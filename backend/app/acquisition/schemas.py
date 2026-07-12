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

SUPPORTED_INTENTS = [
    "collect_ai_news",
    "research_ai_company",
    "research_ai_model",
    "research_ai_product",
    "research_ai_paper",
    "research_ai_policy",
    "research_ai_investment",
    "monitor_ai_sources",
    "research_topic",
    "crawl_url",
    "fetch_financial_data",
    "collect_media",
    "custom",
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


class SourceReliability(BaseModel):
    level: Literal["A", "B", "C", "D"] = "C"
    reason: str = "Default reliability classification."
    source_type: str = "unknown"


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
    source_reliability: SourceReliability = Field(default_factory=SourceReliability)
    structured_data: dict[str, Any] | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ProviderConfig(BaseModel):
    provider_id: str
    name: str
    provider_type: str
    enabled: bool = True
    priority: int = 100
    fallback_provider_id: str | None = None
    supported_task_types: list[str] = Field(default_factory=list)
    supported_intents: list[str] = Field(default_factory=list)
    supported_capabilities: list[str] = Field(default_factory=list)
    reliability_level: Literal["A", "B", "C", "D"] = "C"
    cost_profile: dict[str, Any] = Field(default_factory=dict)
    latency_profile: dict[str, Any] = Field(default_factory=dict)
    auth_required: bool = False
    quota_config: dict[str, Any] = Field(default_factory=dict)
    health_check_config: dict[str, Any] = Field(default_factory=dict)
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
        "BROWSER_RUNTIME_REQUIRED",
        "QUOTA_EXCEEDED",
        "RATE_LIMITED",
        "VALIDATION_EXPIRED",
        "READY",
    ] = "CONFIGURATION_REQUIRED"
    installed: bool = False
    version: str | None = None
    api_key_configured: bool = False
    health_status: str = "unknown"
    quota_info: dict[str, Any] = Field(default_factory=dict)
    quota: dict[str, Any] = Field(default_factory=dict)
    last_success: str | None = None
    last_failure: str | None = None
    latency_ms: int | None = None
    required_env_vars: list[str] = Field(default_factory=list)
    validation_message: str | None = None
    validation_expires_at: str | None = None
    config_hash: str | None = None
    diagnostics: dict[str, Any] = Field(default_factory=dict)
    fake_mode: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)


class ProviderTestResult(BaseModel):
    provider_id: str
    ok: bool
    status: str
    message: str
    latency_ms: int = 0
    package_installed: bool | None = None
    package_name: str | None = None
    package_version: str | None = None
    import_error: str | None = None
    install_command: str | None = None
    run_command: str | None = None
    runner_exists: bool | None = None
    runner_path: str | None = None
    python_executable: str | None = None
    working_directory: str | None = None
    last_command: str | None = None
    stdout: str | None = None
    stderr: str | None = None
    exit_code: int | None = None
    suggested_fix: str | None = None
    api_key_configured: bool | None = None
    auth_type: str | None = None
    base_url: str | None = None
    validation_endpoint: str | None = None
    http_status: int | None = None
    response_excerpt: str | None = None
    quota_status: dict[str, Any] = Field(default_factory=dict)
    diagnostics: dict[str, Any] = Field(default_factory=dict)


class ProviderApiKeyRequest(BaseModel):
    api_key: str


class ProviderContactEmailRequest(BaseModel):
    contact_email: str


class ProviderConfigurationRequest(BaseModel):
    api_key: str | None = None
    contact_email: str | None = None
    base_url: str | None = None
    method: Literal["GET", "POST"] | None = None
    auth_type: Literal["none", "api_key", "bearer", "basic"] | None = None
    headers: dict[str, str] | None = None
    query_params: dict[str, Any] | None = None
    body_template: dict[str, Any] | None = None
    health_check_config: dict[str, Any] | None = None
    timeout_seconds: int | None = None
    retry_count: int | None = None
    run_command: str | None = None
    working_directory: str | None = None
    environment: dict[str, str] | None = None
    metadata: dict[str, Any] | None = None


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
    command: str | None = None
    output: str | None = None
    started_at: str = Field(default_factory=utc_now)
    updated_at: str = Field(default_factory=utc_now)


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
    validation_expires_at: str | None = None
    seconds_until_expiry: int | None = None
    last_error: str | None = None
    diagnostics: dict[str, Any] = Field(default_factory=dict)


class RoutingRule(BaseModel):
    default: str | None = None
    fallback: list[str] = Field(default_factory=list)


class ExecutionTraceEntry(BaseModel):
    provider_id: str
    status: str
    reason: str | None = None
    error: str | None = None
    capability_id: str | None = None
    capability_status: str | None = None
    capability_items_count: int | None = None
    capability_required: bool | None = None
    capability_error: str | None = None
    decision_policy: str | None = None
    selected_provider_id: str | None = None
    attempted_provider_id: str | None = None
    skipped_provider_id: str | None = None
    skip_reason: str | None = None
    fallback_from: str | None = None
    fallback_to: str | None = None
    provider_lifecycle_state: str | None = None
    capability_or_task_type: str | None = None
    diagnostics: dict[str, Any] = Field(default_factory=dict)


class AcquisitionResponse(BaseModel):
    run_id: str
    provider_id: str | None
    task_type: str
    status: str
    items: list[AcquisitionItem]
    outputs: list[dict[str, Any]] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    execution_trace: list[ExecutionTraceEntry] = Field(default_factory=list)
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


class TaskScope(BaseModel):
    date_from: str | None = None
    date_to: str | None = None
    language: str | None = "zh"
    region: str | None = None
    limit: int = 10


class BrowserAuthorization(BaseModel):
    enabled: bool = False
    mode: str = "manual_approve"
    allowed_domains: list[str] = Field(default_factory=list)
    allow_login: bool = False
    allow_click: bool = True
    allow_download: bool = True
    allow_form_submit: bool = False


class DecisionConstraints(BaseModel):
    min_reliability_level: Literal["A", "B", "C", "D"] | None = None
    max_cost_per_run: float | None = None
    max_latency_ms: int | None = None
    allow_paid_sources: bool | None = None
    allow_browser_automation: bool | None = None


class TaskSubmitRequest(BaseModel):
    intent: str
    target: str
    limit: int | None = None
    decision_policy: str | None = None
    keywords: list[str] = Field(default_factory=list)
    category: str | None = None
    scope: TaskScope = Field(default_factory=TaskScope)
    urls: list[str] = Field(default_factory=list)
    platforms: list[str] = Field(default_factory=list)
    preferred_data_sources: list[str] = Field(default_factory=list)
    excluded_data_sources: list[str] = Field(default_factory=list)
    constraints: DecisionConstraints = Field(default_factory=DecisionConstraints)
    output_formats: list[str] = Field(default_factory=lambda: ["json", "markdown", "html"])
    browser_authorization: BrowserAuthorization = Field(default_factory=BrowserAuthorization)
    advanced_overrides: dict[str, Any] = Field(default_factory=dict)


class TaskRecord(BaseModel):
    task_id: str
    intent: str
    target: str
    status: str
    message: str
    request: TaskSubmitRequest
    run_id: str | None = None
    result: AcquisitionResponse | None = None
    decision_trace: dict[str, Any] = Field(default_factory=dict)
    errors: list[str] = Field(default_factory=list)
    created_at: str = Field(default_factory=utc_now)
    updated_at: str = Field(default_factory=utc_now)


class StoragePolicy(BaseModel):
    retention: Literal["keep_1_day", "keep_7_days", "keep_30_days", "keep_forever_manual", "delete_after_download"] = "keep_7_days"
    delete_after_download: bool = False
    keep_forever_manual: bool = False
