"""Message handler - bridges server/CLI and AI client."""

import logging
from gemini_client import call_gemini, GeminiAPIError

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# System instruction for Gemini
SYSTEM_INSTRUCTION = (
    "You are FinnacleDesk, the FinWorks employee service desk assistant. "
    "Be helpful, concise and professional. Don't pretend to have access to internal systems. "
    "Keep answers short."
)


def handle(message: dict, asker: dict) -> dict:
    """
    Handle a message from the chat interface or CLI.
    
    Args:
        message: dict with keys:
            - text: The user's message text
            - history: List of previous conversation turns (unused in Module 1)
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
    
    # Call Gemini (Module 1: current message only, history unused)
    try:
        result = call_gemini(message_text, SYSTEM_INSTRUCTION)
        
        reply = result["reply"]
        duration = result["duration"]
        tokens = result["usage_metadata"]
        
        # Build response
        response = {
            "reply": reply,
            "steps": [
                {
                    "kind": "ai",
                    "title": "Asked Gemini",
                    "seconds": round(duration, 2),
                    "tokens": tokens["total_tokens"]
                }
            ],
            "usage": {
                "ai_calls": 1,
                "input_tokens": tokens["input_tokens"],
                "output_tokens": tokens["output_tokens"],
                "total_tokens": tokens["total_tokens"],
                "seconds": round(duration, 2)
            }
        }
        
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
