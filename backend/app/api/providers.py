import subprocess
import sys
import threading
from uuid import uuid4

from fastapi import APIRouter, HTTPException

from app.acquisition.lifecycle import INSTALL_PACKAGES, health_record, save_provider_api_key, validate_provider
from app.acquisition.provider_factory import create_provider
from app.acquisition.registry import registry
from app.acquisition.schemas import ProviderApiKeyRequest, ProviderConfig, ProviderInstallJob, ProviderInstallRequest, RoutingRule
from app.acquisition.tool_diagnostics import is_tool_provider

router = APIRouter(tags=["providers"])

INSTALL_JOBS: dict[str, ProviderInstallJob] = {}


@router.get("/providers")
def list_providers() -> list[dict]:
    return registry.list_providers()


@router.get("/providers/health")
def provider_health() -> list[dict]:
    return [health_record(registry.get_provider(provider["provider_id"])).model_dump() for provider in registry.list_providers(masked=False)]


@router.post("/providers")
def create_provider_config(provider: ProviderConfig) -> dict:
    return registry.upsert_provider(provider).model_dump()


@router.get("/providers/{provider_id}")
def get_provider(provider_id: str) -> dict:
    try:
        return registry.get_provider(provider_id).model_dump()
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Provider not found") from exc


@router.put("/providers/{provider_id}")
def update_provider(provider_id: str, provider: ProviderConfig) -> dict:
    if provider_id != provider.provider_id:
        raise HTTPException(status_code=400, detail="Provider ID cannot be changed")
    return registry.upsert_provider(provider).model_dump()


@router.delete("/providers/{provider_id}")
def delete_provider(provider_id: str) -> dict:
    try:
        registry.delete_provider(provider_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Provider not found") from exc
    return {"deleted": provider_id}


@router.post("/providers/{provider_id}/test")
async def test_provider(provider_id: str) -> dict:
    try:
        config = registry.get_provider(provider_id)
        provider = create_provider(config)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Provider not found") from exc
    if is_tool_provider(config.provider_id):
        result = await validate_provider(provider, config)
        registry.upsert_provider(config)
        return result.model_dump()
    return (await provider.test()).model_dump()


@router.post("/providers/{provider_id}/validate")
async def validate_provider_config(provider_id: str) -> dict:
    try:
        config = registry.get_provider(provider_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Provider not found") from exc
    provider = create_provider(config)
    result = await validate_provider(provider, config)
    registry.upsert_provider(config)
    return result.model_dump()


@router.post("/providers/{provider_id}/api-key")
def save_api_key(provider_id: str, request: ProviderApiKeyRequest) -> dict:
    try:
        config = registry.get_provider(provider_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Provider not found") from exc
    result = save_provider_api_key(config, request.api_key)
    registry.upsert_provider(config)
    return result.model_dump()


@router.post("/providers/{provider_id}/install")
def install_provider(provider_id: str, request: ProviderInstallRequest) -> dict:
    try:
        config = registry.get_provider(provider_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Provider not found") from exc
    packages = INSTALL_PACKAGES.get(config.provider_id)
    if not packages:
        return {
            "provider_id": config.provider_id,
            "ok": False,
            "status": "CONFIGURATION_REQUIRED",
            "message": "Automatic installation is only available for whitelisted built-in Python tool providers.",
            "output": None,
        }
    if not request.confirm:
        return {
            "provider_id": config.provider_id,
            "ok": False,
            "status": "CONFIRMATION_REQUIRED",
            "message": f"Confirm installation for: {', '.join(packages)}",
            "output": None,
        }
    job_id = uuid4().hex
    job = ProviderInstallJob(
        job_id=job_id,
        provider_id=config.provider_id,
        status="QUEUED",
        progress=5,
        message=f"Queued installation for {config.name}.",
    )
    INSTALL_JOBS[job_id] = job
    thread = threading.Thread(target=_run_install_job, args=(job_id, config.provider_id, packages), daemon=True)
    thread.start()
    return job.model_dump()


@router.get("/provider-install-jobs/{job_id}")
def get_install_job(job_id: str) -> dict:
    job = INSTALL_JOBS.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Install job not found")
    return job.model_dump()


def _run_install_job(job_id: str, provider_id: str, packages: list[str]) -> None:
    job = INSTALL_JOBS[job_id]
    job.status = "RUNNING"
    job.progress = 20
    job.message = "Installing dependencies with pip."
    command = [sys.executable, "-m", "pip", "install", *packages]
    completed = subprocess.run(command, capture_output=True, text=True, timeout=300, check=False)
    output = "\n".join(part for part in [completed.stdout, completed.stderr] if part)
    job.output = output[-4000:] if output else None
    try:
        config = registry.get_provider(provider_id)
        if completed.returncode == 0:
            job.status = "COMPLETED"
            job.progress = 100
            job.message = "Installation completed. Run one-click validation next."
            config.installed = True
            config.lifecycle_state = "INSTALLED"
            config.health_status = "installed"
            config.validation_message = job.message
        else:
            job.status = "FAILED"
            job.progress = 100
            job.message = "Installation failed. Check output."
            config.installed = False
            config.lifecycle_state = "NOT_INSTALLED"
            config.health_status = "not_installed"
            config.last_error = job.output or job.message
        registry.upsert_provider(config)
    except Exception as exc:
        job.status = "FAILED"
        job.progress = 100
        job.message = f"Installation result could not be saved: {exc}"


@router.get("/routing")
def get_routing() -> dict[str, RoutingRule]:
    return registry.list_routing()


@router.put("/routing")
def put_routing(routing: dict[str, RoutingRule]) -> dict[str, RoutingRule]:
    return registry.replace_routing(routing)
