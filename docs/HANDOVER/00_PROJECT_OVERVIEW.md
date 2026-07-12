# UIAP V2 Project Overview

## Snapshot

- Project: Universal Information Acquisition Platform (UIAP)
- Version: UIAP V2 Baseline (Pre-Freeze)
- Repository: `D:\learn\AI\universal-acquisition-agent`
- Baseline date: 2026-06-29
- Current maturity: 63/100

## Positioning

UIAP is a capability-oriented information acquisition platform.

It exists to let external systems ask for business-level acquisition intents, while UIAP decides how to fulfill those intents through workflows, connectors, providers, normalization, temporary storage, and export.

UIAP is not built around a single crawler, a single search API, or a single persistence model. It is a capability-oriented acquisition platform. In the current V2 code it executes simple single-acquisition tasks rather than multi-step business workflows.

## What UIAP Is

UIAP is a universal information acquisition platform that provides:

1. Intent submission
2. Decision policy evaluation
3. Workflow selection
4. Connector runtime execution
5. Provider invocation
6. Result normalization
7. Citation-preserving export
8. Temporary artifact storage
9. API return to external systems

```mermaid
flowchart LR
    A["External System"] --> B["Product API"]
    B --> C["Decision Engine"]
    C --> D["Workflow"]
    D --> E["Connector Runtime"]
    E --> F["Provider"]
    F --> G["Normalization"]
    G --> H["Export"]
    H --> I["External System"]
    G --> J["Temporary Storage"]
```

## What UIAP Is Not

UIAP is not:

- a crawler product
- a search engine
- a permanent business database

More specifically:

- It is not the final system of record.
- It is not the place where business applications should keep long-term data.
- It is not a reporting application with domain-specific post-processing logic.

## Goals

- Expose a Product API that accepts business intents rather than low-level provider choices.
- Support real-provider-first acquisition with explicit lifecycle states.
- Route execution through a decision engine and workflow templates.
- Normalize heterogeneous results into a common item model with citations and retrieval metadata.
- Export reusable JSON, Markdown, and HTML outputs.
- Allow developers to add providers, policies, routes, and testing paths without changing the public product contract.
- Keep current Product API execution scoped to single acquisition tasks until multi-step workflow execution is intentionally implemented.

## Scope

Current V2 baseline scope includes:

- FastAPI backend
- Next.js operator console
- Product task API
- Developer advanced acquire API
- Decision policies and simulation/explanation APIs
- Provider registry and provider health dashboard
- Storage root under project `storage/`
- Export pipeline for JSON, Markdown, and HTML
- Fake mode isolated to Developer Testing only

## Non-Goals

Current V2 baseline does not attempt to deliver:

- long-term business persistence
- vector database storage
- enterprise RBAC and audit trails
- production-grade secret vault integration
- distributed queue processing
- full browser automation execution
- full crawler fleet execution for all declared crawler providers
- multi-step business workflow orchestration

## Current Maturity

UIAP V2 Baseline is a usable pre-freeze foundation, not a production-complete platform.

What is solid:

- Product API shape
- task execution path for selected real providers
- provider lifecycle model
- decision policy model
- storage/output pipeline
- local Windows scripts and build/test flow

What is still incomplete:

- full provider execution coverage
- capability-first runtime orchestration across multi-step workflows
- browser runtime execution
- robust task persistence and job durability
- fully clean Chinese UI localization

## Source-of-Truth Architecture Decisions

These decisions should be treated as baseline platform rules:

- UIAP is a platform, not a database.
- External systems call Product API only, not providers directly.
- Decision Engine decides by capability, not by provider identity.
- Storage is temporary; business systems persist their own data.
- Providers must expose `validate()`, `execute()`, `health()`, and `metadata()`.
- Connector Runtime is the core execution chain.
- Fake Mode is for developer testing only and is off by default in production flows.
- User-added APIs, tools, and providers must be able to participate in the Decision Engine.
- UIAP does not currently orchestrate multi-step business workflows.
