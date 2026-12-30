import { useRef, useState } from "react";
import { api, VideoInfo, fmtBytes, fmtDuration, Settings } from "../api";
import { LiveState } from "../App";
import { Download, Link2 } from "lucide-react";

export default function VideoPage({ settings }: { live: LiveState; settings: Settings | null }) {
  const [url, setUrl] = useState("");
  const [info, setInfo] = useState<VideoInfo | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [quality, setQuality] = useState("best");
  const [filename, setFilename] = useState("");
  const [subs, setSubs] = useState<string[]>([]);
  const [autoSubs, setAutoSubs] = useState(false);
  const [wantThumb, setWantThumb] = useState(true);
  const [msg, setMsg] = useState("");
  const fileRef = useRef<HTMLInputElement>(null);

  const fetchInfo = async () => {
    setError(""); setInfo(null); setMsg("");
    if (!url.trim()) return setError("Paste a YouTube URL first");
    setLoading(true);
    try {
      const det = await api.detect(url);
      if (!det.ok) throw new Error(det.error || "Invalid URL");
      if (det.url_type === "playlist" || det.kind === "playlist")
        throw new Error("This is a playlist URL — use the Playlist Downloader");
      const v = await api.video(det.url || url);
      setInfo(v);
      setQuality(settings?.default_video_quality || "best");
    } catch (e: any) {
      setError(e.message || "Failed to fetch video info");
    } finally { setLoading(false); }
  };

  const startDownload = async (kind: "video" | "audio" | "subtitle" | "thumbnail" = "video") => {
    if (!info) return;
    setMsg("");
    try {
      const options: any = {
        quality, filename: filename || undefined,
        thumbnail: wantThumb,
        subtitles: subs.length > 0, subtitle_langs: subs.join(","),
        auto_subs: autoSubs,
      };
      const r = await api.createDownloads([{
        url: info.webpage_url || `https://www.youtube.com/watch?v=${info.id}`,
        kind, title: info.title, thumbnail: info.thumbnail, options,
      }]);
      setMsg(`Queued ${r.count} download(s)${r.skipped?.length ? `, skipped ${r.skipped.length}` : ""}`);
      if (kind === "subtitle" || kind === "thumbnail") setSubs([]);
    } catch (e: any) { setMsg("Error: " + e.message); }
  };

  const allSubLangs = Array.from(new Set([...(info?.subtitles || []), ...(info?.automatic_captions || [])])).sort();
  const sizeFor = (h?: number | null) => {
    if (!h || !info) return "";
    const f = info.formats.filter((f) => f.has_video && f.height === h)
      .sort((a, b) => (b.filesize || 0) - (a.filesize || 0))[0];
    return f?.filesize ? `~${fmtBytes(f.filesize)}` : "";
  };

  return (
    <div>
      <h1>Video Downloader</h1>
      <div className="sub">Paste a YouTube video, Shorts, or youtu.be link</div>

      <div className="card" style={{ marginBottom: 18 }}>
        <div className="row">
          <input className="input" style={{ flex: 1 }} placeholder="https://www.youtube.com/watch?v=..."
            value={url} onChange={(e) => setUrl(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && fetchInfo()} />
          <button className="btn primary" onClick={fetchInfo} disabled={loading}>
            <Link2 size={15} /> {loading ? "Fetching…" : "Fetch Info"}
          </button>
        </div>
        {error && <div style={{ color: "var(--red)", marginTop: 10, fontSize: 14 }}>{error}</div>}
      </div>

      {info && (
        <div className="card">
          <div className="row" style={{ alignItems: "flex-start" }}>
            <img className="thumb" style={{ width: 200, height: 113 }} src={info.thumbnail} alt="" />
            <div style={{ flex: 1, minWidth: 0 }}>
              <h2 style={{ marginBottom: 4 }}>{info.title}</h2>
              <div className="muted small">
                {info.channel} · {fmtDuration(info.duration)} · {info.upload_date || ""}
                {info.view_count ? ` · ${info.view_count.toLocaleString()} views` : ""}
              </div>
              {info.description && (
                <p className="muted small" style={{ marginTop: 8, maxHeight: 90, overflow: "hidden" }}>{info.description}</p>
              )}
            </div>
          </div>

          <div className="two-col" style={{ marginTop: 18 }}>
            <div>
              <label className="f">Quality</label>
              <select className="input" value={quality} onChange={(e) => setQuality(e.target.value)}>
                {info.qualities.map((q) => (
                  <option key={q.value} value={q.value}>{q.label} {sizeFor(q.height)}</option>
                ))}
              </select>
              <label className="f">Custom filename (optional)</label>
              <input className="input" placeholder="{title} [id] — uses template" value={filename}
                onChange={(e) => setFilename(e.target.value)} />
              <label className="f">Subtitles / Captions</label>
              <div className="check-grid" style={{ maxHeight: 140, overflowY: "auto" }}>
                {allSubLangs.map((l) => (
                  <label key={l} className={`check-item ${subs.includes(l) ? "sel" : ""}`}>
                    <input type="checkbox" checked={subs.includes(l)}
                      onChange={(e) => setSubs(e.target.checked ? [...subs, l] : subs.filter((x) => x !== l))} />
                    <span className="small">{l}</span>
                  </label>
                ))}
                {allSubLangs.length === 0 && <span className="muted small">No subtitles available</span>}
              </div>
              <label className="check-item" style={{ marginTop: 8 }}>
                <input type="checkbox" checked={autoSubs} onChange={(e) => setAutoSubs(e.target.checked)} />
                <span className="small">Include auto-generated captions</span>
              </label>
              <label className="check-item">
                <input type="checkbox" checked={wantThumb} onChange={(e) => setWantThumb(e.target.checked)} />
                <span className="small">Download thumbnail</span>
              </label>
            </div>
            <div>
              <label className="f">Actions</label>
              <div className="row" style={{ flexDirection: "column", alignItems: "stretch" }}>
                <button className="btn primary" onClick={() => startDownload("video")}>
                  <Download size={15} /> Download Video
                </button>
                <button className="btn" onClick={() => startDownload("audio")}>Download Audio (MP3)</button>
                {subs.length > 0 && <button className="btn" onClick={() => startDownload("subtitle")}>Download Subtitles Only</button>}
                <button className="btn" onClick={() => startDownload("thumbnail")}>Download Thumbnail Only</button>
              </div>
              {msg && <div className="small" style={{ marginTop: 12, color: "var(--green)" }}>{msg}</div>}
            </div>
          </div>
        </div>
      )}
      <input ref={fileRef} type="file" accept=".txt,.csv" style={{ display: "none" }} />
    </div>
  );
}
