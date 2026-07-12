import subprocess
import sys
from pathlib import Path

from app.acquisition.schemas import ProviderConfig, ProviderTestResult


TOOL_DEFINITIONS = {
    "scrapy": {"module": "scrapy", "package": "scrapy", "install": "pip install scrapy", "runner": "app.acquisition.providers.crawl.scrapy_runner"},
    "scrapling": {"module": "scrapling", "package": "scrapling", "install": "pip install scrapling curl_cffi", "runner": "app.acquisition.providers.crawl.scrapling_runner"},
    "crawl4ai": {"module": "crawl4ai", "package": "crawl4ai", "install": "pip install crawl4ai", "runner": "app.acquisition.providers.crawl.crawl4ai_runner", "runner_required": False},
    "browser_use": {"module": "browser_use", "package": "browser-use", "install": "pip install browser-use", "runner": "app.acquisition.providers.browser.browser_use_runner", "runner_required": False},
    "playwright": {"module": "playwright", "package": "playwright", "install": "pip install playwright", "runner": "app.acquisition.providers.browser.playwright_runner", "runner_required": False},
}


def is_tool_provider(provider_id: str) -> bool:
    return provider_id in TOOL_DEFINITIONS


def diagnose_tool_provider(config: ProviderConfig, project_root: Path | None = None) -> ProviderTestResult:
    definition = TOOL_DEFINITIONS[config.provider_id]
    module_name = definition["module"]
    package_name = definition["package"]
    root = project_root or _project_root()
    runner_module = _runner_module(config, definition["runner"])
    runner_path = root / "backend" / Path(*runner_module.split(".")).with_suffix(".py")
    install_command = config.install_command or definition["install"]
    run_command = config.run_command or f"{sys.executable} -m {runner_module}"
    version_command = _version_command(module_name, config.provider_id)
    completed = subprocess.run(version_command, capture_output=True, text=True, timeout=20, check=False)
    stdout = (completed.stdout or "").strip()
    stderr = (completed.stderr or "").strip()
    package_installed = completed.returncode == 0
    version = stdout.splitlines()[-1].strip() if package_installed and stdout else None
    import_error = None if package_installed else (stderr or stdout or f"Could not import {module_name}.")
    runner_exists = runner_path.exists()
    runner_required = bool(definition.get("runner_required", True))

    diagnostics = {
        "package_installed": package_installed,
        "package_name": package_name,
        "package_version": version,
        "import_error": import_error,
        "install_command": install_command,
        "run_command": run_command,
        "runner_exists": runner_exists,
        "runner_required": runner_required,
        "runner_path": str(runner_path),
        "python_executable": sys.executable,
        "working_directory": str(Path.cwd()),
        "last_command": _command_text(version_command),
        "stdout": stdout,
        "stderr": stderr,
        "exit_code": completed.returncode,
    }

    if not package_installed:
        suggested_fix = install_command
        return _result(config, False, "NOT_INSTALLED", f"{package_name} is not installed or cannot be imported.", suggested_fix, diagnostics)

    if runner_required and not runner_exists:
        suggested_fix = f"Create or configure {runner_path.name}"
        return _result(config, False, "CONFIGURATION_REQUIRED", f"Runner is missing: {runner_path}", suggested_fix, diagnostics)

    if runner_required:
        return _result(config, True, "READY", "Provider package and runner are ready.", None, diagnostics)
    return _result(config, True, "READY", "Provider package is ready for direct connector execution.", None, diagnostics)


def _result(config: ProviderConfig, ok: bool, status: str, message: str, suggested_fix: str | None, diagnostics: dict) -> ProviderTestResult:
    payload = {**diagnostics, "suggested_fix": suggested_fix}
    return ProviderTestResult(
        provider_id=config.provider_id,
        ok=ok,
        status=status,
        message=message,
        suggested_fix=suggested_fix,
        diagnostics=payload,
        **diagnostics,
    )


def _version_command(module_name: str, provider_id: str) -> list[str]:
    if provider_id == "scrapy":
        code = "import scrapy; print(scrapy.__version__)"
    else:
        code = f"import {module_name} as package; print(getattr(package, '__version__', 'unknown'))"
    return [sys.executable, "-c", code]


def _runner_module(config: ProviderConfig, default_module: str) -> str:
    command = config.run_command or ""
    marker = "python -m "
    if marker in command:
        return command.split(marker, 1)[1].strip().split()[0]
    return default_module


def _command_text(command: list[str]) -> str:
    return " ".join(f'"{part}"' if " " in part else part for part in command)


def _project_root() -> Path:
    current = Path.cwd()
    if current.name == "backend":
        return current.parent
    return current
