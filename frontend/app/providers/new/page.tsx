"use client";

import { FormEvent, useState } from "react";
import { Save } from "lucide-react";
import { apiSend } from "../../lib/api";

export default function NewProviderPage() {
  const [message, setMessage] = useState("");
  const [form, setForm] = useState({
    provider_id: "custom_news_api",
    name: "Custom News API",
    provider_type: "custom_api",
    enabled: true,
    priority: 40,
    supported_task_types: "custom_api_fetch,news_search",
    auth_type: "none",
    base_url: "https://example.com/api/search",
    method: "GET",
    headers: "{}",
    query_params: "{}",
    body_template: "{}",
    response_mapping: "{\"items_path\":\"$.articles[*]\",\"title\":\"$.title\",\"url\":\"$.url\",\"content\":\"$.description\"}",
    rate_limit_per_minute: 60,
    timeout_seconds: 15,
    retry_count: 1,
    execution_type: "",
    install_command: "",
    run_command: "",
    health_check_command: "",
    working_directory: "",
    environment: "{}",
    fake_mode: false
  });

  async function submit(event: FormEvent) {
    event.preventDefault();
    const payload = {
      ...form,
      supported_task_types: split(form.supported_task_types),
      headers: parseJson(form.headers),
      query_params: parseJson(form.query_params),
      body_template: parseJson(form.body_template),
      response_mapping: parseJson(form.response_mapping),
      environment: parseJson(form.environment),
      execution_type: form.execution_type || null,
      install_command: form.install_command || null,
      run_command: form.run_command || null,
      health_check_command: form.health_check_command || null,
      working_directory: form.working_directory || null
    };
    const result = await apiSend("/api/providers", "POST", payload);
    setMessage(JSON.stringify(result, null, 2));
  }

  return (
    <>
      <div className="topbar"><div><h1>新增 Provider</h1><div className="muted">注册真实 API、开放源代码工具或企业内部连接器。Fake Provider 只在开发测试页面使用。</div></div></div>
      <form className="panel" onSubmit={submit}>
        <div className="form-grid">
          <label>名称<input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></label>
          <label>Provider ID<input value={form.provider_id} onChange={(e) => setForm({ ...form, provider_id: e.target.value })} /></label>
          <label>Provider type<select value={form.provider_type} onChange={(e) => setForm({ ...form, provider_type: e.target.value })}><option>custom_api</option><option>custom_search</option><option>open_source_tool</option><option>data_api</option><option>browser</option><option>media</option></select></label>
          <label>HTTP method<select value={form.method} onChange={(e) => setForm({ ...form, method: e.target.value })}><option>GET</option><option>POST</option></select></label>
          <label>Auth type<select value={form.auth_type} onChange={(e) => setForm({ ...form, auth_type: e.target.value })}><option value="none">None</option><option value="api_key">API Key</option><option value="bearer">Bearer Token</option><option value="basic">Basic Auth</option></select></label>
          <label>Base URL<input value={form.base_url} onChange={(e) => setForm({ ...form, base_url: e.target.value })} /></label>
          <label>Supported tasks<input value={form.supported_task_types} onChange={(e) => setForm({ ...form, supported_task_types: e.target.value })} /></label>
          <label>Priority<input type="number" value={form.priority} onChange={(e) => setForm({ ...form, priority: Number(e.target.value) })} /></label>
          <label>Rate limit<input type="number" value={form.rate_limit_per_minute} onChange={(e) => setForm({ ...form, rate_limit_per_minute: Number(e.target.value) })} /></label>
          <label>Timeout<input type="number" value={form.timeout_seconds} onChange={(e) => setForm({ ...form, timeout_seconds: Number(e.target.value) })} /></label>
          <label>Retry count<input type="number" value={form.retry_count} onChange={(e) => setForm({ ...form, retry_count: Number(e.target.value) })} /></label>
          <label>Execution type<input value={form.execution_type} onChange={(e) => setForm({ ...form, execution_type: e.target.value })} /></label>
          <label>Install command<input value={form.install_command} onChange={(e) => setForm({ ...form, install_command: e.target.value })} /></label>
          <label>Run command<input value={form.run_command} onChange={(e) => setForm({ ...form, run_command: e.target.value })} /></label>
          <label>Health check command<input value={form.health_check_command} onChange={(e) => setForm({ ...form, health_check_command: e.target.value })} /></label>
          <label>Working directory<input value={form.working_directory} onChange={(e) => setForm({ ...form, working_directory: e.target.value })} /></label>
          <label>Headers JSON<textarea value={form.headers} onChange={(e) => setForm({ ...form, headers: e.target.value })} /></label>
          <label>Query params JSON<textarea value={form.query_params} onChange={(e) => setForm({ ...form, query_params: e.target.value })} /></label>
          <label>Body template JSON<textarea value={form.body_template} onChange={(e) => setForm({ ...form, body_template: e.target.value })} /></label>
          <label>Response mapping JSON<textarea value={form.response_mapping} onChange={(e) => setForm({ ...form, response_mapping: e.target.value })} /></label>
          <label>Environment JSON<textarea value={form.environment} onChange={(e) => setForm({ ...form, environment: e.target.value })} /></label>
          <label className="check"><input type="checkbox" checked={form.enabled} onChange={(e) => setForm({ ...form, enabled: e.target.checked })} />启用</label>
        </div>
        <div className="actions" style={{ marginTop: 16 }}><button className="button"><Save size={16} />Save Provider</button></div>
      </form>
      {message && <pre className="pre" style={{ marginTop: 16 }}>{message}</pre>}
    </>
  );
}

function split(value: string): string[] {
  return value.split(",").map((item) => item.trim()).filter(Boolean);
}

function parseJson(value: string): Record<string, unknown> {
  return value ? JSON.parse(value) : {};
}
