# FinnacleDesk - Setup Instructions

Follow these steps to set up and run FinnacleDesk on your machine.

## Prerequisites

- **Python 3.12 or higher** installed on your system
- **uv** package manager installed ([Installation guide](https://docs.astral.sh/uv/getting-started/installation/))

## Setup Steps

### 1. Navigate to the project directory

```bash
cd /path/to/FinnacleDesk
```

### 2. Create your environment configuration file

Copy the example file to create your own `.env`:

```bash
cp .env.example .env
```

### 3. Get your Gemini API key

1. Go to [Google AI Studio](https://aistudio.google.com/app/apikey)
2. Sign in with your Google account
3. Click "Create API Key"
4. Copy the generated API key

### 4. Get your LangSmith API key

1. Go to [LangSmith Settings](https://smith.langchain.com/settings)
2. Sign in or create an account
3. Navigate to API Keys section
4. Create a new API key
5. Copy the generated API key

### 5. Configure your .env file

Open `.env` in a text editor and fill in your API keys:

```
GEMINI_API_KEY=your_gemini_key_here
LANGSMITH_API_KEY=your_langsmith_key_here
LANGSMITH_TRACING=true
LANGSMITH_PROJECT=finnacledesk
```

**Important**: Replace `your_gemini_key_here` and `your_langsmith_key_here` with the actual keys you obtained in steps 3 and 4.

### 6. Install dependencies

Run uv to install all required Python packages:

```bash
uv sync
```

This will read `pyproject.toml` and install FastAPI, Gemini client, LangSmith, and other dependencies.

### 7. Verify your setup

Run the validation script to check everything is configured correctly:

```bash
uv run check.py
```

You should see "PASS" for all checks. If any check fails, review the error message and fix the issue before proceeding.

### 8. Start the server

Launch FinnacleDesk:

```bash
uv run main.py
```

You should see a message like:
```
INFO: Starting FinnacleDesk server on http://127.0.0.1:8000
INFO: Uvicorn running on http://127.0.0.1:8000
```

### 9. Open the chat interface

Open your web browser and go to:

```
http://localhost:8000
```

You should see the FinnacleDesk chat interface. Select an employee from the "Who am I" dropdown and start asking questions!

### 10. Test from the command line (optional)

You can also test FinnacleDesk from your terminal:

```bash
uv run ask.py "Hello, what can you help me with?" --as E012
```

This will print the JSON response that the web interface receives.

To continue a conversation, use the `--continue` flag:

```bash
uv run ask.py "What was my previous question?" --as E012 --continue
```

## Troubleshooting

### "FAIL: Missing .env settings"
- Make sure you created the `.env` file (step 2)
- Verify you filled in both API keys (step 5)

### "FAIL: Gemini test call failed"
- Check your `GEMINI_API_KEY` is correct
- Verify you have internet connectivity
- Make sure the API key is enabled in Google AI Studio

### "FAIL: Chat page not served"
- Verify the `ui/` folder exists in your project directory
- Check that `ui/index.html` is present

### "Module not found" errors
- Run `uv sync` again to ensure all dependencies are installed
- Make sure you're running commands with `uv run` prefix

### Port 8000 already in use
- Stop any other server running on port 8000, or
- Edit `main.py` and change the port number in the `uvicorn.run()` call

## Next Steps

Once FinnacleDesk is running:

1. Try asking various questions to test the AI responses
2. Check the LangSmith dashboard to see trace data: https://smith.langchain.com
3. Look at the "steps" and "usage" information displayed under each response

---

## Module 2: Handbook Search with Citations

Module 2 adds the ability to answer questions from the FinWorks Finance handbook with verified citations.

### Prerequisites

Module 1 must be fully set up and working before proceeding with Module 2.

### Additional Setup for Module 2

#### 11. Build the handbook index

Before using handbook search, you need to build the vector index:

```bash
uv run build_index.py
```

**What this does:**
- Downloads the latest FinWorks Finance Policy from Google Docs
- Saves it as `handbook/finance-policy.md`
- Splits the handbook into rule-based passages
- Generates embeddings using Gemini
- Stores the vector index in `chroma_data/`

**This only needs to be done once.** The index is saved to disk and reused on subsequent starts.

**Expected output:**
```
Building Finance Handbook Index
Downloaded handbook: XXXXX characters
Saved handbook to: handbook/finance-policy.md
Split handbook into XX rules
Generating embeddings for XX passages...
Stored XX passages in ChromaDB collection 'finance_handbook'
✓ Index building complete!
```

**If the download fails:** The script will use the existing local copy of the handbook if present.

#### 12. Verify Module 2 setup

Run the check script to verify everything is configured correctly:

```bash
uv run check.py
```

You should now see **8 checks** including:
- Handbook Index (Module 2) - **PASS**

#### 13. Test handbook search

Try asking a question that the handbook covers:

```bash
uv run ask.py "What is my meal limit?" --as E012
```

**Expected behavior:**
- The answer cites a rule ID (e.g., FIN-001)
- The response includes `citations` with passage details
- The response includes `confidence` score
- Steps show "Searched the handbook" before the AI call

Try a question that is not about FinWorks Finance:

```bash
uv run ask.py "Who won the cricket match yesterday?" --as E012
```

**Expected behavior:**
- The answer says the desk only handles Finance policy questions from the FinWorks handbook and that this question is outside its scope
- It does not send you to the Finance team
- No source is shown

### Rebuilding the Index

If the handbook is updated, rebuild the index:

```bash
uv run build_index.py
```

The script will download the latest version and rebuild the index from scratch.

### Module 2 Troubleshooting

#### "FAIL: Handbook index not found"
- Run `uv run build_index.py` to build the index
- Check that `chroma_data/` directory was created

#### "Failed to download handbook"
- Check your internet connection
- The script will use the existing local copy if present
- Manual workaround: Place the handbook at `handbook/finance-policy.md`

#### No citations in responses
- Verify the index exists: `uv run check.py`
- Check server startup logs for index warnings
- Rebuild the index: `uv run build_index.py`

#### "ChromaDB index not found" warning at startup
- This is informational only - the server will still start
- Run `uv run build_index.py` to build the index
- Handbook search will be enabled after building

---

## Stopping the Server

Press `Ctrl+C` in the terminal where the server is running to stop it.

## Platform-Specific Notes

### Windows
- Use Command Prompt or PowerShell
- Commands work the same: `uv run main.py`

### macOS/Linux
- Use Terminal
- Commands work the same: `uv run main.py`

The application is designed to work identically on both platforms.
