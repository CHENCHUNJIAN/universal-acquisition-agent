# Capability Runtime V1

## Stage Goal

Capability Runtime V1 adds a lightweight runtime layer between Workflow Engine and Connector Runtime.

This stage intentionally does not add:

- Multi-Agent
- DAG execution
- planner
- capability graph
- Workflow Engine rewrite
- Provider Contract changes
- `/api/acquire` changes
- Product API request/response main-structure changes

## Feature Flag

The runtime is disabled by default:

```text
UIAP_CAPABILITY_RUNTIME_ENABLED=false
```

When disabled, `research_ai_company` keeps the previous single-provider `web_search` path.

When enabled, only this Product API intent is routed through Capability Runtime:

```text
intent=research_ai_company
```

## V1 Capability

Runtime capability:

```text
company_research
```

Sequential steps:

| Capability | Task type | Preferred provider | Required |
| --- | --- | --- | --- |
| `search` | `web_search` | `tavily` | yes |
| `official_filing` | `company_filings` | `sec_edgar` | yes |
| `financial_snapshot` | `financial_data` | `alpha_vantage` | yes |
| `crawl_url` | `web_crawl` | `crawl4ai` | optional |

`crawl_url` runs only when URLs are provided. If it fails, the overall `company_research` response can still complete when required capabilities produced items.

## Runtime Behavior

Each capability still uses the existing Decision Engine and Connector Runtime:

1. Capability Runtime selects a fixed V1 capability step.
2. Decision Engine scores providers for the capability task type.
3. Acquisition Service executes the selected provider/fallback chain.
4. Existing normalization, deduplication, storage, and export behavior are reused.
5. Capability Runtime merges successful items into a combined Product API result.

The merged Product API result keeps the existing `AcquisitionResponse` shape.

## Trace Additions

`execution_trace` is extended with optional, backward-compatible fields:

- `capability_id`
- `capability_status`
- `capability_items_count`
- `capability_required`
- `capability_error`

Existing decision/execution trace fields remain available.

## Failure Semantics

V1 keeps compatibility conservative:

- required capability failures are recorded clearly in `execution_trace`
- a successful required capability can still allow the combined task to complete
- optional `crawl_url` failure does not fail `company_research`
- if no capability returns items, the combined result falls back to setup/failure status from trace diagnostics

## Tests

Covered in `backend/app/tests/test_decision_execution_verification.py`:

- default flag off keeps `research_ai_company` on the old `web_search` path
- flag on routes `research_ai_company` through `company_research`
- `search`, `official_filing`, and `financial_snapshot` execute sequentially
- optional `crawl_url` failure does not fail the overall task
- trace entries include capability metadata

Current backend verification:

```text
71 passed
```

## Manual Verification

Windows helper script:

```powershell
.\scripts\windows\verify_capability_runtime.ps1
```

What the script does:

1. Temporarily sets `UIAP_CAPABILITY_RUNTIME_ENABLED=true` for the script process.
2. Starts backend on `http://localhost:8100` if it is not already reachable.
3. Submits:

```json
{
  "intent": "research_ai_company",
  "target": "Microsoft",
  "output_formats": ["json", "markdown", "html"]
}
```

4. Reads `/api/tasks/{task_id}`.
5. Reads `/api/tasks/{task_id}/result`.
6. Prints task status, result provider, selected providers from `decision_trace`, capability rows from `execution_trace`, and output file paths.

If backend is already running, the script cannot change that process environment. If the script reports no `capability_id` entries in `execution_trace`, stop the existing backend and rerun the script so it can start backend with `UIAP_CAPABILITY_RUNTIME_ENABLED=true`.

`setup_required` is acceptable for manual runtime verification when local provider credentials or validation state are missing, as long as `execution_trace` contains capability rows such as `search`, `official_filing`, and `financial_snapshot`.
