# Kiosko

A drive-thru ordering kiosk for one McDonald's outlet (Nemi Nagar, Jaipur). A customer orders by
touch, by typing, or by talking to an assistant, and every route changes the same order. The
assistant understands English, Hindi and Hinglish.

It has three parts:

- **The ordering server** (`backend/`): the menu, prices, customisations, customers and orders, in
  Postgres. The final authority: it checks every order line.
- **The agent API** (`app/`): a Python FastAPI service that runs the conversation, the speech, and
  the order taps.
- **The kiosk page** (`web/`): a React screen with a menu, "My Order", a review screen, and the
  assistant chat and voice.

```
 browser (web/)  ──/api──>  agent API (app/, :8001)  ──>  ordering server (backend/, :8010) ──> Postgres
       │                      │        │
       └──/images────────────────────────────────────────>  (dish pictures)
                              │        └──> Sarvam (speech to text, text to speech)
                              └──> LLM (any OpenAI-compatible API; default Groq)
```

## What the assistant does

- Takes an order from natural speech: "a paneer wrap, an aloo burger and two McFlurry Oreo regular".
- Matches the words to real dishes, asks about anything unclear, and adds, removes, or changes the
  quantity of lines.
- Answers menu questions: what is available, what is vegetarian, what is under a price.
- Remembers a customer by phone number: name, allergies, usual dishes.
- Reads the order back, then places it and gives the order number.

## How a turn works

Each customer message runs one LangGraph turn (`app/agent/graph.py`). The design principle is that
**the model writes words and code makes decisions**. The model never sets a dish id, a status, a
quantity, a price, a total or an order number.

```
message → guard → supervisor → router ─┬→ searcher ──→ router
                                       ├→ executor ──→ respond → commit
                                       └→ respond  ──→ commit
```

1. **guard** (plain code). Refuses an empty or over-long message, a chat over its token budget, or
   too many turns per minute. Starts a new chat.
2. **supervisor** (one model call). Reads the message and records what the customer asked for as a
   list of typed items (`add`, `remove`, `change_qty`, `place`, `cancel`, `phone`, `need`,
   `show_order`, `search`, `chat`), in the customer's own words. It also answers the customer's
   reply to an open question, as an update to that question's item.
3. **classify** (plain code). Turns each item's words into a status: `ready`, `needs_search`,
   `needs_user`, `done` or `failed`. A dish name is matched by `app/menu/fuzzy.py`, with no model.
4. **router** (plain code). Picks the next step from the statuses: search what is unknown, make the
   changes that are clear, or reply. Every item moves through its statuses once, so a turn cannot loop.
5. **searcher** (a model with menu tools). Used only when the words are not a dish name ("something
   spicy", "a drink"). It looks with `get_menu` and `get_item`, then finishes with an answer or
   candidates.
6. **executor** (plain code, no model). Runs the ready items through the order tools, in the order
   the customer said them. One failing item does not stop the others.
7. **respond** (one model call). Writes a few friendly words from a turn report that code builds.
   Code then adds the order summary and the question.
8. **commit**. Saves the chat state, and the open questions, for the next turn.

The design and the reasons for it are in `docs/supervisor-graph.md`.

### How dishes are matched

`app/menu/fuzzy.py` scores every dish against what was said, with spaces ignored, so spoken "mc aloo
tikki" finds "McAloo Tikki Burger".

- A whole name, or a score of at least 0.85 and clearly ahead of the next, is taken.
- Otherwise the best dishes are put to the customer. A wrong dish on an order is worse than a question.
- A word that names a menu section ("burger", "wrap") narrows the search to that section. "chicken
  burger" searches "chicken" among the burgers, and "McChicken burger" is taken directly.
- Combos are considered only when the customer says "meal" or "combo".
- When a question is asked again for the same dish, the list grows from 3 to 6 to 9.
- Nothing close enough goes to the searcher.

### How questions are put

- **One question at a time**, in the order the customer said the dishes. The others stay open and
  are asked as each is answered.
- Code writes the question, not the model, so one is never left out or asked about the wrong dish.
  Each question names its dish ("For the aloo burger, did you mean McAloo Tikki Burger?").
- The order summary is not read out while a question is open. In voice it is read only when asked for
  or when the order is placed.
- By voice, questions are worded to be heard: no prices or symbols, and "small, medium or large".

### Voice

A mic button appears when `SARVAM_API_KEY` is set. Tap to record and tap to send, or turn on
hands-free: it listens continuously, and you can speak over the agent to interrupt it. Speech to
text and text to speech both use Sarvam. The reply is spoken sentence by sentence as the model
writes it. Headphones work best, since the browser has to tell your voice from the agent's.

When the order is placed, the kiosk keeps the ordering screen for up to 8 seconds so the agent can
finish speaking before the green order-number screen appears.

## Layout

```
app/
  runtime.py       builds the real services once per process
  config/          settings.py (environment) · observability.py (logfire)
  backend/         client.py (the only HTTP client for the ordering server) · errors.py · models.py
  menu/            everything that knows the menu: menu.py (cached, reloaded on version change) ·
                   names.py · lookup.py (exact names -> ids) · fuzzy.py (spoken words -> dish) ·
                   card.py (the short summary in prompts) · questions.py (a dish's questions)
  llm/             contract.py · messages.py · tool_spec.py · openai_compat.py
  speech/          contract.py · sarvam.py · sarvam_stream.py · sentences.py · spoken_turn.py
  tools/           what the model or a screen tap can do
                   contract.py (Tool, ToolContext, ToolResult) · registry.py · backend_errors.py
                   order/ (add, remove, change quantity, place, cancel) · customer/ · menu/
  agent/           the ordering graph: graph.py · state.py · items.py · services.py · router.py ·
                   prompts.py · context.py · order_summary.py · trace.py · tool_context.py
                   nodes/ (guard, supervisor, searcher, executor, respond, commit)
                   utils/ (classify_item.py: an item's words -> ids and a status)
  session/         session.py (one chat over the graph) · store.py (chats held in memory)
  api/             app.py (routes) · kiosk.py · voice.py · schemas.py · main.py
backend/           the ordering server: FastAPI + Postgres, with its own README and tests
web/               the React kiosk page (Vite, TypeScript, Tailwind)
docs/              backend-contract.md · backend-openapi.json · supervisor-graph.md
tests/             mirrors app/; support/ holds the fakes (order server, speech, LLM)
```

Packages depend one way: `llm`, `backend` -> `menu` -> `tools` -> `agent` -> `session` -> `api`.

### The API

| Route | What it does |
|---|---|
| `POST /api/sessions` | Starts a chat and an order. Returns the session, the greeting, and whether voice is on. |
| `GET /api/sessions/{id}` | The session and its order as they are now. |
| `POST /api/sessions/{id}/messages` | One typed customer message; returns the reply and its trace. |
| `WS /api/sessions/{id}/voice` | A voice turn: audio in, transcript, spoken reply audio and reply text out. |
| `POST /api/sessions/{id}/keepalive` | Keeps an idle order from timing out. |
| `DELETE /api/sessions/{id}` | Ends the chat and cancels the draft order. |
| `GET /api/menu` | The menu for the page. |
| `POST/PATCH/DELETE /api/sessions/{id}/lines…`, `POST /api/sessions/{id}/place` | The screen taps. They go through the same tools as the assistant. |

## Setup

1. Start the ordering server in `backend/` (its README has the details): `docker compose up -d db`,
   `uv run python -m app.seed`, `uv run uvicorn app.main:app --port 8010`; check
   `curl localhost:8010/health`. `OUTLET_CODE` in `.env` names the outlet (the seed has `JPR-013-7429`).
   Do not run `docker compose down -v`: it wipes the database.
2. `make install`, then copy `.env.example` to `.env` and set `LLM_API_KEY`. Add `SARVAM_API_KEY` for
   voice.
3. Checks: `make check` (lint, types, tests). For the page: `cd web && npm run build && npx oxlint`.
4. Run the web app: `make api` (Python API on :8001) and, in a second terminal, `make web`
   (React on :5173, which forwards `/api` to the API). Open http://localhost:5173.
   `make help` lists all targets. The dish pictures come from the ordering server, so the page
   forwards `/images` to it as well (`BACKEND_URL`, default http://localhost:8010).

**Restart `make api` after changing Python code or `.env`: it does not reload by itself.**

Voice needs `localhost` or HTTPS, since browsers allow the microphone only there.

### Settings (`.env`)

| Setting | What it does |
|---|---|
| `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` | Any OpenAI-compatible chat API with native tool calling. Default: Groq `openai/gpt-oss-120b`. |
| `LLM_MAX_OUTPUT_TOKENS`, `LLM_TIMEOUT_S` | Per-call limits. |
| `SARVAM_API_KEY`, `SARVAM_*` | Speech. With no key, the mic is hidden. |
| `BACKEND_URL`, `OUTLET_CODE` | Where the ordering server is, and which outlet. |
| `MAX_MESSAGE_CHARS`, `RATE_LIMIT_TURNS_PER_MIN`, `SESSION_TOKEN_BUDGET` | The guard's limits for each chat. |
| `IDLE_TIMEOUT_S` | How long an untouched order lives before it is cancelled. |
| `RESTAURANT_TIMEZONE` | Default `Asia/Kolkata`. |

## The page

A drive-thru kiosk styled after the reference redesign: touch to start, a home screen with category
tiles and popular dishes, "My Order" always beside the menu, a sheet per dish for its meal and
options, then a green review screen before the order is placed. "Ask Kiosko" opens the chat and
voice assistant over the same order, so taps and talk can be mixed. It works in landscape and
portrait, in light and dark (dark at night by the clock, or the switch on the start screen). Colours,
radii and fonts are named values in `web/src/index.css`; the logo is `web/public/logo.png`.

## Testing

`make check` runs `ruff`, `mypy` and `pytest`. The Python tests are offline: they use fakes for the
ordering server, the speech services and the model (`tests/support/`), so no key or network is needed.
Live behaviour with a real model is checked by hand.

## Limits and what is not done

- **Prototype security.** The API holds chats in memory, and the session id is the only credential.
  A restart ends every open chat. It must run as one process.
- **Guardrails** are the guard node's length, rate and token limits. There is no filter for prompt
  injection or off-topic input, and no limit across chats.
- **The model's rate limit** matters: each supervisor call sends the menu card, so a free-tier limit
  can be reached within a turn or two.
- **No deployment setup yet:** no Dockerfiles or production config. The pieces to run are Postgres,
  the ordering server, the API (a single process) and the built web page, behind HTTPS with
  websocket support.
- The ordering server has no login and no migrations: tables are created once, never altered.

## Assumptions

- OpenAI-compatible chat API with native tool calling.
- Restaurant time zone defaults to `Asia/Kolkata`; datetimes are naive ISO 8601.
- Backend contract: `docs/backend-contract.md`.
