# Architecture

## 1. Goals

This project is a lab, not a production system. The architecture optimises for
**one thing**: making LangGraph's moving parts visible without hiding them
behind frameworks.

That leads to a few deliberate choices:

* Two independent graph applications that do not import each other.
* No repository/service/unit-of-work layers. The graph *is* the application.
* A thin HTTP layer that only validates payloads and calls the compiled graphs.
* One optional external dependency (Ollama) behind a single service module.

## 2. Layers and dependency direction

```text
┌──────────────────────────────────────────────────────────────┐
│ Frontend (React + IBM Carbon)   frontend/src                  │
│  pages → api/workflows.ts → axios/fetch (JSON + SSE)           │
└──────────────────────────────┬───────────────────────────────┘
                               │ HTTP (CORS: localhost:5173)
┌──────────────────────────────▼───────────────────────────────┐
│ Transport layer        app/main.py, app/api/routes.py         │
│  FastAPI + Pydantic   (validates HTTP, calls workflows)        │
│  app/shared/execution.py (trace, SSE, history, graph info)     │
└──────────────────────────────┬───────────────────────────────┘
                               │ calls
┌──────────────────────────────▼───────────────────────────────┐
│ Workflow layer         */workflow.py                          │
│  StateGraph → compile() → invoke()  (LangGraph)               │
└──────────────┬───────────────────────────────┬───────────────┘
               │ uses                          │ uses
┌──────────────▼──────────────┐  ┌─────────────▼───────────────┐
│ Graph internals             │  │ Model provider (optional)   │
│  state.py (TypedDict)        │  │  llm_service.py             │
│  nodes.py (pure functions)   │  │  langchain_ollama.ChatOllama │
│  routing.py (router funcs)   │  │  (LangChain integration)    │
│  knowledge_base.py (local)  │  └─────────────────────────────┘
└──────────────┬──────────────┘
               │ shared utilities
┌──────────────▼──────────────────────────────────────────────┐
│ Shared layer      app/shared/schemas.py, logging_config.py   │
│  Pydantic boundary models + logging/redaction                 │
└──────────────────────────────────────────────────────────────┘
```

Rules that hold in the code:

* `authentication/` and `question_answering/` never import each other.
* `shared/` imports nothing from the applications.
* Only `api/` imports the workflows; only `llm_service.py` imports `langchain_ollama`.
* Nodes receive and return dictionaries -- no global state, no request objects.

## 3. File responsibilities

| File | Responsibility | ASP.NET Core analogy |
|---|---|---|
| `app/main.py` | Creates the FastAPI app, loads `.env`, configures logging. | `Program.cs` (builder, middleware, endpoint mapping) |
| `app/api/routes.py` | HTTP endpoints; validation and delegation only. | Controller classes / minimal API endpoints |
| `app/shared/schemas.py` | Request/response contracts. | DTOs / records with validation attributes |
| `app/shared/execution.py` | Workflow registry, traceable runs, SSE events, execution history, graph description for the UI. | A service layer + `IAsyncEnumerable` streaming endpoint |
| `frontend/src/pages/*` | The six UI screens. | Razor Pages / MVC views |
| `frontend/src/api/workflows.ts` | Typed HTTP + SSE client for the backend. | A typed `HttpClient` service |
| `frontend/src/components/WorkflowGraph.tsx` | React Flow rendering of the backend graph with live node statuses. | A client-side diagram component |
| `app/shared/logging_config.py` | Log format and secret redaction. | `ILoggerFactory` + a log-scrubbing filter |
| `authentication/state.py` | Shape of the shared state. | ViewModel / request DTO flowing through a pipeline |
| `authentication/nodes.py` | One function per workflow step. | Action methods or middleware components |
| `authentication/routing.py` | Next-node decisions. | Route constraints / endpoint selection |
| `authentication/workflow.py` | Builds, compiles and invokes the graph. | Pipeline configuration in `Program.cs` |
| `question_answering/knowledge_base.py` | Local documents + deterministic retrieval. | A repository returning domain data |
| `question_answering/llm_service.py` | Ollama connectivity, generation, typed errors. | An `HttpClient`-based service with Polly-style fallback |
| `question_answering/nodes.py` | Workflow steps incl. the LLM call and the cycle check. | Action methods / background step handlers |
| `question_answering/workflow.py` | Graph with a cycle, compiled once. | Pipeline plus a loop-driving job |

## 4. Graph architecture

### Authentication (linear workflow with two conditional branches)

```mermaid
flowchart TD
    START([START]) --> validate_input
    validate_input -->|status = pending| check_credentials
    validate_input -->|invalid input| error
    check_credentials -->|authenticated| success
    check_credentials -->|rejected or error| error
    success --> END([END])
    error --> END
```

### Question answering (branching + bounded cycle)

```mermaid
flowchart TD
    START([START]) --> validate_question
    validate_question -->|valid| classify_intent
    validate_question -->|invalid| invalid_question
    invalid_question --> END
    classify_intent -->|greeting| greeting
    greeting --> END
    classify_intent -->|LangGraph question| retrieve_context
    retrieve_context -->|documents found| generate_answer
    retrieve_context -->|nothing found| unsupported
    unsupported --> END
    generate_answer --> assess_answer
    assess_answer -->|coverage low AND attempts < 2| refine_query
    assess_answer -->|done| END
    refine_query --> retrieve_context
```

The cycle `refine_query → retrieve_context` is bounded by
`MAX_RETRIEVAL_ATTEMPTS = 2` inside `route_after_assessment`. LangGraph's own
`recursion_limit` (default 25) is the final safety net.

## 5. The proposed folder structure is ours, not LangGraph's

LangGraph imposes **no** directory layout. It is a library: you import
`StateGraph`, add nodes and compile. The split into
`authentication/`, `question_answering/`, `shared/` and `api/` is an
application-design decision of this lab, useful because each folder maps to one
bounded context. You could put every graph in a single file and LangGraph would
not care.

## 6. Extension points

* **Add a knowledge document**: append a `KnowledgeDocument` to
  `KNOWLEDGE_BASE` in `knowledge_base.py`.
* **Swap the model provider**: edit only `llm_service.py`
  (`langchain_openai`, `langchain_anthropic`, ...).
* **Add persistence**: pass a checkpointer (`InMemorySaver`, SQLite or Postgres
  saver) to either `build_*_graph()` function.
* **Add an endpoint**: write a Pydantic model in `shared/schemas.py`, a thin
  route in `api/routes.py`, and keep the logic in the workflow module.
* **Add a screen**: create a page in `frontend/src/pages/`, a route in
  `App.tsx`, and reuse `frontend/src/api/workflows.ts` for the data.

## 7. Frontend

The UI is a separate Vite SPA that consumes the FastAPI endpoints:

* **IBM Carbon** components for the shell, forms, tables, notifications and tags.
* **React Flow** for the workflow visualiser; node colours come from the real
  execution statuses (`pending/active/completed/error`) delivered over SSE.
* **Arabic RTL by default**, English LTR on demand, light/dark Carbon themes.
* Business logic stays in the backend: React only renders state and forwards
  user input.

See `frontend-architecture.md` for the full component map and the SSE pipeline.
