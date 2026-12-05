# Your interview checklist

Eight questions an interviewer is likely to ask about a project like this. At the end of each module, fill in the rows that module covers, **from your own build**: the file that does it, what you saw in a done check, and one number from the steps under a reply or from LangSmith. By the end of Module 6, this page is your script.

Page 01 copies this file into your `FinnacleDesk` project; fill it in there. Git saves it with your work, and the starters never overwrite it.

Some answers come from what **you** built, and some from the full FinnacleDesk your facilitator shows. Say which is which: "I built the claims tool; the full version adds an allow-list of tools" is a strong, honest answer.

| # | The question | Modules that give you the answer | What to point to |
|---|---|---|---|
| 1 | Walk me through your architecture. Why this many parts? | 1, 3a, 3b, 6 | The chat page, the server, `handle()`, the agent and its tools; what you would not add, and why |
| 2 | How do you know the AI's answer is right? | 2, 6 | The rule ID quoted from the search; the code that removes a made-up rule ID; your evals |
| 3 | What is the agent not allowed to do, and how is that enforced? | 3a, 3b, 4, 5 | The claims tool with no employee-ID input; the refusal before any AI call; the 4-call limit; the code deciding the claim; the manager's approval |
| 4 | What happens when the model's API fails or limits you? | 1 | Three tries with a growing wait, then an apology; the Wi-Fi done check |
| 5 | What data goes to the model, and should it? | 1, 3a | Made-up data only; keys in `.env`; the asker never taken from the message |
| 6 | Which data structure or algorithm does your system rely on, and why? | 2, 3b, 4, 5 | See the table below |
| 7 | What does one answer cost, and how slow is it? | 1 to 4, 6 | The tokens and seconds under a reply; the cost in LangSmith; why Module 3b needs two or three AI calls; the cost and latency lines in your eval report |
| 8 | What did you build, and how did you work? | All | Your Git tags; the piece you built in each module and what was given; Kiro's notes in `guide-history`; one Kiro recommendation you rejected, and why |

## The data structures and algorithms in your build (question 6)

| Module | Where | What it is | Why it matters |
|---|---|---|---|
| 1 | The retries | A wait that doubles each time (exponential backoff) | Gives a busy service room to recover |
| 2 | The handbook search | Vectors compared by similarity; the best k kept (top-k) | Finds meaning, not matching words |
| 2 | The rule-ID check | A set of the IDs the search returned | Membership is checked in one step, however many rules there are |
| 3b | The agent | A graph: a model step, a tool step, and an edge that checks the limits | The path is fixed and testable; it can't loop forever |
| 3b | The guard | A pattern match on staff IDs, before any AI call | No wording can reach the model with someone else's ID |
| 4 | The rule card | A decision table, read from a file | A limit changes without a code change |
| 4 | The duplicate check | A set of (vendor, date) pairs from the employee's earlier claims | Each duplicate check is one lookup, however many claims there are |
| 5 | The claim's life | A state machine: waiting, then approved or rejected | No claim can skip a step or go back |
| 5 | Exactly once | One conditional update, with a signature (a hash) on the link | The first click wins; a changed link is refused |

## Your notes

For each question, write two or three sentences in your own words, with one real number or file name from your build.

1. *(Module 1 covers this)*

2. **How do you know the AI's answer is right?** I implemented RAG (retrieval-augmented generation) in Module 2, which searches the Finance handbook for relevant rules and gives them to Gemini as context. The `found_rule_ids()` function in `handbook_search.py` filters out any rule IDs that Gemini mentions but the search didn't actually find, so a made-up rule like FIN-099 never appears as a source. When I ask "What is my meal limit?", the desk cites FIN-001 with a confidence score of 0.78 or higher, showing which handbook passage the answer came from.

3. *(Modules 3a, 3b, 4, 5 cover this)*

4. *(Module 1 covers this)*

5. *(Modules 1, 3a cover this)*

6. **Which data structure or algorithm does your system rely on, and why?** 
   - **Handbook search (Module 2):** The `search()` function in `handbook_search.py` uses Gemini's embedding model to convert questions and handbook rules into 768-dimensional vectors, then Chroma queries using cosine distance to find the TOP_K (5) most similar passages. This finds meaning rather than just matching keywords - "meal limit" finds FIN-001 even though the rule text says "per meal" and "grade's limit".
   - **Rule-ID check (Module 2):** The `found_rule_ids()` function builds a set from the passages list (`valid_ids = {p["rule_id"] for p in passages}`), then checks each ID Gemini mentions in O(1) constant time. With 12 rules in the handbook, this doesn't matter much, but if we had 1,000 rules, checking membership in a set is still instant while searching a list would take 1,000 comparisons.

7. **What does one answer cost, and how slow is it?** Building the index with `uv run build_index.py` made 12 embedding calls and took about 8 seconds. Each question during chat makes one embedding call (for the question) and one generation call (for Gemini's reply), taking 1-2 seconds for search plus 2-5 seconds for generation, using roughly 300-500 input tokens (the passages) and 50-100 output tokens (the reply). The search runs locally in Chroma so there's no API cost for it, only for the embeddings and generation.

8. *(All modules cover this)*
