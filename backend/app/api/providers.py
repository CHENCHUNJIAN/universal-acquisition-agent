import subprocess
import sys
import threading
from time import monotonic
from uuid import uuid4

from fastapi import APIRouter, HTTPException

from app.acquisition.lifecycle import INSTALL_PACKAGES, health_record, save_provider_api_key, save_provider_configuration, save_provider_contact_email, validate_provider
from app.acquisition.provider_factory import create_provider
from app.acquisition.registry import registry
from app.acquisition.schemas import ProviderApiKeyRequest, ProviderConfig, ProviderConfigurationRequest, ProviderContactEmailRequest, ProviderInstallJob, ProviderInstallRequest, RoutingRule, utc_now

router = APIRouter(tags=["providers"])

INSTALL_JOBS: dict[str, ProviderInstallJob] = {}
RUNTIME_DEPENDENCY_COMMANDS = {
    "crawl4ai": [sys.executable, "-m", "playwright", "install", "chromium"],
    "playwright": [sys.executable, "-m", "playwright", "install", "chromium"],
}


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
    result = await validate_provider(provider, config)
    registry.upsert_provider(config)
    return result.model_dump()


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


@router.post("/providers/{provider_id}/contact-email")
def save_contact_email(provider_id: str, request: ProviderContactEmailRequest) -> dict:
    try:
        config = registry.get_provider(provider_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Provider not found") from exc
    result = save_provider_contact_email(config, request.contact_email)
    registry.upsert_provider(config)
    return result.model_dump()


@router.post("/providers/{provider_id}/configuration")
def save_configuration(provider_id: str, request: ProviderConfigurationRequest) -> dict:
    try:
        config = registry.get_provider(provider_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Provider not found") from exc
    result = save_provider_configuration(config, request)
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
        command=f"{sys.executable} -u -m pip install {' '.join(packages)}",
    )
    INSTALL_JOBS[job_id] = job
    thread = threading.Thread(target=_run_install_job, args=(job_id, config.provider_id, packages), daemon=True)
    thread.start()
    return job.model_dump()


@router.post("/providers/{provider_id}/runtime-dependencies/install")
def install_provider_runtime_dependencies(provider_id: str, request: ProviderInstallRequest) -> dict:
    try:
        config = registry.get_provider(provider_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Provider not found") from exc
    command = RUNTIME_DEPENDENCY_COMMANDS.get(config.provider_id)
    if not command:
        return {
            "provider_id": config.provider_id,
            "ok": False,
            "status": "CONFIGURATION_REQUIRED",
            "message": "No runtime dependency installer is configured for this provider.",
            "output": None,
        }
    if not request.confirm:
        return {
            "provider_id": config.provider_id,
            "ok": False,
            "status": "CONFIRMATION_REQUIRED",
            "message": f"Confirm runtime dependency installation: {' '.join(command)}",
            "output": None,
        }
    job_id = uuid4().hex
    job = ProviderInstallJob(
        job_id=job_id,
        provider_id=config.provider_id,
        status="QUEUED",
        progress=5,
        message=f"Queued runtime dependency installation for {config.name}.",
        command=" ".join(command),
    )
    INSTALL_JOBS[job_id] = job
    thread = threading.Thread(target=_run_runtime_dependency_job, args=(job_id, config.provider_id, command), daemon=True)
    thread.start()
    return job.model_dump()


@router.get("/provider-install-jobs/{job_id}")
def get_install_job(job_id: str) -> dict:
    job = INSTALL_JOBS.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Install job not found")
    return job.model_dump()


def _run_install_job(job_id: str, provider_id: str, packages: list[str]) -> None:
    command = [sys.executable, "-u", "-m", "pip", "install", *packages]
    post_success_commands = [RUNTIME_DEPENDENCY_COMMANDS[provider_id]] if provider_id == "crawl4ai" else []
    _run_command_job(
        job_id,
        provider_id,
        command,
        success_message="Installation completed",
        success_validation_message="Dependency installed. Run one-click validation next.",
        failure_lifecycle="NOT_INSTALLED",
        post_success_commands=post_success_commands,
    )


def _run_runtime_dependency_job(job_id: str, provider_id: str, command: list[str]) -> None:
    _run_command_job(
        job_id,
        provider_id,
        command,
        success_message="Runtime dependency installation completed",
        success_validation_message="Runtime dependencies installed. Run validation next.",
        failure_lifecycle="BROWSER_RUNTIME_REQUIRED",
        post_success_commands=[],
    )


def _run_command_job(
    job_id: str,
    provider_id: str,
    command: list[str],
    *,
    success_message: str,
    success_validation_message: str,
    failure_lifecycle: str,
    post_success_commands: list[list[str]],
) -> None:
    job = INSTALL_JOBS[job_id]
    job.status = "RUNNING"
    job.progress = 10
    job.command = " ".join(command)
    job.message = f"Running: {job.command}"
    job.updated_at = utc_now()
    output_lines: list[str] = []
    started = monotonic()

    try:
        process = subprocess.Popen(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )
        assert process.stdout is not None
        for raw_line in process.stdout:
            line = raw_line.rstrip()
            if not line:
                continue
            output_lines.append(line)
            if len(output_lines) > 160:
                output_lines = output_lines[-160:]
            job.output = "\n".join(output_lines)[-4000:]
            job.progress = _install_progress_from_output(line, job.progress)
            job.message = _install_message_from_output(line)
            job.updated_at = utc_now()
        exit_code = process.wait(timeout=900)
        if exit_code == 0:
            for post_command in post_success_commands:
                output_lines.append(f"Running: {' '.join(post_command)}")
                job.output = "\n".join(output_lines)[-4000:]
                job.message = f"Running: {' '.join(post_command)}"
                job.updated_at = utc_now()
                post_process = subprocess.Popen(
                    post_command,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    bufsize=1,
                )
                assert post_process.stdout is not None
                for raw_line in post_process.stdout:
                    line = raw_line.rstrip()
                    if not line:
                        continue
                    output_lines.append(line)
                    if len(output_lines) > 160:
                        output_lines = output_lines[-160:]
                    job.output = "\n".join(output_lines)[-4000:]
                    job.progress = max(job.progress, 85)
                    job.message = _install_message_from_output(line)
                    job.updated_at = utc_now()
                exit_code = post_process.wait(timeout=900)
                if exit_code != 0:
                    break
    except subprocess.TimeoutExpired:
        process.kill()
        exit_code = 1
        output_lines.append("Installation timed out after 900 seconds.")
        job.output = "\n".join(output_lines)[-4000:]
        job.status = "FAILED"
        job.progress = 100
        job.message = "Installation timed out. Check network or package index access."
        job.updated_at = utc_now()
    except Exception as exc:
        exit_code = 1
        output_lines.append(str(exc))
        job.output = "\n".join(output_lines)[-4000:]
        job.status = "FAILED"
        job.progress = 100
        job.message = f"Installation failed before completion: {exc}"
        job.updated_at = utc_now()

    try:
        config = registry.get_provider(provider_id)
        if exit_code == 0:
            job.status = "COMPLETED"
            job.progress = 100
            seconds = int(monotonic() - started)
            job.message = f"{success_message} in {seconds}s. Run one-click validation next."
            config.installed = True
            config.lifecycle_state = "INSTALLED"
            config.health_status = "installed"
            config.validation_message = success_validation_message
        else:
            job.status = "FAILED"
            job.progress = 100
            job.message = "Installation failed. Check output."
            config.lifecycle_state = failure_lifecycle
            config.health_status = failure_lifecycle.lower()
            config.last_error = job.output or job.message
        job.updated_at = utc_now()
        registry.upsert_provider(config)
    except Exception as exc:
        job.status = "FAILED"
        job.progress = 100
        job.message = f"Installation result could not be saved: {exc}"
        job.updated_at = utc_now()


def _install_progress_from_output(line: str, current: int) -> int:
    lowered = line.lower()
    if "collecting" in lowered:
        return max(current, 25)
    if "downloading" in lowered:
        return max(current, 45)
    if "building wheel" in lowered or "preparing metadata" in lowered:
        return max(current, 60)
    if "installing collected packages" in lowered:
        return max(current, 80)
    if "successfully installed" in lowered:
        return max(current, 95)
    return max(current, 15)


def _install_message_from_output(line: str) -> str:
    text = line.strip()
    if len(text) > 180:
        return text[:177] + "..."
    return text


@router.get("/routing")
def get_routing() -> dict[str, RoutingRule]:
    return registry.list_routing()


@router.put("/routing")
def put_routing(routing: dict[str, RoutingRule]) -> dict[str, RoutingRule]:
    return registry.replace_routing(routing)
