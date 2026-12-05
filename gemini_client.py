"""Gemini API client with retry logic and LangSmith tracing."""

import logging
import os
import time
from dotenv import load_dotenv
from google import genai
from google.genai import types
from langsmith import traceable
from tenacity import retry, stop_after_attempt, wait_exponential, RetryError

# Load environment variables at module top
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Set httpx and httpcore loggers to WARNING
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)


class GeminiAPIError(Exception):
    """Custom exception for Gemini API errors after retries exhausted."""
    pass


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=4),
    reraise=True
)
def _call_gemini_with_retry(client: genai.Client, model_name: str, message_text: str, system_instruction: str) -> types.GenerateContentResponse:
    """
    Call Gemini API with retry logic.
    
    Retries: 3 attempts with exponential backoff (1s, 2s, 4s)
    """
    response = client.models.generate_content(
        model=model_name,
        contents=message_text,
        config=types.GenerateContentConfig(
            system_instruction=system_instruction,
            temperature=0.7,
        )
    )
    return response


@traceable(
    run_type="llm",
    name="gemini_call",
    metadata={"ls_provider": "google_genai", "ls_model_name": "gemini-3.5-flash-lite"}
)
def call_gemini(message_text: str, system_instruction: str) -> dict:
    """
    Call Gemini API with the given message and system instruction.
    
    Args:
        message_text: The user's message text
        system_instruction: System instruction for Gemini
        
    Returns:
        dict with keys:
            - reply: The AI's response text
            - usage_metadata: Token counts (input_tokens, output_tokens, total_tokens)
            - duration: Time taken in seconds
            
    Raises:
        GeminiAPIError: After 3 failed retry attempts
    """
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY not found in environment")
    
    model_name = "gemini-3.5-flash-lite"
    client = genai.Client(api_key=api_key)
    
    start_time = time.time()
    
    try:
        response = _call_gemini_with_retry(client, model_name, message_text, system_instruction)
        duration = time.time() - start_time
        
        # Extract reply text
        reply = response.text if response.text else ""
        
        # Extract token counts from response metadata
        usage_metadata = {
            "input_tokens": getattr(response.usage_metadata, "prompt_token_count", 0),
            "output_tokens": getattr(response.usage_metadata, "candidates_token_count", 0),
            "total_tokens": getattr(response.usage_metadata, "total_token_count", 0),
        }
        
        logger.info(f"Gemini call successful: {usage_metadata['total_tokens']} tokens in {duration:.2f}s")
        
        return {
            "reply": reply,
            "usage_metadata": usage_metadata,
            "duration": duration
        }
        
    except RetryError as e:
        duration = time.time() - start_time
        logger.error(f"Gemini API call failed after 3 retries: {e}")
        raise GeminiAPIError(f"Failed to get response from Gemini after 3 attempts (took {duration:.1f}s)") from e
    except Exception as e:
        duration = time.time() - start_time
        logger.error(f"Gemini API call error: {e}")
        raise GeminiAPIError(f"Gemini API error: {str(e)}") from e
