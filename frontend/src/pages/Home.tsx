import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, fmtBytes, fmtSpeed, Task, fmtDuration } from "../api";
import { LiveState } from "../App";

export default function HomePage({ live }: { live: LiveState }) {
  const [stats, setStats] = useState<any>(null);
  const [disk, setDisk] = useState<any>(null);
  const [, force] = useState(0);

  const load = () => {
    api.stats().then(setStats).catch(() => {});
    api.disk().then(setDisk).catch(() => {});
  };
  useEffect(() => { load(); }, [live.tick]);

  const c = stats?.counts || {};
  const cards = [
    { label: "Total Downloads", val: Object.values(c).reduce((a: number, b: any) => a + (b?.count ?? b ?? 0), 0) },
    { label: "Completed", val: c.completed ?? 0 },
    { label: "Active", val: (c.downloading ?? 0) + (c.queued ?? 0) },
    { label: "Failed", val: c.failed ?? 0 },
    { label: "Paused", val: c.paused ?? 0 },
    { label: "Storage Used", val: fmtBytes(stats?.storage_bytes) },
    { label: "Current Speed", val: fmtSpeed(stats?.current_speed) },
    { label: "Disk Free", val: disk ? fmtBytes(disk.free) : "—" },
  ];

  return (
    <div>
      <h1>Dashboard</h1>
      <div className="sub">Overview of your download activity</div>
      <div className="grid stats">
        {cards.map((s) => (
          <div className="card stat" key={s.label}>
            <div className="num">{s.val}</div>
            <div className="lbl">{s.label}</div>
          </div>
        ))}
      </div>

      <div className="two-col">
        <div className="card">
          <h2>Quick Actions</h2>
          <div className="row">
            <Link to="/video" className="btn primary">Download Video</Link>
            <Link to="/playlist" className="btn">Download Playlist</Link>
            <Link to="/audio" className="btn">Extract Audio</Link>
            <Link to="/converter" className="btn">Convert Files</Link>
          </div>
        </div>
        <div className="card">
          <h2>Recent Downloads</h2>
          {(stats?.recent || []).length === 0 && <div className="muted small">No downloads yet.</div>}
          {(stats?.recent || []).slice(0, 6).map((t: Task) => (
            <div key={t.id} className="row" style={{ justifyContent: "space-between", padding: "6px 0" }}>
              <span className="small" style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap", maxWidth: 260 }}>
                {t.title || t.url}
              </span>
              <span className="muted small">{fmtBytes(t.total_bytes)}</span>
            </div>
          ))}
        </div>
      </div>
      <div style={{ display: "none" }}>{force as any}</div>
    </div>
  );
}
