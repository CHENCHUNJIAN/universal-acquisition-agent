"use client";

import { useEffect, useState } from "react";
import { apiGet } from "../lib/api";

type WorkflowTemplate = {
  template_id: string;
  name: string;
  description: string;
  intent: string;
  workflow_steps: Array<Record<string, unknown>>;
  output_defaults: string[];
  enabled: boolean;
};

export default function TemplatesPage() {
  const [templates, setTemplates] = useState<WorkflowTemplate[]>([]);
  const [pack, setPack] = useState<Record<string, unknown> | null>(null);

  useEffect(() => {
    apiGet<WorkflowTemplate[]>("/api/workflow-templates").then(setTemplates);
    apiGet<Record<string, unknown>>("/api/domain-packs/ai-industry").then(setPack);
  }, []);

  return (
    <>
      <div className="topbar">
        <div>
          <h1>模板</h1>
          <div className="muted">内置 Workflow Templates 和 AI Industry Pack。</div>
        </div>
      </div>
      <div className="grid">
        {templates.map((template) => (
          <section className="panel span-6" key={template.template_id}>
            <h2>{template.name}</h2>
            <p className="muted">{template.description}</p>
            <div className="pill">{template.intent}</div>
            <pre className="pre">{JSON.stringify(template.workflow_steps, null, 2)}</pre>
          </section>
        ))}
        <section className="panel span-12">
          <h2>AI Industry Pack</h2>
          <pre className="pre">{pack ? JSON.stringify(pack, null, 2) : "Loading..."}</pre>
        </section>
      </div>
    </>
  );
}
