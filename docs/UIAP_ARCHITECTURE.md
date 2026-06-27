# UIAP Architecture

Universal Information Acquisition Platform is organized into six layers:

1. Product API
2. Workflow Engine
3. Capability Engine
4. Connector Layer
5. Provider Layer
6. Infrastructure

The current baseline keeps the existing acquisition service as the provider execution core and adds a Product API and workflow templates above it. Public users call intent-based APIs. Developer APIs remain available for provider-level testing and routing.

Infrastructure includes configuration, logging, SSRF guard, temporary storage, export, health checks, normalization, citation, retention cleanup, and quota checks.
