# UIAP V2 Product API

## Product Boundary

External systems should call Product API only.

They should not call provider setup APIs directly.

They should not choose low-level providers as the main integration contract.

They should submit intents and receive normalized results plus exports and decision trace.

## Primary Product Endpoints

### Submit task

`POST /api/tasks/submit`

Purpose:

- submit a business-level acquisition intent

Example request:

```json
{
  "intent": "collect_ai_news",
  "target": "AI agent infrastructure",
  "decision_policy": "balanced",
  "preferred_data_sources": ["tavily"],
  "excluded_data_sources": [],
  "constraints": {
    "min_reliability_level": "B",
    "max_cost_per_run": 1.0,
    "allow_paid_sources": true,
    "allow_browser_automation": false
  },
  "output_formats": ["json", "html"]
}
```

### List tasks

`GET /api/tasks`

Purpose:

- list in-memory task records for current backend process lifetime

### Get task

`GET /api/tasks/{task_id}`

Purpose:

- retrieve task status, message, decision trace, errors, and result metadata

### Get task result

`GET /api/tasks/{task_id}/result`

Purpose:

- retrieve acquisition result payload for a completed task

### Low-level acquire

`POST /api/acquire`

Purpose:

- execute a single acquisition request directly against compatible providers
- return normalized items, outputs, errors, and `execution_trace`
- remain a Developer Advanced API rather than the recommended external product contract

## Request Shape

Current `TaskSubmitRequest` supports:

- `intent`
- `target`
- `limit`
- `decision_policy`
- `keywords`
- `category`
- `scope`
- `urls`
- `platforms`
- `preferred_data_sources`
- `excluded_data_sources`
- `constraints`
- `output_formats`
- `browser_authorization`
- `advanced_overrides`

## Response Shape

Current `TaskRecord` contains:

- `task_id`
- `intent`
- `target`
- `status`
- `message`
- `request`
- `run_id`
- `result`
- `decision_trace`
- `errors`
- `created_at`
- `updated_at`

The nested acquisition result contains:

- `run_id`
- `provider_id`
- `task_type`
- `status`
- `items`
- `outputs`
- `errors`
- `execution_trace`
- `created_at`

## Important Status Meanings

- `completed`: result items and outputs were produced
- `setup_required`: all compatible execution paths require missing setup or configuration
- `failed`: compatible providers were attempted but did not produce results
- `error_unknown`: unexpected runtime failure occurred; inspect diagnostics and `execution_trace`

## Product Result Guarantees

When execution succeeds, callers should expect:

- normalized `items`
- `outputs`
- output artifact metadata with `output_id`, `format`, `title`, `file_path`, and `created_at`
- source URLs
- citations
- provider id
- retrieval timestamps
- decision trace
- acquisition `execution_trace`

When setup is missing, callers should expect:

- no fake data
- a clear actionable provider message
- skipped-provider and failed-provider diagnostics in `execution_trace`

## Related Public Read APIs

These endpoints are useful to product-side operators, but are secondary to the main Product API contract:

- `GET /api/runs`
- `GET /api/runs/{run_id}`
- `GET /api/runs/{run_id}/items`
- `GET /api/outputs`
- `GET /api/outputs/{output_id}`

## Developer APIs

The following APIs are developer/console oriented, not the main external integration contract:

### Low-level execution

- `POST /api/acquire`

### Provider setup and testing

- `GET /api/providers`
- `GET /api/providers/health`
- `POST /api/providers`
- `PUT /api/providers/{provider_id}`
- `DELETE /api/providers/{provider_id}`
- `POST /api/providers/{provider_id}/test`
- `POST /api/providers/{provider_id}/validate`
- `POST /api/providers/{provider_id}/api-key`
- `POST /api/providers/{provider_id}/contact-email`
- `POST /api/providers/{provider_id}/install`
- `GET /api/provider-install-jobs/{job_id}`

### Decision policy and diagnostics

- `GET /api/decision/policies`
- `GET /api/decision/policies/{policy_id}`
- `POST /api/decision/policies`
- `PUT /api/decision/policies/{policy_id}`
- `DELETE /api/decision/policies/{policy_id}`
- `GET /api/decision/default`
- `PUT /api/decision/default/{policy_id}`
- `POST /api/decision/explain`
- `POST /api/decision/simulate`

### Source, routing, quota, storage, browser policy

- `/api/sources/*`
- `/api/routing`
- `/api/quota/*`
- `/api/storage/*`
- `/api/browser/policies`

### Developer testing only

- `POST /api/developer/testing/fake-providers/acquire`

## API Design Rules Going Forward

- Product API remains intent-based.
- External systems do not bind to provider-specific endpoints.
- Provider setup remains a developer/operator concern.
- Result schema should remain normalized and citation-preserving.
- Fake mode must never leak into Product API responses.
