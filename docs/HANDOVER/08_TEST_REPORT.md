# UIAP V2 Test Report

## Snapshot

Most recent documented verification in this conversation:

- date: 2026-07-05
- environment: Windows local mode
- repository: `D:\learn\AI\universal-acquisition-agent`

## Automated Backend Tests

Command used:

```powershell
powershell.exe -ExecutionPolicy Bypass -File .\scripts\windows\test.ps1
```

Observed result:

- backend test suite passed
- `86 passed`
- frontend `next build` passed
- warnings were deprecation-related, not functional failures

Covered areas include:

- health endpoint
- provider list and provider CRUD behavior
- public acquire setup-required behavior
- fake-provider developer path
- provider health dashboard data
- API key save behavior
- provider install confirmation behavior
- Product API task submission
- source catalog and quota APIs
- storage policy and cleanup
- tool diagnostics
- decision policy CRUD and simulation
- Tavily real-connector validation behavior
- NewsAPI validation and execution mocks
- Alpha Vantage validation and execution mocks
- Product task execution through decision -> connector -> normalize -> outputs
- Product task Decision Execution Verification through decision -> selected provider / fallback_plan -> connector -> execution_trace
- preferred/excluded data source execution behavior
- balanced, speed_first, and reliability_first policy scoring participation
- setup-required provider skip/fallback behavior
- selected provider failure followed by fallback success
- fake provider isolation from Product API
- Capability Runtime V1 default-off behavior
- Capability Runtime V1 `research_ai_company -> company_research` execution
- company research capability trace metadata
- optional `crawl_url` capability failure compatibility
- SEC EDGAR contact email handling
- provider lifecycle state persistence and validation TTL behavior
- provider execution diagnostics and fallback compatibility
- Crawl4AI, Browser Use, and Playwright direct diagnostics/execution paths
- Firecrawl validation states and single URL scrape execution
- Provider Readiness Gate filtering for non-ready, fake, shell-only, and partial providers

## Frontend Validation

Observed checks:

- `next build` passed via bundled Node.js and direct `next.CMD build`
- Next.js build-time linting/type checks passed
- `/providers` returned HTTP 200 after local restart

## Prior Local Runtime Smoke Checks

Previously observed, not freshly rerun in the documentation consolidation pass:

- `GET /health` returned 200
- `GET /api/providers/health` returned 200
- `GET http://localhost:3100/providers` returned 200

## Real Provider Validation Checks Observed

### Confirmed working in prior runtime verification

- Tavily validation returned `READY`
- NewsAPI validation returned `READY`
- Alpha Vantage validation returned `READY`
- SEC EDGAR validation state is currently persisted as `READY`
- Crawl4AI validation state is currently persisted as `READY`
- Firecrawl supports real validation and scoped single URL scrape when `FIRECRAWL_API_KEY` is configured
- Playwright validation state is currently persisted as `READY`

### SEC EDGAR

Current state:

- contact email configuration path is implemented
- contact email save endpoint worked
- provider lifecycle state is currently `READY`
- `company_filings` execution path is covered by tests

Interpretation:

- configuration issue is addressed
- external SEC network reachability can still fail in a live environment, but it is not the current documented state

## Capability Verification Summary

| Area | Result |
| --- | --- |
| Product API baseline | PASS |
| Decision execution verification | PASS |
| Capability Runtime V1 | PASS behind disabled-by-default flag |
| Decision policy CRUD and simulation | PASS |
| Connector runtime for Tavily | PASS |
| Connector runtime for NewsAPI | PASS |
| Connector runtime for Alpha Vantage | PASS |
| Connector runtime for Firecrawl | PASS / SCOPED |
| Storage root under project `storage/` | PASS |
| Output metadata enrichment | PASS |
| Fake mode isolation | PASS |
| Provider Readiness Gate | PASS |
| Browser capability end-to-end | PARTIAL |
| Full crawler provider coverage | PARTIAL |
| SEC EDGAR company_filings execution | PASS for ticker/submissions path |

## Docker Status

What is confirmed:

- `docker-compose.yml` is present
- Dockerfiles/build targets exist
- frontend production build path passes
- storage mount strategy is defined

What is not freshly confirmed in this handover step:

- full `docker compose up --build` end-to-end runtime smoke

Assessment:

- Docker status: PARTIAL

## PASS Items

- Product API shape is stable
- decision traces are returned
- execution traces now prove selected, attempted, skipped, setup-required, and fallback provider behavior
- Provider Readiness Gate prevents non-ready or non-executable providers from becoming Product API selected/fallback candidates
- Capability Runtime V1 is present for `research_ai_company` and disabled by default via `UIAP_CAPABILITY_RUNTIME_ENABLED=false`
- connector runtime path exists and is exercised by tests
- real provider execution works for Tavily, NewsAPI, Alpha Vantage, SEC EDGAR `company_filings`, Crawl4AI simple crawl, Firecrawl single URL scrape, and Playwright basic browser task paths
- output generation works
- project-root storage policy works

## Current FAIL or Incomplete Items

- several providers remain registered but not product-ready because of missing setup, dependencies, or execution completeness
- Browser Use still needs browser-agent task execution; Playwright has a basic URL open/screenshot path
- SEC EDGAR execution is implemented for `company_filings`, but not wired into multi-source company research
- task persistence is not durable across backend restarts
- Chinese UI text quality is inconsistent because of encoding corruption

## Manual Provider Verification Commands

### Crawl4AI crawl_url Product API

```powershell
Invoke-RestMethod http://localhost:8100/api/tasks/submit `
  -Method Post `
  -ContentType "application/json" `
  -Body '{
    "intent": "crawl_url",
    "target": "https://example.com",
    "urls": ["https://example.com"],
    "preferred_data_sources": ["crawl4ai"],
    "output_formats": ["json","markdown","html"]
  }'
```

### Firecrawl crawl_url Product API

Requires `FIRECRAWL_API_KEY` and a READY Firecrawl provider:

```powershell
Invoke-RestMethod http://localhost:8100/api/tasks/submit `
  -Method Post `
  -ContentType "application/json" `
  -Body '{
    "intent": "crawl_url",
    "target": "https://example.com",
    "urls": ["https://example.com"],
    "preferred_data_sources": ["firecrawl"],
    "output_formats": ["json","markdown","html"]
  }'
```
