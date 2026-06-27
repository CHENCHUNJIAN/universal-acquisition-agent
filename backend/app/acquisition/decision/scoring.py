from app.acquisition.decision.schemas import CandidateDecision, DecisionPolicy
from app.acquisition.schemas import ProviderConfig


RELIABILITY_SCORE = {"A": 1.0, "B": 0.85, "C": 0.6, "D": 0.3}
RELIABILITY_ORDER = {"A": 4, "B": 3, "C": 2, "D": 1}


def score_provider(
    provider: ProviderConfig,
    intent: str,
    task_type: str,
    policy: DecisionPolicy,
    preferred_sources: list[str],
) -> CandidateDecision:
    weights = policy.weights
    total_weight = sum(max(value, 0) for value in weights.values()) or 1
    factor_scores = {
        "intent_match": _intent_match(provider, intent),
        "capability_match": _capability_match(provider, task_type),
        "source_reliability": RELIABILITY_SCORE.get(provider.reliability_level, 0.6),
        "freshness": _freshness(provider),
        "provider_health": _provider_health(provider),
        "quota_available": _quota_available(provider),
        "cost": _cost(provider, policy),
        "latency": _latency(provider, policy),
        "user_preference": 1.0 if provider.provider_id in preferred_sources else 0.0,
        "authorization_status": _authorization_status(provider, policy),
    }
    weighted = sum(factor_scores.get(key, 0) * max(weight, 0) for key, weight in weights.items())
    score = round((weighted / total_weight) * 100, 2)
    reasons = _reasons(provider, factor_scores, preferred_sources)
    warnings = _warnings(provider, policy)
    return CandidateDecision(
        provider_id=provider.provider_id,
        name=provider.name,
        score=score,
        reasons=reasons,
        factor_scores={key: round(value * 100, 2) for key, value in factor_scores.items()},
        warnings=warnings,
    )


def passes_policy_filters(provider: ProviderConfig, policy: DecisionPolicy) -> tuple[bool, list[str]]:
    warnings: list[str] = []
    if provider.provider_id in policy.excluded_sources:
        return False, ["excluded by policy"]
    if RELIABILITY_ORDER.get(provider.reliability_level, 1) < RELIABILITY_ORDER.get(policy.min_reliability_level, 1):
        return False, [f"reliability below {policy.min_reliability_level}"]
    estimated_cost = _estimated_cost(provider)
    if policy.max_cost_per_run is not None and estimated_cost > policy.max_cost_per_run:
        return False, ["estimated cost exceeds policy limit"]
    if not policy.allow_paid_sources and estimated_cost > 0:
        return False, ["paid sources are disabled"]
    latency = _estimated_latency(provider)
    if policy.max_latency_ms is not None and latency > policy.max_latency_ms:
        return False, ["latency exceeds policy limit"]
    if provider.provider_type == "browser" and not policy.allow_browser_automation:
        return False, ["browser automation is disabled"]
    return True, warnings


def _intent_match(provider: ProviderConfig, intent: str) -> float:
    if intent in provider.supported_intents:
        return 1.0
    metadata_intents = provider.metadata.get("supported_intents", [])
    if intent in metadata_intents:
        return 1.0
    if not provider.supported_intents and not metadata_intents:
        return 0.55
    return 0.1


def _capability_match(provider: ProviderConfig, task_type: str) -> float:
    capabilities = provider.supported_capabilities or provider.supported_task_types
    if task_type in provider.supported_task_types or task_type in capabilities:
        return 1.0
    return 0.2


def _freshness(provider: ProviderConfig) -> float:
    source_type = provider.provider_type
    if source_type in {"search_api", "data_api", "crawl_api"}:
        return 0.9
    if source_type in {"open_source_tool", "browser"}:
        return 0.75
    return 0.6


def _provider_health(provider: ProviderConfig) -> float:
    if provider.lifecycle_state == "READY":
        return 1.0
    if provider.lifecycle_state == "INSTALLED":
        return 0.55
    return 0.15


def _quota_available(provider: ProviderConfig) -> float:
    quota = provider.quota_config or provider.quota or provider.quota_info
    used = int(quota.get("requests_used", 0) or 0)
    daily = quota.get("daily_limit")
    monthly = quota.get("monthly_limit")
    if daily is not None and used >= int(daily):
        return 0.0
    if monthly is not None and used >= int(monthly):
        return 0.0
    return 1.0


def _cost(provider: ProviderConfig, policy: DecisionPolicy) -> float:
    estimated = _estimated_cost(provider)
    if estimated <= 0:
        return 1.0
    if policy.max_cost_per_run is None:
        return 0.6
    return max(0.0, 1 - (estimated / max(policy.max_cost_per_run, 0.01)))


def _latency(provider: ProviderConfig, policy: DecisionPolicy) -> float:
    latency = _estimated_latency(provider)
    if latency <= 0:
        return 0.7
    limit = policy.max_latency_ms or 5000
    return max(0.0, 1 - (latency / max(limit, 1)))


def _authorization_status(provider: ProviderConfig, policy: DecisionPolicy) -> float:
    if provider.provider_type == "browser":
        return 1.0 if policy.allow_browser_automation else 0.0
    if provider.auth_required:
        return 1.0 if provider.api_key_configured else 0.0
    return 1.0


def _estimated_cost(provider: ProviderConfig) -> float:
    profile = provider.cost_profile or provider.cost_info or provider.quota_config or provider.quota
    return float(profile.get("estimated_cost", profile.get("cost_per_request", 0)) or 0)


def _estimated_latency(provider: ProviderConfig) -> int:
    profile = provider.latency_profile or {}
    return int(profile.get("p95_ms", profile.get("avg_ms", provider.latency_ms or 0)) or 0)


def _reasons(provider: ProviderConfig, factors: dict[str, float], preferred_sources: list[str]) -> list[str]:
    reasons: list[str] = []
    if factors["intent_match"] >= 0.9:
        reasons.append("high intent match")
    if factors["capability_match"] >= 0.9:
        reasons.append("capability match")
    if provider.lifecycle_state == "READY":
        reasons.append("configured and healthy")
    elif provider.lifecycle_state == "INSTALLED":
        reasons.append("installed but validation is required")
    if provider.reliability_level in {"A", "B"}:
        reasons.append("high reliability source")
    if factors["quota_available"] >= 1:
        reasons.append("quota available")
    if provider.provider_id in preferred_sources:
        reasons.append("preferred by caller or policy")
    return reasons or ["candidate source"]


def _warnings(provider: ProviderConfig, policy: DecisionPolicy) -> list[str]:
    warnings: list[str] = []
    if provider.lifecycle_state != "READY":
        warnings.append(f"provider status is {provider.lifecycle_state}")
    if provider.provider_type == "browser" and not policy.allow_browser_automation:
        warnings.append("browser automation not authorized")
    return warnings
