"use client";

import { FormEvent, useState } from "react";
import { Play, RefreshCw } from "lucide-react";
import { apiSend } from "./lib/api";

const intents = [
  { label: "新闻采集", taskType: "news_search", placeholder: "例如：AI agent infrastructure" },
  { label: "主题研究", taskType: "web_search", placeholder: "例如：OpenAI enterprise strategy 2026" },
  { label: "URL 抓取", taskType: "web_crawl", placeholder: "请输入下方 URLs" },
  { label: "金融数据", taskType: "financial_data", placeholder: "例如：MSFT 或 Microsoft" },
  { label: "公司公告", taskType: "company_filings", placeholder: "例如：Apple Inc" },
  { label: "媒体采集", taskType: "media_fetch", placeholder: "例如：AI podcast" }
];

export default function HomePage() {
  const [result, setResult] = useState<Record<string, unknown> | null>(null);
  const [loading, setLoading] = useState(false);
  const [form, setForm] = useState({
    intent: intents[0].label,
    task_type: intents[0].taskType,
    query: "AI agent infrastructure",
    keywords: "",
    urls: "",
    date_from: "",
    date_to: "",
    max_results: 5,
    output_formats: "json,markdown,html"
  });

  async function submit(event: FormEvent) {
    event.preventDefault();
    setLoading(true);
    setResult(null);
    const payload = {
      task_type: form.task_type,
      query: form.query || null,
      keywords: split(form.keywords),
      urls: split(form.urls),
      date_from: form.date_from || null,
      date_to: form.date_to || null,
      max_results: form.max_results,
      save_raw: true,
      save_html: true,
      save_markdown: true,
      output_formats: split(form.output_formats)
    };
    try {
      setResult(await apiSend("/api/acquire", "POST", payload));
    } finally {
      setLoading(false);
    }
  }

  function chooseIntent(label: string) {
    const intent = intents.find((item) => item.label === label) || intents[0];
    setForm({ ...form, intent: intent.label, task_type: intent.taskType, query: intent.taskType === "web_crawl" ? "" : form.query });
  }

  const activeIntent = intents.find((item) => item.label === form.intent) || intents[0];

  return (
    <>
      <div className="topbar">
        <div>
          <h1>你想采集什么？</h1>
          <div className="muted">首页只使用真实 Provider。Provider 未 READY 时，会显示需要配置 API Key 或安装依赖的明确提示。</div>
        </div>
      </div>
      <div className="grid">
        <form className="panel span-8" onSubmit={submit}>
          <h2>新建采集任务</h2>
          <div className="form-grid">
            <label>采集意图
              <select value={form.intent} onChange={(event) => chooseIntent(event.target.value)}>
                {intents.map((intent) => <option key={intent.label}>{intent.label}</option>)}
              </select>
            </label>
            <label>目标 / 查询词
              <input placeholder={activeIntent.placeholder} value={form.query} onChange={(event) => setForm({ ...form, query: event.target.value })} />
            </label>
            <label>关键词，用英文逗号分隔
              <input placeholder="agent, infrastructure, model" value={form.keywords} onChange={(event) => setForm({ ...form, keywords: event.target.value })} />
            </label>
            <label>URLs，用英文逗号分隔
              <input placeholder="https://example.com/report" value={form.urls} onChange={(event) => setForm({ ...form, urls: event.target.value })} />
            </label>
            <label>开始日期
              <input type="date" value={form.date_from} onChange={(event) => setForm({ ...form, date_from: event.target.value })} />
            </label>
            <label>结束日期
              <input type="date" value={form.date_to} onChange={(event) => setForm({ ...form, date_to: event.target.value })} />
            </label>
            <label>最多结果数
              <input type="number" min={1} max={50} value={form.max_results} onChange={(event) => setForm({ ...form, max_results: Number(event.target.value) })} />
            </label>
            <label>导出格式
              <input value={form.output_formats} onChange={(event) => setForm({ ...form, output_formats: event.target.value })} />
            </label>
          </div>
          <div className="actions" style={{ marginTop: 16 }}>
            <button className="button" disabled={loading}><Play size={16} />运行</button>
            <button className="button secondary" type="button" onClick={() => setResult(null)}><RefreshCw size={16} />清空结果</button>
          </div>
        </form>
        <section className="panel span-4">
          <h2>运行结果</h2>
          <pre className="pre">{result ? JSON.stringify(result, null, 2) : "还没有运行任务。"}</pre>
        </section>
      </div>
    </>
  );
}

function split(value: string): string[] {
  return value.split(",").map((item) => item.trim()).filter(Boolean);
}
