# API reference

Base URL (local): `http://127.0.0.1:8000`
Interactive docs: `http://127.0.0.1:8000/docs`

All endpoints return JSON except the SSE stream. Errors follow FastAPI's shape:
`422` for validation problems, `404` for unknown ids, `{"detail": ...}` in the body.

---

## Health and model status

### `GET /api/health`

App status plus Ollama reachability. Never fails when Ollama is down.

```json
{
  "status": "ok",
  "app": "langgraph-101-lab",
  "ollama": {
    "reachable": true,
    "model": "qwen2.5:1.5b",
    "model_installed": true,
    "installed_models": ["qwen2.5:1.5b"],
    "detail": "Model 'qwen2.5:1.5b' is ready."
  }
}
```

`status` is `ok` only when Ollama is reachable **and** the configured model is installed; otherwise `degraded` (the app still answers deterministically).

### `GET /api/ollama/status`

Returns the `ollama` object above on its own.

---

## Authentication

### `POST /api/auth/login`

Runs the compiled authentication graph.

Request:

```json
{ "username": "alice", "password": "lab-pass-alice" }
```

Success (200):

```json
{
  "authenticated": true,
  "username": "alice",
  "outcome": "authenticated",
  "message": "مرحباً Alice، تم تسجيل الدخول بنجاح."
}
```

Rejected (200, same message for unknown user and wrong password):

```json
{
  "authenticated": false,
  "username": "alice",
  "outcome": "rejected",
  "message": "اسم المستخدم أو كلمة المرور غير صحيحة."
}
```

Missing fields return `422`. The password never appears in any response.

---

## Question answering

### `POST /api/questions/ask`

Runs the compiled question-answering graph (Ollama when available, deterministic fallback otherwise).

Request:

```json
{ "question": "What is a conditional edge?" }
```

Response (200):

```json
{
  "question": "What is a conditional edge?",
  "answer": "Conditional edges: add_conditional_edges(node, router) ...",
  "intent": "langgraph_question",
  "status": "answered",
  "sources": [
    { "id": "conditional-edges", "title": "Conditional edges" },
    { "id": "edges", "title": "Edges, START and END" }
  ],
  "used_llm": true,
  "llm_error": null,
  "attempts": 1
}
```

`status` is `answered`, `unsupported` (nothing relevant in the knowledge base), `invalid` or `error`.
`used_llm: false` with a non-null `llm_error` means Ollama failed and the deterministic fallback answered.

---

## Workflow inspection and execution

### `GET /api/workflows`

```json
[
  { "id": "authentication", "name": "Authentication Workflow", "description": "..." },
  { "id": "question_answering", "name": "Question Answering Workflow", "description": "..." }
]
```

### `GET /api/workflows/{workflow_id}/graph`

Nodes and edges of the **compiled** graph, ready for React Flow.

```json
{
  "workflow_id": "authentication",
  "name": "Authentication Workflow",
  "nodes": [
    { "id": "START", "label": "START", "kind": "start" },
    { "id": "validate_input", "label": "validate_input", "kind": "node" }
  ],
  "edges": [
    { "id": "e1-validate_input-check_credentials", "source": "validate_input",
      "target": "check_credentials", "conditional": true, "label": "check_credentials" }
  ]
}
```

`conditional: true` marks edges created by `add_conditional_edges`; the label is the branch target.

### `POST /api/workflows/{workflow_id}/execute`

Runs the graph and returns the full trace. Body depends on the workflow:

* `authentication`: `{ "username": "...", "password": "..." }`
* `question_answering`: `{ "question": "..." }`

Response:

```json
{
  "execution_id": "exec-7275c0225bf5",
  "workflow_id": "authentication",
  "workflow_name": "Authentication Workflow",
  "status": "success",
  "started_at": "2026-12-18T22:01:12.733Z",
  "finished_at": "2026-12-18T22:01:12.845Z",
  "duration_ms": 112.0,
  "input": { "username": "alice", "status": "pending" },
  "steps": [
    { "index": 1, "node": "validate_input",
      "update": { "username": "alice", "status": "pending" }, "elapsed_ms": 14.0 },
    { "index": 2, "node": "check_credentials",
      "update": { "status": "authenticated", "authenticated": true }, "elapsed_ms": 96.0 }
  ],
  "node_order": ["validate_input", "check_credentials", "success"],
  "final_state": { "authenticated": true, "status": "authenticated" },
  "error": null
}
```

Secret-looking keys are removed recursively from `input`, `steps[].update` and `final_state`.

### `POST /api/workflows/{workflow_id}/stream`

Same body as `/execute`. Returns **Server-Sent Events** (`text/event-stream`) generated from
LangGraph's `astream(stream_mode="updates")`:

```text
event: start
data: {"execution_id":"exec-...","workflow_id":"authentication","workflow_name":"...","input":{...}}

event: node
data: {"index":1,"node":"validate_input","update":{...},"elapsed_ms":14.0}

event: node
data: {"index":2,"node":"check_credentials","update":{...},"elapsed_ms":96.0}

event: final
data: {"execution_id":"exec-...","status":"success","duration_ms":112.0,
       "node_order":["validate_input","check_credentials","success"],
       "final_state":{...},"error":null}
```

On an exception inside the graph an `event: error` frame is sent before `final`.
The stream is consumed by `streamWorkflow()` in the frontend with `fetch` + `ReadableStream`
(`EventSource` cannot POST).

### `GET /api/executions`

Recent executions (last 25, newest first), full `ExecutionRecord` objects.

### `GET /api/executions/{execution_id}`

One execution or `404`.

---

## CORS

Allowed origins: `http://localhost:5173` and `http://127.0.0.1:5173` (the Vite dev server).
