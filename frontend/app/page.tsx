"use client";

import { FormEvent, useState } from "react";
import { ExternalLink, Play, RefreshCw } from "lucide-react";
import { ProviderSelectionHelp } from "./components/ProviderSelectionHelp";
import { DecisionTrace, TaskRecord, apiSend } from "./lib/api";

const intents = [
  { label: "AI 新闻", value: "collect_ai_news", placeholder: "例如：AI agent infrastructure" },
  { label: "AI 公司", value: "research_ai_company", placeholder: "例如：OpenAI" },
  { label: "AI 模型", value: "research_ai_model", placeholder: "例如：GPT-5" },
  { label: "AI 产品", value: "research_ai_product", placeholder: "例如：Cursor coding agent" },
  { label: "AI 论文", value: "research_ai_paper", placeholder: "例如：agentic retrieval" },
  { label: "AI 政策", value: "research_ai_policy", placeholder: "例如：AI regulation China US EU" },
  { label: "AI 投资", value: "research_ai_investment", placeholder: "例如：AI infrastructure funding" },
  { label: "主题研究", value: "research_topic", placeholder: "例如：enterprise AI adoption" },
  { label: "URL 抓取", value: "crawl_url", placeholder: "目标可留空，在 URL 中填写" },
  { label: "金融数据", value: "fetch_financial_data", placeholder: "例如：MSFT" }
];

type ResultItem = {
  title?: string | null;
  summary?: string | null;
  content?: string | null;
  source_name?: string | null;
  original_url?: string | null;
  url?: string | null;
  source_reliability?: { level?: string; reason?: string; source_type?: string };
  metadata?: Record<string, unknown>;
};

export default function HomePage() {
  const [result, setResult] = useState<TaskRecord | null>(null);
  const [loading, setLoading] = useState(false);
  const [form, setForm] = useState({
    intent: "collect_ai_news",
    target: "AI agent infrastructure",
    keywords: "",
    urls: "",
    date_from: "",
    date_to: "",
    limit: 5,
    decision_policy: "balanced",
    preferred_data_sources: "",
    excluded_data_sources: "",
    min_reliability_level: "",
    output_formats: "json,markdown,html"
  });

  async function submit(event: FormEvent) {
    event.preventDefault();
    setLoading(true);
    setResult(null);
    const payload = {
      intent: form.intent,
      target: form.target,
      decision_policy: form.decision_policy || undefined,
      keywords: split(form.keywords),
      scope: {
        date_from: form.date_from || null,
        date_to: form.date_to || null,
        language: "zh",
        region: null,
        limit: form.limit
      },
      urls: split(form.urls),
      preferred_data_sources: split(form.preferred_data_sources),
      excluded_data_sources: split(form.excluded_data_sources),
      constraints: {
        min_reliability_level: form.min_reliability_level || null,
        allow_paid_sources: true,
        allow_browser_automation: false
      },
      output_formats: split(form.output_formats)
    };
    try {
      setResult(await apiSend<TaskRecord>("/api/tasks/submit", "POST", payload));
    } finally {
      setLoading(false);
    }
  }

  const activeIntent = intents.find((item) => item.value === form.intent) || intents[0];
  const items = extractItems(result);

  return (
    <>
      <div className="topbar">
        <div>
          <h1>你想采集什么？</h1>
          <div className="muted">首页使用 UIAP Product API。选择业务意图和目标后，Provider、路由和回退由平台自动处理。</div>
        </div>
      </div>
      <div className="grid">
        <form className="panel span-8" onSubmit={submit}>
          <h2>新建采集任务</h2>
          <div className="form-grid">
            <label>采集意图
              <select value={form.intent} onChange={(event) => setForm({ ...form, intent: event.target.value })}>
                {intents.map((intent) => <option key={intent.value} value={intent.value}>{intent.label}</option>)}
              </select>
            </label>
            <label>目标
              <input placeholder={activeIntent.placeholder} value={form.target} onChange={(event) => setForm({ ...form, target: event.target.value })} />
            </label>
            <label>关键词，用英文逗号分隔
              <input placeholder="agent, infrastructure, model" value={form.keywords} onChange={(event) => setForm({ ...form, keywords: event.target.value })} />
            </label>
            <label>URL，用英文逗号分隔
              <input placeholder="https://example.com/report" value={form.urls} onChange={(event) => setForm({ ...form, urls: event.target.value })} />
            </label>
            <label>开始日期
              <input type="date" value={form.date_from} onChange={(event) => setForm({ ...form, date_from: event.target.value })} />
            </label>
            <label>结束日期
              <input type="date" value={form.date_to} onChange={(event) => setForm({ ...form, date_to: event.target.value })} />
            </label>
            <label>最多结果数
              <input type="number" min={1} max={50} value={form.limit} onChange={(event) => setForm({ ...form, limit: Number(event.target.value) })} />
            </label>
            <label>decision_policy
              <select value={form.decision_policy} onChange={(event) => setForm({ ...form, decision_policy: event.target.value })}>
                {["balanced", "reliability_first", "cost_first", "speed_first", "deep_research", "official_sources_only"].map((policy) => <option key={policy}>{policy}</option>)}
              </select>
            </label>
            <label>preferred_data_sources
              <input placeholder="tavily,newsapi" value={form.preferred_data_sources} onChange={(event) => setForm({ ...form, preferred_data_sources: event.target.value })} />
            </label>
            <label>excluded_data_sources
              <input placeholder="serpapi" value={form.excluded_data_sources} onChange={(event) => setForm({ ...form, excluded_data_sources: event.target.value })} />
            </label>
            <label>min_reliability_level
              <select value={form.min_reliability_level} onChange={(event) => setForm({ ...form, min_reliability_level: event.target.value })}>
                <option value="">policy default</option>
                {["A", "B", "C", "D"].map((level) => <option key={level}>{level}</option>)}
              </select>
            </label>
            <label>输出格式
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
          {result ? (
            <>
              <div className={`pill ${result.status === "completed" ? "ok" : "warn"}`}>{result.status}</div>
              <p>{result.message}</p>
              {result.decision_trace && <WhySelected trace={result.decision_trace} />}
              <pre className="pre">{JSON.stringify(result, null, 2)}</pre>
            </>
          ) : (
            <div className="muted">还没有运行任务。</div>
          )}
        </section>
        {items.length > 0 && (
          <section className="panel span-12">
            <h2>采集结果</h2>
            <div className="result-list">
              {items.map((item, index) => <ResultCard item={item} key={`${item.original_url || item.url || index}`} />)}
            </div>
          </section>
        )}
        <ProviderSelectionHelp />
      </div>
    </>
  );
}

function ResultCard({ item }: { item: ResultItem }) {
  const originalUrl = item.original_url || item.url || "";
  const provider = String(item.metadata?.provider_id || item.source_name || "-");
  return (
    <article className="result-card">
      <div>
        <h2>{item.title || "Untitled source"}</h2>
        <p>{item.summary || item.content || "No summary available."}</p>
      </div>
      <div className="result-meta">
        <span><strong>Source:</strong> {item.source_name || "-"}</span>
        <span><strong>Original URL:</strong> {originalUrl || "-"}</span>
        <span><strong>Reliability:</strong> {item.source_reliability?.level || "-"}</span>
        <span><strong>Provider:</strong> {provider}</span>
      </div>
      {originalUrl && (
        <a className="button secondary" href={originalUrl} target="_blank" rel="noreferrer">
          <ExternalLink size={16} />Open Original
        </a>
      )}
    </article>
  );
}

function WhySelected({ trace }: { trace: DecisionTrace }) {
  const selected = trace.candidate_sources.filter((candidate) => candidate.selected);
  return (
    <div className="why-selected">
      <h2>Why these sources were selected</h2>
      <div className="muted">Policy: {trace.selected_policy} / Workflow: {trace.selected_workflow}</div>
      {selected.map((candidate) => (
        <div className="decision-candidate" key={candidate.provider_id}>
          <strong>{candidate.provider_id}</strong> <span className="pill">{candidate.score}</span>
          <div className="muted">{candidate.reasons.join(", ")}</div>
        </div>
      ))}
    </div>
  );
}

function extractItems(result: TaskRecord | null): ResultItem[] {
  const payload = result?.result as { items?: ResultItem[] } | null | undefined;
  return payload?.items || [];
}

function split(value: string): string[] {
  return value.split(",").map((item) => item.trim()).filter(Boolean);
}
