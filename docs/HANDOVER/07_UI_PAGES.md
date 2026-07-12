# UIAP V2 UI Pages

## Overview

The frontend is a Next.js operator console on port `3100`.

It serves two audiences:

- product-side operators
- developers configuring and validating the platform

## Page Inventory

| Route | Purpose | Audience | Current status | Missing features / issues |
| --- | --- | --- | --- | --- |
| `/` | Home task submission via Product API, result preview, decision explanation | Product | PARTIAL | Functionally useful, but several Chinese labels are mojibake due to encoding corruption |
| `/templates` | View workflow templates and AI Industry Pack | Product / Developer | PASS | Read-only; no template editing UI |
| `/source-catalog` | View source catalog with setup state and metadata | Operator | PASS | Could use filtering, pagination, and bulk actions |
| `/runs` | View run history | Operator | PASS | No pagination or advanced filtering |
| `/runs/[id]` | Run detail with items and raw payload | Operator | PASS | Good debugging page; could use better visualization |
| `/outputs` | View exported outputs and metadata, open/download files | Operator | PASS | No search/filter/grouping yet |
| `/providers` | Provider health dashboard, install, validate, test, configure secrets/contact email | Developer / Operator | PASS | Secret management is local-file based, install jobs are not durable across restart |
| `/providers/new` | Register new provider metadata | Developer | PASS | Needs richer schemas and guided mapping UX |
| `/routing` | Edit provider default/fallback routing per task type | Developer | PASS | No validation against execution completeness |
| `/developer/decision-policy` | Policy CRUD, default policy, simulate, explain | Developer | PASS | Strong admin page; still reflects provider-ranked engine |
| `/developer/advanced-acquire` | Low-level `/api/acquire` execution surface | Developer | PASS | Intended for developers only; not a public product contract |
| `/developer/browser-authorization` | Configure browser automation policy | Developer / Security | PARTIAL | Policy exists, but browser runtimes are not production-complete |
| `/developer/cost-quota` | View and configure quota/cost model | Developer / Operator | PARTIAL | Visibility exists; live provider usage accounting is still limited |
| `/developer/testing/fake-providers` | Fake mode testing only | Developer | PASS | Correctly isolated from public flows |
| `/settings` | Runtime/health endpoint inspection | Operator | PASS | Lightweight status page only |

## Navigation Structure

Current main areas:

- Home
- Templates
- Source Catalog
- Runs
- Outputs
- Providers
- Add Provider
- Routing
- Decision Policy
- Advanced Acquire
- Browser Authorization
- Cost & Quota
- Fake Providers
- Settings

## UI Strengths

- provider management is visible and actionable
- outputs and run history are inspectable
- decision policy page gives useful explain/simulate access
- fake testing is separated from public flows

## UI Weaknesses

- some Chinese display text is garbled
- pages are mostly operator-oriented and not yet polished for broader user audiences
- no global search
- little pagination/filtering
- no persistent notification/operation center

## Highest UI Risks

1. Home page text encoding issues undermine trust.
2. Users can see providers that score in the decision engine but still do not execute successfully.
3. Provider install jobs are visible only while the current process is alive.
