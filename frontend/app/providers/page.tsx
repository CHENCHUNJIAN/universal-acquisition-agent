"use client";

import { useEffect, useMemo, useState } from "react";
import {
  CheckCircle2,
  Download,
  Power,
  RefreshCw,
  Save,
  Settings2,
  ShieldAlert,
  TestTube2,
  Trash2,
  Wrench,
} from "lucide-react";
import { ProviderConfig, ProviderHealthRecord, ProviderInstallJob, ProviderTestResult, apiGet, apiSend } from "../lib/api";

type ConfigForm = {
  apiKey: string;
  contactEmail: string;
  baseUrl: string;
  method: "GET" | "POST";
  authType: string;
  headersJson: string;
  queryParamsJson: string;
  bodyTemplateJson: string;
  healthCheckConfigJson: string;
  timeoutSeconds: string;
  retryCount: string;
  runCommand: string;
  workingDirectory: string;
  environmentJson: string;
};

type ConfigDialog = { provider: ProviderConfig; form: ConfigForm } | null;

const EMPTY_JSON = "{}";

export default function ProvidersPage() {
  const [providers, setProviders] = useState<ProviderConfig[]>([]);
  const [health, setHealth] = useState<ProviderHealthRecord[]>([]);
  const [message, setMessage] = useState("");
  const [testResult, setTestResult] = useState<ProviderTestResult | null>(null);
  const [configDialog, setConfigDialog] = useState<ConfigDialog>(null);
  const [installJobs, setInstallJobs] = useState<Record<string, ProviderInstallJob>>({});

  async function load() {
    const [providerData, healthData] = await Promise.all([
      apiGet<ProviderConfig[]>("/api/providers"),
      apiGet<ProviderHealthRecord[]>("/api/providers/health"),
    ]);
    setProviders(providerData);
    setHealth(healthData);
  }

  useEffect(() => {
    load();
  }, []);

  async function toggle(provider: ProviderConfig) {
    await apiSend(`/api/providers/${provider.provider_id}`, "PUT", { ...provider, enabled: !provider.enabled });
    await load();
  }

  async function remove(provider: ProviderConfig) {
    if (!window.confirm(`确认删除 ${provider.name} 吗？`)) return;
    await apiSend(`/api/providers/${provider.provider_id}`, "DELETE");
    await load();
  }

  async function validate(provider: ProviderConfig) {
    const result = await apiSend<ProviderTestResult>(`/api/providers/${provider.provider_id}/validate`, "POST", {});
    setTestResult(result);
    setMessage(JSON.stringify(result, null, 2));
    await load();
  }

  async function test(provider: ProviderConfig) {
    const result = await apiSend<ProviderTestResult>(`/api/providers/${provider.provider_id}/test`, "POST", {});
    setTestResult(result);
    setMessage(JSON.stringify(result, null, 2));
    await load();
  }

  async function install(provider: ProviderConfig) {
    const ok = window.confirm(`确认安装 ${provider.name} 的依赖吗？安装会调用当前 Python 环境中的 pip，可能需要几分钟。`);
    if (!ok) return;
    const job = await apiSend<ProviderInstallJob | Record<string, unknown>>(`/api/providers/${provider.provider_id}/install`, "POST", { confirm: true });
    if (isInstallJob(job)) {
      setInstallJobs((current) => ({ ...current, [provider.provider_id]: job }));
      void pollInstallJob(provider.provider_id, job.job_id);
    } else {
      setMessage(JSON.stringify(job, null, 2));
    }
  }

  async function installRuntime(provider: ProviderConfig) {
    const ok = window.confirm(`确认安装 ${provider.name} 的运行时依赖吗？这可能会安装浏览器运行环境。`);
    if (!ok) return;
    const job = await apiSend<ProviderInstallJob | Record<string, unknown>>(`/api/providers/${provider.provider_id}/runtime-dependencies/install`, "POST", { confirm: true });
    if (isInstallJob(job)) {
      setInstallJobs((current) => ({ ...current, [provider.provider_id]: job }));
      void pollInstallJob(provider.provider_id, job.job_id);
    } else {
      setMessage(JSON.stringify(job, null, 2));
    }
  }

  async function pollInstallJob(providerId: string, jobId: string) {
    const timer = window.setInterval(async () => {
      try {
        const job = await apiGet<ProviderInstallJob>(`/api/provider-install-jobs/${jobId}`);
        setInstallJobs((current) => ({ ...current, [providerId]: job }));
        if (["COMPLETED", "FAILED"].includes(job.status)) {
          window.clearInterval(timer);
          setMessage(JSON.stringify(job, null, 2));
          await load();
        }
      } catch (error) {
        window.clearInterval(timer);
        setMessage(error instanceof Error ? error.message : String(error));
      }
    }, 1200);
  }

  function openConfigurationDialog(provider: ProviderConfig) {
    setConfigDialog({ provider, form: createConfigForm(provider) });
  }

  function updateConfigForm(patch: Partial<ConfigForm>) {
    setConfigDialog((current) => (current ? { ...current, form: { ...current.form, ...patch } } : current));
  }

  async function saveConfiguration() {
    if (!configDialog) return;
    const { provider, form } = configDialog;
    try {
      const headers = parseJsonObject(form.headersJson, "Headers");
      const queryParams = parseJsonObject(form.queryParamsJson, "Query Params");
      const bodyTemplate = parseJsonObject(form.bodyTemplateJson, "Body Template");
      const healthCheckConfig = parseJsonObject(form.healthCheckConfigJson, "Health Check");
      const environment = parseStringJsonObject(form.environmentJson, "Environment");
      const payload: Record<string, unknown> = {
        base_url: form.baseUrl.trim() || null,
        method: form.method,
        auth_type: form.authType,
        headers,
        query_params: queryParams,
        body_template: bodyTemplate,
        health_check_config: healthCheckConfig,
        timeout_seconds: Number(form.timeoutSeconds) || 15,
        retry_count: Number(form.retryCount) || 0,
        run_command: form.runCommand.trim() || null,
        working_directory: form.workingDirectory.trim() || null,
        environment,
      };
      if (form.apiKey.trim()) payload.api_key = form.apiKey.trim();
      if (provider.provider_id === "sec_edgar" && form.contactEmail.trim()) {
        payload.contact_email = form.contactEmail.trim();
      }
      const result = await apiSend<Record<string, unknown>>(`/api/providers/${provider.provider_id}/configuration`, "POST", payload);
      setMessage(JSON.stringify(result, null, 2));
      setConfigDialog(null);
      await load();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : String(error));
    }
  }

  const unresolvedRecords = useMemo(
    () => health.filter((record) => record.lifecycle_state !== "READY"),
    [health],
  );

  return (
    <>
      <div className="topbar">
        <div>
          <h1>Provider 健康仪表盘</h1>
          <div className="muted">
            管理真实 Provider 的安装、配置、验证、测试和诊断。Product API 只会使用真实且可执行的 Provider。
          </div>
        </div>
        <button className="button secondary" onClick={load}>
          <RefreshCw size={16} />
          刷新
        </button>
      </div>

      <section className="panel">
        <table>
          <thead>
            <tr>
              <th>Provider</th>
              <th>Installed</th>
              <th>Version</th>
              <th>API Key</th>
              <th>Health</th>
              <th>Quota</th>
              <th>Last Success</th>
              <th>Validation Expiry</th>
              <th>Last Failure</th>
              <th>Last Error</th>
              <th>Latency</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            {providers.map((provider) => {
              const record = health.find((item) => item.provider_id === provider.provider_id);
              const ready = provider.lifecycle_state === "READY";
              const needsInstall = provider.lifecycle_state === "NOT_INSTALLED";
              const supportsRuntimeInstall = ["crawl4ai", "playwright"].includes(provider.provider_id);
              const installJob = installJobs[provider.provider_id];
              return (
                <tr key={provider.provider_id}>
                  <td>
                    <strong>{provider.name}</strong>
                    <br />
                    <span className="muted">{provider.provider_id}</span>
                    <br />
                    <span className={`pill ${ready ? "ok" : "warn"}`}>
                      {ready ? <CheckCircle2 size={14} /> : <ShieldAlert size={14} />}
                      {provider.lifecycle_state}
                    </span>
                  </td>
                  <td>{record?.installed ? "已安装" : "未安装"}</td>
                  <td>{record?.version || "Not available"}</td>
                  <td>{formatApiKeyState(record?.api_key)}</td>
                  <td>{record?.health || provider.health_status || "Not available"}</td>
                  <td>{formatJson(record?.quota)}</td>
                  <td>{formatDateTime(record?.last_success)}</td>
                  <td>
                    {formatDateTime(record?.validation_expires_at)}
                    {record?.seconds_until_expiry != null && record.seconds_until_expiry > 0 && (
                      <div className="muted">{formatDuration(record.seconds_until_expiry)} remaining</div>
                    )}
                  </td>
                  <td>{formatDateTime(record?.last_failure)}</td>
                  <td>{record?.last_error || "Not available"}</td>
                  <td>{record?.latency_ms == null ? "Not available" : `${record.latency_ms} ms`}</td>
                  <td className="actions">
                    {needsInstall && (
                      <button
                        className="button"
                        disabled={installJob?.status === "RUNNING" || installJob?.status === "QUEUED"}
                        onClick={() => install(provider)}
                      >
                        <Download size={15} />
                        安装依赖
                      </button>
                    )}
                    {supportsRuntimeInstall && (
                      <button
                        className="button secondary"
                        disabled={installJob?.status === "RUNNING" || installJob?.status === "QUEUED"}
                        onClick={() => installRuntime(provider)}
                      >
                        <Wrench size={15} />
                        Runtime
                      </button>
                    )}
                    <button className="button" onClick={() => openConfigurationDialog(provider)}>
                      <Settings2 size={15} />
                      配置
                    </button>
                    <button className="button secondary" onClick={() => validate(provider)}>
                      <CheckCircle2 size={15} />
                      验证
                    </button>
                    <button className="button secondary" onClick={() => test(provider)}>
                      <TestTube2 size={15} />
                      测试
                    </button>
                    <button className="button secondary" onClick={() => toggle(provider)}>
                      <Power size={15} />
                      {provider.enabled ? "停用" : "启用"}
                    </button>
                    <button className="button danger" onClick={() => remove(provider)}>
                      <Trash2 size={15} />
                      删除
                    </button>
                    {installJob && (
                      <div className="progress-cell" style={{ minWidth: 320 }}>
                        <span className="muted">
                          {installJob.status}: {installJob.message}
                        </span>
                        <progress value={installJob.progress} max={100} />
                        {installJob.command && <span className="muted">命令: {installJob.command}</span>}
                        {installJob.output && (
                          <pre className="pre" style={{ marginTop: 8, maxHeight: 160, overflow: "auto" }}>
                            {installJob.output}
                          </pre>
                        )}
                      </div>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </section>

      {configDialog && (
        <div className="modal-backdrop">
          <section className="panel modal provider-config-modal">
            <h2>配置 {configDialog.provider.name}</h2>
            <div className="form-grid">
              {providerAcceptsApiKey(configDialog.provider) && (
                <label>
                  API Key
                  <input
                    type="password"
                    value={configDialog.form.apiKey}
                    onChange={(event) => updateConfigForm({ apiKey: event.target.value })}
                    placeholder="留空表示不更新密钥"
                    autoFocus
                  />
                </label>
              )}
              {configDialog.provider.provider_id === "sec_edgar" && (
                <label>
                  联系邮箱
                  <input
                    type="email"
                    value={configDialog.form.contactEmail}
                    onChange={(event) => updateConfigForm({ contactEmail: event.target.value })}
                  />
                </label>
              )}
              <label>
                Base URL
                <input
                  value={configDialog.form.baseUrl}
                  onChange={(event) => updateConfigForm({ baseUrl: event.target.value })}
                />
              </label>
              <label>
                Method
                <select
                  value={configDialog.form.method}
                  onChange={(event) => updateConfigForm({ method: event.target.value as "GET" | "POST" })}
                >
                  <option value="GET">GET</option>
                  <option value="POST">POST</option>
                </select>
              </label>
              <label>
                Auth Type
                <select value={configDialog.form.authType} onChange={(event) => updateConfigForm({ authType: event.target.value })}>
                  <option value="none">none</option>
                  <option value="api_key">api_key</option>
                  <option value="bearer">bearer</option>
                  <option value="basic">basic</option>
                </select>
              </label>
              <label>
                Timeout Seconds
                <input
                  type="number"
                  min={1}
                  value={configDialog.form.timeoutSeconds}
                  onChange={(event) => updateConfigForm({ timeoutSeconds: event.target.value })}
                />
              </label>
              <label>
                Retry Count
                <input
                  type="number"
                  min={0}
                  value={configDialog.form.retryCount}
                  onChange={(event) => updateConfigForm({ retryCount: event.target.value })}
                />
              </label>
              <label>
                Run Command
                <input
                  value={configDialog.form.runCommand}
                  onChange={(event) => updateConfigForm({ runCommand: event.target.value })}
                />
              </label>
              <label>
                Working Directory
                <input
                  value={configDialog.form.workingDirectory}
                  onChange={(event) => updateConfigForm({ workingDirectory: event.target.value })}
                />
              </label>
            </div>
            <div className="form-grid" style={{ marginTop: 14 }}>
              <JsonTextarea label="Headers" value={configDialog.form.headersJson} onChange={(value) => updateConfigForm({ headersJson: value })} />
              <JsonTextarea label="Query Params" value={configDialog.form.queryParamsJson} onChange={(value) => updateConfigForm({ queryParamsJson: value })} />
              <JsonTextarea label="Body Template" value={configDialog.form.bodyTemplateJson} onChange={(value) => updateConfigForm({ bodyTemplateJson: value })} />
              <JsonTextarea label="Health Check" value={configDialog.form.healthCheckConfigJson} onChange={(value) => updateConfigForm({ healthCheckConfigJson: value })} />
              <JsonTextarea label="Environment" value={configDialog.form.environmentJson} onChange={(value) => updateConfigForm({ environmentJson: value })} />
            </div>
            <div className="actions" style={{ marginTop: 16 }}>
              <button className="button" onClick={saveConfiguration}>
                <Save size={16} />
                保存配置
              </button>
              <button className="button secondary" onClick={() => setConfigDialog(null)}>
                取消
              </button>
            </div>
          </section>
        </div>
      )}

      {unresolvedRecords.length > 0 && (
        <section className="panel" style={{ marginTop: 16 }}>
          <h2>需要处理的 Provider</h2>
          {unresolvedRecords.map((record) => (
            <pre className="pre" key={record.provider_id} style={{ marginBottom: 10 }}>
              {record.actionable_message}
            </pre>
          ))}
        </section>
      )}

      {testResult && (
        <section className="panel" style={{ marginTop: 16 }}>
          <h2>测试诊断: {testResult.provider_id}</h2>
          <div className="diagnostic-grid">
            <Diagnostic label="Status" value={testResult.status} />
            <Diagnostic label="API key configured" value={formatBool(testResult.api_key_configured)} />
            <Diagnostic label="Package installed" value={formatBool(testResult.package_installed)} />
            <Diagnostic label="Version" value={testResult.package_version || "Not available"} />
            <Diagnostic label="Validation endpoint" value={testResult.validation_endpoint || "Not available"} />
            <Diagnostic label="HTTP status" value={testResult.http_status == null ? "Not available" : String(testResult.http_status)} />
            <Diagnostic label="Result count" value={formatResultCount(testResult.diagnostics)} />
            <Diagnostic label="Install command" value={testResult.install_command || "Not available"} />
            <Diagnostic label="Suggested fix" value={testResult.suggested_fix || testResult.message} />
            <Diagnostic label="Runner" value={testResult.runner_exists == null ? "Not available" : `${formatBool(testResult.runner_exists)} ${testResult.runner_path || ""}`} />
          </div>
          {testResult.response_excerpt && (
            <>
              <h2 style={{ marginTop: 16 }}>response excerpt</h2>
              <pre className="pre">{testResult.response_excerpt}</pre>
            </>
          )}
          {testResult.stderr && (
            <>
              <h2 style={{ marginTop: 16 }}>stderr</h2>
              <pre className="pre">{testResult.stderr}</pre>
            </>
          )}
        </section>
      )}

      {message && <pre className="pre" style={{ marginTop: 16 }}>{message}</pre>}
    </>
  );
}

function JsonTextarea({ label, value, onChange }: { label: string; value: string; onChange: (value: string) => void }) {
  return (
    <label>
      {label}
      <textarea value={value} onChange={(event) => onChange(event.target.value)} spellCheck={false} />
    </label>
  );
}

function Diagnostic({ label, value }: { label: string; value: string }) {
  return (
    <div className="diagnostic-item">
      <span className="muted">{label}</span>
      <strong>{value}</strong>
    </div>
  );
}

function createConfigForm(provider: ProviderConfig): ConfigForm {
  return {
    apiKey: "",
    contactEmail: currentContactEmail(provider),
    baseUrl: provider.base_url || defaultBaseUrl(provider.provider_id),
    method: provider.method || "GET",
    authType: provider.auth_type || (provider.auth_required ? "api_key" : "none"),
    headersJson: stringifyJson(editableHeaders(provider.headers)),
    queryParamsJson: stringifyJson(provider.query_params),
    bodyTemplateJson: stringifyJson(provider.body_template),
    healthCheckConfigJson: stringifyJson(provider.health_check_config),
    timeoutSeconds: String(provider.timeout_seconds || 15),
    retryCount: String(provider.retry_count || 1),
    runCommand: provider.run_command || "",
    workingDirectory: provider.working_directory || "",
    environmentJson: stringifyJson(provider.environment),
  };
}

function defaultBaseUrl(providerId: string): string {
  if (providerId === "firecrawl") return "https://api.firecrawl.dev/v1/scrape";
  return "";
}

function providerAcceptsApiKey(provider: ProviderConfig): boolean {
  return Boolean(provider.auth_required || provider.api_key_configured || provider.lifecycle_state === "API_KEY_REQUIRED");
}

function editableHeaders(headers: Record<string, string> | undefined): Record<string, string> {
  if (!headers) return {};
  return Object.fromEntries(
    Object.entries(headers).filter(([key, value]) => {
      const lowered = key.toLowerCase();
      const secretKey = ["authorization", "token", "secret", "password", "key"].some((marker) => lowered.includes(marker));
      return !(secretKey && value.includes("********"));
    }),
  );
}

function stringifyJson(value: Record<string, unknown> | Record<string, string> | undefined): string {
  if (!value || Object.keys(value).length === 0) return EMPTY_JSON;
  return JSON.stringify(value, null, 2);
}

function parseJsonObject(value: string, label: string): Record<string, unknown> {
  const trimmed = value.trim();
  if (!trimmed) return {};
  const parsed = JSON.parse(trimmed);
  if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
    throw new Error(`${label} 必须是 JSON object`);
  }
  return parsed as Record<string, unknown>;
}

function parseStringJsonObject(value: string, label: string): Record<string, string> {
  const parsed = parseJsonObject(value, label);
  return Object.fromEntries(Object.entries(parsed).map(([key, item]) => [key, String(item)]));
}

function formatJson(value: Record<string, unknown> | undefined): string {
  if (!value || Object.keys(value).length === 0) return "Not available";
  return JSON.stringify(value);
}

function formatBool(value: boolean | null | undefined): string {
  if (value == null) return "Not available";
  return value ? "true" : "false";
}

function formatResultCount(diagnostics: Record<string, unknown> | undefined): string {
  const value = diagnostics?.result_count;
  return typeof value === "number" ? String(value) : "Not available";
}

function formatApiKeyState(value: string | undefined): string {
  if (!value) return "Not available";
  if (value === "configured") return "已配置";
  if (value === "missing") return "缺失";
  if (value === "not_required") return "不需要";
  return value;
}

function formatDateTime(value: string | null | undefined): string {
  if (!value) return "Not available";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  const hour = String(date.getHours()).padStart(2, "0");
  const minute = String(date.getMinutes()).padStart(2, "0");
  const second = String(date.getSeconds()).padStart(2, "0");
  return `${year}-${month}-${day} ${hour}:${minute}:${second}`;
}

function formatDuration(seconds: number): string {
  const clamped = Math.max(0, seconds);
  const hours = Math.floor(clamped / 3600);
  const minutes = Math.floor((clamped % 3600) / 60);
  if (hours > 0) return `${hours}h ${minutes}m`;
  return `${minutes}m`;
}

function currentContactEmail(provider: ProviderConfig): string {
  const metadataEmail = typeof provider.metadata?.["contact_email"] === "string" ? provider.metadata["contact_email"] : "";
  if (metadataEmail) return metadataEmail;
  const userAgent = provider.headers?.["User-Agent"] || "";
  if (userAgent.includes("(") && userAgent.includes(")")) {
    return userAgent.split("(").pop()?.split(")")[0]?.trim() || "";
  }
  return "";
}

function isInstallJob(value: ProviderInstallJob | Record<string, unknown>): value is ProviderInstallJob {
  return typeof value.job_id === "string" && typeof value.provider_id === "string";
}
