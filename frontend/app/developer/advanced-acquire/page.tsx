"use client";

import { FormEvent, useState } from "react";
import { Play, RefreshCw } from "lucide-react";
import { ProviderSelectionHelp } from "../../components/ProviderSelectionHelp";
import { apiSend } from "../../lib/api";

const taskTypes = ["web_search", "news_search", "web_crawl", "adaptive_crawl", "financial_data", "company_filings", "custom_api_fetch", "media_fetch"];

export default function AdvancedAcquirePage() {
  const [result, setResult] = useState<Record<string, unknown> | null>(null);
  const [loading, setLoading] = useState(false);
  const [form, setForm] = useState({
    task_type: "news_search",
    query: "AI agent infrastructure",
    urls: "",
    preferred_providers: "",
    max_results: 5,
    max_depth: 1,
    fallback_enabled: true,
    output_formats: "json,markdown,html"
  });

  async function submit(event: FormEvent) {
    event.preventDefault();
    setLoading(true);
    setResult(null);
    const payload = {
      task_type: form.task_type,
      query: form.query || null,
      urls: split(form.urls),
      preferred_providers: split(form.preferred_providers),
      max_results: form.max_results,
      max_depth: form.max_depth,
      fallback_enabled: form.fallback_enabled,
      save_raw: true,
      save_html: true,
      save_markdown: true,
      output_formats: split(form.output_formats)
    };
    try {
      setResult(await apiSend<Record<string, unknown>>("/api/acquire", "POST", payload));
    } finally {
      setLoading(false);
    }
  }

  return (
    <>
      <div className="topbar">
        <div>
          <h1>Advanced Acquire</h1>
          <div className="muted">开发者高级 API。这里可以直接指定 task_type、provider、depth 和 fallback。</div>
        </div>
      </div>
      <div className="grid">
        <form className="panel span-8" onSubmit={submit}>
          <div className="form-grid">
            <label>task_type
              <select value={form.task_type} onChange={(event) => setForm({ ...form, task_type: event.target.value })}>
                {taskTypes.map((type) => <option key={type}>{type}</option>)}
              </select>
            </label>
            <label>query
              <input value={form.query} onChange={(event) => setForm({ ...form, query: event.target.value })} />
            </label>
            <label>urls
              <input value={form.urls} onChange={(event) => setForm({ ...form, urls: event.target.value })} placeholder="https://example.com" />
            </label>
            <label>preferred_providers
              <input value={form.preferred_providers} onChange={(event) => setForm({ ...form, preferred_providers: event.target.value })} placeholder="newsapi,tavily" />
            </label>
            <label>max_results
              <input type="number" min={1} max={100} value={form.max_results} onChange={(event) => setForm({ ...form, max_results: Number(event.target.value) })} />
            </label>
            <label>max_depth
              <input type="number" min={1} max={5} value={form.max_depth} onChange={(event) => setForm({ ...form, max_depth: Number(event.target.value) })} />
            </label>
            <label>output_formats
              <input value={form.output_formats} onChange={(event) => setForm({ ...form, output_formats: event.target.value })} />
            </label>
            <label className="check"><input type="checkbox" checked={form.fallback_enabled} onChange={(event) => setForm({ ...form, fallback_enabled: event.target.checked })} />fallback_enabled</label>
          </div>
          <div className="actions" style={{ marginTop: 16 }}>
            <button className="button" disabled={loading}><Play size={16} />运行</button>
            <button className="button secondary" type="button" onClick={() => setResult(null)}><RefreshCw size={16} />清空</button>
          </div>
        </form>
        <section className="panel span-4">
          <h2>结果</h2>
          <pre className="pre">{result ? JSON.stringify(result, null, 2) : "No result yet."}</pre>
        </section>
        <ProviderSelectionHelp />
      </div>
    </>
  );
}

function split(value: string): string[] {
  return value.split(",").map((item) => item.trim()).filter(Boolean);
}
