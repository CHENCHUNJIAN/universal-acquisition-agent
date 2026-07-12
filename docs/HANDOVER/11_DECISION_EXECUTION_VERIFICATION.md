# Decision Execution Verification

## Stage Goal

This stage verifies that existing Decision Engine output is not only explanatory ranking, but is actually used by the Product API execution path.

Verified path:

```text
POST /api/tasks/submit
-> Workflow Engine
-> Decision Engine
-> selected provider / fallback_plan
-> Acquisition Service
-> Connector Registry
-> connector.execute()
-> normalized items
-> outputs
-> execution_trace
```

No new provider, capability runtime, capability graph, multi-agent layer, or workflow rewrite was added.

## Covered Tests

New backend tests in `backend/app/tests/test_decision_execution_verification.py` cover:

- `preferred_data_sources=["tavily"]` influences scoring and reaches actual Product API execution.
- `excluded_data_sources=["newsapi"]` prevents NewsAPI selection and execution, with a skipped trace entry.
- `balanced`, `speed_first`, and `reliability_first` select the requested policy and produce policy-dependent scores/order.
- setup-required providers can appear in candidate diagnostics, but are not executed and can fall back to READY providers.
- selected provider failure falls through to a successful fallback provider while preserving original decision trace.
- developer fake providers remain isolated to `/api/developer/testing/fake-providers/acquire` and do not enter Product API results.

The legacy Product API no-fake-data test was also isolated from local `.env`, provider validation state, and persisted provider config so it does not call real networks during this assertion.

## Current Finding

The Decision Engine does influence Product API execution today.

The Workflow Engine builds an acquisition preferred provider chain from:

1. selected candidate providers from `decision_trace.candidate_sources`
2. `decision_trace.fallback_plan`

The Acquisition Service then routes that chain through the Connector Registry and attempts the resolved connector providers in order.

## Ranking Hints

The current engine still returns a provider ranking, not a full capability-step execution plan.

These remain ranking hints rather than hard execution guarantees:

- preferred sources increase `user_preference` score only when compatible with the task type
- policy weights influence score/order, but do not force a provider if another policy factor wins
- setup-required providers can score highly, but execution skips them unless they are READY

Excluded sources are stronger than ranking hints: they are removed from candidate execution and marked skipped in `execution_trace`.

## Fallback Behavior

Fallback is provider-linear:

- selected provider is attempted first when executable
- setup-required selected providers are recorded and skipped
- failed selected providers are recorded with error diagnostics
- fallback providers are attempted in order
- successful fallback becomes `result.provider_id`
- `decision_trace` keeps the original selected provider and fallback plan

`execution_trace` now includes compatible optional fields such as `decision_policy`, `selected_provider_id`, `attempted_provider_id`, `skipped_provider_id`, `skip_reason`, `fallback_from`, `fallback_to`, `provider_lifecycle_state`, and `capability_or_task_type`.

## Setup-Required Behavior

Providers in states such as `API_KEY_REQUIRED`, `CONFIGURATION_REQUIRED`, `INSTALLED`, `NOT_INSTALLED`, or expired validation are not treated as executable Product API paths.

They can still appear in candidate explanations or trace diagnostics, but execution records `setup_required` and either:

- falls back to the next available provider, or
- returns Product API status `setup_required` when no provider can execute.

## Fake Mode Isolation

Fake provider execution remains developer-only.

Allowed:

- `POST /api/developer/testing/fake-providers/acquire`

Not allowed:

- Product API decision candidates
- Product API Connector Registry routes
- Product API result items or `provider_id`

The Product API fake isolation test verifies fake data does not leak into `/api/tasks/submit`.
