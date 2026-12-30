import { useState } from "react";
import { api, PlaylistInfo, fmtDuration, Settings } from "../api";
import { LiveState } from "../App";
import { Download, ListVideo } from "lucide-react";

export default function PlaylistPage({ settings }: { live: LiveState; settings: Settings | null }) {
  const [url, setUrl] = useState("");
  const [pl, setPl] = useState<PlaylistInfo | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [selected, setSelected] = useState<Set<number>>(new Set());
  const [kind, setKind] = useState<"video" | "audio">("video");
  const [quality, setQuality] = useState("best");
  const [startIdx, setStartIdx] = useState("");
  const [endIdx, setEndIdx] = useState("");
  const [msg, setMsg] = useState("");
  const [busy, setBusy] = useState(false);

  const fetchPlaylist = async () => {
    setError(""); setPl(null); setMsg(""); setSelected(new Set());
    if (!url.trim()) return setError("Paste a playlist URL");
    setLoading(true);
    try {
      const det = await api.detect(url);
      if (!det.ok) throw new Error(det.error || "Invalid URL");
      const target = det.url_type === "both" ? url : (det.url || url);
      const p = await api.playlist(target);
      setPl(p);
      setSelected(new Set(p.entries.map((e) => e.index)));
      setQuality(settings?.default_video_quality || "best");
    } catch (e: any) {
      setError(e.message || "Failed to fetch playlist");
    } finally { setLoading(false); }
  };

  const toggle = (i: number) => {
    setSelected((s) => {
      const n = new Set(s);
      n.has(i) ? n.delete(i) : n.add(i);
      return n;
    });
  };

  const startDownload = async (onlySelected: boolean) => {
    if (!pl) return;
    setBusy(true); setMsg("");
    try {
      let items = pl.entries;
      if (onlySelected) items = items.filter((e) => selected.has(e.index));
      const s = parseInt(startIdx), e = parseInt(endIdx);
      const body: any = {
        playlist_url: pl.url, playlist_title: pl.title, items, kind, quality,
        options: {},
      };
      if (!isNaN(s) || !isNaN(e)) { body.start = isNaN(s) ? 1 : s; body.end = isNaN(e) ? 1e9 : e; }
      const r = await api.playlistDownload(body);
      setMsg(`Queued ${r.created} video(s)${r.skipped?.length ? ` · skipped ${r.skipped.length} (duplicates/unavailable)` : ""}`);
    } catch (e: any) { setMsg("Error: " + e.message); }
    finally { setBusy(false); }
  };

  return (
    <div>
      <h1>Playlist Downloader</h1>
      <div className="sub">Download complete YouTube playlists — select videos, ranges, or everything</div>

      <div className="card" style={{ marginBottom: 18 }}>
        <div className="row">
          <input className="input" style={{ flex: 1 }} placeholder="https://www.youtube.com/playlist?list=..."
            value={url} onChange={(e) => setUrl(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && fetchPlaylist()} />
          <button className="btn primary" onClick={fetchPlaylist} disabled={loading}>
            <ListVideo size={15} /> {loading ? "Fetching…" : "Fetch Playlist"}
          </button>
        </div>
        {error && <div style={{ color: "var(--red)", marginTop: 10, fontSize: 14 }}>{error}</div>}
      </div>

      {pl && (
        <div className="card">
          <div className="row" style={{ marginBottom: 14 }}>
            {pl.thumbnail && <img className="thumb" style={{ width: 140, height: 79 }} src={pl.thumbnail} alt="" />}
            <div style={{ flex: 1 }}>
              <h2 style={{ marginBottom: 2 }}>{pl.title}</h2>
              <div className="muted small">{pl.channel} · {pl.item_count} videos</div>
            </div>
          </div>

          <div className="row" style={{ marginBottom: 12 }}>
            <select className="input" style={{ width: 140 }} value={kind} onChange={(e) => setKind(e.target.value as any)}>
              <option value="video">Video (MP4)</option>
              <option value="audio">Audio only</option>
            </select>
            {kind === "video" && (
              <select className="input" style={{ width: 160 }} value={quality} onChange={(e) => setQuality(e.target.value)}>
                <option value="best">Best quality</option>
                {["2160","1440","1080","720","480","360","240","144"].map((h) => (
                  <option key={h} value={h}>{h}p</option>
                ))}
              </select>
            )}
            <input className="input" style={{ width: 80 }} placeholder="From #" value={startIdx}
              onChange={(e) => setStartIdx(e.target.value)} />
            <input className="input" style={{ width: 80 }} placeholder="To #" value={endIdx}
              onChange={(e) => setEndIdx(e.target.value)} />
            <button className="btn sm" onClick={() => setSelected(new Set(pl.entries.map((e) => e.index)))}>Select All</button>
            <button className="btn sm" onClick={() => setSelected(new Set())}>Deselect All</button>
            <span className="muted small">{selected.size} selected</span>
          </div>

          <div style={{ maxHeight: 420, overflowY: "auto", border: "1px solid var(--border)", borderRadius: 10 }}>
            {pl.entries.map((e) => (
              <label key={e.id + e.index} className={`check-item ${selected.has(e.index) ? "sel" : ""}`}
                style={{ borderRadius: 0, borderLeft: "none", borderRight: "none", borderTop: "none" }}>
                <input type="checkbox" checked={selected.has(e.index)} onChange={() => toggle(e.index)} />
                <img src={e.thumbnail} alt="" onError={(ev) => ((ev.target as HTMLImageElement).style.display = "none")} />
                <div style={{ flex: 1, minWidth: 0 }}>
                  <div className="small" style={{ fontWeight: 600 }}>{e.index}. {e.title}</div>
                  <div className="muted small">{fmtDuration(e.duration)} · {e.id}</div>
                </div>
              </label>
            ))}
          </div>

          <div className="row" style={{ marginTop: 14 }}>
            <button className="btn primary" disabled={busy || selected.size === 0}
              onClick={() => startDownload(true)}>
              <Download size={15} /> Download Selected ({selected.size})
            </button>
            <button className="btn" disabled={busy} onClick={() => startDownload(false)}>
              Download Entire Playlist ({pl.entries.length})
            </button>
            {msg && <span className="small" style={{ color: "var(--green)" }}>{msg}</span>}
          </div>
        </div>
      )}
    </div>
  );
}
