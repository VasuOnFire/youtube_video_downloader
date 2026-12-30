import { useRef, useState } from "react";
import { api, fmtBytes, Settings } from "../api";
import { LiveState } from "../App";
import { Download, FileAudio, Upload } from "lucide-react";

const AUDIO_FORMATS = [
  { v: "mp3", label: "MP3" }, { v: "m4a", label: "M4A (AAC)" },
  { v: "wav", label: "WAV" }, { v: "flac", label: "FLAC" },
  { v: "opus", label: "Opus" },
];

export default function AudioPage({ settings }: { live: LiveState; settings: Settings | null }) {
  const [tab, setTab] = useState<"urls" | "files">("urls");
  const [text, setText] = useState("");
  const [format, setFormat] = useState(settings?.default_audio_format || "mp3");
  const [bitrate, setBitrate] = useState(settings?.audio_bitrate || "192");
  const [filename, setFilename] = useState("");
  const [msg, setMsg] = useState("");
  const [busy, setBusy] = useState(false);
  const txtRef = useRef<HTMLInputElement>(null);
  const [files, setFiles] = useState<File[]>([]);

  const queueUrls = async () => {
    setBusy(true); setMsg("");
    try {
      const r = await api.importUrls(text, "audio",
        { audio_format: format, audio_bitrate: bitrate, filename: filename || undefined });
      setMsg(`Queued ${r.count} audio download(s)${r.skipped?.length ? ` · skipped ${r.skipped.length}` : ""}`);
      setText("");
    } catch (e: any) { setMsg("Error: " + e.message); }
    finally { setBusy(false); }
  };

  const queueFiles = async () => {
    setBusy(true); setMsg("");
    let ok = 0, fail = 0;
    for (const f of files) {
      try {
        const opts: any = { output_format: format === "mp3" ? "mp3" : format,
          audio_bitrate: bitrate, extract_audio: true };
        await api.convertFile(f, opts);
        ok++;
      } catch { fail++; }
    }
    setMsg(`Queued ${ok} conversion(s)${fail ? ` · ${fail} failed` : ""}`);
    setFiles([]); setBusy(false);
  };

  return (
    <div>
      <h1>Audio Downloader</h1>
      <div className="sub">Extract MP3, M4A, WAV, FLAC and more — single videos or batches</div>

      <div className="card">
        <div className="row" style={{ marginBottom: 14 }}>
          <button className={`btn ${tab === "urls" ? "primary" : ""}`} onClick={() => setTab("urls")}>
            <FileAudio size={15} /> From YouTube URLs
          </button>
          <button className={`btn ${tab === "files" ? "primary" : ""}`} onClick={() => setTab("files")}>
            <Upload size={15} /> Batch Convert Local Files
          </button>
        </div>

        <div className="row" style={{ marginBottom: 14 }}>
          <div style={{ width: 160 }}>
            <label className="f">Format</label>
            <select className="input" value={format} onChange={(e) => setFormat(e.target.value)}>
              {AUDIO_FORMATS.map((f) => <option key={f.v} value={f.v}>{f.label}</option>)}
            </select>
          </div>
          <div style={{ width: 140 }}>
            <label className="f">Bitrate (kbps)</label>
            <select className="input" value={bitrate} onChange={(e) => setBitrate(e.target.value)}>
              {["128", "192", "256", "320"].map((b) => <option key={b}>{b}</option>)}
            </select>
          </div>
          {tab === "urls" && (
            <div style={{ flex: 1, minWidth: 200 }}>
              <label className="f">Filename template (optional)</label>
              <input className="input" placeholder="{title}" value={filename}
                onChange={(e) => setFilename(e.target.value)} />
            </div>
          )}
        </div>

        {tab === "urls" ? (
          <>
            <label className="f">YouTube URLs — one per line (videos, playlists, Shorts, youtu.be)</label>
            <textarea className="input" rows={7}
              placeholder={"https://youtu.be/xxxx\nhttps://www.youtube.com/playlist?list=xxxx"}
              value={text} onChange={(e) => setText(e.target.value)} />
            <div className="row" style={{ marginTop: 12 }}>
              <button className="btn primary" disabled={busy || !text.trim()} onClick={queueUrls}>
                <Download size={15} /> Queue Audio Downloads
              </button>
              <button className="btn" onClick={() => txtRef.current?.click()}>Import .txt file</button>
              <input ref={txtRef} type="file" accept=".txt,.csv" style={{ display: "none" }}
                onChange={async (e) => {
                  const f = e.target.files?.[0];
                  if (f) {
                    const r = await api.importFile(f, "audio");
                    setMsg(`Imported: queued ${r.count} · skipped ${r.skipped?.length || 0}`);
                  }
                  e.target.value = "";
                }} />
            </div>
          </>
        ) : (
          <>
            <div
              className="card" style={{ borderStyle: "dashed", textAlign: "center", padding: 30, cursor: "pointer" }}
              onClick={() => document.getElementById("audio-file-input")?.click()}
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => {
                e.preventDefault();
                setFiles((f) => [...f, ...Array.from(e.dataTransfer.files)]);
              }}>
              <Upload size={22} style={{ margin: "0 auto 8px", display: "block", color: "var(--muted)" }} />
              <div className="small">Drop audio/video files here or click to browse</div>
              <input id="audio-file-input" type="file" multiple style={{ display: "none" }}
                accept=".mp4,.mkv,.webm,.avi,.mov,.mp3,.m4a,.wav,.flac,.ogg"
                onChange={(e) => setFiles((f) => [...f, ...Array.from(e.target.files || [])])} />
            </div>
            {files.length > 0 && (
              <div style={{ marginTop: 10 }}>
                {files.map((f, i) => (
                  <div key={i} className="row small" style={{ justifyContent: "space-between", padding: "4px 0" }}>
                    <span>{f.name} <span className="muted">({fmtBytes(f.size)})</span></span>
                    <button className="btn sm danger" onClick={() => setFiles(files.filter((_, j) => j !== i))}>✕</button>
                  </div>
                ))}
                <button className="btn primary" style={{ marginTop: 10 }} disabled={busy} onClick={queueFiles}>
                  Convert {files.length} file(s)
                </button>
              </div>
            )}
          </>
        )}
        {msg && <div className="small" style={{ marginTop: 10, color: "var(--green)" }}>{msg}</div>}
      </div>
    </div>
  );
}
