# LangGraph concepts used in this project

## 0. Three kinds of code (read this first)

When you read a LangGraph project it helps to separate three layers:

| Layer | Examples here | What it is |
|---|---|---|
| **LangGraph library code** | `StateGraph`, `START`, `END`, `add_node`, `add_conditional_edges`, `compile`, `invoke`, `InMemorySaver` | The orchestration engine. You never modify it; you call it. |
| **LangChain library code** | `ChatOllama` (from `langchain_ollama`), `SystemMessage`/`HumanMessage` (from `langchain_core.messages`) | Model integration and message abstractions used *inside* one node. |
| **Our application code** | everything under `app/authentication/` and `app/question_answering/` (`state.py`, `nodes.py`, `routing.py`, `workflow.py`, `knowledge_base.py`, `llm_service.py`) | The workflow design: what the state is, what each step does, where the graph branches. |

LangGraph does not need LangChain: the authentication workflow uses only
LangGraph and the Python standard library. LangChain appears only in the
question-answering app, inside the Ollama service.

---

## 1. State

The shared memory that flows through the graph. Every node receives it and
returns a partial update that LangGraph merges.

```python
# app/authentication/state.py  (our code)
class AuthState(TypedDict, total=False):
    username: str
    password: str
    status: AuthStatus
    authenticated: bool
    message: str
```

`total=False` allows nodes to return only the keys they change:

```python
def validate_input(state: AuthState) -> dict:
    return {"username": username, "status": "pending"}
```

> **بالعربية:** الحالة (State) هي الذاكرة المشتركة للرسم البياني. كل عقدة تستقبلها وتعيد تحديثاً جزئياً فقط، و LangGraph يدمج التحديث في الحالة بعد انتهاء العقدة.

**ASP.NET Core analogy:** the request-scoped model that flows through the
middleware pipeline or an action filter chain.

## 2. Node

A plain function (sync or async) registered with `add_node`. It should do one
clear step.

```python
# app/authentication/nodes.py  (our code)
def check_credentials(state: AuthState) -> dict:
    ...
    return {"status": "authenticated", "authenticated": True, "password": ""}
```

```python
# app/authentication/workflow.py
builder.add_node("check_credentials", check_credentials)   # LangGraph API
```

Nodes are ordinary functions, which is why they are tested without any graph:

```python
update = check_credentials({"username": "alice", "password": "lab-pass-alice"})
assert update["authenticated"] is True
```

> **بالعربية:** العقدة (Node) دالة عادية تستقبل الحالة وتعيد قاموس تحديثات. تُسجَّل في الرسم عبر `add_node`.

## 3. Edge

A fixed transition between nodes. `START` and `END` are virtual nodes marking
the entry and the exit.

```python
# app/authentication/workflow.py
builder.add_edge(START, "validate_input")
builder.add_edge("success", END)
builder.add_edge("error", END)
```

> **بالعربية:** الحافة (Edge) انتقال ثابت من عقدة إلى أخرى، و `START`/`END` نقطتا الدخول والخروج الوهميتان.

## 4. Conditional edge

A router function reads the state and returns the name of the next node. The
graph can then branch.

```python
# app/authentication/routing.py  (our code)
def route_after_credentials(state: AuthState) -> Literal["success", "error"]:
    return "success" if state.get("authenticated") is True else "error"
```

```python
# app/authentication/workflow.py
builder.add_conditional_edges(
    "check_credentials",
    route_after_credentials,
    {"success": "success", "error": "error"},   # optional explicit mapping
)
```

> **بالعربية:** الحافة الشرطية (Conditional Edge) دالة تقرأ الحالة وتعيد اسم العقدة التالية (أو `END`)، فتتفرع المسارات: نجاح/خطأ، ترحيب/استرجاع، استمرار الحلقة/توقف.

Keep routers pure: they decide, nodes do the work.

## 5. StateGraph

The builder that describes the workflow. It runs nothing.

```python
from langgraph.graph import StateGraph      # LangGraph library

builder = StateGraph(AuthState)
builder.add_node(...)
builder.add_edge(...)
builder.add_conditional_edges(...)
```

> **بالعربية:** `StateGraph` هو المُنشئ (builder) الذي يصف الرسم: الحالة التي يمر بها البيانات، والعقد، والحواف. وحده لا ينفّذ شيئاً.

## 6. Graph compilation

`compile()` validates the graph and returns an executable runnable.

```python
# app/authentication/workflow.py
authentication_graph = builder.compile()
```

Compilation catches structural mistakes early: an edge pointing to a node that
does not exist, an unreachable entry point, ambiguous conditional targets.
Options such as a checkpointer or interrupts are also passed at this stage.

After compiling, the builder is frozen from the runnable's point of view --
editing it later does not change the already compiled graph.

> **بالعربية:** `compile()` يتحقق من بنية الرسم ويعيد كائناً قابلاً للتنفيذ. التجميع يكشف أخطاء البنية مبكراً، وبعده لا يتأثر الرسم المُجمَّع بأي تعديل لاحق على الـ builder.

**ASP.NET Core analogy:** building the final request pipeline (`app.Build()`),
after which the pipeline is executed as configured.

## 7. Graph invocation

Running the compiled graph once with an initial state.

```python
final_state = authentication_graph.invoke(
    {"username": "alice", "password": "lab-pass-alice", "status": "pending"}
)
```

The return value is the **final state**. `stream()` / `astream()` give
intermediate updates instead -- that is how `execution-flow.md` traces were
produced:

```python
for step in authentication_graph.stream(payload, stream_mode="updates"):
    print(next(iter(step)))
```

> **بالعربية:** `invoke()` ينفّذ الرسم مرة واحدة بحالة أولية ويعيد الحالة النهائية، أما `stream()` فيعرض التحديثات خطوة بخطوة.

**ASP.NET Core analogy:** sending a request through the built pipeline and
receiving the response.

## 8. Linear workflow

The simplest topology: a chain of unconditional edges.

```text
START → validate_input → success → END
```

The authentication workflow is *mostly* linear: the happy path is
`validate_input → check_credentials → success`, and branching only happens on
invalid input or failed credentials.

> **بالعربية:** المسار الخطي سلسلة حواف غير مشروطة بلا فروع.

## 9. Cyclic workflow

A node can route back to an earlier node, forming a loop. Every loop needs a
**termination condition**, or LangGraph's `recursion_limit` will stop the run
with an error.

In the question-answering graph:

```python
# app/question_answering/workflow.py
builder.add_edge("refine_query", "retrieve_context")        # the cycle
builder.add_conditional_edges(
    "assess_answer",
    route_after_assessment,
    {"refine_query": "refine_query", "done": END},
)
```

```python
# app/question_answering/routing.py
def route_after_assessment(state: QaState) -> Literal["refine_query", "done"]:
    if not state.get("retrieved"):
        return "done"
    if int(state.get("attempts", 0)) >= MAX_RETRIEVAL_ATTEMPTS:   # budget
        return "done"
    if float(state.get("coverage", 0.0)) >= COVERAGE_THRESHOLD:   # quality
        return "done"
    return "refine_query"
```

Real trace for `"How does it remember things between runs?"`:

```text
retrieve_context (attempt 1) → ... → assess_answer (coverage 0.333)
→ refine_query (adds: memory, checkpoint) → retrieve_context (attempt 2)
→ ... → assess_answer → END
```

> **بالعربية:** الرسم الدوري (Cyclic) يعيد التوجيه إلى عقدة سابقة. كل دورة تحتاج شرط توقف واضحاً: حد أقصى للمحاولات أو تحقيق جودة معينة. و `recursion_limit` في LangGraph شبكة أمان أخيرة.

## 10. Checkpointing and persistence

A checkpointer saves the state after every step, keyed by `thread_id`.

```python
# tests/test_workflows.py  (our code using LangGraph API)
from langgraph.checkpoint.memory import InMemorySaver

graph = build_authentication_graph(checkpointer=InMemorySaver())
config = {"configurable": {"thread_id": "thread-1"}}

graph.invoke({"username": "alice", "password": "lab-pass-alice"}, config)

snapshot = graph.get_state(config)          # current saved state
history = list(graph.get_state_history(config))   # every saved step
```

`InMemorySaver` keeps checkpoints in process memory. SQLite/Postgres savers
persist them across restarts. Checkpointing enables resuming runs, inspecting
past states, human-in-the-loop interrupts and "time travel".

> **بالعربية:** الـ Checkpointer يحفظ الحالة بعد كل خطوة تحت مفتاح `thread_id`. هذا يتيح استئناف التنفيذ، وفحص الحالات السابقة، والتدخل البشري (human-in-the-loop).

**ASP.NET Core analogy:** session state or a distributed cache keyed by a
session/thread id -- but with a full step history, not just the latest value.

## 11. Error handling

Two levels:

1. **Inside a node** (expected failures): convert the exception into a state
   update so the graph can route to an error/fallback node.

```python
# app/authentication/nodes.py
try:
    ...
except Exception:
    logger.exception("Unexpected error while checking credentials")
    return {"status": "error", "error_code": "INTERNAL_ERROR", ...}
```

```python
# app/question_answering/nodes.py
try:
    answer = llm_service.generate_answer(...)
    return {"used_llm": True, "answer": answer, ...}
except llm_service.LLMServiceError as exc:
    return {"used_llm": False, "answer": fallback, "llm_error": str(exc), ...}
```

2. **Structural safety nets** (LangGraph): `recursion_limit` for runaway
cycles; `RetryPolicy` can be attached to nodes that call flaky services.

> **بالعربية:** معالجة الأخطاء تبدأ داخل العقدة: تحويل الفشل المتوقع إلى تحديث حالة (رمز خطأ ورسالة آمنة) بدلاً من إسقاط الرسم بالكامل، ثم توجيه الحالة إلى عقدة خطأ أو بديل. أما `recursion_limit` وسياسات إعادة المحاولة فهي شبكات أمان يقدمها LangGraph.

## 12. Where each concept is demonstrated

| Concept | Authentication | Question answering |
|---|---|---|
| State | `AuthState` | `QaState` |
| Node | 4 nodes | 9 nodes |
| Edge | `START → validate_input`, terminals | `generate_answer → assess_answer`, cycle |
| Conditional edge | validation and credential routers | validation, intent, retrieval, assessment routers |
| Compilation | `builder.compile()` | `builder.compile()` |
| Invocation | `authenticate()` | `answer_question()` |
| Linear path | happy path | greeting path |
| Cycle | – | `refine_query → retrieve_context` |
| Checkpointing | `checkpointer=` parameter + test | optional parameter |
| Error handling | contained exceptions + error node | LLM fallback + invalid/unsupported nodes |
