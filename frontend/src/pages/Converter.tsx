import { useEffect, useRef, useState } from "react";
import { api, fmtBytes, Settings } from "../api";
import { LiveState } from "../App";
import { RefreshCw, Upload, FolderOpen } from "lucide-react";

const VIDEO_CONTAINERS = ["mp4", "mkv", "webm", "avi", "mov"];
const AUDIO_CONTAINERS = ["mp3", "m4a", "wav", "flac"];
const ALL = [...VIDEO_CONTAINERS, ...AUDIO_CONTAINERS];

export default function ConverterPage({ settings }: { live: LiveState; settings: Settings | null }) {
  const [mode, setMode] = useState<"upload" | "path">("upload");
  const [file, setFile] = useState<File | null>(null);
  const [path, setPath] = useState("");
  const [files, setFiles] = useState<any[]>([]);
  const [outFmt, setOutFmt] = useState("mp4");
  const [vcodec, setVcodec] = useState("");
  const [acodec, setAcodec] = useState("");
  const [abr, setAbr] = useState("192");
  const [res, setRes] = useState("original");
  const [extractAudio, setExtractAudio] = useState(false);
  const [msg, setMsg] = useState("");
  const [busy, setBusy] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => { api.browseFiles().then((r) => setFiles(r.files)).catch(() => {}); }, []);

  const submit = async () => {
    setBusy(true); setMsg("");
    try {
      const opts: any = {
        output_format: outFmt, video_codec: vcodec || undefined,
        audio_codec: acodec || undefined, audio_bitrate: abr || undefined,
        resolution: res, extract_audio: extractAudio,
      };
      if (mode === "upload") {
        if (!file) throw new Error("Choose a file first");
        await api.convertFile(file, opts);
        setMsg(`Queued conversion of ${file.name}`);
        setFile(null);
      } else {
        if (!path) throw new Error("Enter a file path");
        await api.convertPath({ input_path: path, ...opts });
        setMsg(`Queued conversion of ${path}`);
      }
    } catch (e: any) { setMsg("Error: " + e.message); }
    finally { setBusy(false); }
  };

  const isAudio = AUDIO_CONTAINERS.includes(outFmt);

  return (
    <div>
      <h1>Format Converter</h1>
      <div className="sub">Convert local media files with FFmpeg — MP4, MKV, WebM, AVI, MOV, MP3, M4A, WAV, FLAC</div>

      <div className="card">
        <div className="row" style={{ marginBottom: 14 }}>
          <button className={`btn ${mode === "upload" ? "primary" : ""}`} onClick={() => setMode("upload")}>
            <Upload size={15} /> Upload File
          </button>
          <button className={`btn ${mode === "path" ? "primary" : ""}`} onClick={() => setMode("path")}>
            <FolderOpen size={15} /> From Download Folder
          </button>
        </div>

        {mode === "upload" ? (
          <div className="card" style={{ borderStyle: "dashed", textAlign: "center", padding: 26, cursor: "pointer", marginBottom: 14 }}
            onClick={() => inputRef.current?.click()}
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => { e.preventDefault(); setFile(e.dataTransfer.files[0]); }}>
            <input ref={inputRef} type="file" style={{ display: "none" }}
              accept=".mp4,.mkv,.webm,.avi,.mov,.mp3,.m4a,.wav,.flac,.ogg,.opus"
              onChange={(e) => setFile(e.target.files?.[0] || null)} />
            {file ? (
              <div><b>{file.name}</b> <span className="muted small">({fmtBytes(file.size)})</span></div>
            ) : (
              <div className="small muted">Drop a media file here or click to browse</div>
            )}
          </div>
        ) : (
          <div style={{ marginBottom: 14 }}>
            <label className="f">Select file from download folder</label>
            <select className="input" value={path} onChange={(e) => setPath(e.target.value)}>
              <option value="">— choose a file —</option>
              {files.map((f) => (
                <option key={f.path} value={f.path}>{f.rel} ({fmtBytes(f.size)})</option>
              ))}
            </select>
            {files.length === 0 && <div className="muted small" style={{ marginTop: 6 }}>No media files found in the download folder yet.</div>}
          </div>
        )}

        <div className="row" style={{ alignItems: "flex-end" }}>
          <div style={{ width: 150 }}>
            <label className="f">Output format</label>
            <select className="input" value={outFmt} onChange={(e) => { setOutFmt(e.target.value); setExtractAudio(AUDIO_CONTAINERS.includes(e.target.value)); }}>
              <optgroup label="Video">{VIDEO_CONTAINERS.map((f) => <option key={f}>{f.toUpperCase()}</option>)}</optgroup>
              <optgroup label="Audio">{AUDIO_CONTAINERS.map((f) => <option key={f}>{f.toUpperCase()}</option>)}</optgroup>
            </select>
          </div>
          {!isAudio && (
            <>
              <div style={{ width: 150 }}>
                <label className="f">Video codec</label>
                <select className="input" value={vcodec} onChange={(e) => setVcodec(e.target.value)}>
                  <option value="">Auto</option>
                  <option value="libx264">H.264</option>
                  <option value="libx265">H.265/HEVC</option>
                  <option value="libvpx-vp9">VP9</option>
                  <option value="mpeg4">MPEG-4</option>
                  <option value="copy">Copy (no re-encode)</option>
                </select>
              </div>
              <div style={{ width: 130 }}>
                <label className="f">Resolution</label>
                <select className="input" value={res} onChange={(e) => setRes(e.target.value)}>
                  {["original", "2160", "1440", "1080", "720", "480", "360", "240"].map((r) => (
                    <option key={r} value={r}>{r === "original" ? "Original" : `${r}p`}</option>
                  ))}
                </select>
              </div>
            </>
          )}
          <div style={{ width: 140 }}>
            <label className="f">Audio codec</label>
            <select className="input" value={acodec} onChange={(e) => setAcodec(e.target.value)}>
              <option value="">Auto</option>
              <option value="aac">AAC</option>
              <option value="libmp3lame">MP3</option>
              <option value="libopus">Opus</option>
              <option value="libvorbis">Vorbis</option>
              <option value="pcm_s16le">PCM</option>
              <option value="flac">FLAC</option>
            </select>
          </div>
          <div style={{ width: 120 }}>
            <label className="f">Bitrate</label>
            <select className="input" value={abr} onChange={(e) => setAbr(e.target.value)}>
              {["128", "192", "256", "320"].map((b) => <option key={b}>{b}k</option>)}
            </select>
          </div>
          {!isAudio && (
            <label className="check-item" style={{ alignSelf: "flex-end", marginBottom: 4 }}>
              <input type="checkbox" checked={extractAudio} onChange={(e) => setExtractAudio(e.target.checked)} />
              <span className="small">Audio only</span>
            </label>
          )}
          <button className="btn primary" disabled={busy || (mode === "upload" ? !file : !path)} onClick={submit}>
            <RefreshCw size={15} /> {busy ? "Queueing…" : "Convert"}
          </button>
        </div>
        {msg && <div className="small" style={{ marginTop: 12, color: msg.startsWith("Error") ? "var(--red)" : "var(--green)" }}>{msg}</div>}
      </div>
    </div>
  );
}
