# UIAP Cost And Quota

Provider quota configuration supports:

```json
{
  "quota": {
    "daily_limit": null,
    "monthly_limit": null,
    "cost_per_request": null,
    "currency": "USD"
  }
}
```

APIs:

```text
GET /api/quota
GET /api/quota/{provider_id}
```

If a provider is over quota, UIAP does not call it. The acquisition service records a warning and tries fallback providers when fallback is enabled.
