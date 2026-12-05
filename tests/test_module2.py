"""Module 2: RAG over the handbook. LOCKED: don't change this file; add your own tests in a new file.

No API key is needed: the handbook is the saved copy, a fake embedder stands in for Gemini, and a
throwaway Chroma collection stands in for the index. Only the test marked "live" uses your real index
and key, and it runs only when you set RUN_LIVE=1.
"""

import re
import uuid
from pathlib import Path

import chromadb
import pytest

import build_index
import handbook_search
import handler

HANDBOOK = Path(__file__).parent.parent / "handbook" / "finance-policy.md"


def rules_from_saved_handbook():
    return build_index.split_into_rules(build_index.clean_markdown(HANDBOOK.read_text(encoding="utf-8")))


# Splitting the handbook into rules

def test_the_handbook_splits_into_its_12_rules():
    rules = rules_from_saved_handbook()
    assert len(rules) == 12, f"Expected 12 rules, got {len(rules)}."
    ids = [r["rule_id"] for r in rules]
    assert len(set(ids)) == 12 and all(re.fullmatch(r"[A-Z]+-\d{3}", i) for i in ids)


def test_each_rule_has_its_id_title_and_text():
    meals = next(r for r in rules_from_saved_handbook() if r["rule_id"] == "FIN-001")
    assert meals["title"] == "Meals"
    assert "2,500" in meals["text"], "The rule's text should hold its own paragraph, with the limits."
    assert "FIN-003" not in meals["text"], "A rule's text must stop at the next rule's heading."
    assert meals["full_content"].startswith("FIN-001 Meals")


# Searching

VECTORS = {"FIN-001": [1.0, 0.0, 0.0], "FIN-003": [0.0, 1.0, 0.0], "FIN-007": [0.0, 0.0, 1.0], "FIN-009": [0.6, 0.8, 0.0]}


@pytest.fixture
def fake_index(monkeypatch):
    """A throwaway collection with four rules, and a fake embedder that points the question at FIN-003."""
    collection = chromadb.EphemeralClient(settings=chromadb.Settings(anonymized_telemetry=False)).create_collection(
        name=f"test-{uuid.uuid4().hex[:8]}", metadata={"hnsw:space": "cosine"})
    collection.add(
        ids=list(VECTORS), embeddings=list(VECTORS.values()),
        metadatas=[{"rule_id": i, "title": i, "text": f"Text of {i}", "source": "FinWorks Finance Policy"} for i in VECTORS])
    monkeypatch.setattr(handbook_search, "open_collection", lambda: collection)
    monkeypatch.setattr(handbook_search, "embed_question", lambda question: [0.05, 1.0, 0.0])


def test_the_closest_rule_comes_first(fake_index):
    passages = handbook_search.search("How many days do I have to claim?")
    assert passages[0]["rule_id"] == "FIN-003"
    assert passages[0]["score"] > 0.99, "Score is 1 minus the cosine distance: almost 1 for the same direction."


def test_passages_are_best_first_with_all_their_fields(fake_index):
    passages = handbook_search.search("How many days do I have to claim?")
    scores = [p["score"] for p in passages]
    assert scores == sorted(scores, reverse=True)
    assert all(0.0 <= s <= 1.0 for s in scores)
    assert set(passages[0]) >= {"rule_id", "title", "text", "source", "score"}
    assert len(passages) <= handbook_search.TOP_K


# Keeping only real rule IDs

def test_only_rule_ids_the_search_found_are_kept():
    passages = [{"rule_id": "FIN-001"}, {"rule_id": "FIN-003"}]
    reply = "Per FIN-099 and FIN-001, meals are covered (FIN-001)."
    assert handbook_search.found_rule_ids(reply, passages) == ["FIN-001"]


def test_a_made_up_rule_is_never_shown_as_a_source(monkeypatch):
    found = [{"rule_id": "FIN-001", "title": "Meals", "text": "…", "source": "FinWorks Finance Policy", "score": 0.78},
             {"rule_id": "FIN-011", "title": "Local travel", "text": "…", "source": "FinWorks Finance Policy", "score": 0.6}]
    monkeypatch.setattr(handler, "_INDEX_EXISTS", True)
    monkeypatch.setattr(handler, "search_handbook", lambda question: found)
    monkeypatch.setattr(handler, "call_gemini", lambda text, instruction: {
        "reply": "Your limit is ₹2,500 (FIN-001). See also FIN-099.", "duration": 0.1,
        "usage_metadata": {"input_tokens": 10, "output_tokens": 5, "total_tokens": 15}})
    response = handler.handle({"text": "What is my meal limit?", "history": []}, {"employee_id": "E012", "name": "Rohan"})
    assert [c["id"] for c in response.get("citations", [])] == ["FIN-001"], (
        "Only FIN-001 should be a source: the reply also names FIN-099, which the search never found.")
    assert response.get("confidence", {}).get("level") == "verified"


@pytest.mark.live
def test_live_the_meal_question_finds_fin_001():
    assert "FIN-001" in [p["rule_id"] for p in handbook_search.search("What is my meal limit?")[:3]]
