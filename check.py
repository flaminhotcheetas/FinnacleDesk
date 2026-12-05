"""Validation script for FinnacleDesk setup verification."""

import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

def check_env_settings():
    """Check that all required .env settings have values."""
    env_path = Path(".env")
    if not env_path.exists():
        print("FAIL: .env file not found")
        return False
    
    required_settings = [
        "GEMINI_API_KEY",
        "LANGSMITH_API_KEY",
        "LANGSMITH_TRACING",
        "LANGSMITH_PROJECT"
    ]
    
    missing = []
    for setting in required_settings:
        value = os.getenv(setting)
        if not value or not value.strip():
            missing.append(setting)
    
    if missing:
        print(f"FAIL: Missing .env settings: {', '.join(missing)}")
        return False
    
    print("PASS: All .env settings have values")
    return True


def check_chat_page():
    """Check that GET / returns the chat page using TestClient."""
    try:
        from fastapi.testclient import TestClient
        from main import app
        
        client = TestClient(app)
        response = client.get("/")
        
        if response.status_code == 200 and "text/html" in response.headers.get("content-type", ""):
            print("PASS: GET / returns the chat page")
            return True
        else:
            print(f"FAIL: GET / returned status {response.status_code}")
            return False
            
    except Exception as e:
        print(f"FAIL: Chat page check error: {e}")
        return False


def check_employees_endpoint():
    """Check that GET /api/employees returns staff list using TestClient."""
    try:
        from fastapi.testclient import TestClient
        from main import app
        
        client = TestClient(app)
        response = client.get("/api/employees")
        
        if response.status_code != 200:
            print(f"FAIL: GET /api/employees returned status {response.status_code}")
            return False
        
        data = response.json()
        if not isinstance(data, list):
            print("FAIL: GET /api/employees did not return a list")
            return False
        
        if len(data) == 0:
            print("FAIL: GET /api/employees returned empty list")
            return False
        
        # Check first employee has required fields
        first_emp = data[0]
        if "employee_id" not in first_emp or "name" not in first_emp:
            print("FAIL: Employee data missing required fields")
            return False
        
        print("PASS: GET /api/employees returns staff list")
        return True
        
    except Exception as e:
        print(f"FAIL: Employees endpoint check error: {e}")
        return False


def check_chat_endpoint():
    """Check that POST /api/chat returns reply, steps, and usage using TestClient."""
    try:
        from fastapi.testclient import TestClient
        from main import app
        
        client = TestClient(app)
        
        # Send test message
        test_request = {
            "message": "Hello",
            "employee_id": "E012",
            "history": [],
            "image": None,
            "image_mime": None
        }
        
        response = client.post("/api/chat", json=test_request)
        
        if response.status_code != 200:
            print(f"FAIL: POST /api/chat returned status {response.status_code}")
            return False
        
        data = response.json()
        
        # Check for required fields
        if "reply" not in data:
            print("FAIL: POST /api/chat response missing 'reply'")
            return False
        
        if "steps" not in data:
            print("FAIL: POST /api/chat response missing 'steps'")
            return False
        
        if "usage" not in data:
            print("FAIL: POST /api/chat response missing 'usage'")
            return False
        
        print("PASS: POST /api/chat returns reply, steps, usage")
        return True
        
    except Exception as e:
        print(f"FAIL: Chat endpoint check error: {e}")
        return False


def check_gemini_api():
    """Check that Gemini API responds to a test question."""
    try:
        from gemini_client import call_gemini
        
        # Make a tiny test call
        result = call_gemini("Hi", "You are a helpful assistant.")
        
        if "reply" in result and result["reply"]:
            print("PASS: Gemini answers test question")
            return True
        else:
            print("FAIL: Gemini did not return a reply")
            return False
            
    except Exception as e:
        print(f"FAIL: Gemini test call failed: {e}")
        return False


def check_langsmith_tracing():
    """Check that LangSmith tracing is configured."""
    tracing = os.getenv("LANGSMITH_TRACING", "").lower()
    api_key = os.getenv("LANGSMITH_API_KEY", "")
    
    if tracing == "true" and api_key.strip():
        print("PASS: LangSmith tracing is configured")
        return True
    else:
        if tracing != "true":
            print("FAIL: LANGSMITH_TRACING not set to 'true'")
        else:
            print("FAIL: LANGSMITH_API_KEY not set")
        return False


def check_handler_function():
    """Check that handler.handle() returns a reply."""
    try:
        import handler
        
        test_message = {
            "text": "Test",
            "history": [],
            "image": None,
            "image_mime": None
        }
        
        test_asker = {
            "employee_id": "E012",
            "name": "Test User"
        }
        
        response = handler.handle(test_message, test_asker)
        
        if "reply" in response and response["reply"]:
            print("PASS: handle() returns a reply")
            return True
        else:
            print("FAIL: handle() did not return a reply")
            return False
            
    except Exception as e:
        print(f"FAIL: handle() test failed: {e}")
        return False


def check_handbook_index():
    """Check that ChromaDB handbook index exists (Module 2)."""
    index_path = Path("chroma_data")
    
    if index_path.exists() and index_path.is_dir():
        print("PASS: Handbook index exists")
        return True
    else:
        print("FAIL: Handbook index not found. Run: uv run build_index.py")
        return False


def main():
    """Run all checks and report results."""
    checks = [
        ("Environment Settings", check_env_settings),
        ("Chat Page (GET /)", check_chat_page),
        ("Employees Endpoint (GET /api/employees)", check_employees_endpoint),
        ("Chat Endpoint (POST /api/chat)", check_chat_endpoint),
        ("Gemini API", check_gemini_api),
        ("LangSmith Tracing", check_langsmith_tracing),
        ("Handler Function", check_handler_function),
        ("Handbook Index (Module 2)", check_handbook_index),
    ]
    
    results = []
    
    print("=" * 60)
    print("FinnacleDesk - Setup Verification")
    print("=" * 60)
    print()
    
    for name, check_func in checks:
        results.append(check_func())
        print()
    
    print("=" * 60)
    
    passed = sum(results)
    total = len(results)
    
    print(f"\nResults: {passed}/{total} checks passed")
    
    if passed == total:
        print("\n✓ All checks passed! FinnacleDesk is ready to use.")
        sys.exit(0)
    else:
        print(f"\n✗ {total - passed} check(s) failed. Please review the output above.")
        sys.exit(1)


if __name__ == "__main__":
    main()
