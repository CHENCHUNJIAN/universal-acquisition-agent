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
  auth_type: string;
  base_url?: string | null;
  method: "GET" | "POST";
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
  actionable_message: string;
};

export type ProviderInstallJob = {
  job_id: string;
  provider_id: string;
  status: string;
  progress: number;
  message: string;
  output?: string | null;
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
};
