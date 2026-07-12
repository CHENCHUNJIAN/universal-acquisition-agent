export const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8100";

export async function apiGet<T>(path: string): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, { cache: "no-store" });
  if (!response.ok) throw new Error(await response.text());
  return response.json();
}

export async function apiSend<T>(path: string, method: "POST" | "PUT" | "DELETE", body?: unknown): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    method,
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined
  });
  if (!response.ok) throw new Error(await response.text());
  return response.json();
}

export type ProviderConfig = {
  provider_id: string;
  name: string;
  provider_type: string;
  enabled: boolean;
  priority: number;
  supported_task_types: string[];
  supported_intents?: string[];
  supported_capabilities?: string[];
  reliability_level?: string;
  cost_profile?: Record<string, unknown>;
  latency_profile?: Record<string, unknown>;
  auth_required?: boolean;
  quota_config?: Record<string, unknown>;
  health_check_config?: Record<string, unknown>;
  auth_type: string;
  base_url?: string | null;
  method: "GET" | "POST";
  headers?: Record<string, string>;
  query_params?: Record<string, unknown>;
  body_template?: Record<string, unknown>;
  timeout_seconds?: number;
  retry_count?: number;
  run_command?: string | null;
  working_directory?: string | null;
  environment?: Record<string, string>;
  metadata?: Record<string, unknown>;
  fake_mode: boolean;
  lifecycle_state: string;
  installed: boolean;
  version?: string | null;
  api_key_configured: boolean;
  health_status?: string;
  quota_info?: Record<string, unknown>;
  last_success?: string | null;
  last_failure?: string | null;
  latency_ms?: number | null;
  validation_message?: string | null;
  validation_expires_at?: string | null;
  config_hash?: string | null;
  diagnostics?: Record<string, unknown>;
  last_error?: string | null;
  rate_limit_info?: Record<string, unknown>;
};

export type ProviderHealthRecord = {
  provider_id: string;
  name: string;
  installed: boolean;
  version?: string | null;
  api_key: string;
  health: string;
  lifecycle_state: string;
  quota: Record<string, unknown>;
  last_success?: string | null;
  last_failure?: string | null;
  latency_ms?: number | null;
  validation_expires_at?: string | null;
  seconds_until_expiry?: number | null;
  last_error?: string | null;
  diagnostics?: Record<string, unknown>;
  actionable_message: string;
};

export type ProviderTestResult = {
  provider_id: string;
  ok: boolean;
  status: string;
  message: string;
  latency_ms: number;
  package_installed?: boolean | null;
  package_name?: string | null;
  package_version?: string | null;
  import_error?: string | null;
  install_command?: string | null;
  run_command?: string | null;
  runner_exists?: boolean | null;
  runner_path?: string | null;
  python_executable?: string | null;
  working_directory?: string | null;
  last_command?: string | null;
  stdout?: string | null;
  stderr?: string | null;
  exit_code?: number | null;
  suggested_fix?: string | null;
  api_key_configured?: boolean | null;
  auth_type?: string | null;
  base_url?: string | null;
  validation_endpoint?: string | null;
  http_status?: number | null;
  response_excerpt?: string | null;
  quota_status?: Record<string, unknown>;
  diagnostics?: Record<string, unknown>;
};

export type ProviderInstallJob = {
  job_id: string;
  provider_id: string;
  status: string;
  progress: number;
  message: string;
  command?: string | null;
  output?: string | null;
  started_at?: string;
  updated_at?: string;
};

export type SourceCatalogItem = {
  source_id: string;
  name: string;
  category: string;
  provider_type: string;
  connector_type?: string | null;
  authentication_type: string;
  configuration_status: string;
  provider_lifecycle_state: string;
  health_status: string;
  documentation_url?: string | null;
  enabled: boolean;
  supported_intents: string[];
  supported_capabilities: string[];
  reliability_level: string;
  cost_profile: Record<string, unknown>;
  quota_status: Record<string, unknown>;
  latency: Record<string, unknown>;
  authentication_state: string;
  priority: number;
  setup_required: boolean;
  actionable_message?: string | null;
};

export type DecisionPolicy = {
  policy_id: string;
  name: string;
  description: string;
  scope: Record<string, unknown>;
  weights: Record<string, number>;
  preferred_sources: string[];
  excluded_sources: string[];
  min_reliability_level: "A" | "B" | "C" | "D";
  max_cost_per_run?: number | null;
  max_latency_ms?: number | null;
  allow_paid_sources: boolean;
  allow_browser_automation: boolean;
  fallback_enabled: boolean;
  enabled: boolean;
  built_in: boolean;
  default: boolean;
};

export type CandidateDecision = {
  provider_id: string;
  name: string;
  score: number;
  selected: boolean;
  reasons: string[];
  factor_scores: Record<string, number>;
  warnings: string[];
};

export type DecisionTrace = {
  selected_policy: string;
  intent: string;
  selected_workflow: string;
  candidate_sources: CandidateDecision[];
  fallback_plan: string[];
  warnings: string[];
};

export type QuotaRecord = {
  provider_id: string;
  name: string;
  free_quota?: number | null;
  paid_quota?: number | null;
  requests_used: number;
  daily_limit?: number | null;
  monthly_limit?: number | null;
  estimated_cost?: number | null;
  cost_per_request?: number | null;
  currency: string;
  last_reset_time?: string | null;
  rate_limit_status: string;
  over_quota: boolean;
};

export type BrowserPolicy = {
  enabled: boolean;
  mode: string;
  allowed_domains: string[];
  allow_login: boolean;
  allow_click: boolean;
  allow_download: boolean;
  allow_form_submit: boolean;
};

export type TaskRecord = {
  task_id: string;
  intent: string;
  target: string;
  status: string;
  message: string;
  run_id?: string | null;
  result?: Record<string, unknown> | null;
  decision_trace?: DecisionTrace;
  errors: string[];
  created_at: string;
  updated_at: string;
};

export type RunRecord = {
  run_id: string;
  provider_id?: string | null;
  task_type: string;
  status: string;
  items: Array<Record<string, unknown>>;
  outputs: Array<Record<string, unknown>>;
  errors: string[];
  created_at: string;
  task_id?: string | null;
  intent?: string | null;
  target?: string | null;
  task_created_at?: string | null;
  task_updated_at?: string | null;
  retrieved_at_start?: string | null;
  retrieved_at_end?: string | null;
  request?: Record<string, unknown>;
};

export type OutputRecord = {
  output_id: string;
  run_id: string;
  format: string;
  title: string;
  file_path: string;
  created_at: string;
  task_id?: string | null;
  intent?: string | null;
  target?: string | null;
  provider_id?: string | null;
  run_created_at?: string | null;
  task_created_at?: string | null;
  task_updated_at?: string | null;
  retrieved_at_start?: string | null;
  retrieved_at_end?: string | null;
};
