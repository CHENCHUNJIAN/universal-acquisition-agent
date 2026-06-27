from fastapi import APIRouter, HTTPException

from app.acquisition.registry import registry

router = APIRouter(tags=["quota"])


def quota_payload(provider_id: str) -> dict:
    provider = registry.get_provider(provider_id)
    quota = provider.quota or provider.quota_info or {}
    requests_used = int(quota.get("requests_used", 0) or 0)
    daily_limit = quota.get("daily_limit")
    monthly_limit = quota.get("monthly_limit")
    over_quota = bool(
        (daily_limit is not None and requests_used >= int(daily_limit))
        or (monthly_limit is not None and requests_used >= int(monthly_limit))
    )
    return {
        "provider_id": provider.provider_id,
        "name": provider.name,
        "free_quota": quota.get("free_quota"),
        "paid_quota": quota.get("paid_quota"),
        "requests_used": requests_used,
        "daily_limit": daily_limit,
        "monthly_limit": monthly_limit,
        "estimated_cost": quota.get("estimated_cost", 0),
        "cost_per_request": quota.get("cost_per_request"),
        "currency": quota.get("currency", "USD"),
        "last_reset_time": quota.get("last_reset_time"),
        "rate_limit_status": provider.rate_limit_info.get("status", "unknown"),
        "over_quota": over_quota,
    }


@router.get("/quota")
def list_quota() -> list[dict]:
    return [quota_payload(provider["provider_id"]) for provider in registry.list_providers(masked=False)]


@router.get("/quota/{provider_id}")
def get_quota(provider_id: str) -> dict:
    try:
        return quota_payload(provider_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Provider not found") from exc
