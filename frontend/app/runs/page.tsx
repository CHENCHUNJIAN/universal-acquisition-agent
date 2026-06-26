"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { RunRecord, apiGet } from "../lib/api";

export default function RunsPage() {
  const [runs, setRuns] = useState<RunRecord[]>([]);
  useEffect(() => { apiGet<RunRecord[]>("/api/runs").then(setRuns); }, []);
  return (
    <>
      <div className="topbar"><div><h1>Runs</h1><div className="muted">Acquisition task history.</div></div></div>
      <section className="panel">
        <table>
          <thead><tr><th>Run</th><th>Task</th><th>Provider</th><th>Status</th><th>Items</th><th>Created</th></tr></thead>
          <tbody>{runs.map((run) => (
            <tr key={run.run_id}>
              <td><Link className="ok" href={`/runs/${run.run_id}`}>{run.run_id.slice(0, 12)}</Link></td>
              <td>{run.task_type}</td><td>{run.provider_id}</td><td>{run.status}</td><td>{run.items.length}</td><td>{run.created_at}</td>
            </tr>
          ))}</tbody>
        </table>
      </section>
    </>
  );
}
