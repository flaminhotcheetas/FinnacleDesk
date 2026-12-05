"""Test settings. Tests make no LangSmith traces: they run often, and a free LangSmith account has a monthly limit."""

import os

import pytest

os.environ["LANGSMITH_TRACING"] = "false"


def pytest_collection_modifyitems(config, items):
    """Tests marked "live" call the real Gemini API: run them only with RUN_LIVE=1."""
    if os.environ.get("RUN_LIVE") == "1":
        return
    skip = pytest.mark.skip(reason="live test: set RUN_LIVE=1 to call the real Gemini API")
    for item in items:
        if "live" in item.keywords:
            item.add_marker(skip)
