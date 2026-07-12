# UIAP V2 Current Architecture

## High-Level Structure

UIAP currently spans these layers:

1. Product API
2. Workflow Engine
3. Decision Engine
4. Connector Runtime
5. Provider Implementations
6. Normalization / Export / Storage Infrastructure

```mermaid
flowchart TD
    A["External System"] --> B["Product API /api/tasks/*"]
    B --> C["Workflow Engine"]
    C --> D["Decision Engine"]
    D --> E["Preferred Provider Chain + Fallback Plan"]
    E --> F["Acquisition Service"]
    F --> G["Connector Runtime"]
    G --> H["Provider Connector"]
    H --> I["Provider Execution"]
    I --> J["Normalizer + Deduplicator"]
    J --> K["Storage Service"]
    J --> L["Export Service"]
    K --> M["storage/raw | normalized | outputs | screenshots | runs | config"]
    L --> N["JSON / Markdown / HTML"]
```

## Key Modules

| Layer | Primary files | Responsibility |
| --- | --- | --- |
| Product API | `backend/app/api/tasks.py` | Accept intent-based tasks and expose task status/result |
| Workflow | `backend/app/acquisition/workflows/engine.py` | Convert product task into acquisition request and persist task record |
| Decision | `backend/app/acquisition/decision/*` | Policy store, scoring, simulation, explanation, fallback planning |
| Connector Runtime | `backend/app/acquisition/service.py`, `backend/app/acquisition/connectors/registry.py` | Resolve selected provider to executable connector and run it |
| Provider layer | `backend/app/acquisition/providers/*` | Provider-specific validation and execution logic |
| Storage / Export | `backend/app/acquisition/storage.py`, `backend/app/acquisition/output/service.py` | Temporary artifacts, run records, outputs, cleanup |
| UI | `frontend/app/*` | Operator and developer console |

## Product API vs Developer API

### Product API

Product API is the public business-facing entry point.

The main contract is:

- `POST /api/tasks/submit`
- `GET /api/tasks`
- `GET /api/tasks/{task_id}`
- `GET /api/tasks/{task_id}/result`

External systems are expected to use Product API only.

Product API accepts:

- intent
- target
- optional decision policy
- optional preferred/excluded data sources
- optional reliability/cost/browser constraints
- requested output formats

### Developer API

Developer API exists for diagnostics, setup, simulation, testing, and low-level control.

Examples:

- `/api/acquire`
- `/api/providers/*`
- `/api/routing`
- `/api/decision/*`
- `/api/sources/*`
- `/api/quota/*`
- `/api/storage/*`
- `/api/developer/testing/fake-providers/acquire`

Developer API is intentionally broader and more operational than Product API.

## Workflow Layer

Workflow templates currently exist for:

- `collect_ai_news`
- `research_ai_company`
- `research_ai_paper`
- `crawl_url`
- `fetch_financial_data`

Current implementation note:

- Templates exist as the workflow vocabulary.
- The runtime still resolves to a provider chain and executes one provider at a time through the acquisition service.
- The platform has not yet evolved into a full multi-step capability graph executor.

## Decision Engine

Decision inputs:

- intent
- default or selected policy
- preferred/excluded sources
- constraints such as reliability, cost, latency, and browser authorization

Decision outputs:

- selected policy
- selected workflow template id
- ranked candidate sources
- selected provider
- fallback plan
- warnings

Important architectural nuance:

- The intended architecture is capability-first.
- The current implementation already uses capability/task-type matching.
- However, the scoring unit returned today is still a provider candidate, not a full capability graph node.

## Connector Runtime

Connector Runtime is the execution core of UIAP.

Current flow:

1. Decision Engine identifies candidate providers.
2. Workflow Engine builds a preferred provider chain.
3. Acquisition Service asks Connector Registry to resolve provider id to connector class.
4. Connector instance is created.
5. `connector.execute()` is called.
6. Returned items are normalized, deduplicated, stored, and exported.

This is why connector registry completeness matters so much: if validation exists without a matching executable connector, the product path breaks.

## Provider Contract

The platform contract for providers is:

- `validate()`
- `execute()`
- `health()`
- `metadata()`

The base class exposes these methods uniformly.

Current implementation nuance:

- Some providers implement real overrides for validation and execution.
- Some providers still rely on inherited stubs and are not production-complete.

## Storage and Export

Storage root is project-level:

- `storage/raw`
- `storage/normalized`
- `storage/outputs`
- `storage/screenshots`
- `storage/runs`
- `storage/config`

The platform stores temporary acquisition artifacts and run metadata, but it is not the final system of record.

## Architecture Diagram with Product vs Developer Split

```mermaid
flowchart LR
    A["External Product Caller"] --> B["/api/tasks/submit"]
    B --> C["Workflow Engine"]
    C --> D["Decision Engine"]
    D --> E["Connector Runtime"]
    E --> F["Real Provider Connector"]
    F --> G["Normalization / Export / Temporary Storage"]

    H["Developer Console"] --> I["/api/providers /api/routing /api/decision /api/acquire"]
    I --> D
    I --> E
    I --> J["Diagnostics / Setup / Fake Testing"]
```

## Current Architectural Strengths

- Clean separation between Product API and Developer API
- Explicit lifecycle states
- Connector registry as a real execution binding
- Decision traces returned with task results
- Temporary storage and outputs separated from business persistence

## Current Architectural Gaps

- Workflow runtime is not yet a full multi-step capability executor
- Several providers are wired in the registry but are not all product-ready because of missing setup, dependencies, or execution completeness
- Tasks are kept in memory instead of durable task state storage
- Background install jobs are not persisted across process restarts
