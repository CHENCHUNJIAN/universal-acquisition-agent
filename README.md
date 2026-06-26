# Universal Acquisition Agent

Reusable acquisition agent and provider orchestration platform for search, crawling, API fetches, browser tasks, normalization, storage, citation, and export.

## What Is Included

- FastAPI backend on port `8100`
- Next.js control console on port `3100`
- Provider registry with built-in fake-mode providers
- Custom API and open-source tool provider registration
- Routing defaults and fallback priority
- Normalized acquisition items with source links, file paths, citations, and `retrieved_at`
- JSON, Markdown, and HTML exporters
- Prepared exporter interfaces for DOCX, PPTX, PDF, CSV, and XLSX
- Windows PowerShell scripts with UTF-8 output
- Docker Compose runtime

## Provider List

Built-in providers:

- Tavily
- SerpAPI
- NewsAPI
- Alpha Vantage
- SEC EDGAR
- Scrapy
- Scrapling
- Crawl4AI
- Firecrawl
- Browser Use
- Playwright
- Custom API Provider
- Custom Search Provider
- YouTube Provider
- Podcast Provider

All built-ins default to `fake_mode=true` so the platform runs without paid keys or heavy crawler dependencies.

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

## Docker Mode

```powershell
docker compose up --build
```

Verify:

```powershell
Invoke-RestMethod http://localhost:8100/health
Invoke-RestMethod http://localhost:8100/api/providers
```

## Example API Requests

Keyword search:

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

URL crawl:

```powershell
Invoke-RestMethod http://localhost:8100/api/acquire -Method Post -ContentType 'application/json' -Body '{
  "task_type": "adaptive_crawl",
  "urls": ["https://example.com/report"],
  "max_depth": 2,
  "render_javascript": true,
  "save_raw": true,
  "save_html": true,
  "save_markdown": true,
  "preferred_providers": ["scrapling", "firecrawl"],
  "output_formats": ["json", "html"]
}'
```

Add a custom API provider:

```powershell
Invoke-RestMethod http://localhost:8100/api/providers -Method Post -ContentType 'application/json' -Body '{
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
  "fake_mode": true
}'
```

Add an open-source tool provider:

```json
{
  "provider_id": "scrapy_custom",
  "name": "Scrapy Custom",
  "provider_type": "open_source_tool",
  "execution_type": "python_module",
  "install_command": "pip install scrapy",
  "run_command": "python -m app.acquisition.providers.crawl.scrapy_runner",
  "supported_task_types": ["structured_large_crawl", "web_crawl"],
  "enabled": true,
  "fake_mode": true
}
```

## Export Output Examples

Generated files are written under `storage/outputs`:

- `json_*.json`: full run payload with items and citations
- `markdown_*.md`: report-friendly source list with clickable links
- `html_*.html`: source cards with original URL, retrieved time, provider, saved raw file path, and asset links

## 中文说明

本项目是一个独立的采集编排层，不直接把业务系统绑定到 Scrapy、Tavily、NewsAPI、Firecrawl 等具体工具。外部系统应该通过 HTTP API 或未来 SDK 调用本项目，由本项目负责 provider 选择、回退、归一化、存储、引用和导出。
