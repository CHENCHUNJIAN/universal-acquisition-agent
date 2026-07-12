# UIAP V2 Storage and Output

## Storage Philosophy

UIAP storage is temporary operational storage.

It exists to:

- keep raw provider artifacts
- keep normalized item files
- keep exported outputs
- keep run records
- keep operator configuration

It does not exist to become the long-term business database.

External systems should persist the results they need in their own databases.

## Default Storage Root

Current default storage root:

- project root `storage/`

Expected local directories:

```text
storage/
  raw/
  normalized/
  outputs/
  screenshots/
  runs/
  config/
```

## Folder Meanings

### `storage/raw`

- raw JSON representation of acquired items
- closest durable snapshot of provider-returned content after normalization input is formed

### `storage/normalized`

- normalized Markdown and HTML item files
- readable per-item artifacts

### `storage/outputs`

- exported run-level artifacts
- JSON, Markdown, HTML
- additional exporters exist in code for `docx`, `pptx`, `pdf`, `csv`, and `xlsx`, but JSON/Markdown/HTML are the current product-default formats
- paired `.record.json` metadata files

### `storage/screenshots`

- reserved for browser or render artifacts
- currently lightly used

### `storage/runs`

- per-run JSON records
- includes request metadata, items, outputs, status, errors, and `execution_trace`

### `storage/config`

- providers
- routing
- decision policies
- default decision policy
- browser policy
- storage policy
- provider validation state

## Artifact Lifecycle

```mermaid
flowchart LR
    A["Provider Result"] --> B["AcquisitionItem"]
    B --> C["storage/raw"]
    B --> D["storage/normalized"]
    B --> E["Run Record"]
    E --> F["Export Service"]
    F --> G["storage/outputs"]
    G --> H["External Download or API Retrieval"]
```

## Run and Output Metadata

Outputs are enriched with:

- `run_id`
- `task_id`
- `intent`
- `target`
- `provider_id`
- `created_at`
- `run_created_at`
- `task_created_at`
- `task_updated_at`
- `retrieved_at_start`
- `retrieved_at_end`

This makes UI outputs easier to inspect without opening raw files directly.

## Output and Trace Shape

Current successful task runs can produce:

- JSON output artifact
- Markdown output artifact
- HTML output artifact
- output record metadata stored beside each artifact
- `execution_trace` on acquisition results and run records

`execution_trace` records provider attempts and skipped providers with:

- `provider_id`
- `status`
- `reason`
- `error`
- `diagnostics`

## Storage Root Configuration

`STORAGE_ROOT` can override the default.

Rules:

- relative paths resolve from project root
- default is project root `storage`
- Docker uses `/app/storage` with host mount `./storage:/app/storage`

## Retention

Storage policy is configurable through:

- `GET /api/storage/policy`
- `PUT /api/storage/policy`
- `POST /api/storage/cleanup`

Retention modes include:

- `keep_1_day`
- `keep_7_days`
- `keep_30_days`
- `keep_forever_manual`
- `delete_after_download`

## Migration Note

Older versions wrote artifacts under `backend/storage`.

New baseline behavior writes to project root `storage`.

Old files can be moved manually if still needed.

## Guidance for External Systems

Recommended integration pattern:

1. Submit a Product API task.
2. Read normalized result items and outputs.
3. Persist business-relevant records into the caller's own database.
4. Treat UIAP storage as temporary operational evidence, not as the business source of truth.
