from app.acquisition.decision.policy import policy_store
from app.acquisition.decision.schemas import DecisionExplainRequest, DecisionPolicy, DecisionTrace
from app.acquisition.decision.scoring import passes_policy_filters, score_provider
from app.acquisition.registry import registry
from app.acquisition.schemas import DecisionConstraints, ProviderConfig, TaskSubmitRequest
from app.acquisition.workflows.intent_router import task_type_for_intent
from app.acquisition.workflows.templates import get_workflow_template


class DecisionEngine:
    def decide_for_task(self, request: TaskSubmitRequest) -> DecisionTrace:
        policy = self._policy_for_task(request)
        preferred = [*policy.preferred_sources, *request.preferred_data_sources]
        excluded = [*policy.excluded_sources, *request.excluded_data_sources]
        policy.excluded_sources = excluded
        policy = self._apply_constraints(policy, request.constraints)
        return self.evaluate(request.intent, policy, preferred)

    def explain(self, request: DecisionExplainRequest) -> DecisionTrace:
        policy = policy_store.get(request.decision_policy)
        policy.excluded_sources = [*policy.excluded_sources, *request.excluded_data_sources]
        policy.preferred_sources = [*policy.preferred_sources, *request.preferred_data_sources]
        policy = self._apply_constraints_dict(policy, request.constraints)
        return self.evaluate(request.intent, policy, policy.preferred_sources)

    def evaluate(self, intent: str, policy: DecisionPolicy, preferred_sources: list[str]) -> DecisionTrace:
        task_type = task_type_for_intent(intent) or "web_search"
        template = get_workflow_template(intent)
        workflow_id = template.template_id if template else f"{intent}_default"
        candidates: list[ProviderConfig] = []
        warnings: list[str] = []
        for raw in registry.list_providers(masked=False):
            provider = registry.get_provider(raw["provider_id"])
            if not provider.enabled:
                continue
            if not self._candidate_matches(provider, intent, task_type):
                continue
            passes, filter_warnings = passes_policy_filters(provider, policy)
            if not passes:
                warnings.extend(f"{provider.provider_id}: {warning}" for warning in filter_warnings)
                continue
            candidates.append(provider)
        decisions = [score_provider(provider, intent, task_type, policy, preferred_sources) for provider in candidates]
        decisions.sort(key=lambda item: item.score, reverse=True)
        selected_ids = self._selected_provider_ids(decisions, policy)
        for decision in decisions:
            decision.selected = decision.provider_id in selected_ids
        fallback_plan = [item.provider_id for item in decisions if not item.selected][:5] if policy.fallback_enabled else []
        return DecisionTrace(
            selected_policy=policy.policy_id,
            intent=intent,
            selected_workflow=workflow_id,
            candidate_sources=decisions,
            fallback_plan=fallback_plan,
            warnings=warnings,
        )

    def _policy_for_task(self, request: TaskSubmitRequest) -> DecisionPolicy:
        return policy_store.get(request.decision_policy)

    def _apply_constraints(self, policy: DecisionPolicy, constraints: DecisionConstraints) -> DecisionPolicy:
        return self._apply_constraints_dict(policy.model_copy(deep=True), constraints.model_dump(exclude_none=True))

    def _apply_constraints_dict(self, policy: DecisionPolicy, constraints: dict) -> DecisionPolicy:
        policy = policy.model_copy(deep=True)
        for key in ("min_reliability_level", "max_cost_per_run", "max_latency_ms", "allow_paid_sources", "allow_browser_automation"):
            if key in constraints and constraints[key] is not None:
                setattr(policy, key, constraints[key])
        return policy

    def _candidate_matches(self, provider: ProviderConfig, intent: str, task_type: str) -> bool:
        if intent in provider.supported_intents or intent in provider.metadata.get("supported_intents", []):
            return True
        capabilities = provider.supported_capabilities or provider.supported_task_types
        return task_type in provider.supported_task_types or task_type in capabilities

    def _selected_provider_ids(self, decisions, policy: DecisionPolicy) -> list[str]:
        if not decisions:
            return []
        return [decisions[0].provider_id]


decision_engine = DecisionEngine()
