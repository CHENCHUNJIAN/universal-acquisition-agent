# UIAP Source Catalog

The Source Catalog lists data sources derived from the provider registry.

APIs:

```text
GET  /api/sources
GET  /api/sources/{source_id}
POST /api/sources/{source_id}/configure
POST /api/sources/{source_id}/test
```

Each source exposes category, provider type, connector type, authentication type, configuration status, provider lifecycle state, health status, documentation URL, enabled status, supported intents, and supported capabilities.
