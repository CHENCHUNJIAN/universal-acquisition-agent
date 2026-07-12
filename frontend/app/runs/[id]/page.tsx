"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { RunRecord, apiGet } from "../../lib/api";

export default function RunDetailPage() {
  const params = useParams<{ id: string }>();
  const [run, setRun] = useState<RunRecord | null>(null);

  useEffect(() => {
    if (params.id) apiGet<RunRecord>(`/api/runs/${params.id}`).then(setRun);
  }, [params.id]);

  if (!run) return <div className="panel">Loading</div>;

  return (
    <>
      <div className="topbar"><div><h1>Run Detail</h1><div className="muted">{run.run_id}</div></div></div>
      <div className="grid">
        <section className="panel span-12">
          <h2>Summary</h2>
          <div className="metadata-grid">
            <Meta label="Run ID" value={run.run_id} />
            <Meta label="Task ID" value={run.task_id} />
            <Meta label="Intent" value={run.intent} />
            <Meta label="Target" value={run.target} />
            <Meta label="Task type" value={run.task_type} />
            <Meta label="Provider ID" value={run.provider_id} />
            <Meta label="Status" value={run.status} />
            <Meta label="Items" value={String(run.items.length)} />
            <Meta label="Run created" value={formatDate(run.created_at)} />
            <Meta label="Task created" value={formatDate(run.task_created_at)} />
            <Meta label="Task updated" value={formatDate(run.task_updated_at)} />
            <Meta label="Retrieved range" value={formatRange(run.retrieved_at_start, run.retrieved_at_end)} />
          </div>
        </section>
        <section className="panel span-12">
          <h2>Items</h2>
          <table>
            <thead><tr><th>Title</th><th>Source</th><th>Retrieved</th><th>Saved raw</th></tr></thead>
            <tbody>{run.items.map((item, index) => (
              <tr key={String(item.item_id || index)}>
                <td>{value(String(item.title || item.item_id || ""))}</td>
                <td><a className="ok" href={String(item.original_url || item.url || "#")}>{value(String(item.original_url || item.url || ""))}</a></td>
                <td>{formatDate(String(item.retrieved_at || ""))}</td>
                <td>{value(String(item.raw_file_path || ""))}</td>
              </tr>
            ))}</tbody>
          </table>
        </section>
        <section className="panel span-12"><h2>Raw Run</h2><pre className="pre">{JSON.stringify(run, null, 2)}</pre></section>
      </div>
    </>
  );
}

function Meta({ label, value: rawValue }: { label: string; value?: string | null }) {
  return (
    <div className="metadata-item">
      <span>{label}</span>
      <strong>{value(rawValue)}</strong>
    </div>
  );
}

function formatDate(input?: string | null): string {
  if (!input) return "Not available";
  const date = new Date(input);
  if (Number.isNaN(date.getTime())) return "Not available";
  return new Intl.DateTimeFormat("sv-SE", {
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: false
  }).format(date).replace("T", " ");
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
