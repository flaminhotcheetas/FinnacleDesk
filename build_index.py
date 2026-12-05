"""Build vector index for Finance handbook."""

import ctypes
import logging
import os
import platform
import re
import sys
from pathlib import Path

import chromadb
import httpx
from dotenv import load_dotenv
from google import genai
from google.genai import types
from langsmith import traceable

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Handbook source
HANDBOOK_URL = "https://docs.google.com/document/d/1dq_q2xNyQ7LyqSQcD4y9yqPmfOv6tFvnbwIpGgJvt18/export?format=md"
HANDBOOK_PATH = Path("handbook/finance-policy.md")
CHROMA_DATA_DIR = "chroma_data"
COLLECTION_NAME = "finance_handbook"

# Rule ID pattern: capital letters, hyphen, three digits
RULE_ID_PATTERN = re.compile(r'### \*\*([A-Z]+-\d{3}) (.+?)\*\*', re.MULTILINE)


def fix_windows_stream_limit():
    """Raise Windows C runtime open file limit if needed."""
    if platform.system() != "Windows":
        return
    
    try:
        # Try to get current limit
        current = ctypes.cdll.msvcrt._getmaxstdio()
        logger.info(f"Windows C runtime max stdio: {current}")
        
        # Raise to 2048 if lower
        if current < 2048:
            result = ctypes.cdll.msvcrt._setmaxstdio(2048)
            logger.info(f"Raised Windows C runtime max stdio to: {result}")
    except Exception as e:
        logger.warning(f"Could not adjust Windows stream limit: {e}")


def download_handbook() -> str:
    """Download handbook from Google Docs, fallback to local copy."""
    logger.info(f"Downloading handbook from {HANDBOOK_URL}")
    
    try:
        with httpx.Client(timeout=30.0, follow_redirects=True) as client:
            response = client.get(HANDBOOK_URL)
            response.raise_for_status()
            content = response.text
            logger.info(f"Downloaded handbook: {len(content)} characters")
            return content
    except Exception as e:
        logger.error(f"Failed to download handbook: {e}")
        
        # Fallback to existing local copy
        if HANDBOOK_PATH.exists():
            logger.info(f"Using existing local copy: {HANDBOOK_PATH}")
            with open(HANDBOOK_PATH, "r", encoding="utf-8") as f:
                return f.read()
        else:
            logger.error("No local copy available. Cannot proceed.")
            sys.exit(1)


def clean_markdown(text: str) -> str:
    """Remove Google Docs Markdown export artifacts."""
    # Remove bold markers in headings: ### **FIN-001 Meals** → ### FIN-001 Meals
    text = re.sub(r'### \*\*([A-Z]+-\d{3})\*\* (.+?)$', r'### \1 \2', text, flags=re.MULTILINE)
    
    # Remove escaped dots: 2026\. → 2026.
    text = text.replace(r'\.', '.')
    
    # Remove quote prefixes before lists: > - → -
    text = re.sub(r'^> ([-*])', r'\1', text, flags=re.MULTILINE)
    
    return text


def split_into_rules(text: str) -> list[dict]:
    """Split the handbook into rules: one passage per rule. (Module 2: yours to fill.)

    Each rule starts with a heading that RULE_ID_PATTERN matches, for example "### **FIN-001 Meals**":
    group 1 is the rule ID (FIN-001), group 2 the title (Meals). A rule's text runs from the end of its
    heading to the start of the next heading (or to the end of the handbook), with spaces trimmed.

    Return a list of dicts, in handbook order, each with:
    rule_id, title, text, and full_content = f"{rule_id} {title}\n\n{text}" (the text that is embedded).
    """
    # Find all rule headings using the given pattern
    matches = list(RULE_ID_PATTERN.finditer(text))
    
    if not matches:
        return []
    
    rules = []
    
    for i, match in enumerate(matches):
        # Extract rule_id and title from the regex groups
        rule_id = match.group(1)
        title = match.group(2)
        
        # Find where the rule's text starts (after the heading line)
        text_start = match.end()
        # Skip to end of line if not already there
        newline_pos = text.find('\n', text_start)
        if newline_pos != -1:
            text_start = newline_pos + 1
        
        # Find where the rule's text ends (start of next heading or end of file)
        if i + 1 < len(matches):
            text_end = matches[i + 1].start()
        else:
            text_end = len(text)
        
        # Extract and strip the rule's text
        rule_text = text[text_start:text_end].strip()
        
        # If text is empty or whitespace-only, raise an error (malformed handbook)
        if not rule_text:
            raise ValueError(f"Rule {rule_id} has no text content (malformed handbook)")
        
        # Build full_content for embedding
        full_content = f"{rule_id} {title}\n\n{rule_text}"
        
        # Add rule dict to results
        rules.append({
            "rule_id": rule_id,
            "title": title,
            "text": rule_text,
            "full_content": full_content
        })
    
    return rules


@traceable(run_type="llm", name="embed_passages")
def embed_passages(rules: list[dict]) -> list[list[float]]:
    """Generate embeddings for all rule passages."""
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        logger.error("GEMINI_API_KEY not found in environment")
        sys.exit(1)
    
    client = genai.Client(api_key=api_key)
    embeddings = []
    
    logger.info(f"Generating embeddings for {len(rules)} passages...")
    
    for i, rule in enumerate(rules, 1):
        try:
            # Create Content with RETRIEVAL_DOCUMENT task type
            content = types.Content(
                parts=[types.Part(text=rule["full_content"])]
            )
            
            # Generate embedding (one Content per text)
            result = client.models.embed_content(
                model="gemini-embedding-2",
                contents=content,
                config=types.EmbedContentConfig(
                    task_type="RETRIEVAL_DOCUMENT"
                )
            )
            
            embeddings.append(result.embeddings[0].values)
            
            if i % 5 == 0:
                logger.info(f"  Embedded {i}/{len(rules)} passages")
                
        except Exception as e:
            logger.error(f"Failed to embed rule {rule['rule_id']}: {e}")
            sys.exit(1)
    
    logger.info(f"Generated {len(embeddings)} embeddings")
    return embeddings


def build_index(rules: list[dict], embeddings: list[list[float]]):
    """Store embeddings in ChromaDB."""
    logger.info("Building ChromaDB index...")
    
    # Fix Windows stream limit before creating client
    fix_windows_stream_limit()
    
    # Create ChromaDB client
    client = chromadb.PersistentClient(
        path=CHROMA_DATA_DIR,
        settings=chromadb.Settings(anonymized_telemetry=False)
    )
    
    # Delete existing collection if present
    try:
        client.delete_collection(name=COLLECTION_NAME)
        logger.info(f"Deleted existing collection: {COLLECTION_NAME}")
    except Exception:
        pass
    
    # Create collection with cosine distance metric
    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"}
    )
    
    # Prepare data for ChromaDB
    ids = [rule["rule_id"] for rule in rules]
    documents = [rule["full_content"] for rule in rules]
    metadatas = [
        {
            "rule_id": rule["rule_id"],
            "title": rule["title"],
            "text": rule["text"],
            "source": "FinWorks Finance Policy"
        }
        for rule in rules
    ]
    
    # Add to collection
    collection.add(
        ids=ids,
        embeddings=embeddings,
        documents=documents,
        metadatas=metadatas
    )
    
    logger.info(f"Stored {len(rules)} passages in ChromaDB collection '{COLLECTION_NAME}'")
    logger.info(f"Index saved to: {CHROMA_DATA_DIR}/")


def main():
    """Main execution: download, process, embed, and index handbook."""
    logger.info("=" * 60)
    logger.info("Building Finance Handbook Index")
    logger.info("=" * 60)
    
    # Create handbook directory
    HANDBOOK_PATH.parent.mkdir(parents=True, exist_ok=True)
    
    # Download handbook
    raw_content = download_handbook()
    
    # Save to file
    with open(HANDBOOK_PATH, "w", encoding="utf-8") as f:
        f.write(raw_content)
    logger.info(f"Saved handbook to: {HANDBOOK_PATH}")
    
    # Clean Markdown artifacts
    cleaned_content = clean_markdown(raw_content)
    
    # Split into rules
    rules = split_into_rules(cleaned_content)
    
    if not rules:
        logger.error("No rules found in handbook. Cannot build index.")
        sys.exit(1)
    
    # Generate embeddings
    embeddings = embed_passages(rules)
    
    # Build ChromaDB index
    build_index(rules, embeddings)
    
    logger.info("=" * 60)
    logger.info("✓ Index building complete!")
    logger.info(f"  - Handbook: {HANDBOOK_PATH}")
    logger.info(f"  - Index: {CHROMA_DATA_DIR}/")
    logger.info(f"  - Rules indexed: {len(rules)}")
    logger.info("=" * 60)


if __name__ == "__main__":
    main()
