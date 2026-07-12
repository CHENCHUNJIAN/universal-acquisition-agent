# UIAP Architecture

Universal Information Acquisition Platform is organized into six layers:

1. Product API
2. Workflow Engine
3. Decision Engine
4. Connector Layer
5. Provider Layer
6. Infrastructure

The current baseline keeps the acquisition service as the provider execution core and adds a Product API, workflow templates, and Decision Engine above it. Public users call intent-based APIs. Developer APIs remain available for provider-level testing and routing.

Current execution is provider-chain based for a single acquisition task. It is not yet a multi-step business workflow executor.

Infrastructure includes configuration, logging, SSRF guard, temporary storage, export, health checks, normalization, citation, retention cleanup, and quota checks.
