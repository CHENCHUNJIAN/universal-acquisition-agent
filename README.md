# Universal Information Acquisition Platform

Universal Information Acquisition Platform (UIAP) is a reusable, capability-oriented information acquisition platform for search, crawling, API fetches, browser tasks, normalization, temporary storage, citation, and export.

UIAP is capability-oriented, not provider-oriented.

External systems request business capabilities, such as collect AI news or research a company. UIAP is responsible for selecting, orchestrating, and managing the underlying providers, connectors, workflows, outputs, source reliability, and cost control.

## What Is Included

- FastAPI backend on port `8100`
- Next.js control console on port `3100`
- Product API with intent-based task submission
- Existing `/api/acquire` preserved as Developer Advanced API
- Provider registry with real-first lifecycle states
- Provider Health Dashboard with install, API key, test, and validation actions
- Workflow templates and AI Industry Pack
- Source Catalog, Browser Authorization, Cost & Quota, and Storage Retention APIs
- Normalized acquisition items with source links, file paths, citations, `retrieved_at`, and source reliability
- JSON, Markdown, and HTML exporters
- Windows PowerShell scripts with UTF-8 output
- Docker Compose runtime

## Real-First Provider Policy

Built-in providers do not silently fall back to fake data. If a provider is missing dependencies, an API key, or a passing health check, public APIs return setup guidance. Fake providers are available only under Developer Testing.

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

Provider validation state is persisted to `storage/config/provider_state.json` with a 24 hour validation TTL. A `READY` provider remains ready across browser refreshes and backend restarts until the TTL expires or its configuration changes. Expired providers show `VALIDATION_EXPIRED`; Product API execution may revalidate once before execution.

`Crawl4AI` and `Playwright` require the Playwright Chromium runtime:

```powershell
python -m playwright install chromium
```

`scripts/windows/setup.ps1` runs this step, and the Provider Health Dashboard also exposes an `Install runtime dependencies` action for providers that need it.

## Windows Local Mode

```powershell
.\scripts\windows\setup.ps1
.\scripts\windows\start.ps1
```

Open:

- Backend: http://localhost:8100/health
- Frontend: http://localhost:3100

Run tests:

```powershell
.\scripts\windows\test.ps1
```

Stop services:

```powershell
.\scripts\windows\stop.ps1
```

Repair frontend cache:

```powershell
.\scripts\windows\repair-frontend.ps1
```

Cleanup temporary storage:

```powershell
.\scripts\windows\cleanup-storage.ps1
```

## Docker Mode

```powershell
docker compose up --build
```

Verify:

```powershell
Invoke-RestMethod http://localhost:8100/health
Invoke-RestMethod http://localhost:8100/api/providers
Invoke-RestMethod http://localhost:8100/api/sources
```

## Product API Example

```powershell
Invoke-RestMethod http://localhost:8100/api/tasks/submit -Method Post -ContentType 'application/json' -Body '{
  "intent": "collect_ai_news",
  "target": "AI agent infrastructure",
  "keywords": [],
  "scope": {
    "language": "zh",
    "limit": 10
  },
  "urls": [],
  "output_formats": ["json", "markdown", "html"]
}'
```

## Developer Advanced API Example

```powershell
Invoke-RestMethod http://localhost:8100/api/acquire -Method Post -ContentType 'application/json' -Body '{
  "task_type": "news_search",
  "query": "latest AI agent infrastructure news",
  "max_results": 5,
  "preferred_providers": ["newsapi", "tavily"],
  "save_raw": true,
  "output_formats": ["json", "markdown", "html"]
}'
```

## Custom Provider Example

```json
{
  "provider_id": "custom_news_api",
  "name": "Custom News API",
  "provider_type": "custom_api",
  "enabled": true,
  "priority": 40,
  "supported_task_types": ["custom_api_fetch", "news_search"],
  "auth_type": "none",
  "base_url": "https://example.com/api/search",
  "method": "GET",
  "response_mapping": {
    "items_path": "$.articles[*]",
    "title": "$.title",
    "url": "$.url",
    "content": "$.description",
    "published_at": "$.publishedAt",
    "source_name": "$.source.name"
  },
  "fake_mode": false
}
```

## Export Outputs

Generated files are written under `storage/outputs`:

- `json_*.json`: full run payload with items and citations
- `markdown_*.md`: report-friendly source list with clickable links
- `html_*.html`: source cards with original URL, retrieved time, provider, saved raw file path, and asset links

## Storage Root

UIAP uses one default artifact storage root: the project root `storage` directory.

Default local paths:

- `storage/raw`
- `storage/normalized`
- `storage/outputs`
- `storage/screenshots`
- `storage/runs`
- `storage/config`

The backend also exposes the active absolute path through:

```powershell
Invoke-RestMethod http://localhost:8100/health
Invoke-RestMethod http://localhost:8100/api/storage/policy
```

Set `STORAGE_ROOT` only when you need to override the default. Relative values are resolved from the project root, not from `backend`.

Docker mode mounts `./storage` to `/app/storage`, which keeps the same logical storage root inside the container.

Migration note: older local runs may have files under `backend/storage`. UIAP no longer writes new artifacts there by default. Move any old files you still need from `backend/storage` to project root `storage` manually.

## 中文说明

UIAP 是一个独立的信息采集平台。外部系统通过 Product API 请求业务能力，例如采集 AI 新闻、研究公司、抓取 URL 或获取金融数据。UIAP 负责选择真实 Provider、执行工作流、标准化结果、保留引用、临时存储并导出文件。
