# Execution flows (real traces)

All traces below were produced by running the compiled graphs with
`stream(..., stream_mode="updates")`, which yields one entry per executed node.
They are real outputs, not illustrations.

How to reproduce a trace yourself:

```powershell
.venv\Scripts\python.exe -c @"
from app.authentication.workflow import authentication_graph
for step in authentication_graph.stream({'username':'alice','password':'lab-pass-alice'}, stream_mode='updates'):
    node = next(iter(step))
    print(node, '->', step[node])
"@
```

---

## 1. Authentication workflow

### 1.1 Successful login (`alice` / correct password)

```text
validate_input     -> {'username': 'alice', 'status': 'pending', 'error_code': None}
check_credentials  -> {'status': 'authenticated', 'authenticated': True,
                       'display_name': 'Alice', 'error_code': None, 'password': '',
                       'message': 'مرحباً Alice، تم تسجيل الدخول بنجاح.'}
success            -> {'status': 'authenticated', 'authenticated': True,
                       'error_code': None, 'password': '',
                       'message': 'مرحباً Alice، تم تسجيل الدخول بنجاح.'}
```

Path: `START → validate_input → check_credentials → success → END`

State evolution:

| Step | `status` | `authenticated` | `password` |
|---|---|---|---|
| input | (pending) | – | the submitted value |
| after `validate_input` | `pending` | – | still present |
| after `check_credentials` | `authenticated` | `True` | **cleared** |
| after `success` | `authenticated` | `True` | `""` |

### 1.2 Wrong password

```text
validate_input     -> {'username': 'alice', 'status': 'pending', 'error_code': None}
check_credentials  -> {'status': 'rejected', 'authenticated': False,
                       'error_code': 'INVALID_CREDENTIALS', 'password': '',
                       'message': 'اسم المستخدم أو كلمة المرور غير صحيحة.'}
error              -> {'status': 'rejected', 'authenticated': False, 'password': '',
                       'message': 'اسم المستخدم أو كلمة المرور غير صحيحة.'}
```

Path: `START → validate_input → check_credentials → error → END`

### 1.3 Unknown user

Identical path and identical public message as 1.2 -- by design, to avoid user
enumeration. The only internal difference is the hash comparison against a dummy
credential.

### 1.4 Missing input

```text
validate_input -> {'username': '', 'status': 'invalid_input', 'authenticated': False,
                   'error_code': 'MISSING_CREDENTIALS',
                   'message': 'اسم المستخدم وكلمة المرور مطلوبان.'}
error          -> {'status': 'invalid_input', 'authenticated': False, 'password': '',
                   'message': 'اسم المستخدم وكلمة المرور مطلوبان.'}
```

Path: `START → validate_input → error → END`

**Key observation:** `check_credentials` never runs -- the conditional edge
`route_after_validation` sent the state directly to the error node. That is the
whole point of conditional edges: skipping work depending on state.

### 1.5 Unexpected error

If hashing raises (simulated in tests with a monkeypatched `_verify`), the node
catches it and returns `status='error', error_code='INTERNAL_ERROR'`; the graph
still finishes at the `error` node with a structured response instead of an
unhandled exception.

---

## 2. Question-answering workflow

### 2.1 Supported question (no cycle)

`"What is a conditional edge?"` in deterministic mode:

```text
validate_question -> {'status': 'pending', 'attempts': 0, 'search_terms': []}
classify_intent   -> {'intent': 'langgraph_question'}
retrieve_context  -> {'attempts': 1}       # 3 documents found
generate_answer   -> {'status': 'answered'}  # deterministic or Ollama
assess_answer     -> {'coverage': ...}     # >= threshold -> END
```

Path: `START → validate_question → classify_intent → retrieve_context → generate_answer → assess_answer → END`

### 2.2 Greeting (early exit)

`"hello"`:

```text
validate_question -> {'status': 'pending', ...}
classify_intent   -> {'intent': 'greeting'}
greeting          -> {'status': 'answered', 'answer': 'مرحباً! اسألني عن مفاهيم LangGraph ...'}
```

Path: `START → validate_question → classify_intent → greeting → END`

No retrieval, no model call. The conditional edge after `classify_intent`
selected a completely different branch.

### 2.3 Unsupported question

`"What is the capital of France?"`:

```text
validate_question -> {'status': 'pending', ...}
classify_intent   -> {'intent': 'langgraph_question'}
retrieve_context  -> {'attempts': 1}       # zero documents
unsupported       -> {'status': 'unsupported', ...}
```

Path: `START → validate_question → classify_intent → retrieve_context → unsupported → END`

`route_after_retrieval` saw an empty `retrieved` list and skipped answer
generation entirely.

### 2.4 Cycle: refine and retry once, then terminate

`"How does it remember things between runs?"`:

```text
validate_question -> {'status': 'pending', 'attempts': 0, 'search_terms': []}
classify_intent   -> {'intent': 'langgraph_question'}
retrieve_context  -> {'attempts': 1}
generate_answer   -> {'status': 'answered'}
assess_answer     -> {'coverage': 0.333}          # below 0.75
refine_query      -> {'search_terms': ['memory', 'checkpoint']}
retrieve_context  -> {'attempts': 2}              # back in the cycle
generate_answer   -> {'status': 'answered'}
assess_answer     -> {'coverage': 0.333}
                                                  # attempts == MAX -> END
```

Termination is decided by `route_after_assessment`, not by the nodes:

| Check after attempt 2 | Value | Result |
|---|---|---|
| `attempts >= MAX_RETRIEVAL_ATTEMPTS` | 2 >= 2 | `done` → `END` |

Without that check the graph would loop until LangGraph's `recursion_limit`
(default 25) raised an error. **A cycle without a termination condition is a bug.**

### 2.5 Ollama inside the `generate_answer` node

When `QA_MODE` is `auto` or `llm` and `OLLAMA_MODEL` is set:

```text
generate_answer (node, our code)
  └─ llm_service.load_settings()               # env vars
  └─ llm_service.generate_answer()             # our service module
       ├─ GET {OLLAMA_BASE_URL}/api/tags       # connectivity + model check
       ├─ ChatOllama(...).invoke(messages)     # LangChain integration -> Ollama HTTP
       └─ returns text or raises a typed error
  └─ returns {"answer": ..., "used_llm": True/False, "llm_error": ...}
```

Error mapping in `llm_service.py`:

| Failure | Exception | Node behaviour |
|---|---|---|
| Ollama not running | `OllamaUnavailableError` | deterministic fallback, `llm_error` stored |
| Model not installed | `OllamaModelMissingError` | deterministic fallback, `llm_error` stored |
| Timeout / generation failure | `OllamaGenerationError` | deterministic fallback, `llm_error` stored |
| Success | – | `used_llm: True` |

The workflow always reaches `status='answered'`: the LLM is an enhancement,
never a single point of failure.

---

## 3. Checkpointing flow

With `InMemorySaver`, every step above becomes a checkpoint:

```python
graph = build_authentication_graph(checkpointer=InMemorySaver())
config = {"configurable": {"thread_id": "thread-1"}}
graph.invoke({"username": "alice", "password": "lab-pass-alice"}, config)

graph.get_state(config)               # latest values (password already cleared)
list(graph.get_state_history(config)) # one entry per step, newest first
```

Each history entry contains the state values, the node that produced them and
the checkpoint id -- enough to resume or inspect a run later.

---

## 4. From a button click to a rendered result

End-to-end path for "Run workflow" in the frontend visualiser:

```text
1. User clicks Run            WorkflowVisualizerPage.run()
2. Frontend opens the stream  streamWorkflow() -> fetch POST
                              /api/workflows/question_answering/stream
3. FastAPI validates         routes.stream_workflow -> _validated_payload
                              (Pydantic QuestionRequest)
4. FastAPI starts the SSE    execution.stream_workflow() async generator
5. LangGraph runs            graph.astream(initial_state, stream_mode="updates")
6. Each node event          node returns its state update
                              -> sanitize() (secrets removed)
                              -> "event: node" frame written to the response
7. Frontend reads frames     parseSseEvents() -> handlers.onNode
8. UI updates               previous node -> completed, current -> active,
                              trace list appended, executed edge highlighted
9. final event              statuses finalised, final state JSON rendered
10. History                 ExecutionRecord stored in backend memory;
                              visible in /api/executions and the monitor page
```

For the synchronous variant (`/execute` or the Authentication Lab) the same
path applies without step 2: one JSON response carries the whole trace.
