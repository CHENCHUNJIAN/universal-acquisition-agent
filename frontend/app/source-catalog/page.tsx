"use client";

import { useEffect, useState } from "react";
import { RefreshCw, TestTube2 } from "lucide-react";
import { SourceCatalogItem, apiGet, apiSend } from "../lib/api";

export default function SourceCatalogPage() {
  const [sources, setSources] = useState<SourceCatalogItem[]>([]);
  const [message, setMessage] = useState("");

  async function load() {
    setSources(await apiGet<SourceCatalogItem[]>("/api/sources"));
  }

  useEffect(() => { load(); }, []);

  async function testSource(source: SourceCatalogItem) {
    const result = await apiSend<Record<string, unknown>>(`/api/sources/${source.source_id}/test`, "POST", {});
    setMessage(JSON.stringify(result, null, 2));
    await load();
  }

  return (
    <>
      <div className="topbar">
        <div>
          <h1>源目录</h1>
          <div className="muted">查看数据源状态，以及 Decision Engine 用于评分的可靠性、成本、配额、速度和认证字段。</div>
        </div>
        <button className="button secondary" onClick={load}><RefreshCw size={16} />刷新</button>
      </div>
      <section className="panel">
        <table>
          <thead>
            <tr>
              <th>Source</th>
              <th>Intent / Capability</th>
              <th>Reliability</th>
              <th>Cost</th>
              <th>Quota</th>
              <th>Health</th>
              <th>Latency</th>
              <th>Auth</th>
              <th>Priority</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            {sources.map((source) => (
              <tr key={source.source_id}>
                <td><strong>{source.name}</strong><br /><span className="muted">{source.source_id}</span><br />{source.provider_type}</td>
                <td>
                  <strong>{source.supported_intents.join(", ") || "-"}</strong><br />
                  <span className="muted">{source.supported_capabilities.join(", ") || "-"}</span>
                </td>
                <td>{source.reliability_level}</td>
                <td>{formatJson(source.cost_profile)}</td>
                <td>{formatJson(source.quota_status)}</td>
                <td><span className={`pill ${source.configuration_status === "ready" ? "ok" : "warn"}`}>{source.provider_lifecycle_state}</span></td>
                <td>{formatJson(source.latency)}</td>
                <td>{source.authentication_state}</td>
                <td>{source.priority}</td>
                <td><button className="button secondary" onClick={() => testSource(source)}><TestTube2 size={15} />测试</button></td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
      {sources.some((source) => source.setup_required) && (
        <section className="panel" style={{ marginTop: 16 }}>
          <h2>需要配置的数据源</h2>
          {sources.filter((source) => source.setup_required).map((source) => (
            <pre className="pre" key={source.source_id}>{source.actionable_message}</pre>
          ))}
        </section>
      )}
      {message && <pre className="pre" style={{ marginTop: 16 }}>{message}</pre>}
    </>
  );
}

function formatJson(value: Record<string, unknown>): string {
  if (!value || Object.keys(value).length === 0) return "-";
  return JSON.stringify(value);
}
