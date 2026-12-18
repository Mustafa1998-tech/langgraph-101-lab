# Frontend architecture

## 1. Stack

| Concern | Choice | Version |
|---|---|---|
| UI framework | React + TypeScript | React 19.3, TS 7.0 |
| Build tool | Vite | 8.4 |
| Design system | IBM Carbon Design System (`@carbon/react`) | 1.123 |
| Icons | `@carbon/icons-react` | 11.94 |
| Graph rendering | `@xyflow/react` (React Flow) | 13.1 |
| HTTP | axios (JSON) + fetch (SSE) | |
| Routing | react-router-dom | 7.18 |
| Tests | Vitest + Testing Library + jsdom | 5.1 |

No Next.js: FastAPI is the backend and Vite serves the SPA. No state library:
each screen owns its state with hooks, which is enough for this size.

## 2. Folder layout

```text
frontend/
├── index.html                  # RTL/Arabic shell
├── vite.config.ts              # Vite + Vitest (jsdom, setup file)
├── tsconfig*.json
├── package.json
├── .env.example                # VITE_API_BASE_URL
└── src/
    ├── main.tsx                # BrowserRouter + LanguageProvider + App
    ├── App.tsx                 # Carbon Theme + header + routes
    ├── styles.scss             # Carbon SCSS + RTL/React-Flow/chat styles
    ├── api/
    │   ├── client.ts           # axios instance, ApiError, toApiError()
    │   ├── types.ts            # TS mirrors of the Pydantic models
    │   ├── workflows.ts        # every HTTP call + SSE parser + streamWorkflow()
    │   └── api.test.ts
    ├── i18n/
    │   ├── LanguageContext.tsx # lang/dir/t(), dir attribute side effect
    │   └── strings.ts          # Arabic + English dictionaries
    ├── components/
    │   ├── AppHeader.tsx       # Carbon UI shell, nav, language/theme switches
    │   ├── Feedback.tsx        # PageHeading, StatusTag, JsonViewer, NodeTrace, ErrorNotification
    │   ├── WorkflowNode.tsx    # custom React Flow node with live status
    │   └── WorkflowGraph.tsx   # layoutGraph() (pure) + ReactFlow wrapper
    ├── pages/
    │   ├── DashboardPage.tsx
    │   ├── AuthenticationLabPage.tsx
    │   ├── QuestionAnsweringLabPage.tsx
    │   ├── WorkflowVisualizerPage.tsx
    │   ├── ExecutionMonitorPage.tsx
    │   └── LearningPage.tsx
    └── test/
        ├── setup.ts            # jest-dom, ResizeObserver/matchMedia polyfills
        ├── utils.tsx           # renderWithProviders
        ├── fixtures.ts         # synthetic API payloads
        └── *.test.tsx
```

## 3. Data flow (the only direction allowed)

```text
Carbon page component
  └─ api/workflows.ts        (typed service functions)
       ├─ api/client.ts     (axios, error normalisation)
       └─ fetch + SSE       (streaming only)
            │
            ▼
        FastAPI  ──►  compiled LangGraph  ──►  Ollama (optionally)
```

Rules enforced in code:

* No LangGraph concept (state, nodes, routing) is re-implemented in React.
* The browser never calls Ollama; it only knows the backend URL.
* Components receive plain data; parsing/sanitising stays in the API layer.

## 4. SSE consumption

`streamWorkflow()`:

1. `fetch(POST /api/workflows/{id}/stream)` with `Accept: text/event-stream`.
2. Reads `response.body` with a `ReadableStream` reader.
3. `parseSseEvents(buffer)` extracts complete `event:`/`data:` frames and keeps the partial tail
   (pure function, unit tested with split frames and malformed JSON).
4. Dispatches `start` / `node` / `final` / `error` to typed handlers.
5. Supports `AbortSignal` (the Cancel button aborts the HTTP stream).

## 5. Live graph state

`WorkflowVisualizerPage` keeps three pieces of state derived from events:

| State | Updated by | Meaning |
|---|---|---|
| `statuses: Record<nodeId, NodeStatus>` | `node` events (previous → `completed`, current → `active`), `final` (last → `completed`/`error`) | colour of each node |
| `executed: Set<"source->target">` | consecutive node pairs | highlighted edges = the real path |
| `steps: StreamNodeEvent[]` | every `node` event | trace panel with per-node state updates |

`layoutGraph(graph, statuses, executed)` is a pure function that converts the backend graph
description plus live statuses into React Flow nodes/edges; it is unit tested, so visual state is
verifiable without a browser.

> Implementation note: state updaters run asynchronously, so the "previous node" is captured in a
> local constant before `setStatuses` is called. A frontend test caught this closure bug.

## 6. Internationalisation and RTL

* Arabic is the default (`dir="rtl"` on `<html>`), English switches to LTR.
* Every UI string lives in `i18n/strings.ts` (typed keys from the English dictionary).
* Carbon is LTR-first; RTL support here is best-effort: direction attribute plus CSS rules for
  inputs, header items and layout. Documented limitation, not a claim of full Carbon RTL.
* IBM Plex Sans Arabic is registered under the `IBM Plex Sans` family with an Arabic
  `unicode-range`, so Arabic glyphs use it inside Carbon components too.

## 7. Theming

Carbon `Theme` wraps the app; the header action toggles `white` ↔ `g100` (dark).
All custom colours use Carbon CSS custom properties (`--cds-*`), so both themes work.

## 8. Testing strategy

| Test file | Covers |
|---|---|
| `api/api.test.ts` | SSE frame parsing (complete, partial, malformed, multi-line), error normalisation |
| `test/Dashboard.test.tsx` | loading → data rendering, empty state, API failure notification |
| `test/AuthenticationLab.test.tsx` | form submit, success/rejected messages, executed-nodes tab, API error, password never displayed |
| `test/QuestionAnsweringLab.test.tsx` | model status, empty state, question → answer with metadata, error keeps the form usable |
| `test/WorkflowVisualizer.test.tsx` | `layoutGraph` status/edge mapping, live SSE node updates, stream error |
| `test/LearningPage.test.tsx` | bilingual concept sections render |

React Flow is mocked in tests (jsdom has no layout engine); the node-status logic is tested through
`layoutGraph` and the mocked node renderer. Carbon components run for real.

## 9. Known limitations

* RTL is best-effort; Carbon itself does not officially support RTL.
* React Flow graph layout is a simple BFS grid, not a polished hierarchical layout.
* The executions history lives in backend memory and disappears on restart.
* No authentication tokens for the API (educational app).
