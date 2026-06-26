from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, Field


TASK_TYPES = [
    "web_search",
    "news_search",
    "web_crawl",
    "structured_large_crawl",
    "adaptive_crawl",
    "browser_task",
    "financial_data",
    "company_filings",
    "custom_api_fetch",
    "media_fetch",
    "document_fetch",
]


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class AcquisitionRequest(BaseModel):
    task_type: str
    query: str | None = None
    keywords: list[str] = Field(default_factory=list)
    urls: list[str] = Field(default_factory=list)
    domains: list[str] = Field(default_factory=list)
    exclude_domains: list[str] = Field(default_factory=list)
    max_results: int = 10
    max_depth: int = 1
    max_pages: int = 20
    date_from: str | None = None
    date_to: str | None = None
    language: str | None = "zh"
    region: str | None = None
    symbols: list[str] = Field(default_factory=list)
    company_names: list[str] = Field(default_factory=list)
    crawl_mode: str = "auto"
    render_javascript: bool = False
    follow_links: bool = False
    same_domain_only: bool = True
    save_raw: bool = True
    save_html: bool = True
    save_markdown: bool = True
    save_screenshot: bool = False
    save_pdf: bool = False
    include_images: bool = True
    include_tables: bool = True
    include_videos: bool = True
    include_files: bool = True
    preferred_providers: list[str] = Field(default_factory=list)
    excluded_providers: list[str] = Field(default_factory=list)
    fallback_enabled: bool = True
    output_formats: list[str] = Field(default_factory=lambda: ["json"])
    metadata: dict[str, Any] = Field(default_factory=dict)


class AcquisitionItem(BaseModel):
    item_id: str
    title: str | None = None
    url: str | None = None
    original_url: str | None = None
    source_name: str | None = None
    source_type: str
    content: str | None = None
    markdown: str | None = None
    html: str | None = None
    summary: str | None = None
    raw_json: dict[str, Any] | None = None
    published_at: str | None = None
    retrieved_at: str = Field(default_factory=utc_now)
    author: str | None = None
    language: str | None = None
    images: list[dict[str, Any]] = Field(default_factory=list)
    videos: list[dict[str, Any]] = Field(default_factory=list)
    files: list[dict[str, Any]] = Field(default_factory=list)
    tables: list[dict[str, Any]] = Field(default_factory=list)
    raw_file_path: str | None = None
    html_file_path: str | None = None
    markdown_file_path: str | None = None
    screenshot_path: str | None = None
    credibility_score: float | None = None
    citation: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)


class ProviderConfig(BaseModel):
    provider_id: str
    name: str
    provider_type: str
    enabled: bool = True
    priority: int = 100
    fallback_provider_id: str | None = None
    supported_task_types: list[str] = Field(default_factory=list)
    auth_type: Literal["none", "api_key", "bearer", "basic"] = "none"
    base_url: str | None = None
    method: Literal["GET", "POST"] = "GET"
    headers: dict[str, str] = Field(default_factory=dict)
    query_params: dict[str, Any] = Field(default_factory=dict)
    body_template: dict[str, Any] = Field(default_factory=dict)
    pagination_rule: dict[str, Any] = Field(default_factory=dict)
    response_mapping: dict[str, Any] = Field(default_factory=dict)
    rate_limit_per_minute: int | None = None
    timeout_seconds: int = 15
    retry_count: int = 1
    execution_type: str | None = None
    install_command: str | None = None
    run_command: str | None = None
    health_check_command: str | None = None
    input_schema: dict[str, Any] = Field(default_factory=dict)
    output_mapping: dict[str, Any] = Field(default_factory=dict)
    working_directory: str | None = None
    environment: dict[str, str] = Field(default_factory=dict)
    cost_info: dict[str, Any] = Field(default_factory=dict)
    rate_limit_info: dict[str, Any] = Field(default_factory=dict)
    last_error: str | None = None
    lifecycle_state: Literal[
        "NOT_INSTALLED",
        "INSTALLED",
        "CONFIGURATION_REQUIRED",
        "API_KEY_REQUIRED",
        "AUTHENTICATION_FAILED",
        "HEALTH_CHECK_FAILED",
        "READY",
    ] = "CONFIGURATION_REQUIRED"
    installed: bool = False
    version: str | None = None
    api_key_configured: bool = False
    health_status: str = "unknown"
    quota_info: dict[str, Any] = Field(default_factory=dict)
    last_success: str | None = None
    last_failure: str | None = None
    latency_ms: int | None = None
    required_env_vars: list[str] = Field(default_factory=list)
    validation_message: str | None = None
    fake_mode: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)


class ProviderTestResult(BaseModel):
    provider_id: str
    ok: bool
    status: str
    message: str
    latency_ms: int = 0


class ProviderApiKeyRequest(BaseModel):
    api_key: str


class ProviderInstallRequest(BaseModel):
    confirm: bool = False


class ProviderActionResult(BaseModel):
    provider_id: str
    ok: bool
    status: str
    message: str
    output: str | None = None


class ProviderInstallJob(BaseModel):
    job_id: str
    provider_id: str
    status: str
    progress: int = 0
    message: str
    output: str | None = None


class ProviderHealthRecord(BaseModel):
    provider_id: str
    name: str
    installed: bool
    version: str | None = None
    api_key: str
    health: str
    lifecycle_state: str
    quota: dict[str, Any] = Field(default_factory=dict)
    last_success: str | None = None
    last_failure: str | None = None
    latency_ms: int | None = None
    actionable_message: str


class RoutingRule(BaseModel):
    default: str | None = None
    fallback: list[str] = Field(default_factory=list)


class AcquisitionResponse(BaseModel):
    run_id: str
    provider_id: str | None
    task_type: str
    status: str
    items: list[AcquisitionItem]
    outputs: list[dict[str, Any]] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    created_at: str = Field(default_factory=utc_now)


class RunRecord(AcquisitionResponse):
    request: AcquisitionRequest


class ExportRequest(BaseModel):
    run_id: str
    formats: list[str] = Field(default_factory=lambda: ["json"])
    title: str | None = None


class ExportRecord(BaseModel):
    output_id: str
    run_id: str
    format: str
    title: str
    file_path: str
    created_at: str = Field(default_factory=utc_now)
