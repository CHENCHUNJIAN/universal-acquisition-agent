"use client";

import { FormEvent, useEffect, useState } from "react";
import { ExternalLink, FileDown } from "lucide-react";
import { API_BASE, OutputRecord, apiGet, apiSend } from "../lib/api";

export default function OutputsPage() {
  const [outputs, setOutputs] = useState<OutputRecord[]>([]);
  const [runId, setRunId] = useState("");
  const [formats, setFormats] = useState("json,markdown,html");

  async function load() {
    setOutputs(await apiGet<OutputRecord[]>("/api/outputs"));
  }

  useEffect(() => { load(); }, []);

  async function submit(event: FormEvent) {
    event.preventDefault();
    await apiSend("/api/outputs/export", "POST", { run_id: runId, formats: split(formats) });
    await load();
  }

  return (
    <>
      <div className="topbar"><div><h1>Outputs</h1><div className="muted">Exported artifacts with task, run, provider, and acquisition metadata.</div></div></div>
      <form className="panel" onSubmit={submit}>
        <div className="form-grid">
          <label>Run ID<input value={runId} onChange={(event) => setRunId(event.target.value)} /></label>
          <label>Formats<input value={formats} onChange={(event) => setFormats(event.target.value)} /></label>
        </div>
        <div className="actions" style={{ marginTop: 16 }}><button className="button"><FileDown size={16} />Export</button></div>
      </form>
      <section className="output-list" style={{ marginTop: 16 }}>
        {outputs.map((output) => <OutputCard output={output} key={output.output_id} />)}
        {outputs.length === 0 && <div className="panel muted">Not available</div>}
      </section>
    </>
  );
}

function OutputCard({ output }: { output: OutputRecord }) {
  const href = `${API_BASE}/api/outputs/${output.output_id}`;
  return (
    <article className="panel output-card">
      <div className="output-card-head">
        <div>
          <h2>{value(output.title)}</h2>
          <div className="muted">{value(output.output_id)}</div>
        </div>
        <span className="pill">{value(output.format)}</span>
      </div>
      <div className="metadata-grid">
        <Meta label="Run ID" value={output.run_id} />
        <Meta label="Task ID" value={output.task_id} />
        <Meta label="Intent" value={output.intent} />
        <Meta label="Target" value={output.target} />
        <Meta label="Provider ID" value={output.provider_id} />
        <Meta label="Created at" value={formatDate(output.created_at)} />
        <Meta label="Executed at" value={formatDate(output.run_created_at)} />
        <Meta label="Task created" value={formatDate(output.task_created_at)} />
        <Meta label="Task updated" value={formatDate(output.task_updated_at)} />
        <Meta label="Retrieved range" value={formatRange(output.retrieved_at_start, output.retrieved_at_end)} />
        <Meta label="File path" value={output.file_path} wide />
      </div>
      <div className="actions">
        <a className="button secondary" href={href} target="_blank" rel="noreferrer"><ExternalLink size={16} />Open</a>
        <a className="button" href={href} download><FileDown size={16} />Download</a>
      </div>
    </article>
  );
}

function Meta({ label, value: rawValue, wide = false }: { label: string; value?: string | null; wide?: boolean }) {
  return (
    <div className={`metadata-item ${wide ? "wide" : ""}`}>
      <span>{label}</span>
      <strong>{value(rawValue)}</strong>
    </div>
  );
}

function formatDate(input?: string | null): string {
  if (!input) return "Not available";
  const date = new Date(input);
  if (Number.isNaN(date.getTime())) return "Not available";
  const parts = new Intl.DateTimeFormat("sv-SE", {
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: false
  }).format(date);
  return parts.replace("T", " ");
}

function formatRange(start?: string | null, end?: string | null): string {
  const formattedStart = formatDate(start);
  const formattedEnd = formatDate(end);
  if (formattedStart === "Not available" && formattedEnd === "Not available") return "Not available";
  if (formattedStart === formattedEnd) return formattedStart;
  return `${formattedStart} -> ${formattedEnd}`;
}

function value(input?: string | null): string {
  return input && input.trim() ? input : "Not available";
}

function split(input: string): string[] {
  return input.split(",").map((item) => item.trim()).filter(Boolean);
}
