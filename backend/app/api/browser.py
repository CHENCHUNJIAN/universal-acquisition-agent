import json

from fastapi import APIRouter, HTTPException

from app.acquisition.schemas import BrowserAuthorization
from app.core.config import migrate_legacy_config_file, settings

router = APIRouter(tags=["browser"])

migrate_legacy_config_file("browser_policy.json")
POLICY_PATH = settings.storage_root / "config" / "browser_policy.json"


def read_policy() -> BrowserAuthorization:
    if not POLICY_PATH.exists():
        write_policy(BrowserAuthorization())
    return BrowserAuthorization(**json.loads(POLICY_PATH.read_text(encoding="utf-8")))


def write_policy(policy: BrowserAuthorization) -> BrowserAuthorization:
    if policy.enabled and not policy.allowed_domains:
        raise ValueError("Allowed domains are required when browser automation is enabled.")
    POLICY_PATH.parent.mkdir(parents=True, exist_ok=True)
    POLICY_PATH.write_text(json.dumps(policy.model_dump(), ensure_ascii=False, indent=2), encoding="utf-8")
    return policy


@router.get("/browser/policies")
def get_browser_policy() -> dict:
    return read_policy().model_dump()


@router.put("/browser/policies")
def put_browser_policy(policy: BrowserAuthorization) -> dict:
    try:
        return write_policy(policy).model_dump()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
