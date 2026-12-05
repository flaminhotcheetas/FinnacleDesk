# The chat page (given)

This folder holds the FinnacleDesk chat page, already built: `index.html` and the `assets/` folder. **Don't change, rebuild or reverse-engineer any file in this folder.** Your server only has to serve it and answer the two requests below.

## Serving the page

- Serve this folder at `/`, so that `http://localhost:8000/` opens `index.html` and `/assets/...` serves the files in `assets/`.
- The page calls the API with relative addresses (`api/employees`, `api/chat`), so the API must be at `/api/...` on the same server.
- The page chooses who is asking from its "Who am I" list, and keeps that choice in the address (`?as=E017`). The server never needs to read the address.

## `GET /api/employees`

The staff list for "Who am I", read from `data/employees.csv`. Answer with a JSON list:

```json
[
  { "employee_id": "E012", "name": "Rohan Gupta", "title": "Senior Software Engineer",
    "department": "Engineering", "location": "Mumbai", "grade": "3" }
]
```

`employee_id` and `name` are required; the other fields are shown when present.

## `POST /api/chat`

**The page sends:**

```json
{
  "message": "What is my meal limit?",
  "employee_id": "E012",
  "history": [
    { "role": "user", "text": "Hello" },
    { "role": "assistant", "text": "Hello! I'm FinnacleDesk..." }
  ],
  "image": null,
  "image_mime": null
}
```

- `employee_id`: who is asking, chosen in the page. It is never taken from the words of the message.
- `history`: the earlier turns of this conversation, oldest first, **without** the current message. The page keeps the conversation; the server doesn't have to.
- `image`: a picture attached to the message, as base64 text, with its type in `image_mime` (for example `image/png` or `image/jpeg`); otherwise both are `null`.

**The server answers with one JSON object, always with status 200,** even when something fails inside. Only `reply` is required; each module adds the fields it needs, and the page shows whatever is present.

```json
{
  "reply": "Your meal limit for Grade 3 is ₹2,500 per meal (FIN-001).",
  "steps": [
    { "kind": "search", "title": "Searched the handbook", "detail": "5 passages, best match 0.81", "seconds": 0.4 },
    { "kind": "ai", "title": "Asked Gemini", "seconds": 1.3, "tokens": 742 }
  ],
  "usage": { "ai_calls": 1, "input_tokens": 610, "output_tokens": 132, "total_tokens": 742, "seconds": 1.8 },
  "citations": [
    { "id": "FIN-001", "title": "Meals", "text": "…up to your grade's limit per meal: ==Grade 1 ₹1,500, Grade 2 ₹2,000, Grade 3 ₹2,500.==", "source": "FinWorks Finance Policy", "score": 0.81 }
  ],
  "confidence": { "level": "verified", "score": 0.81 },
  "refusal": null,
  "choices": []
}
```

| Field | From module | What the page shows |
|---|---|---|
| `reply` | 1 | The answer. Markdown is allowed (bold, lists). |
| `steps` | 1 | The "What I did" trace under the answer, one line per step, in order. Each step has a `title`; `kind` (`ai`, `search`, `tool`, `check`, `refusal`), `detail`, `seconds` and `tokens` are shown when present. |
| `usage` | 1 | A last trace line with the totals for the whole message. |
| `citations` | 2 | One source chip per passage; the side pane opens the best match, with any text wrapped in `==double equals==` highlighted. Every mention of a citation's `id` in `reply` (for example FIN-001) becomes a chip that opens it. |
| `confidence` | 2 | A meter above the answer. `level` is `verified` (found in the handbook), `partial` or `unsure` (not covered); `score` is 0 to 1. Optional: `label`, `note`. |
| `refusal` | 3 | A "Where I stop" notice above the answer: `{ "title": "Only your own claims", "reason": "…" }`. `reply` may then be empty. |
| `choices` | 4 | Up to four reply buttons under the answer, for example `["Yes, file it", "Correct the amount"]`. Clicking one sends its words as the next message. |

**When something fails:** answer with status 200 and a `reply` the person can read (for example a short apology). Never put a stack trace, a setting or a key in any field. If the server answers with another status, the page shows only "Your desk answered with an error" and asks the person to look at the desk's terminal.

## Testing without a browser

`ask.py` must print the same JSON object that `POST /api/chat` returns, so that a test in the terminal proves what the page will show.

## Where the page comes from

It is the Employee Help Desk component from the course team's UI library, inside a small host page that adds the "Who am I" list and turns the JSON answer above into what the component displays. The course team rebuilds it; the source is not part of this pack.
