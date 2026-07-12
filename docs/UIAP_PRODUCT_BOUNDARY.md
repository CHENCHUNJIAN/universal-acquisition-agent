# UIAP Product Boundary

UIAP provides unified, extensible, real information acquisition capability.

UIAP handles connecting to data sources, fetching data, normalizing results, preserving source URLs and citations, temporarily storing artifacts, returning API results, and exporting downloadable files.

UIAP does not own long-term business databases, vector databases, enterprise knowledge governance, report-writing business logic, or permanent data warehouses. External systems should persist returned data in their own systems when needed.

UIAP is capability-oriented, not provider-oriented.

External systems request business capabilities, such as collect AI news or research a company. UIAP is responsible for selecting and managing the underlying providers, connectors, workflow vocabulary, outputs, source reliability, and cost control.

Current V2 execution is intentionally scoped to simple single acquisition tasks. UIAP does not yet orchestrate multi-step business workflows.
