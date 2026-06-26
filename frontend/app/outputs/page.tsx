"use client";

import { FormEvent, useEffect, useState } from "react";
import { FileDown } from "lucide-react";
import { API_BASE, apiGet, apiSend } from "../lib/api";

export default function OutputsPage() {
  const [outputs, setOutputs] = useState<Array<Record<string, unknown>>>([]);
  const [runId, setRunId] = useState("");
  const [formats, setFormats] = useState("json,markdown,html");

  async function load() {
    setOutputs(await apiGet<Array<Record<string, unknown>>>("/api/outputs"));
  }
  useEffect(() => { load(); }, []);

  async function submit(event: FormEvent) {
    event.preventDefault();
    await apiSend("/api/outputs/export", "POST", { run_id: runId, formats: formats.split(",").map((item) => item.trim()).filter(Boolean) });
    await load();
  }

  return (
    <>
      <div className="topbar"><div><h1>Outputs</h1><div className="muted">Exported JSON, Markdown, and HTML artifacts.</div></div></div>
      <form className="panel" onSubmit={submit}>
        <div className="form-grid">
          <label>Run ID<input value={runId} onChange={(e) => setRunId(e.target.value)} /></label>
          <label>Formats<input value={formats} onChange={(e) => setFormats(e.target.value)} /></label>
        </div>
        <div className="actions" style={{ marginTop: 16 }}><button className="button"><FileDown size={16} />Export</button></div>
      </form>
      <section className="panel" style={{ marginTop: 16 }}>
        <table><thead><tr><th>Output</th><th>Run</th><th>Format</th><th>Path</th></tr></thead><tbody>
          {outputs.map((output) => (
            <tr key={String(output.output_id)}>
              <td><a className="ok" href={`${API_BASE}/api/outputs/${output.output_id}`}>{String(output.output_id)}</a></td>
              <td>{String(output.run_id)}</td><td>{String(output.format)}</td><td>{String(output.file_path)}</td>
            </tr>
          ))}
        </tbody></table>
      </section>
    </>
  );
}
