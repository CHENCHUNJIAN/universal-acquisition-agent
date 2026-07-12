# UIAP V2 Baseline

## Status

- Name: Universal Information Acquisition Platform (UIAP)
- Baseline: UIAP V2 Baseline (Pre-Freeze)
- Date: 2026-07-01
- Maturity: 63/100

This document is the baseline source of truth for future Codex conversations continuing this repository.

## Platform Identity

UIAP is a universal information acquisition platform.

It is not:

- a crawler product
- a search engine
- a permanent database

It is:

- a capability-oriented acquisition platform for acquisition intents

## Source-of-Truth Decisions

1. UIAP is a platform, not a database.
2. External systems call Product API only, not providers directly.
3. Decision Engine decides by capability, not by provider identity.
4. Storage is temporary; business systems persist their own data.
5. Providers must expose `validate()`, `execute()`, `health()`, and `metadata()`.
6. Connector Runtime is the execution-chain core.
7. Fake Mode is developer-testing-only and off by default in production flows.
8. User-added APIs, tools, and providers must participate in the Decision Engine.
9. Registry/dashboard visibility does not imply Product API readiness; executable Product API candidates must pass the Provider Readiness Gate.

## Stable Baseline Components

The following baseline areas are present and should be preserved unless intentionally redesigned:

- Product API task contract
- Workflow templates
- Decision policy model
- Provider Readiness Gate for Product API execution
- Connector registry
- Provider lifecycle states
- Project-root storage model
- JSON / Markdown / HTML export model
- Developer testing isolation for fake providers

## Current Lifecycle States

```text
NOT_INSTALLED
INSTALLED
CONFIGURATION_REQUIRED
API_KEY_REQUIRED
AUTHENTICATION_FAILED
HEALTH_CHECK_FAILED
BROWSER_RUNTIME_REQUIRED
QUOTA_EXCEEDED
RATE_LIMITED
VALIDATION_EXPIRED
READY
```

## Public Product Contract

Primary external integration endpoints:

- `POST /api/tasks/submit`
- `GET /api/tasks`
- `GET /api/tasks/{task_id}`
- `GET /api/tasks/{task_id}/result`

Supporting inspection endpoints:

- `GET /api/runs`
- `GET /api/runs/{run_id}`
- `GET /api/outputs`

## Current Strong Areas

- Product API is real and routed
- decision traces are returned
- execution traces prove selected provider, skipped provider, setup-required, and fallback behavior in Product API runs
- Provider Readiness Gate prevents non-executable providers from being selected or executed by Product API flows
- Capability Runtime V1 exists behind disabled-by-default `UIAP_CAPABILITY_RUNTIME_ENABLED=false`
- connector runtime exists and is exercised
- Tavily, NewsAPI, Alpha Vantage, SEC EDGAR, Crawl4AI, Firecrawl, and Playwright have real scoped execution paths
- provider setup and health surfaces are usable
- storage/output behavior is coherent

## Current Weak Areas

- capability-step execution is not fully realized
- Capability Runtime V1 is limited to sequential `company_research` for `research_ai_company`
- several registered providers are still visible but not product-ready because of missing setup, dependencies, or execution completeness
- browser capability is not complete
- task durability is not complete
- UI localization/encoding needs cleanup

## Current Provider Readiness Snapshot

### Ready enough for core baseline use

- Tavily
- NewsAPI
- Alpha Vantage
- SEC EDGAR for `company_filings`
- Firecrawl for single URL scrape
- Custom Search

### Partial

- Scrapy
- Crawl4AI
- Browser Use
- Playwright
- Custom API until configured

### Setup required or not installed

- SerpAPI
- Scrapling

### Not complete

- YouTube
- Podcast

## Current Handover Documents

Use these documents for detail:

- [00_PROJECT_OVERVIEW.md](./00_PROJECT_OVERVIEW.md)
- [01_CURRENT_ARCHITECTURE.md](./01_CURRENT_ARCHITECTURE.md)
- [02_CAPABILITY_MATRIX.md](./02_CAPABILITY_MATRIX.md)
- [03_PROVIDER_STATUS.md](./03_PROVIDER_STATUS.md)
- [04_DECISION_ENGINE.md](./04_DECISION_ENGINE.md)
- [05_PRODUCT_API.md](./05_PRODUCT_API.md)
- [06_STORAGE_AND_OUTPUT.md](./06_STORAGE_AND_OUTPUT.md)
- [07_UI_PAGES.md](./07_UI_PAGES.md)
- [08_TEST_REPORT.md](./08_TEST_REPORT.md)
- [09_KNOWN_ISSUES.md](./09_KNOWN_ISSUES.md)
- [10_NEXT_PHASE_PLAN.md](./10_NEXT_PHASE_PLAN.md)
- [11_DECISION_EXECUTION_VERIFICATION.md](./11_DECISION_EXECUTION_VERIFICATION.md)
- [12_CAPABILITY_RUNTIME_V1.md](./12_CAPABILITY_RUNTIME_V1.md)
- [SESSION_SUMMARY.md](./SESSION_SUMMARY.md)

## Rule for Future Conversations

Future conversations should:

1. treat this document as the top-level baseline
2. avoid reintroducing fake-mode behavior into public APIs
3. preserve Product API as the only public integration contract
4. continue moving runtime design toward capability-first execution
5. keep Product API execution behind the Provider Readiness Gate
6. update the handover documents whenever architecture or readiness materially changes
