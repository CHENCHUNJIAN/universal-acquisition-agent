"use client";

import { FormEvent, useEffect, useState } from "react";
import { Save } from "lucide-react";
import { apiGet, apiSend } from "../lib/api";

export default function RoutingPage() {
  const [text, setText] = useState("{}");
  const [message, setMessage] = useState("");

  useEffect(() => {
    apiGet<Record<string, unknown>>("/api/routing").then((routing) => setText(JSON.stringify(routing, null, 2)));
  }, []);

  async function submit(event: FormEvent) {
    event.preventDefault();
    const result = await apiSend("/api/routing", "PUT", JSON.parse(text));
    setMessage(JSON.stringify(result, null, 2));
  }

  return (
    <>
      <div className="topbar"><div><h1>Routing</h1><div className="muted">Configure provider defaults and fallback priority.</div></div></div>
      <form className="panel" onSubmit={submit}>
        <textarea style={{ minHeight: 520, fontFamily: "monospace" }} value={text} onChange={(e) => setText(e.target.value)} />
        <div className="actions" style={{ marginTop: 16 }}><button className="button"><Save size={16} />Save Routing</button></div>
      </form>
      {message && <pre className="pre" style={{ marginTop: 16 }}>{message}</pre>}
    </>
  );
}
