"""FinnacleDesk Module 1 - FastAPI web server."""

import csv
import logging
import os
from pathlib import Path
from typing import Optional
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import handler

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Set httpx and httpcore loggers to WARNING
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

# Create FastAPI app
app = FastAPI(title="FinnacleDesk", version="1.0.0")


# Request/Response models
class ChatRequest(BaseModel):
    message: str
    employee_id: str
    history: list = []
    image: Optional[str] = None
    image_mime: Optional[str] = None


# --- API ROUTES (DEFINE FIRST) ---

@app.get("/api/employees")
async def get_employees():
    """
    Get employee list from CSV.
    Returns JSON array with employee data.
    """
    try:
        employees = []
        csv_path = Path("data/employees.csv")
        
        with open(csv_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                # Required fields: employee_id, name
                # Optional fields: title, department, location, grade
                employee = {
                    "employee_id": row["employee_id"],
                    "name": row["name"]
                }
                
                # Add optional fields if present
                for field in ["title", "department", "location", "grade"]:
                    if field in row and row[field]:
                        employee[field] = row[field]
                
                employees.append(employee)
        
        logger.info(f"Loaded {len(employees)} employees from CSV")
        return employees
        
    except FileNotFoundError:
        logger.error("employees.csv not found")
        raise HTTPException(status_code=500, detail="Employee data not found")
    except Exception as e:
        logger.error(f"Error reading employees.csv: {e}")
        raise HTTPException(status_code=500, detail="Error loading employee data")


@app.post("/api/chat")
async def chat(request: ChatRequest):
    """
    Handle chat message from UI.
    Always returns HTTP 200 with JSON response.
    """
    try:
        # Transform UI request format to handler format
        message_dict = {
            "text": request.message,  # Extract text from "message" field
            "history": request.history,
            "image": request.image,
            "image_mime": request.image_mime
        }
        
        # Look up employee name from CSV
        employee_name = "Unknown"
        try:
            csv_path = Path("data/employees.csv")
            with open(csv_path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    if row["employee_id"] == request.employee_id:
                        employee_name = row["name"]
                        break
        except Exception as e:
            logger.warning(f"Could not look up employee name: {e}")
        
        # Create asker dict
        asker_dict = {
            "employee_id": request.employee_id,
            "name": employee_name
        }
        
        # Call handler
        response = handler.handle(message_dict, asker_dict)
        
        logger.info(f"Chat request processed for {employee_name}")
        return response
        
    except Exception as e:
        # Always return HTTP 200 with user-friendly error
        logger.error(f"Error in chat endpoint: {e}", exc_info=True)
        return {
            "reply": "I encountered an issue processing your request. Please try again.",
            "steps": [
                {
                    "kind": "check",
                    "title": "Server error",
                    "detail": "Internal processing error"
                }
            ]
        }


# --- STATIC FILE SERVING (DEFINE AFTER API ROUTES) ---

# Mount assets folder
app.mount("/assets", StaticFiles(directory="ui/assets"), name="assets")


# Serve root index.html
@app.get("/")
async def root():
    """Serve the chat interface."""
    index_path = Path("ui/index.html")
    if not index_path.exists():
        raise HTTPException(status_code=404, detail="Chat interface not found")
    return FileResponse(index_path)


# Entry point
if __name__ == "__main__":
    import uvicorn
    logger.info("Starting FinnacleDesk server on http://127.0.0.1:8000")
    uvicorn.run(app, host="127.0.0.1", port=8000)
