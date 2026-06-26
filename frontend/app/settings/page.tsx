"use client";

import { useEffect, useState } from "react";
import { apiGet } from "../lib/api";

export default function SettingsPage() {
  const [health, setHealth] = useState<Record<string, unknown> | null>(null);
  useEffect(() => { apiGet<Record<string, unknown>>("/health").then(setHealth); }, []);
  return (
    <>
      <div className="topbar"><div><h1>Settings</h1><div className="muted">Runtime status and integration endpoints.</div></div></div>
      <div className="grid">
        <section className="panel span-6"><h2>Backend</h2><pre className="pre">{health ? JSON.stringify(health, null, 2) : "Loading"}</pre></section>
        <section className="panel span-6"><h2>HTTP Endpoints</h2><pre className="pre">{`GET  /health
GET  /api/providers
POST /api/providers
GET  /api/routing
PUT  /api/routing
POST /api/acquire
GET  /api/runs
POST /api/outputs/export`}</pre></section>
      </div>
    </>
  );
}
