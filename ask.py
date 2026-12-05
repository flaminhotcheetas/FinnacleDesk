"""CLI tool for testing FinnacleDesk from the terminal."""

import argparse
import csv
import json
import sys
from pathlib import Path
from dotenv import load_dotenv
import handler

# Load environment variables
load_dotenv()

HISTORY_FILE = ".ask_history.json"


def load_history():
    """Load conversation history from file."""
    history_path = Path(HISTORY_FILE)
    if history_path.exists():
        try:
            with open(history_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"Warning: Could not load history: {e}", file=sys.stderr)
            return []
    return []


def save_history(history):
    """Save conversation history to file."""
    try:
        with open(HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(history, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"Warning: Could not save history: {e}", file=sys.stderr)


def get_employee_name(employee_id):
    """Look up employee name from CSV."""
    try:
        csv_path = Path("data/employees.csv")
        with open(csv_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                if row["employee_id"] == employee_id:
                    return row["name"]
    except Exception as e:
        print(f"Warning: Could not load employee data: {e}", file=sys.stderr)
    return "Unknown"


def main():
    parser = argparse.ArgumentParser(description="FinnacleDesk CLI - Test the desk from your terminal")
    parser.add_argument("message", help="Your question or message")
    parser.add_argument("--as", dest="employee_id", default="E012", help="Employee ID (default: E012)")
    parser.add_argument("--continue", dest="continue_conversation", action="store_true",
                       help="Continue previous conversation (load history)")
    
    args = parser.parse_args()
    
    # Load history if --continue flag is set
    if args.continue_conversation:
        history = load_history()
    else:
        history = []
        # Clear history file when starting new conversation
        if Path(HISTORY_FILE).exists():
            Path(HISTORY_FILE).unlink()
    
    # Get employee name
    employee_name = get_employee_name(args.employee_id)
    
    # Create message dict
    # Note: History is loaded but NOT sent to Gemini in Module 1 (for Module 3)
    message_dict = {
        "text": args.message,
        "history": history,
        "image": None,
        "image_mime": None
    }
    
    # Create asker dict
    asker_dict = {
        "employee_id": args.employee_id,
        "name": employee_name
    }
    
    # Call handler
    try:
        response = handler.handle(message_dict, asker_dict)
        
        # Update history with this turn
        history.append({"role": "user", "text": args.message})
        history.append({"role": "assistant", "text": response.get("reply", "")})
        
        # Save updated history
        save_history(history)
        
        # Print response JSON to stdout
        print(json.dumps(response, indent=2, ensure_ascii=False))
        
        sys.exit(0)
        
    except Exception as e:
        # Print error to stderr, but still output valid JSON to stdout
        print(f"Error: {e}", file=sys.stderr)
        error_response = {
            "reply": "An error occurred processing your request.",
            "steps": [
                {
                    "kind": "check",
                    "title": "CLI error"
                }
            ]
        }
        print(json.dumps(error_response, indent=2, ensure_ascii=False))
        sys.exit(1)


if __name__ == "__main__":
    main()
