import { useEffect, useState } from "react";
import { api, fmtBytes, fmtSpeed, fmtDuration, Task } from "../api";
import { LiveState } from "../App";
import { Pause, Play, RotateCcw, X, Trash2, FolderOpen, Search } from "lucide-react";

const STATUS_FILTERS = ["all", "queued", "downloading", "paused", "completed", "failed", "cancelled"];

export default function ManagerPage({ live }: { live: LiveState }) {
  const [tasks, setTasks] = useState<Task[]>([]);
  const [filter, setFilter] = useState("active");
  const [search, setSearch] = useState("");

  const load = () => {
    const params = new URLSearchParams();
    if (filter !== "all" && filter !== "active") params.set("status", filter);
    if (search) params.set("search", search);
    api.tasks(params.toString() ? `?${params}` : "").then(setTasks).catch(() => {});
  };
  useEffect(() => { load(); }, [filter, live.tick]);

  const visible = filter === "active"
    ? tasks.filter((t) => ["queued", "downloading", "paused"].includes(t.status))
    : tasks;

  const act = async (fn: (id: number) => Promise<any>, id: number) => {
    try { await fn(id); load(); } catch {}
  };

  return (
    <div>
      <h1>Download Manager</h1>
      <div className="sub">Monitor and control all downloads — pause, resume, retry, cancel</div>

      <div className="row" style={{ marginBottom: 14 }}>
        <div className="row" style={{ gap: 6 }}>
          {["active", ...STATUS_FILTERS.slice(1)].map((f) => (
            <button key={f} className={`btn sm ${filter === f ? "primary" : ""}`}
              onClick={() => setFilter(f)}>{f}</button>
          ))}
        </div>
        <div style={{ flex: 1 }} />
        <div className="row">
          <Search size={15} style={{ color: "var(--muted)" }} />
          <input className="input" style={{ width: 220 }} placeholder="Search title or URL…"
            value={search} onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && load()} />
        </div>
      </div>

      <div className="card" style={{ padding: 0, overflow: "hidden" }}>
        <table className="table">
          <thead>
            <tr>
              <th style={{ width: 130 }}>Status</th><th>Item</th>
              <th style={{ width: 160 }}>Progress</th><th style={{ width: 110 }}>Speed</th>
              <th style={{ width: 90 }}>ETA</th><th style={{ width: 90 }}>Size</th>
              <th style={{ width: 200 }}>Actions</th>
            </tr>
          </thead>
          <tbody>
            {visible.length === 0 && (
              <tr><td colSpan={7} className="muted small" style={{ textAlign: "center", padding: 30 }}>
                No downloads in this view.
              </td></tr>
            )}
            {visible.map((t) => (
              <tr key={t.id}>
                <td><span className={`pill ${t.status}`}>{t.status}</span>
                  {t.retries > 0 && <span className="muted small"> r{t.retries}</span>}</td>
                <td style={{ maxWidth: 340 }}>
                  <div style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                    {t.title || t.url}
                  </div>
                  <div className="muted small" style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                    {t.url}
                  </div>
                  {t.error && <div className="small" style={{ color: "var(--red)" }}>{t.error}</div>}
                </td>
                <td>
                  <div className="progress"><div style={{ width: `${t.progress || 0}%` }} /></div>
                  <div className="muted small">{(t.progress || 0).toFixed(0)}%</div>
                </td>
                <td className="small">{t.status === "downloading" ? fmtSpeed(t.speed) : "—"}</td>
                <td className="small muted">{t.eta ? fmtDuration(t.eta) : "—"}</td>
                <td className="small">{fmtBytes(t.downloaded_bytes || t.total_bytes)}</td>
                <td>
                  <div className="row" style={{ gap: 4 }}>
                    {t.status === "queued" && (
                      <button className="btn sm" title="Pause" onClick={() => act(api.pause, t.id)}><Pause size={13} /></button>)}
                    {t.status === "paused" && (
                      <button className="btn sm" title="Resume" onClick={() => act(api.resume, t.id)}><Play size={13} /></button>)}
                    {t.status === "downloading" && (
                      <button className="btn sm" title="Pause" onClick={() => act(api.pause, t.id)}><Pause size={13} /></button>)}
                    {["failed", "cancelled"].includes(t.status) && (
                      <button className="btn sm" title="Retry" onClick={() => act(api.retry, t.id)}><RotateCcw size={13} /></button>)}
                    {["queued", "downloading", "paused"].includes(t.status) && (
                      <button className="btn sm danger" title="Cancel" onClick={() => act(api.cancel, t.id)}><X size={13} /></button>)}
                    {t.filepath && (
                      <button className="btn sm" title="Reveal in Finder" onClick={() => act(api.reveal, t.id)}><FolderOpen size={13} /></button>)}
                    <button className="btn sm danger" title="Delete record" onClick={() => act((id) => api.remove(id, false), t.id)}><Trash2 size={13} /></button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
