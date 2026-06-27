from typing import Any, Literal

from pydantic import BaseModel, Field


DEFAULT_WEIGHTS = {
    "intent_match": 25,
    "capability_match": 20,
    "source_reliability": 15,
    "freshness": 10,
    "provider_health": 10,
    "quota_available": 8,
    "cost": 5,
    "latency": 5,
    "user_preference": 2,
    "authorization_status": 0,
}


class DecisionPolicy(BaseModel):
    policy_id: str
    name: str
    description: str = ""
    scope: dict[str, Any] = Field(default_factory=dict)
    weights: dict[str, float] = Field(default_factory=lambda: DEFAULT_WEIGHTS.copy())
    preferred_sources: list[str] = Field(default_factory=list)
    excluded_sources: list[str] = Field(default_factory=list)
    min_reliability_level: Literal["A", "B", "C", "D"] = "D"
    max_cost_per_run: float | None = None
    max_latency_ms: int | None = None
    allow_paid_sources: bool = True
    allow_browser_automation: bool = False
    fallback_enabled: bool = True
    enabled: bool = True
    built_in: bool = False
    default: bool = False


class CandidateDecision(BaseModel):
    provider_id: str
    name: str
    score: float
    selected: bool = False
    reasons: list[str] = Field(default_factory=list)
    factor_scores: dict[str, float] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)


class DecisionTrace(BaseModel):
    selected_policy: str
    intent: str
    selected_workflow: str
    candidate_sources: list[CandidateDecision] = Field(default_factory=list)
    fallback_plan: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class DecisionExplainRequest(BaseModel):
    intent: str
    decision_policy: str | None = None
    preferred_data_sources: list[str] = Field(default_factory=list)
    excluded_data_sources: list[str] = Field(default_factory=list)
    constraints: dict[str, Any] = Field(default_factory=dict)


class DecisionSimulateRequest(DecisionExplainRequest):
    target: str | None = None
