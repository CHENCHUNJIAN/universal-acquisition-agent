# UIAP V2 Session Summary

## Purpose

This summary exists so a new Codex conversation can continue UIAP development without reading prior chat history.

This handover step did not add new platform features.

It generated the documentation package in `docs/HANDOVER/` and consolidated the state of the repository after the recent V2 baseline work.

## Completed in This Conversation

Across the recent V2 baseline work captured by this repository state, the following were completed:

### Product and architecture

- added Product API task endpoints under `/api/tasks/*`
- connected task submission to Workflow Engine and Decision Engine
- returned decision traces with task results
- preserved `/api/acquire` as a Developer Advanced API

### Execution chain

- fixed task route registration in `backend/app/main.py`
- introduced Connector Registry as the execution binding layer
- ensured Product API execution calls connector `execute()`
- verified decision -> workflow -> connector -> normalize -> outputs path in tests

### Real providers

- Tavily real validation and execution
- NewsAPI real validation and execution
- Alpha Vantage real validation and execution
- SEC EDGAR real validation with contact-email requirement

### Provider lifecycle and setup

- removed automatic fallback to fake mode from public flows
- enforced lifecycle-state-based setup guidance
- added provider health dashboard behavior
- added provider install jobs with visible progress and logs
- added API key save flow
- added SEC EDGAR contact-email save flow

### Storage and outputs

- standardized storage root to project-level `storage/`
- stopped default writes to `backend/storage`
- enriched outputs with run/task/provider/retrieval metadata
- exposed storage root via health/storage APIs

### Frontend and scripts

- fixed Next.js static asset startup/build behavior
- aligned Windows local mode to frontend dev / backend reload
- aligned Docker mode to frontend production build/start
- added frontend repair script and Windows-safe UTF-8 script behavior

### Documentation handover

- generated full handover package in `docs/HANDOVER/`

## Architecture Decisions

These decisions are the intended source of truth for future conversations:

1. UIAP is a platform, not a database.
2. External systems call Product API only, not providers directly.
3. Decision Engine decides by capability, not by provider identity.
4. Storage is temporary; business systems persist their own data.
5. Providers must uniformly implement `validate()`, `execute()`, `health()`, and `metadata()`.
6. Connector Runtime is the execution-chain core.
7. Fake Mode is limited to developer testing and is off by default for production flows.
8. User-added APIs, tools, and providers must be able to participate in the Decision Engine.
9. UIAP does not orchestrate multi-step business workflows.

Important implementation note:

The codebase only partially matches these decisions today. The biggest gap is that the current Decision Engine still returns provider-ranked decisions rather than a true capability-step plan.

## Important Fixes

### Task route registration

- Fix: registered `/api/tasks/submit` and related task routes correctly
- Why: Product API contract was broken when the backend returned `404 Not Found`

### Connector runtime binding

- Fix: connected Decision -> Workflow -> Connector -> Provider execution path
- Why: validation had been added before execution binding was complete, causing "provider has no real connector implementation configured"

### Tavily real validation

- Fix: implemented real provider-specific Tavily test call and lifecycle update behavior
- Why: provider health was reporting static status instead of executing a real API validation request

### NewsAPI and Alpha Vantage real connectors

- Fix: implemented `validate()`, `execute()`, `health()`, and `metadata()` for both providers
- Why: configured API keys were not enough; product execution required real runtime connectors

### Storage root standardization

- Fix: unified artifact writes under project root `storage/`
- Why: users expected files in project storage, not `backend/storage`

### Output metadata enrichment

- Fix: surfaced run/task/provider/retrieval metadata on outputs and run detail views
- Why: output inspection lacked enough acquisition context for operators

### Provider install progress visibility

- Fix: changed install jobs from one blocking `subprocess.run()` to streamed output/progress updates
- Why: UI appeared frozen on `pip` and gave users no useful progress signal

### SEC EDGAR contact email flow

- Fix: corrected email handling, added save endpoint, added UI prompt, and made contact email a configuration requirement
- Why: SEC EDGAR requires a contactable User-Agent and the earlier default email had a typo

## Important Bugs Found

### Provider execution completeness gap

- Many providers were visible in registry and decision logic before real execute logic existed.

### Product/runtime architecture mismatch

- The platform claims capability-driven orchestration, but current runtime still mostly selects one provider for a task type.

### Frontend text encoding corruption

- Some Chinese text in the frontend is garbled and needs cleanup.

### Task durability gap

- Tasks live in memory and disappear after backend restart.

### SEC EDGAR environment timeout

- Earlier runs observed SEC EDGAR timeout risk from the active network environment.
- Current provider lifecycle state is persisted as `READY`; live external network failures can still occur and should be diagnosed through provider diagnostics.

## Why Each Major Fix Was Made

The recent fixes were all driven by one repeated problem pattern:

- surface-level configuration appeared complete
- but the runtime path behind that configuration was incomplete

In other words:

- validation without execution was not enough
- registry entries without working connectors were not enough
- routes described in reports without registration were not enough
- storage conventions without consistent implementation were not enough

The V2 baseline work focused on closing that gap for the most important public path first.

## Current Project Maturity

Recommended maturity score:

- `63 / 100`

Reasoning:

- Product API shape is solid
- execution path exists and is tested for core providers
- provider lifecycle model is much stronger than before
- storage and output model are coherent
- but workflow/capability orchestration, provider coverage, browser runtime, and durable state are still incomplete

## Recommended First Task for the Next Conversation

Recommended first task:

- refactor the Decision Engine and workflow runtime from provider-ranked execution to capability-step execution

Why this first:

- it aligns the implementation with the agreed architecture decisions
- it reduces the risk of routing into non-executable providers
- it creates the right foundation for finishing crawler and browser capabilities

## Handover Rule for the Next Conversation

The next conversation should treat:

- `docs/HANDOVER/UIAP_V2_BASELINE.md`

as the top-level baseline source of truth, and use the rest of the handover package for detail.
