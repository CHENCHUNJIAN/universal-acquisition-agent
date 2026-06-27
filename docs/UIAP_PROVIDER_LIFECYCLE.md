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
READY
```

If a provider is not `READY`, public APIs return setup guidance and do not silently generate fake acquisition data.

Fake providers are only available under Developer Testing.
