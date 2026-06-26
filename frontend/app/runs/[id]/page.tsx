"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { RunRecord, apiGet } from "../../lib/api";

export default function RunDetailPage() {
  const params = useParams<{ id: string }>();
  const [run, setRun] = useState<RunRecord | null>(null);
  useEffect(() => { if (params.id) apiGet<RunRecord>(`/api/runs/${params.id}`).then(setRun); }, [params.id]);
  if (!run) return <div className="panel">Loading</div>;
  return (
    <>
      <div className="topbar"><div><h1>Run Detail</h1><div className="muted">{run.run_id}</div></div></div>
      <div className="grid">
        <section className="panel span-4">
          <h2>Summary</h2>
          <div>Task: <strong>{run.task_type}</strong></div>
          <div>Provider: <strong>{run.provider_id}</strong></div>
          <div>Status: <strong>{run.status}</strong></div>
          <div>Items: <strong>{run.items.length}</strong></div>
        </section>
        <section className="panel span-8">
          <h2>Items</h2>
          <table>
            <thead><tr><th>Title</th><th>Source</th><th>Retrieved</th><th>Saved raw</th></tr></thead>
            <tbody>{run.items.map((item, index) => (
              <tr key={String(item.item_id || index)}>
                <td>{String(item.title || item.item_id)}</td>
                <td><a className="ok" href={String(item.original_url || item.url || "#")}>{String(item.original_url || item.url || "")}</a></td>
                <td>{String(item.retrieved_at || "")}</td>
                <td>{String(item.raw_file_path || "")}</td>
              </tr>
            ))}</tbody>
          </table>
        </section>
        <section className="panel span-12"><h2>Raw Run</h2><pre className="pre">{JSON.stringify(run, null, 2)}</pre></section>
      </div>
    </>
  );
}
