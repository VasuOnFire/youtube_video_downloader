import { useEffect, useState } from "react";
import { api, fmtBytes, Task } from "../api";
import { LiveState } from "../App";
import { Search, Download, FolderOpen, Trash2, FileJson, FileSpreadsheet } from "lucide-react";

export default function HistoryPage({ live }: { live: LiveState }) {
  const [rows, setRows] = useState<Task[]>([]);
  const [search, setSearch] = useState("");
  const [kind, setKind] = useState("all");
  const [sort, setSort] = useState("date");
  const [order, setOrder] = useState("desc");

  const load = () => {
    const p = new URLSearchParams();
    if (search) p.set("search", search);
    if (kind !== "all") p.set("kind", kind);
    p.set("sort", sort); p.set("order", order);
    api.history(`?${p}`).then(setRows).catch(() => {});
  };
  useEffect(() => { load(); }, [live.tick, sort, order]);

  const del = async (t: Task, withFile: boolean) => {
    if (withFile && !confirm(`Delete the record AND the file on disk?\n${t.filepath || ""}`)) return;
    if (!withFile && !confirm("Remove this record from history? (file stays on disk)")) return;
    await api.remove(t.id, withFile); load();
  };

  return (
    <div>
      <h1>Download History</h1>
      <div className="sub">Search, filter, sort and manage your downloaded files</div>

      <div className="row" style={{ marginBottom: 14 }}>
        <div className="row">
          <Search size={15} style={{ color: "var(--muted)" }} />
          <input className="input" style={{ width: 240 }} placeholder="Search…"
            value={search} onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && load()} />
        </div>
        <select className="input" style={{ width: 150 }} value={kind} onChange={(e) => { setKind(e.target.value); }}>
          <option value="all">All types</option>
          <option value="video">Videos</option>
          <option value="audio">Audio</option>
          <option value="playlist_item">Playlist items</option>
          <option value="conversion">Conversions</option>
        </select>
        <select className="input" style={{ width: 140 }} value={sort}
          onChange={(e) => setSort(e.target.value)}>
          <option value="date">Date</option><option value="name">Name</option><option value="size">Size</option>
        </select>
        <button className="btn sm" onClick={() => setOrder(order === "desc" ? "asc" : "desc")}>
          {order === "desc" ? "↓ Desc" : "↑ Asc"}
        </button>
        <div style={{ flex: 1 }} />
        <a className="btn sm" href="/api/history/export?format=csv"><FileSpreadsheet size={14} /> CSV</a>
        <a className="btn sm" href="/api/history/export?format=json"><FileJson size={14} /> JSON</a>
      </div>

      <div className="card" style={{ padding: 0, overflow: "hidden" }}>
        <table className="table">
          <thead>
            <tr><th>Title</th><th style={{ width: 110 }}>Type</th><th style={{ width: 100 }}>Size</th>
              <th style={{ width: 150 }}>Date</th><th style={{ width: 210 }}>Actions</th></tr>
          </thead>
          <tbody>
            {rows.length === 0 && (
              <tr><td colSpan={5} className="muted small" style={{ textAlign: "center", padding: 30 }}>No history yet.</td></tr>)}
            {rows.map((t) => (
              <tr key={t.id}>
                <td style={{ maxWidth: 380 }}>
                  {t.thumbnail && <img className="thumb" style={{ width: 72, height: 40, marginRight: 8, verticalAlign: "middle" }} src={t.thumbnail} alt="" />}
                  <span style={{ verticalAlign: "middle" }}>{t.title || t.url}</span>
                  <div className="muted small" style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{t.url}</div>
                </td>
                <td><span className="pill completed">{t.kind}</span></td>
                <td className="small">{fmtBytes(t.total_bytes || t.downloaded_bytes)}</td>
                <td className="small muted">{new Date(t.created_at * 1000).toLocaleString()}</td>
                <td>
                  <div className="row" style={{ gap: 4 }}>
                    {t.filepath && <>
                      <button className="btn sm" title="Open" onClick={() => api.open(t.id)}><Download size={13} /></button>
                      <button className="btn sm" title="Reveal" onClick={() => api.reveal(t.id)}><FolderOpen size={13} /></button>
                    </>}
                    <button className="btn sm danger" title="Delete record" onClick={() => del(t, false)}><Trash2 size={13} /></button>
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
