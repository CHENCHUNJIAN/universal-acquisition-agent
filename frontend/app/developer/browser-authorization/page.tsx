"use client";

import { FormEvent, useEffect, useState } from "react";
import { Save } from "lucide-react";
import { BrowserPolicy, apiGet, apiSend } from "../../lib/api";

const defaultPolicy: BrowserPolicy = {
  enabled: false,
  mode: "manual_approve",
  allowed_domains: [],
  allow_login: false,
  allow_click: true,
  allow_download: true,
  allow_form_submit: false
};

export default function BrowserAuthorizationPage() {
  const [policy, setPolicy] = useState<BrowserPolicy>(defaultPolicy);
  const [domains, setDomains] = useState("");
  const [message, setMessage] = useState("");

  useEffect(() => {
    apiGet<BrowserPolicy>("/api/browser/policies").then((data) => {
      setPolicy(data);
      setDomains(data.allowed_domains.join(", "));
    });
  }, []);

  async function save(event: FormEvent) {
    event.preventDefault();
    const payload = { ...policy, allowed_domains: split(domains) };
    const result = await apiSend<BrowserPolicy>("/api/browser/policies", "PUT", payload);
    setPolicy(result);
    setDomains(result.allowed_domains.join(", "));
    setMessage("Browser authorization policy saved.");
  }

  return (
    <>
      <div className="topbar">
        <div>
          <h1>Browser Authorization</h1>
          <div className="muted">浏览器自动化默认关闭。登录、下载、表单提交和允许域名都必须显式授权。</div>
        </div>
      </div>
      <form className="panel span-8" onSubmit={save}>
        <div className="checks">
          <label className="check"><input type="checkbox" checked={policy.enabled} onChange={(event) => setPolicy({ ...policy, enabled: event.target.checked })} />启用浏览器自动化</label>
          <label className="check"><input type="checkbox" checked={policy.allow_login} onChange={(event) => setPolicy({ ...policy, allow_login: event.target.checked })} />允许登录</label>
          <label className="check"><input type="checkbox" checked={policy.allow_click} onChange={(event) => setPolicy({ ...policy, allow_click: event.target.checked })} />允许点击</label>
          <label className="check"><input type="checkbox" checked={policy.allow_download} onChange={(event) => setPolicy({ ...policy, allow_download: event.target.checked })} />允许下载</label>
          <label className="check"><input type="checkbox" checked={policy.allow_form_submit} onChange={(event) => setPolicy({ ...policy, allow_form_submit: event.target.checked })} />允许提交表单</label>
        </div>
        <div className="form-grid" style={{ marginTop: 16 }}>
          <label>授权模式
            <select value={policy.mode} onChange={(event) => setPolicy({ ...policy, mode: event.target.value })}>
              <option value="manual_approve">manual_approve</option>
              <option value="deny_by_default">deny_by_default</option>
            </select>
          </label>
          <label>允许域名，用英文逗号分隔
            <input value={domains} onChange={(event) => setDomains(event.target.value)} placeholder="example.com, docs.example.com" />
          </label>
        </div>
        <div className="actions" style={{ marginTop: 16 }}>
          <button className="button"><Save size={16} />保存策略</button>
        </div>
      </form>
      {message && <pre className="pre" style={{ marginTop: 16 }}>{message}</pre>}
    </>
  );
}

function split(value: string): string[] {
  return value.split(",").map((item) => item.trim()).filter(Boolean);
}
