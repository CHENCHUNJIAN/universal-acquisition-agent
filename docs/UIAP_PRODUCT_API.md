# UIAP Product API

The Product API is intent-based:

```text
POST /api/tasks/submit
GET  /api/tasks
GET  /api/tasks/{task_id}
GET  /api/tasks/{task_id}/result
POST /api/acquire
```

Example:

```json
{
  "intent": "collect_ai_news",
  "target": "AI agent infrastructure",
  "keywords": [],
  "scope": {
    "language": "zh",
    "limit": 10
  },
  "urls": [],
  "output_formats": ["json", "markdown", "html"]
}
```

`/api/acquire` remains available as a Developer Advanced API for low-level provider testing and routing. It returns normalized items, outputs, errors, and `execution_trace`.

Product task results include a Decision Trace. Acquisition results include an Execution Trace.

Supported product-default output artifacts are JSON, Markdown, and HTML.
