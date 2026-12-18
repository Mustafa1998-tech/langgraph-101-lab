# LangGraph 101 – Stateful AI Workflows Lab

A small, runnable teaching project that builds two **real LangGraph workflows**:

| Application | Type of workflow | LangGraph features demonstrated |
|---|---|---|
| Authentication | Branching / linear-with-conditions | State, nodes, conditional edges, compilation, invocation, checkpointing |
| Question answering | Branching **with a bounded cycle** | Everything above plus a cycle with an explicit termination condition, LLM call inside a node, deterministic fallback |

The basic project runs with **no API keys and no paid services**. The local
[Ollama](https://ollama.com) model is optional: when it is unavailable the
question-answering graph falls back to deterministic answers from a local
knowledge base.

> ⚠️ **The authentication app is educational, not production-ready.** It has
> hashed demo credentials, but no rate limiting, account lockout, session tokens,
> HTTPS or password policy. See [Security notes](#security-notes).

---

## Project structure

```text
langgraph-101-lab/
├── README.md
├── requirements.txt
├── .env.example
├── .gitignore
├── pytest.ini
│
├── app/
│   ├── __init__.py
│   ├── main.py                     # FastAPI app factory + entry point
│   │
│   ├── authentication/
│   │   ├── __init__.py
│   │   ├── state.py                # AuthState (TypedDict)
│   │   ├── nodes.py                # validate / check / success / error nodes
│   │   ├── routing.py              # conditional-edge functions
│   │   └── workflow.py             # StateGraph, compile(), authenticate()
│   │
│   ├── question_answering/
│   │   ├── __init__.py
│   │   ├── state.py                # QaState (TypedDict)
│   │   ├── knowledge_base.py       # local documents + deterministic retriever
│   │   ├── llm_service.py          # isolated Ollama integration (optional)
│   │   ├── nodes.py                # validation→intent→retrieval→answer→assess→refine
│   │   ├── routing.py              # conditional-edge functions
│   │   └── workflow.py             # StateGraph with a cycle, answer_question()
│   │
│   ├── shared/
│   │   ├── __init__.py
│   │   ├── schemas.py              # Pydantic request/response models
│   │   └── logging_config.py       # log format + secret redaction filter
│   │
│   └── api/
│       ├── __init__.py
│       └── routes.py              # thin HTTP layer over the compiled graphs
│
├── tests/
│   ├── test_authentication.py
│   ├── test_question_answering.py
│   ├── test_workflows.py
│   └── test_execution_api.py      # workflow inspection / execution / SSE
│
├── frontend/                      # React 19 + Vite + IBM Carbon
│   ├── index.html
│   ├── vite.config.ts             # Vite + Vitest (jsdom)
│   ├── package.json
│   ├── .env.example               # VITE_API_BASE_URL
│   └── src/
│       ├── main.tsx               # router + language provider
│       ├── App.tsx                # Carbon theme + header + routes
│       ├── styles.scss            # Carbon + RTL + custom styles
│       ├── api/                   # client.ts, types.ts, workflows.ts (incl. SSE)
│       ├── i18n/                  # Arabic/English dictionaries + context
│       ├── components/            # header, feedback, React Flow graph/node
│       ├── pages/                 # dashboard, auth, QA, visualizer, monitor, learning
│       └── test/                  # setup, fixtures, component tests
│
└── docs/
    ├── architecture.md
    ├── frontend-architecture.md
    ├── api-reference.md
    ├── langgraph-concepts.md
    ├── execution-flow.md
    └── learning-guide-ar.md       # الدليل التعليمي بالعربية
```

### Structure adjustments (and why)

The requested tree was kept almost exactly. Three additions were needed:

| File | Why |
|---|---|
| `pytest.ini` | `pythonpath = .` lets `pytest` import the `app` package from the project root on Windows without installing it. |
| `app/question_answering/knowledge_base.py` | Keeps the demo documents and the retriever out of `nodes.py`; nodes stay about state transitions. |
| `app/question_answering/llm_service.py` | The mission requires the Ollama integration to be isolated in a dedicated service module. Only this file imports `langchain_ollama`. |
| `app/shared/execution.py` | Traceable execution for the frontend: node events, SSE, execution history, graph description. |
| `frontend/` | The React/Carbon UI requested in the second phase of the project. |

Nothing else was added: `.venv/` is a local environment and is ignored by git.

---

## Requirements

* Windows (verified on Windows 11 with PowerShell), also runs on Linux/macOS.
* **Python 3.11+** (verified with Python 3.11.9).
* Optional: Ollama with at least one installed model.

---

## Setup on Windows (PowerShell)

```powershell
cd "C:\Users\a\Desktop\Build LangGraph 101 – Stateful AI Workflows Lab\langgraph-101-lab"

# 1. Create the virtual environment
#    (use the interpreter installed on this machine; `py -3.11 -m venv .venv`
#     works too once Python is on PATH)
& "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe" -m venv .venv

# 2. Activate it
.venv\Scripts\Activate.ps1

# 3. Install dependencies
python -m pip install -r requirements.txt
```

> If PowerShell blocks the activation script, run once:
> `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`
> then activate again.

---

## Run the automated tests

Backend:

```powershell
.venv\Scripts\python.exe -m pytest -v
```

Frontend:

```powershell
cd frontend
npm test
```

Verified results on this machine:

```text
Backend:  69 passed
Frontend: 21 passed (6 test files)
```

Backend breakdown: authentication nodes/routing/graph, question-answering
nodes/routing/retrieval/LLM fallback, cross-cutting graph/checkpointing/API tests,
and the workflow inspection/execution/SSE endpoints.

---

## Run the FastAPI application

```powershell
.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Then open <http://127.0.0.1:8000/docs> for the interactive documentation.

### Example requests

**Login (success)**

```powershell
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/auth/login `
  -ContentType "application/json" `
  -Body '{"username":"alice","password":"lab-pass-alice"}'
```

Expected response (real output):

```json
{
  "authenticated": true,
  "username": "alice",
  "outcome": "authenticated",
  "message": "مرحباً Alice، تم تسجيل الدخول بنجاح."
}
```

**Login (wrong password)** – same endpoint, `"password":"wrong"`:

```json
{
  "authenticated": false,
  "username": "alice",
  "outcome": "rejected",
  "message": "اسم المستخدم أو كلمة المرور غير صحيحة."
}
```

**Ask a question**

```powershell
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/questions/ask `
  -ContentType "application/json" `
  -Body '{"question":"What is a conditional edge?"}'
```

Expected response (trimmed, deterministic mode):

```json
{
  "question": "What is a conditional edge?",
  "answer": "Conditional edges: add_conditional_edges(node, router) attaches a router function ...",
  "intent": "langgraph_question",
  "status": "answered",
  "sources": [
    {"id": "conditional-edges", "title": "Conditional edges"},
    {"id": "edges", "title": "Edges, START and END"},
    {"id": "error-handling", "title": "Error handling in graphs"}
  ],
  "used_llm": false,
  "llm_error": null,
  "attempts": 1
}
```

**Health**

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/health
```

Returns `status: "ok"` when Ollama is reachable *and* the configured model is
installed, otherwise `status: "degraded"` (the app still works in fallback mode).

> **Arabic text in PowerShell 5.1:** `Invoke-RestMethod` may display Arabic
> characters garbled because the old Windows PowerShell assumes Latin-1 when the
> JSON response has no explicit charset. The data itself is correct UTF-8 --
> verify with `$resp.Content` or use PowerShell 7 / the browser at `/docs`.

---

## Run the frontend (React + IBM Carbon)

The frontend talks to the FastAPI backend; start the backend first.

```powershell
cd frontend

# once
npm install

# dev server
npm run dev
```

Open <http://localhost:5173>. The API URL defaults to `http://127.0.0.1:8000`
and can be overridden with `VITE_API_BASE_URL` in `frontend/.env`.

Screens: Dashboard, Authentication Lab, Question Answering Lab, Workflow
Visualizer (React Flow + live SSE node states), Execution Monitor, Learning.
The header switches Arabic RTL ↔ English LTR and light ↔ dark Carbon theme.

Production build check:

```powershell
npm run build
```

### Ports

| Service | Port |
|---|---|
| FastAPI | 8000 |
| Vite dev server | 5173 |
| Ollama | 11434 |

---

## Demo credentials (educational)

| Username | Password | Display name |
|---|---|---|
| `alice` | `lab-pass-alice` | Alice |
| `bob` | `lab-pass-bob` | Bob |

The source code contains only salted PBKDF2-HMAC-SHA256 hashes – these
plain-text demo passwords exist only in this documentation.

---

## Ollama integration (optional)

1. Check that Ollama is running and which models are installed:

   ```powershell
   & "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe" list
   # or, when ollama is on PATH:  ollama list
   ```

2. Copy `.env.example` to `.env` and set the model that is **already installed**:

   ```text
   OLLAMA_BASE_URL=http://localhost:11434
   OLLAMA_MODEL=qwen2.5:1.5b
   ```

3. Start the API (or call `answer_question` from Python). The `generate_answer`
   node inside the LangGraph workflow calls `ChatOllama` from `langchain_ollama`.

**The project never downloads a model.** If the model is missing you get a
clear error message and the deterministic fallback answer.

### Modes (`QA_MODE`)

| Mode | Behaviour |
|---|---|
| `auto` (default) | Try Ollama when `OLLAMA_MODEL` is set; fall back to deterministic answers on any failure. |
| `llm` | Always try Ollama; still falls back so the workflow never crashes. |
| `deterministic` | Never call the model (tests and offline demos). |

---

## Security notes

* Passwords are stored as PBKDF2-HMAC-SHA256 hashes with a random per-user salt.
* Comparisons use `hmac.compare_digest`; unknown users still pay the hash cost
  to reduce user-enumeration by timing.
* Passwords are never logged, and the logging filter redacts
  `password=...`/`token: ...` patterns as defence in depth.
* The password is cleared from the graph state as soon as it has been checked.
* Unknown user and wrong password return the same public message.

Not production-ready: no rate limiting, lockout, MFA, session/JWT issuance,
HTTPS, password policy or audit trail. Use a real identity provider in real systems.

---

## Documentation

| Document | Content |
|---|---|
| [docs/architecture.md](docs/architecture.md) | Layered architecture, file responsibilities, ASP.NET Core analogies |
| [docs/frontend-architecture.md](docs/frontend-architecture.md) | React/Carbon structure, SSE flow, live graph state, testing strategy |
| [docs/api-reference.md](docs/api-reference.md) | Every endpoint with request/response examples |
| [docs/langgraph-concepts.md](docs/langgraph-concepts.md) | Every LangGraph concept used here, with code from this project |
| [docs/execution-flow.md](docs/execution-flow.md) | Real traces of both workflows, state by state |
| [docs/learning-guide-ar.md](docs/learning-guide-ar.md) | الدليل التعليمي الكامل بالعربية + شرح تكامل Ollama |

---

## Version matrix (verified during development)

| Package | Version |
|---|---|
| Python | 3.11.9 |
| langgraph | 1.3.5 |
| langchain-ollama | 1.2.0 |
| langchain-core | 1.9.5 |
| fastapi | 0.168.3 |
| pydantic | 2.14.4 |
| pytest | 9.2.0 |
| Ollama | 0.40.5 |
| Ollama model | qwen2.5:1.5b |
| Node.js / npm | 24.19.0 / 11.17.0 |
| React / react-dom | 19.3.1 |
| @carbon/react | 1.123.0 |
| @xyflow/react | 13.1.0 |
| Vite / Vitest | 8.4.4 / 5.1.2 |
