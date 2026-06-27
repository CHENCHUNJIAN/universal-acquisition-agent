"use client";

import { useEffect, useState } from "react";
import { RefreshCw } from "lucide-react";
import { QuotaRecord, apiGet } from "../../lib/api";

export default function CostQuotaPage() {
  const [records, setRecords] = useState<QuotaRecord[]>([]);

  async function load() {
    setRecords(await apiGet<QuotaRecord[]>("/api/quota"));
  }

  useEffect(() => { load(); }, []);

  return (
    <>
      <div className="topbar">
        <div>
          <h1>Cost & Quota</h1>
          <div className="muted">查看 Provider 配额、用量、费用估算和限流状态。超配额 Provider 不会被公共采集调用。</div>
        </div>
        <button className="button secondary" onClick={load}><RefreshCw size={16} />刷新</button>
      </div>
      <section className="panel">
        <table>
          <thead>
            <tr>
              <th>Provider</th>
              <th>Requests Used</th>
              <th>Daily Limit</th>
              <th>Monthly Limit</th>
              <th>Cost</th>
              <th>Rate Limit</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {records.map((record) => (
              <tr key={record.provider_id}>
                <td><strong>{record.name}</strong><br /><span className="muted">{record.provider_id}</span></td>
                <td>{record.requests_used}</td>
                <td>{record.daily_limit ?? "-"}</td>
                <td>{record.monthly_limit ?? "-"}</td>
                <td>{record.estimated_cost ?? 0} {record.currency}</td>
                <td>{record.rate_limit_status}</td>
                <td><span className={`pill ${record.over_quota ? "danger-text" : "ok"}`}>{record.over_quota ? "OVER_QUOTA" : "OK"}</span></td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </>
  );
}
