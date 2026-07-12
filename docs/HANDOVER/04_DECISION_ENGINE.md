# UIAP V2 Decision Engine

## Purpose

The Decision Engine is responsible for selecting how UIAP should satisfy a business intent.

In architectural terms, it should be capability-led:

- intent asks for a capability
- workflow defines capability steps
- providers are runtime candidates for each capability

In current code, this direction is partially realized. The engine already filters by intent and capability/task-type fit, but the returned ranking is still a provider ranking rather than a full capability graph execution plan.

## Primary Files

- `backend/app/acquisition/decision/schemas.py`
- `backend/app/acquisition/decision/scoring.py`
- `backend/app/acquisition/decision/policy.py`
- `backend/app/acquisition/decision/engine.py`
- `backend/app/acquisition/decision/explain.py`

## Current Flow

```mermaid
flowchart LR
    A["TaskSubmitRequest"] --> B["Load Policy"]
    B --> C["Apply Preferred / Excluded Sources"]
    C --> D["Apply Constraints"]
    D --> E["Find Compatible Providers"]
    E --> F["Apply Product Readiness Gate"]
    F --> G["Score Ready Candidates"]
    G --> H["Select Top Candidate"]
    H --> I["Build Fallback Plan"]
    I --> J["Return DecisionTrace"]
```

## Scoring Factors

Current default scoring factors:

- `intent_match`
- `capability_match`
- `source_reliability`
- `freshness`
- `provider_health`
- `quota_available`
- `cost`
- `latency`
- `user_preference`
- `authorization_status`

## Default Weights

Current defaults from `decision/schemas.py`:

| Factor | Weight |
| --- | ---: |
| intent_match | 25 |
| capability_match | 20 |
| source_reliability | 15 |
| freshness | 10 |
| provider_health | 10 |
| quota_available | 8 |
| cost | 5 |
| latency | 5 |
| user_preference | 2 |
| authorization_status | 0 |

The score is normalized to a 0-100 scale.

## Request Controls

Product task requests can influence the Decision Engine with:

- `decision_policy`
- `preferred_data_sources`
- `excluded_data_sources`
- `constraints.min_reliability_level`
- `constraints.max_cost_per_run`
- `constraints.max_latency_ms`
- `constraints.allow_paid_sources`
- `constraints.allow_browser_automation`

Preferred sources are treated as ranking hints only when they are compatible with the selected task type and pass the Product readiness gate. Excluded sources are removed from the candidate set before readiness scoring. Incompatible or non-ready preferred sources produce warnings instead of being forced into fallback execution.

## Product Readiness Gate

Provider visibility is not the same as Product API executability.

A provider can appear in registry, routing, source catalog, and the provider dashboard while still being excluded from Product API selection. The Decision Engine only scores providers as executable candidates when they pass the readiness gate:

- `lifecycle_state == READY`
- provider supports the requested `task_type`
- provider is not fake or developer-only
- provider has a real execute/acquire implementation
- provider is not in setup states such as `API_KEY_REQUIRED`, `CONFIGURATION_REQUIRED`, `NOT_INSTALLED`, `AUTHENTICATION_FAILED`, or `HEALTH_CHECK_FAILED`

Providers that fail this gate are not selected and are not placed in fallback plans. They can still appear in warnings and execution traces as skipped/setup-required diagnostics.

## Built-In Policies

### `balanced`

- default policy
- balanced across reliability, health, freshness, cost, and latency

### `reliability_first`

- increases reliability and provider health weight
- requires minimum reliability level `B`

### `cost_first`

- prioritizes free or low-cost sources
- disables paid sources

### `speed_first`

- prioritizes latency and healthy sources
- caps allowed latency

### `deep_research`

- favors richer source mix
- broader fallback tolerance
- paid sources allowed

### `official_sources_only`

- strongly favors regulator-grade or official sources
- minimum reliability `A`
- browser automation not allowed

## Workflow Relationship

The Decision Engine does not exist alone. It feeds the workflow layer.

Today the relationship is:

1. Workflow template is chosen by intent.
2. Decision Engine evaluates Product-ready candidate providers for the resulting task type.
3. A preferred provider chain and fallback plan are produced.
4. Acquisition Service executes the selected connector.

Architectural target:

1. Workflow template defines capability steps.
2. Decision Engine scores candidates per capability step.
3. Connector Runtime executes a capability chain, not only a single selected provider.

## Fallback Behavior

Current fallback behavior:

- one top candidate is selected
- remaining ranked candidates become fallback plan
- acquisition service tries selected provider first, then configured fallbacks when appropriate
- non-ready providers are skipped before execution and recorded with `skipped_provider_id` / `skip_reason`

This is useful, but still provider-linear rather than workflow-step-aware.

## Decision Trace

Every Product API task result should carry a decision trace.

Current shape:

```json
{
  "selected_policy": "balanced",
  "intent": "collect_ai_news",
  "selected_workflow": "collect_ai_news",
  "candidate_sources": [
    {
      "provider_id": "newsapi",
      "name": "NewsAPI",
      "score": 92.0,
      "selected": true,
      "reasons": ["high intent match", "configured and healthy"],
      "factor_scores": {
        "intent_match": 100.0,
        "capability_match": 100.0
      },
      "warnings": []
    }
  ],
  "fallback_plan": ["tavily"],
  "warnings": []
}
```

## Current Strengths

- policy CRUD is implemented
- default policy can be changed
- explain and simulate APIs are implemented
- provider ranking is understandable and traceable
- preferred/excluded source hints already work
- readiness gate prevents non-executable providers from being selected for Product API execution

## Current Gaps

- engine returns provider ranking, not capability graph decisions
- one provider is selected, not a multi-step chain
- workflow templates are defined, but execution does not yet fully walk all steps
- policy scope is present but lightly used
- quota tracking is modeled more strongly than it is actually enforced in live providers

## Recommendation for the Next Conversation

Move the engine from:

- "which provider wins for this task"

to:

- "which provider should fulfill each capability step in this workflow"

That is the single most important architecture refinement still outstanding in V2.
