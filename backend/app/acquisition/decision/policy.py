import json
from pathlib import Path

from app.acquisition.decision.schemas import DEFAULT_WEIGHTS, DecisionPolicy
from app.core.config import migrate_legacy_config_file, settings


BUILT_IN_POLICIES = [
    DecisionPolicy(policy_id="balanced", name="Balanced", description="Balanced reliability, health, freshness, cost, and latency.", built_in=True, default=True),
    DecisionPolicy(
        policy_id="reliability_first",
        name="Reliability First",
        description="Prefer official and high-reliability sources.",
        weights={**DEFAULT_WEIGHTS, "source_reliability": 30, "provider_health": 15, "cost": 2, "latency": 3},
        min_reliability_level="B",
        built_in=True,
    ),
    DecisionPolicy(
        policy_id="cost_first",
        name="Cost First",
        description="Prefer free and low-cost sources.",
        weights={**DEFAULT_WEIGHTS, "cost": 25, "quota_available": 15, "source_reliability": 8},
        max_cost_per_run=0,
        allow_paid_sources=False,
        built_in=True,
    ),
    DecisionPolicy(
        policy_id="speed_first",
        name="Speed First",
        description="Prefer low latency and healthy sources.",
        weights={**DEFAULT_WEIGHTS, "latency": 25, "provider_health": 20, "freshness": 8},
        max_latency_ms=2500,
        built_in=True,
    ),
    DecisionPolicy(
        policy_id="deep_research",
        name="Deep Research",
        description="Allow broader fallback and paid sources for richer research.",
        weights={**DEFAULT_WEIGHTS, "source_reliability": 25, "freshness": 15, "capability_match": 25},
        allow_paid_sources=True,
        fallback_enabled=True,
        built_in=True,
    ),
    DecisionPolicy(
        policy_id="official_sources_only",
        name="Official Sources Only",
        description="Only use official or regulator-grade sources.",
        weights={**DEFAULT_WEIGHTS, "source_reliability": 40, "intent_match": 20},
        min_reliability_level="A",
        allow_browser_automation=False,
        built_in=True,
    ),
]


class DecisionPolicyStore:
    def __init__(self) -> None:
        config_dir = settings.storage_root / "config"
        config_dir.mkdir(parents=True, exist_ok=True)
        self.path = config_dir / "decision_policies.json"
        self.default_path = config_dir / "decision_default_policy.json"
        migrate_legacy_config_file("decision_policies.json")
        migrate_legacy_config_file("decision_default_policy.json")
        self._policies = self._load()

    def list(self) -> list[DecisionPolicy]:
        default_id = self.default_policy_id()
        policies = []
        for policy in self._policies.values():
            policy.default = policy.policy_id == default_id
            policies.append(policy)
        return sorted(policies, key=lambda item: (not item.default, item.policy_id))

    def get(self, policy_id: str | None) -> DecisionPolicy:
        selected = policy_id or self.default_policy_id()
        if selected not in self._policies:
            selected = "balanced"
        policy = self._policies[selected]
        policy.default = policy.policy_id == self.default_policy_id()
        return policy

    def upsert(self, policy: DecisionPolicy) -> DecisionPolicy:
        existing = self._policies.get(policy.policy_id)
        if existing and existing.built_in:
            policy.built_in = True
        self._policies[policy.policy_id] = policy
        self._save()
        return self.get(policy.policy_id)

    def delete(self, policy_id: str) -> None:
        policy = self._policies.get(policy_id)
        if not policy:
            raise KeyError(policy_id)
        if policy.built_in:
            raise ValueError("Built-in policies cannot be deleted.")
        del self._policies[policy_id]
        if self.default_policy_id() == policy_id:
            self.set_default("balanced")
        self._save()

    def default_policy_id(self) -> str:
        if self.default_path.exists():
            return json.loads(self.default_path.read_text(encoding="utf-8")).get("policy_id", "balanced")
        return "balanced"

    def set_default(self, policy_id: str) -> DecisionPolicy:
        if policy_id not in self._policies:
            raise KeyError(policy_id)
        self.default_path.write_text(json.dumps({"policy_id": policy_id}, ensure_ascii=False, indent=2), encoding="utf-8")
        return self.get(policy_id)

    def _load(self) -> dict[str, DecisionPolicy]:
        policies = {policy.policy_id: policy for policy in BUILT_IN_POLICIES}
        if self.path.exists():
            data = json.loads(self.path.read_text(encoding="utf-8"))
            for item in data:
                policy = DecisionPolicy(**item)
                if policy.policy_id in policies:
                    policy.built_in = policies[policy.policy_id].built_in
                policies[policy.policy_id] = policy
        else:
            self._write_policies(policies)
        return policies

    def _save(self) -> None:
        self._write_policies(self._policies)

    def _write_policies(self, policies: dict[str, DecisionPolicy]) -> None:
        self.path.write_text(
            json.dumps([policy.model_dump() for policy in policies.values()], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )


policy_store = DecisionPolicyStore()
