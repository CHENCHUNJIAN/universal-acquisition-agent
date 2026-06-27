"use client";

import { FormEvent, useEffect, useState } from "react";
import { Play, Save, Star } from "lucide-react";
import { DecisionPolicy, DecisionTrace, apiGet, apiSend } from "../../lib/api";

const defaultWeights = {
  intent_match: 25,
  capability_match: 20,
  source_reliability: 15,
  freshness: 10,
  provider_health: 10,
  quota_available: 8,
  cost: 5,
  latency: 5,
  user_preference: 2,
  authorization_status: 0
};

export default function DecisionPolicyPage() {
  const [policies, setPolicies] = useState<DecisionPolicy[]>([]);
  const [selected, setSelected] = useState<DecisionPolicy | null>(null);
  const [simulation, setSimulation] = useState<DecisionTrace | null>(null);
  const [form, setForm] = useState({ intent: "collect_ai_news", preferred: "tavily", excluded: "" });

  async function load() {
    const data = await apiGet<DecisionPolicy[]>("/api/decision/policies");
    setPolicies(data);
    setSelected((current) => current ? data.find((item) => item.policy_id === current.policy_id) || data[0] : data[0]);
  }

  useEffect(() => { load(); }, []);

  async function savePolicy(event: FormEvent) {
    event.preventDefault();
    if (!selected) return;
    const method = policies.some((item) => item.policy_id === selected.policy_id) ? "PUT" : "POST";
    const path = method === "PUT" ? `/api/decision/policies/${selected.policy_id}` : "/api/decision/policies";
    const saved = await apiSend<DecisionPolicy>(path, method, selected);
    setSelected(saved);
    await load();
  }

  async function setDefault() {
    if (!selected) return;
    const saved = await apiSend<DecisionPolicy>(`/api/decision/default/${selected.policy_id}`, "PUT");
    setSelected(saved);
    await load();
  }

  async function simulate() {
    if (!selected) return;
    const trace = await apiSend<DecisionTrace>("/api/decision/simulate", "POST", {
      intent: form.intent,
      decision_policy: selected.policy_id,
      preferred_data_sources: split(form.preferred),
      excluded_data_sources: split(form.excluded)
    });
    setSimulation(trace);
  }

  function createCustom() {
    setSelected({
      policy_id: `custom_${Date.now()}`,
      name: "Custom Policy",
      description: "Custom decision policy.",
      scope: {},
      weights: { ...defaultWeights },
      preferred_sources: [],
      excluded_sources: [],
      min_reliability_level: "D",
      max_cost_per_run: null,
      max_latency_ms: null,
      allow_paid_sources: true,
      allow_browser_automation: false,
      fallback_enabled: true,
      enabled: true,
      built_in: false,
      default: false
    });
  }

  return (
    <>
      <div className="topbar">
        <div>
          <h1>Decision Policy</h1>
          <div className="muted">配置 UIAP 如何按意图、可靠性、成本、速度、健康状态和用户偏好选择 workflow/provider。</div>
        </div>
        <button className="button secondary" onClick={createCustom}>创建自定义策略</button>
      </div>
      <div className="grid">
        <section className="panel span-4">
          <h2>Policies</h2>
          <div className="policy-list">
            {policies.map((policy) => (
              <button className={`policy-row ${selected?.policy_id === policy.policy_id ? "active" : ""}`} key={policy.policy_id} onClick={() => setSelected(policy)}>
                <strong>{policy.name}</strong>
                <span>{policy.policy_id}{policy.default ? " / default" : ""}{policy.built_in ? " / built-in" : ""}</span>
              </button>
            ))}
          </div>
        </section>

        {selected && (
          <form className="panel span-8" onSubmit={savePolicy}>
            <h2>编辑策略</h2>
            <div className="form-grid">
              <label>policy_id<input value={selected.policy_id} onChange={(event) => setSelected({ ...selected, policy_id: event.target.value })} disabled={selected.built_in} /></label>
              <label>name<input value={selected.name} onChange={(event) => setSelected({ ...selected, name: event.target.value })} /></label>
              <label>description<input value={selected.description} onChange={(event) => setSelected({ ...selected, description: event.target.value })} /></label>
              <label>min_reliability_level
                <select value={selected.min_reliability_level} onChange={(event) => setSelected({ ...selected, min_reliability_level: event.target.value as "A" | "B" | "C" | "D" })}>
                  {["A", "B", "C", "D"].map((level) => <option key={level}>{level}</option>)}
                </select>
              </label>
              <label>preferred_sources<input value={selected.preferred_sources.join(",")} onChange={(event) => setSelected({ ...selected, preferred_sources: split(event.target.value) })} /></label>
              <label>excluded_sources<input value={selected.excluded_sources.join(",")} onChange={(event) => setSelected({ ...selected, excluded_sources: split(event.target.value) })} /></label>
              <label>max_cost_per_run<input type="number" step="0.01" value={selected.max_cost_per_run ?? ""} onChange={(event) => setSelected({ ...selected, max_cost_per_run: event.target.value ? Number(event.target.value) : null })} /></label>
              <label>max_latency_ms<input type="number" value={selected.max_latency_ms ?? ""} onChange={(event) => setSelected({ ...selected, max_latency_ms: event.target.value ? Number(event.target.value) : null })} /></label>
            </div>
            <div className="checks" style={{ marginTop: 14 }}>
              <label className="check"><input type="checkbox" checked={selected.allow_paid_sources} onChange={(event) => setSelected({ ...selected, allow_paid_sources: event.target.checked })} />allow_paid_sources</label>
              <label className="check"><input type="checkbox" checked={selected.allow_browser_automation} onChange={(event) => setSelected({ ...selected, allow_browser_automation: event.target.checked })} />allow_browser_automation</label>
              <label className="check"><input type="checkbox" checked={selected.fallback_enabled} onChange={(event) => setSelected({ ...selected, fallback_enabled: event.target.checked })} />fallback_enabled</label>
              <label className="check"><input type="checkbox" checked={selected.enabled} onChange={(event) => setSelected({ ...selected, enabled: event.target.checked })} />enabled</label>
            </div>
            <h2 style={{ marginTop: 18 }}>Weights</h2>
            <div className="weights-grid">
              {Object.entries(selected.weights).map(([key, value]) => (
                <label key={key}>{key}
                  <input type="number" min={0} max={100} value={value} onChange={(event) => setSelected({ ...selected, weights: { ...selected.weights, [key]: Number(event.target.value) } })} />
                </label>
              ))}
            </div>
            <div className="actions" style={{ marginTop: 16 }}>
              <button className="button"><Save size={16} />保存</button>
              <button className="button secondary" type="button" onClick={setDefault}><Star size={16} />设为默认</button>
            </div>
          </form>
        )}

        <section className="panel span-12">
          <h2>模拟与解释</h2>
          <div className="form-grid">
            <label>intent<input value={form.intent} onChange={(event) => setForm({ ...form, intent: event.target.value })} /></label>
            <label>preferred sources<input value={form.preferred} onChange={(event) => setForm({ ...form, preferred: event.target.value })} /></label>
            <label>excluded sources<input value={form.excluded} onChange={(event) => setForm({ ...form, excluded: event.target.value })} /></label>
          </div>
          <div className="actions" style={{ marginTop: 16 }}>
            <button className="button" type="button" onClick={simulate}><Play size={16} />模拟 provider selection</button>
          </div>
          {simulation && <DecisionTraceView trace={simulation} />}
        </section>
      </div>
    </>
  );
}

function DecisionTraceView({ trace }: { trace: DecisionTrace }) {
  return (
    <div className="decision-trace">
      <div className="muted">Policy: {trace.selected_policy} / Workflow: {trace.selected_workflow}</div>
      {trace.candidate_sources.map((candidate) => (
        <div className="decision-candidate" key={candidate.provider_id}>
          <div><strong>{candidate.provider_id}</strong> <span className="pill">{candidate.score}</span> {candidate.selected && <span className="pill ok">selected</span>}</div>
          <div className="muted">{candidate.reasons.join(", ")}</div>
        </div>
      ))}
    </div>
  );
}

function split(value: string): string[] {
  return value.split(",").map((item) => item.trim()).filter(Boolean);
}
