# Module 2 checklist: RAG over the handbook

## Requirements
- [ ] **Must** The handbook is split into one passage per rule (12 rules), each with its rule ID, title and text.
- [ ] **Must** A question finds the closest passages by meaning (embeddings and cosine similarity), best first, each with a score from 0 to 1.
- [ ] **Must** The desk shows as sources only rule IDs that the search actually found; a made-up rule ID such as FIN-099 is never shown as a source.

## Execution plan
- [ ] **Must** Only `build_index.py` (`split_into_rules()`) and `handbook_search.py` (`search()`, `found_rule_ids()`) change, plus any extra test file of your own.
- [ ] **Must** The given parts are not changed: the download, the embedding and storing in `build_index.py`, `open_collection()` and `embed_question()` in `handbook_search.py`, `handler.py`, `main.py`, `ui/`, and the locked test file `tests/test_module2.py`.

## Code generation plan
- [ ] **Must** `split_into_rules()` uses the given `RULE_ID_PATTERN`, and each rule's text stops at the next heading.
- [ ] **Must** `search()` uses the given `embed_question()` and `open_collection()`, and the score is 1 minus the cosine distance.
- [ ] **Must** `found_rule_ids()` keeps only IDs that appear in the search's passages, in the order the reply first names them.

## Code and test run
- [ ] **Must** `uv run pytest tests/test_module2.py`: all passed (quote the summary line; the live test is skipped).
- [ ] **Must** `uv run build_index.py` ends with "Rules indexed: 12".
- [ ] **Must** `uv run ask.py "What is my meal limit?" --as E012` cites FIN-001, and its citations list only rules the reply names.
- [ ] **Must** `uv run check.py`: every line PASS.

## Finish
- [ ] **Must** The key check on staged files, printing file names only: `git diff --cached --name-only | xargs grep -lsE "AIza[0-9A-Za-z_-]{30}|lsv2_[a-z]{2}_"` finds nothing.
- [ ] **Must** `guide-docs/audit.md` starts with the full module prompt, quoted exactly, and has an entry with the student's exact words for every message they sent.
- [ ] **Must** Every timestamp in `audit.md` came from running `date -u` at the time (no round or estimated times).
