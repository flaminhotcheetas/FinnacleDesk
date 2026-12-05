"""Message handler - bridges server/CLI and AI client."""

import ctypes
import logging
import os
import platform
from pathlib import Path
from typing import List

import chromadb
from dotenv import load_dotenv
from google import genai
from google.genai import types
from langsmith import traceable

from gemini_client import call_gemini, GeminiAPIError
import handbook_search

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# ChromaDB settings
CHROMA_DATA_DIR = "chroma_data"
COLLECTION_NAME = "finance_handbook"


# System instruction for Gemini
SYSTEM_INSTRUCTION = (
    "You are FinnacleDesk, the FinWorks employee service desk assistant. "
    "Be helpful, concise and professional. Don't pretend to have access to internal systems. "
    "Keep answers short."
)

HANDBOOK_SYSTEM_INSTRUCTION = (
    "You are FinnacleDesk, the FinWorks employee service desk assistant. "
    "Answer the question based ONLY on the handbook passages provided below. "
    "When referencing a rule, cite its rule ID (e.g., FIN-001, AUTO-001, HR-017). "
    "If the handbook doesn't cover the question, say so clearly and suggest asking the Finance team. "
    "Only if the question has nothing to do with FinWorks rules, expenses or claims (for example sport, news "
    "or general knowledge), say instead: \"I only handle Finance policy questions from the FinWorks handbook. "
    "This question is outside my scope.\" "
    "Never guess or make up information not in the passages."
)


# Startup check: Warn if index doesn't exist
def _check_index_exists() -> bool:
    """Check if ChromaDB index exists."""
    chroma_path = Path(CHROMA_DATA_DIR)
    return chroma_path.exists() and chroma_path.is_dir()


_INDEX_EXISTS = _check_index_exists()

if not _INDEX_EXISTS:
    logger.warning("=" * 60)
    logger.warning("ChromaDB index not found!")
    logger.warning("Please build the index first:")
    logger.warning("  uv run build_index.py")
    logger.warning("=" * 60)


# The handbook search itself lives in handbook_search.py, so the MCP server can use it too.
# Here it is traced as a retriever step of the message's trace.
search_handbook = traceable(run_type="retriever", name="search_handbook")(handbook_search.search)


def handle(message: dict, asker: dict) -> dict:
    """
    Handle a message from the chat interface or CLI.
    
    Args:
        message: dict with keys:
            - text: The user's message text
            - history: List of previous conversation turns (unused in Module 2)
            - image: Base64 image data or None
            - image_mime: Image MIME type or None
        asker: dict with keys:
            - employee_id: Employee ID (e.g., "E012")
            - name: Employee name
            
    Returns:
        dict with keys:
            - reply: The response text
            - steps: List of processing steps taken
            - usage: Token usage and timing (omitted on errors before Gemini call)
            - citations: List of handbook passages (Module 2)
            - confidence: Confidence level and score (Module 2)
    """
    logger.info(f"Handling message from {asker.get('name', 'Unknown')} ({asker.get('employee_id', 'Unknown')})")
    
    # Check for image attachment - politely reject
    if message.get("image"):
        logger.info("Message contains image - rejecting politely")
        return {
            "reply": "I can only handle text messages for now. Please send your question as text.",
            "steps": [
                {
                    "kind": "refusal",
                    "title": "Image not supported",
                    "detail": "Module 1 supports text only"
                }
            ]
        }
    
    message_text = message.get("text", "")
    if not message_text.strip():
        logger.warning("Empty message received")
        return {
            "reply": "I didn't receive any message. Please type your question.",
            "steps": [
                {
                    "kind": "check",
                    "title": "Empty message"
                }
            ]
        }
    
    # Module 2: Search handbook if index exists
    passages = []
    search_duration = 0.0
    
    if _INDEX_EXISTS:
        try:
            import time
            start_time = time.time()
            passages = search_handbook(message_text)
            search_duration = time.time() - start_time
            logger.info(f"Handbook search completed in {search_duration:.2f}s")
        except Exception as e:
            logger.error(f"Handbook search failed: {e}")
            # Continue without handbook context
    
    # Build context from passages
    if passages:
        context = "HANDBOOK PASSAGES:\n\n"
        for i, passage in enumerate(passages, 1):
            context += f"{i}. {passage['rule_id']} - {passage['title']}\n"
            context += f"{passage['text']}\n\n"
        
        prompt = f"{context}\nQUESTION: {message_text}"
        system_instruction = HANDBOOK_SYSTEM_INSTRUCTION
    else:
        prompt = message_text
        system_instruction = SYSTEM_INSTRUCTION
    
    # Call Gemini
    try:
        result = call_gemini(prompt, system_instruction)
        
        reply = result["reply"]
        duration = result["duration"]
        tokens = result["usage_metadata"]
        
        # Module 2: the rule IDs the reply names that the search really found (handbook_search.found_rule_ids)
        cited_ids = handbook_search.found_rule_ids(reply, passages) if passages else []

        # Build steps
        steps = []
        
        if passages:
            best_score = passages[0]["score"]
            steps.append({
                "kind": "search",
                "title": "Searched the handbook",
                "detail": f"{len(passages)} passages, best match {best_score:.2f}",
                "seconds": round(search_duration, 2)
            })
        
        steps.append({
            "kind": "ai",
            "title": "Asked Gemini",
            "seconds": round(duration, 2),
            "tokens": tokens["total_tokens"]
        })
        
        # Build response
        response = {
            "reply": reply,
            "steps": steps,
            "usage": {
                "ai_calls": 1,
                "input_tokens": tokens["input_tokens"],
                "output_tokens": tokens["output_tokens"],
                "total_tokens": tokens["total_tokens"],
                "seconds": round(search_duration + duration, 2)
            }
        }
        
        # Module 2: sources are only the rules the reply cites; confidence says how well they matched.
        # verified: a cited rule matched well (0.7 or more); partial: cited, but a weaker match;
        # unsure ("Not covered" in the page): the reply cites no rule the search found.
        if passages:
            cited = sorted((p for p in passages if p["rule_id"] in cited_ids), key=lambda p: p["score"], reverse=True)
            if cited:
                response["citations"] = [
                    {"id": p["rule_id"], "title": p["title"], "text": p["text"],
                     "source": p["source"], "score": round(p["score"], 2)}
                    for p in cited
                ]
                top = cited[0]["score"]
                response["confidence"] = {"level": "verified" if top >= 0.7 else "partial", "score": round(top, 2)}
            else:
                response["confidence"] = {"level": "unsure", "score": round(passages[0]["score"], 2),
                                          "note": "The answer cites no handbook rule."}

        logger.info(f"Successfully generated reply: {tokens['total_tokens']} tokens")
        return response
        
    except GeminiAPIError as e:
        # Gemini call failed after retries
        logger.error(f"Gemini API error: {e}")
        return {
            "reply": "I apologize, but I'm having trouble connecting right now. Please try again in a moment.",
            "steps": [
                {
                    "kind": "ai",
                    "title": "AI call failed after 3 retries",
                    "detail": "Connection issue"
                }
            ]
            # Note: usage field omitted on error
        }
    except Exception as e:
        # Unexpected error
        logger.error(f"Unexpected error in handler: {e}", exc_info=True)
        return {
            "reply": "I encountered an unexpected issue. Please try again.",
            "steps": [
                {
                    "kind": "check",
                    "title": "Internal error",
                    "detail": "Unexpected issue occurred"
                }
            ]
            # Note: usage field omitted on error
        }
