# UIAP Provider Lifecycle

Real providers are the default execution path.

Lifecycle states:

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

If a provider is not `READY`, public APIs return setup guidance and do not silently generate fake acquisition data.

Provider validation state is persisted in:

```text
storage/config/provider_state.json
```

Successful validation has a default TTL of 24 hours. Within the TTL, a provider remains `READY` across browser refreshes and backend restarts. When the TTL expires, the provider becomes `VALIDATION_EXPIRED`; Product API execution may auto-run validation once before calling the provider.

`Crawl4AI` and `Playwright` require the Playwright Chromium browser runtime:

```powershell
python -m playwright install chromium
```

If the Python package imports but Chromium is missing, validation returns `BROWSER_RUNTIME_REQUIRED` with that command as the suggested fix.

Fake providers are only available under Developer Testing.

Current documented provider lifecycle snapshot:

- `READY`: Tavily, NewsAPI, Alpha Vantage, SEC EDGAR, Crawl4AI, Playwright
- `INSTALLED`: Scrapy, Browser Use
- `NOT_INSTALLED`: Scrapling
- `API_KEY_REQUIRED`: SerpAPI, Firecrawl
- `CONFIGURATION_REQUIRED`: built-in Custom API until endpoint configuration is supplied
