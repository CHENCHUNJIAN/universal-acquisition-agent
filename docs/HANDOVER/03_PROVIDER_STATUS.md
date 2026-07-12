# UIAP V2 Provider Status

## How to read this table

- Connector implemented: connector class is registered in Connector Registry
- Validation implemented: a real validation request or meaningful diagnostics exist
- Execute implemented: provider can return real `AcquisitionItem` results today
- Health implemented: provider exposes `health()` through contract or real validation path
- Product API supported: provider can currently participate in successful public task execution
- Decision Engine supported: provider metadata participates in candidate scoring
- Product-ready means registry visibility plus `READY` lifecycle, matching task type, non-fake status, and a real execute/acquire implementation

## Current Providers

| Provider | Purpose | Connector implemented | Validation implemented | Execute implemented | Health implemented | Product API supported | Decision Engine supported | Current status | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Tavily | web search / fallback research | Yes | Yes, real API call | Yes | Yes | Yes | Yes | PASS | Strongest search connector in current baseline |
| SerpAPI | search fallback | Yes | No, API key currently missing | No | Contract only | No | Yes | SETUP_REQUIRED | Current lifecycle state is `API_KEY_REQUIRED`; real execution should be verified after key configuration |
| NewsAPI | news acquisition | Yes | Yes, real API call | Yes | Yes | Yes | Yes | PASS | Core public news path works |
| Alpha Vantage | financial quote data | Yes | Yes, real API call | Yes | Yes | Yes | Yes | PASS | Current scope is limited to quote-style financial retrieval |
| SEC EDGAR | official filing lookup | Yes | Yes, real validation with contact email requirement | Yes, ticker/CIK submissions lookup | Yes | Yes for `company_filings` | Yes | PASS / SCOPED | Current lifecycle state is `READY`; not used as fallback for simple `web_search` company research |
| Scrapy | structured crawl | Yes | Yes, tool diagnostics | No | Yes | No | Yes | PARTIAL | Installation/runner diagnostics exist, but no real execute path |
| Scrapling | adaptive crawl / simple page fetch | Yes | Yes, tool diagnostics plus import check | Yes in connector code | Yes | No until installed | Yes | NOT_INSTALLED | Current lifecycle state is `NOT_INSTALLED`; execution is available only after dependency installation |
| Crawl4AI | crawl / document fetch | Yes | Yes, direct connector validation with lightweight crawl | Yes, simple URL crawl | Yes | Yes for `crawl_url` when READY | Yes | PARTIAL | Direct connector mode no longer requires a runner file; broad crawler orchestration is still limited |
| Firecrawl | API-based crawl fallback | Yes | Yes, real API scrape validation | Yes, single URL scrape | Yes | Yes for `crawl_url` / `web_crawl` when READY | Yes | PASS / SCOPED | Uses Firecrawl `/v1/scrape`; scope is single URL scrape, not full crawl orchestration |
| Browser Use | browser automation | Yes | Yes, direct dependency/config diagnostics | No | Yes | No | Yes | INSTALLED / PARTIAL | Current lifecycle state is `INSTALLED`; runner-missing false failure is fixed, but browser-agent execution still needs task schema and runtime configuration |
| Playwright | browser automation fallback | Yes | Yes, direct Chromium page-open validation | Yes, basic browser_task URL open/screenshot | Yes | Yes for `browser_task` when READY | Yes | PARTIAL | Requires Playwright Chromium runtime; supports basic page open/title/html/screenshot, not full browser-agent workflows |
| Custom API | user-added external API | Yes | Yes, generic endpoint test | Yes | Yes | Yes, when configured | Yes | CONFIGURATION_REQUIRED | Current built-in entry needs user endpoint configuration; best extension point once configured |
| Custom Search | user-added search API | Yes | Yes, via generic custom API path | Yes | Yes | Yes, when configured | Yes | PASS | Good for enterprise adapters |
| YouTube | media fetch | Yes | No, stub behavior | No | Contract only | No | Yes | TODO | Shell only |
| Podcast | media fetch | Yes | No, stub behavior | No | Contract only | No | Yes | TODO | Shell only |

## Provider Status Summary

### PASS

- Tavily
- NewsAPI
- Alpha Vantage
- SEC EDGAR for `company_filings`
- Firecrawl for single URL scrape
- Custom Search

### PARTIAL

- Scrapy
- Crawl4AI
- Browser Use
- Playwright
- Custom API until configured

### SETUP REQUIRED / NOT INSTALLED

- SerpAPI
- Scrapling

### TODO / SHELL ONLY

- YouTube
- Podcast

## Immediate Provider Risk

Provider visibility is not Product readiness.

Several providers are visible in registry, routing, UI, and source catalog, but are not all product-ready in the same way. Some need credentials, some need local dependencies, and some still lack real execution logic. Product API execution now applies a readiness gate before selected/fallback execution.

- provider setup surface
- decision candidacy
- actual runtime deliverability

Providers that fail readiness remain configurable in Developer UI, but are skipped in Product API execution with `skipped_provider_id`, `skip_reason`, and readiness diagnostics.
