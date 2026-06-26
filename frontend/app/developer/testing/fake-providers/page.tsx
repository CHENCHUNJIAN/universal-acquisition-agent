"use client";

import { FormEvent, useState } from "react";
import { FlaskConical, RefreshCw } from "lucide-react";
import { apiSend } from "../../../lib/api";

export default function FakeProvidersPage() {
  const [result, setResult] = useState<Record<string, unknown> | null>(null);
  const [form, setForm] = useState({
    task_type: "web_search",
    query: "infrastructure smoke test",
    urls: "",
    max_results: 2,
    max_depth: 1,
    output_formats: "json,markdown,html"
  });

  async function submit(event: FormEvent) {
    event.preventDefault();
    const payload = {
      ...form,
      urls: split(form.urls),
      output_formats: split(form.output_formats),
      save_raw: true,
      save_html: true,
      save_markdown: true
    };
    setResult(await apiSend("/api/developer/testing/fake-providers/acquire", "POST", payload));
  }

  return (
    <>
      <div className="topbar">
        <div>
          <h1>开发测试 Fake Providers</h1>
          <div className="muted">这个页面只用于基础设施测试。首页和公共 API 永远不会自动切换到 Fake Provider。</div>
        </div>
      </div>
      <div className="grid">
        <form className="panel span-6" onSubmit={submit}>
          <h2>生成测试数据</h2>
          <div className="form-grid">
            <label>任务类型<input value={form.task_type} onChange={(event) => setForm({ ...form, task_type: event.target.value })} /></label>
            <label>查询词<input value={form.query} onChange={(event) => setForm({ ...form, query: event.target.value })} /></label>
            <label>URLs<input value={form.urls} onChange={(event) => setForm({ ...form, urls: event.target.value })} /></label>
            <label>最多结果数<input type="number" value={form.max_results} onChange={(event) => setForm({ ...form, max_results: Number(event.target.value) })} /></label>
            <label>抓取深度<input type="number" value={form.max_depth} onChange={(event) => setForm({ ...form, max_depth: Number(event.target.value) })} /></label>
            <label>导出格式<input value={form.output_formats} onChange={(event) => setForm({ ...form, output_formats: event.target.value })} /></label>
          </div>
          <div className="actions" style={{ marginTop: 16 }}>
            <button className="button"><FlaskConical size={16} />运行 Fake 测试</button>
            <button className="button secondary" type="button" onClick={() => setResult(null)}><RefreshCw size={16} />清空</button>
          </div>
        </form>
        <section className="panel span-6">
          <h2>Fake 测试结果</h2>
          <pre className="pre">{result ? JSON.stringify(result, null, 2) : "尚未运行。"}</pre>
        </section>
      </div>
    </>
  );
}

function split(value: string): string[] {
  return value.split(",").map((item) => item.trim()).filter(Boolean);
}
