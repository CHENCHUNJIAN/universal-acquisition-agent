# UIAP V2 Capability Matrix

## Summary

Status meanings:

- `PASS`: usable in the current V2 baseline
- `PARTIAL`: implemented but limited, fragile, or not complete enough for all expected scenarios
- `TODO`: scaffold exists, but capability is not production-usable yet

## Capability Domains

| Capability domain | Representative intents / task types | Current implementation | Status | Notes |
| --- | --- | --- | --- | --- |
| Search | `research_topic`, `web_search` | Tavily real connector, generic custom search, Decision Engine integration | PASS | SerpAPI currently requires setup and real execution verification; search capability exists through Tavily and custom search |
| News | `collect_ai_news`, `news_search` | NewsAPI real validation and execution, Tavily fallback | PASS | End-to-end product path is available |
| Financial | `fetch_financial_data`, `financial_data` | Alpha Vantage real validation and `GLOBAL_QUOTE` execution | PARTIAL | Financial scope is still narrow and quote-centric |
| Official filing | `company_filings` | SEC EDGAR validation and ticker/submissions execution implemented | PASS / SCOPED | Real execution exists for recent filings; company research remains a simple web-search acquisition unless explicit filing task execution is added |
| Crawler | `crawl_url`, `web_crawl`, `adaptive_crawl`, `document_fetch` | Crawl4AI direct connector executes simple URL crawls; Scrapling connector exists but dependency is currently not installed | PARTIAL | Capability exists for simple URL crawl/document fetch; Scrapy and broader crawl orchestration remain incomplete |
| Browser automation | `browser_task` | Browser policy API, Browser Use direct diagnostics, Playwright basic page-open execution | PARTIAL | Playwright supports URL open/title/html/screenshot when Chromium runtime is installed; Browser Use still needs a browser-agent task schema |
| Custom API | `custom_api_fetch` | Generic custom API connector | PASS | Good baseline for user-added APIs |
| Custom Search | `web_search` via custom source | Generic custom search via `CustomApiProvider` | PASS | Depends on caller-supplied mapping and endpoint behavior |
| Source catalog | `/api/sources` | Source metadata, setup status, testing | PASS | Useful operator surface |
| Provider lifecycle | `/api/providers/*` | Install, API key, contact email, validate/test, health dashboard | PASS | One of the stronger V2 areas |
| Decision policy | `/api/decision/*` | Policy CRUD, default policy, explain, simulate | PASS | Current engine is provider-ranked, not full capability graph execution |
| Normalization and export | run items + JSON/Markdown/HTML outputs and artifact records | Common `AcquisitionItem`, dedupe, exports, `execution_trace` | PASS | Output shape is stable enough for integration |
| Temporary storage | `storage/*` | Unified project-root artifact storage | PASS | Correctly positioned as temporary storage |
| Fake mode | Developer testing only | Isolated fake acquisition endpoint | PASS | Correctly removed from public path |
| Media | `collect_media`, `media_fetch` | YouTube and Podcast provider shells only | TODO | No real execution connectors yet |
