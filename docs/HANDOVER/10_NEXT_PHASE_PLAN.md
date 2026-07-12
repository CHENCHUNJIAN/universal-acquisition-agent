# UIAP V2 Next Phase Plan

This document is intentionally planning-only.

It does not describe implementation work performed in this handover step.

## Priority 1: Complete Provider Capabilities

- extend SEC EDGAR beyond the current ticker/submissions `company_filings` path only if explicit filing workflows are added
- implement real SerpAPI connector
- implement real Firecrawl connector
- decide whether Scrapling remains the baseline crawler or becomes fallback-only
- ensure every provider has meaningful `validate()`, `execute()`, `health()`, and `metadata()`
- prevent non-executable providers from being treated as product-ready candidates

## Priority 2: Crawler Capability

- move from individual provider experiments to a true crawler capability layer
- define supported crawl modes clearly:
  - single URL fetch
  - multi-page crawl
  - structured large crawl
  - document fetch
- connect workflow steps to capability-level crawler execution instead of provider-only selection

## Priority 3: Browser Capability

- implement Browser Use browser-agent execution and extend Playwright beyond the current basic URL open/screenshot path
- connect browser authorization policy to actual runtime gating
- define browser task schema and output expectations
- add screenshot and download artifact lifecycle

## Priority 4: External System Integration

- formalize Product API versioning expectations
- make task state durable across restarts
- define recommended polling / retrieval flow for callers
- clarify export consumption guidance for business systems
- add stronger integration examples for common external systems

## Priority 5: QA Center

- build consolidated diagnostics across:
  - provider health
  - decision simulation
  - workflow dry run
  - connector runtime readiness
  - output validation
- add clearer pass/fail readiness indicators
- add regression suites for provider execution, not only API shape
