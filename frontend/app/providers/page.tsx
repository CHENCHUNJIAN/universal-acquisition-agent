"use client";

import { useEffect, useState } from "react";
import { CheckCircle2, Download, KeyRound, Power, RefreshCw, ShieldAlert, TestTube2, Trash2 } from "lucide-react";
import { ProviderConfig, ProviderHealthRecord, ProviderInstallJob, ProviderTestResult, apiGet, apiSend } from "../lib/api";

export default function ProvidersPage() {
  const [providers, setProviders] = useState<ProviderConfig[]>([]);
  const [health, setHealth] = useState<ProviderHealthRecord[]>([]);
  const [message, setMessage] = useState("");
  const [testResult, setTestResult] = useState<ProviderTestResult | null>(null);
  const [apiKeyProvider, setApiKeyProvider] = useState<ProviderConfig | null>(null);
  const [apiKey, setApiKey] = useState("");
  const [installJobs, setInstallJobs] = useState<Record<string, ProviderInstallJob>>({});

  async function load() {
    const [providerData, healthData] = await Promise.all([
      apiGet<ProviderConfig[]>("/api/providers"),
      apiGet<ProviderHealthRecord[]>("/api/providers/health")
    ]);
    setProviders(providerData);
    setHealth(healthData);
  }

  useEffect(() => { load(); }, []);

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
  }

  async function install(provider: ProviderConfig) {
    const ok = window.confirm(`确认安装 ${provider.name} 的本地依赖吗？安装过程会调用当前 Python 环境的 pip。`);
    if (!ok) return;
    const job = await apiSend<ProviderInstallJob | Record<string, unknown>>(`/api/providers/${provider.provider_id}/install`, "POST", { confirm: true });
    if (isInstallJob(job)) {
      setInstallJobs((current) => ({ ...current, [provider.provider_id]: job }));
      pollInstallJob(provider.provider_id, job.job_id);
    } else {
      setMessage(JSON.stringify(job, null, 2));
    }
  }

  async function pollInstallJob(providerId: string, jobId: string) {
    const timer = window.setInterval(async () => {
      const job = await apiGet<ProviderInstallJob>(`/api/provider-install-jobs/${jobId}`);
      setInstallJobs((current) => ({ ...current, [providerId]: job }));
      if (["COMPLETED", "FAILED"].includes(job.status)) {
        window.clearInterval(timer);
        setMessage(JSON.stringify(job, null, 2));
        await load();
      }
    }, 1500);
  }

  async function saveApiKey() {
    if (!apiKeyProvider) return;
    const result = await apiSend<Record<string, unknown>>(`/api/providers/${apiKeyProvider.provider_id}/api-key`, "POST", { api_key: apiKey });
    setMessage(JSON.stringify(result, null, 2));
    setApiKey("");
    setApiKeyProvider(null);
    await load();
  }

  return (
    <>
      <div className="topbar">
        <div>
          <h1>Provider 健康仪表盘</h1>
          <div className="muted">公共采集只使用真实 Provider。缺依赖可安装，缺 API Key 可在这里安全保存。</div>
        </div>
        <button className="button secondary" onClick={load}><RefreshCw size={16} />刷新</button>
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
              <th>Last Failure</th>
              <th>Latency</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            {providers.map((provider) => {
              const record = health.find((item) => item.provider_id === provider.provider_id);
              const ready = provider.lifecycle_state === "READY";
              const needsInstall = provider.lifecycle_state === "NOT_INSTALLED";
              const needsApiKey = provider.lifecycle_state === "API_KEY_REQUIRED";
              const installJob = installJobs[provider.provider_id];
              return (
                <tr key={provider.provider_id}>
                  <td>
                    <strong>{provider.name}</strong><br />
                    <span className="muted">{provider.provider_id}</span><br />
                    <span className={`pill ${ready ? "ok" : "warn"}`}>{ready ? <CheckCircle2 size={14} /> : <ShieldAlert size={14} />}{provider.lifecycle_state}</span>
                  </td>
                  <td>{record?.installed ? "已安装" : "未安装"}</td>
                  <td>{record?.version || "-"}</td>
                  <td>{record?.api_key === "configured" ? "已配置" : "缺失"}</td>
                  <td>{record?.health || provider.health_status}</td>
                  <td>{formatJson(record?.quota)}</td>
                  <td>{record?.last_success || "-"}</td>
                  <td>{record?.last_failure || "-"}</td>
                  <td>{record?.latency_ms == null ? "-" : `${record.latency_ms} ms`}</td>
                  <td className="actions">
                    {needsInstall && <button className="button" disabled={installJob?.status === "RUNNING" || installJob?.status === "QUEUED"} onClick={() => install(provider)}><Download size={15} />安装依赖</button>}
                    {needsApiKey && <button className="button" onClick={() => setApiKeyProvider(provider)}><KeyRound size={15} />配置 API Key</button>}
                    <button className="button secondary" onClick={() => validate(provider)}><CheckCircle2 size={15} />一键验证</button>
                    <button className="button secondary" onClick={() => test(provider)}><TestTube2 size={15} />测试</button>
                    <button className="button secondary" onClick={() => toggle(provider)}><Power size={15} />{provider.enabled ? "停用" : "启用"}</button>
                    <button className="button danger" onClick={() => remove(provider)}><Trash2 size={15} />删除</button>
                    {installJob && (
                      <span className="progress-cell">
                        <span className="muted">{installJob.status}: {installJob.message}</span>
                        <progress value={installJob.progress} max={100} />
                      </span>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </section>

      {apiKeyProvider && (
        <div className="modal-backdrop">
          <section className="panel modal">
            <h2>配置 API Key：{apiKeyProvider.name}</h2>
            <div className="muted">API Key 会保存到项目根目录 .env，并在当前后端进程中立即生效。页面不会显示完整 Key。</div>
            <label style={{ marginTop: 14 }}>API Key
              <input type="password" value={apiKey} onChange={(event) => setApiKey(event.target.value)} placeholder="请输入 API Key" autoFocus />
            </label>
            <div className="actions" style={{ marginTop: 16 }}>
              <button className="button" onClick={saveApiKey}><KeyRound size={16} />保存 API Key</button>
              <button className="button secondary" onClick={() => { setApiKey(""); setApiKeyProvider(null); }}>取消</button>
            </div>
          </section>
        </div>
      )}

      {health.some((record) => record.lifecycle_state !== "READY") && (
        <section className="panel" style={{ marginTop: 16 }}>
          <h2>需要处理的 Provider</h2>
          {health.filter((record) => record.lifecycle_state !== "READY").map((record) => (
            <pre className="pre" key={record.provider_id} style={{ marginBottom: 10 }}>{record.actionable_message}</pre>
          ))}
        </section>
      )}
      {testResult && (
        <section className="panel" style={{ marginTop: 16 }}>
          <h2>测试诊断：{testResult.provider_id}</h2>
          <div className="diagnostic-grid">
            <Diagnostic label="Status" value={testResult.status} />
            <Diagnostic label="Package installed" value={formatBool(testResult.package_installed)} />
            <Diagnostic label="Version" value={testResult.package_version || "-"} />
            <Diagnostic label="Install command" value={testResult.install_command || "-"} />
            <Diagnostic label="Suggested fix" value={testResult.suggested_fix || testResult.message} />
            <Diagnostic label="Runner" value={testResult.runner_exists == null ? "-" : `${formatBool(testResult.runner_exists)} ${testResult.runner_path || ""}`} />
          </div>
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

function Diagnostic({ label, value }: { label: string; value: string }) {
  return (
    <div className="diagnostic-item">
      <span className="muted">{label}</span>
      <strong>{value}</strong>
    </div>
  );
}

function formatJson(value: Record<string, unknown> | undefined): string {
  if (!value || Object.keys(value).length === 0) return "-";
  return JSON.stringify(value);
}

function formatBool(value: boolean | null | undefined): string {
  if (value == null) return "-";
  return value ? "true" : "false";
}

function isInstallJob(value: ProviderInstallJob | Record<string, unknown>): value is ProviderInstallJob {
  return typeof value.job_id === "string" && typeof value.provider_id === "string";
}
