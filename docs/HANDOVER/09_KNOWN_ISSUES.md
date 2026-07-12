# UIAP V2 Known Issues

## Critical

### None confirmed as release-blocking for the baseline snapshot

The current baseline is intentionally pre-freeze and incomplete, but no single verified issue currently prevents all product usage.

## High

### 1. Capability graph intent is ahead of runtime implementation

- Priority: High
- Symptom: workflow templates describe multi-step capability chains, but runtime usually executes one selected provider path at a time
- Root cause: Decision Engine currently returns provider-ranked decisions rather than a full capability-step execution plan
- Current verification: Product API does execute the selected provider chain and fallback plan, but this is still provider-linear rather than capability-graph execution
- Current mitigation: Capability Runtime V1 adds one disabled-by-default sequential `company_research` runtime for `research_ai_company`; it is not a graph or planner

### 2. Several providers are visible but not truly executable

- Priority: High
- Affected examples: Scrapy, Browser Use, SerpAPI, media providers, and dependency-gated Scrapling
- Root cause: connector registry entries and lifecycle surfaces exist before every provider has complete setup and execution coverage
- Current mitigation: Provider Readiness Gate prevents these providers from becoming Product API selected/fallback candidates unless they are `READY`, task-compatible, non-fake, and backed by a real execute/acquire implementation. They remain visible and configurable in Developer UI.

### 3. Frontend Chinese text mojibake

- Priority: High
- Affected files include: home and layout surfaces
- Root cause: prior encoding corruption in frontend source text

### 4. Task state is not durable

- Priority: High
- Symptom: `/api/tasks` data disappears after backend restart
- Root cause: `WorkflowEngine` keeps task records in an in-memory dictionary only

## Medium

### 5. SEC EDGAR is not part of simple company web-search workflow

- Priority: Medium
- Symptom: with Capability Runtime disabled, `research_ai_company` remains a single `web_search` acquisition
- Root cause: UIAP currently does not orchestrate multi-step business workflows
- Current mitigation: when `UIAP_CAPABILITY_RUNTIME_ENABLED=true`, `research_ai_company` runs `company_research` with `official_filing` through SEC EDGAR

### 6. External provider networks can still time out

- Priority: Medium
- Symptom: real provider validation or execution can still time out depending on active network environment
- Root cause: external network reachability, not provider metadata alone
- Current note: Firecrawl now has real validation and scoped single URL scrape execution, but live success still depends on `FIRECRAWL_API_KEY`, quota, and network availability

### 7. Provider install jobs are not restart-safe

- Priority: Medium
- Symptom: install progress is visible live, but job state is held in memory
- Root cause: install job records are not persisted

### 8. Secret storage is local-file based

- Priority: Medium
- Symptom: API keys and SEC EDGAR contact email are saved into project `.env`
- Root cause: baseline uses local developer convenience storage instead of a secret vault abstraction

### 9. Quota model is richer than live enforcement

- Priority: Medium
- Symptom: quota and cost UI/API exist, but not every provider updates or enforces them consistently
- Root cause: provider execution completeness is ahead of quota accounting completeness

## Low

### 10. No advanced pagination/search in operator UI

- Priority: Low
- Root cause: UI is functional baseline rather than polished operator workspace

### 11. Source catalog still shows non-product-ready providers

- Priority: Low
- Root cause: source catalog and provider dashboard intentionally show setup/configuration surfaces, not only executable Product API providers
- Current mitigation: Product API and Decision Engine use the Provider Readiness Gate; traces expose skipped/setup-required provider diagnostics and fallback decisions

### 12. Mixed English/Chinese surface language

- Priority: Low
- Root cause: incremental UI delivery without full localization pass
