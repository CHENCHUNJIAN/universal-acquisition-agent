from fastapi import APIRouter, HTTPException

from app.acquisition.decision.engine import decision_engine
from app.acquisition.decision.explain import summarize_decision
from app.acquisition.decision.policy import policy_store
from app.acquisition.decision.schemas import DecisionExplainRequest, DecisionPolicy, DecisionSimulateRequest

router = APIRouter(tags=["decision"])


@router.get("/decision/policies")
def list_policies() -> list[dict]:
    return [policy.model_dump() for policy in policy_store.list()]


@router.get("/decision/policies/{policy_id}")
def get_policy(policy_id: str) -> dict:
    try:
        return policy_store.get(policy_id).model_dump()
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Decision policy not found") from exc


@router.post("/decision/policies")
def create_policy(policy: DecisionPolicy) -> dict:
    return policy_store.upsert(policy).model_dump()


@router.put("/decision/policies/{policy_id}")
def update_policy(policy_id: str, policy: DecisionPolicy) -> dict:
    if policy_id != policy.policy_id:
        raise HTTPException(status_code=400, detail="Policy ID cannot be changed")
    return policy_store.upsert(policy).model_dump()


@router.delete("/decision/policies/{policy_id}")
def delete_policy(policy_id: str) -> dict:
    try:
        policy_store.delete(policy_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Decision policy not found") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"deleted": policy_id}


@router.get("/decision/default")
def get_default_policy() -> dict:
    return policy_store.get(policy_store.default_policy_id()).model_dump()


@router.put("/decision/default/{policy_id}")
def set_default_policy(policy_id: str) -> dict:
    try:
        return policy_store.set_default(policy_id).model_dump()
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Decision policy not found") from exc


@router.post("/decision/explain")
def explain_decision(request: DecisionExplainRequest) -> dict:
    trace = decision_engine.explain(request)
    return {"trace": trace.model_dump(), "summary": summarize_decision(trace)}


@router.post("/decision/simulate")
def simulate_decision(request: DecisionSimulateRequest) -> dict:
    trace = decision_engine.explain(request)
    return trace.model_dump()
