import { useEffect, useState } from "react";
import { api, Settings } from "../api";

export default function SettingsPage({ settings, onSave }: {
  settings: Settings | null; onSave: (s: Settings) => void;
}) {
  const [s, setS] = useState<Settings | null>(settings);
  const [msg, setMsg] = useState("");
  useEffect(() => { if (settings) setS({ ...settings }); }, [settings]);
  if (!s) return <div className="muted">Loading settings…</div>;

  const set = (k: keyof Settings, v: any) => setS({ ...s, [k]: v });
  const save = async () => {
    const r = await api.saveSettings(s);
    onSave(r); setMsg("Settings saved ✓");
    setTimeout(() => setMsg(""), 2500);
  };
  const reset = async () => {
    if (!confirm("Restore all default settings?")) return;
    const r = await api.saveSettings({});
    onSave(r); setS(r); setMsg("Defaults restored");
  };

  return (
    <div>
      <h1>Settings</h1>
      <div className="sub">Configure defaults, queue behavior, and appearance</div>

      <div className="two-col">
        <div className="card">
          <h2>Downloads</h2>
          <label className="f">Download directory</label>
          <input className="input" value={s.download_dir} onChange={(e) => set("download_dir", e.target.value)} />
          <label className="f">Max concurrent downloads</label>
          <input className="input" type="number" min={1} max={8} value={s.max_concurrent}
            onChange={(e) => set("max_concurrent", parseInt(e.target.value) || 1)} />
          <label className="f">Bandwidth limit (KB/s, 0 = unlimited)</label>
          <input className="input" type="number" min={0} value={s.rate_limit_kbps}
            onChange={(e) => set("rate_limit_kbps", parseInt(e.target.value) || 0)} />
          <label className="f">Filename template</label>
          <input className="input" value={s.filename_template}
            onChange={(e) => set("filename_template", e.target.value)}
            placeholder="{title} {id} {channel} {index} {upload_date} {height}" />
          <div className="muted small" style={{ marginTop: 4 }}>
            Placeholders: {"{title} {id} {channel} {index} {upload_date} {height}"}
          </div>
        </div>
        <div className="card">
          <h2>Defaults & Quality</h2>
          <label className="f">Default video quality</label>
          <select className="input" value={s.default_video_quality}
            onChange={(e) => set("default_video_quality", e.target.value)}>
            {["best", "2160", "1440", "1080", "720", "480", "360", "240", "144"].map((q) => (
              <option key={q} value={q}>{q === "best" ? "Best available" : `${q}p`}</option>
            ))}
          </select>
          <label className="f">Default audio format</label>
          <select className="input" value={s.default_audio_format}
            onChange={(e) => set("default_audio_format", e.target.value)}>
            {["mp3", "m4a", "wav", "flac", "opus"].map((f) => <option key={f}>{f.toUpperCase()}</option>)}
          </select>
          <label className="f">Audio bitrate (kbps)</label>
          <select className="input" value={s.audio_bitrate}
            onChange={(e) => set("audio_bitrate", e.target.value)}>
            {["128", "192", "256", "320"].map((b) => <option key={b}>{b}</option>)}
          </select>
          <label className="f">Subtitle format</label>
          <select className="input" value={s.subtitle_format}
            onChange={(e) => set("subtitle_format", e.target.value)}>
            <option value="srt">SRT</option><option value="vtt">VTT</option>
            <option value="srv3">SBV</option><option value="ttml">TTML</option>
          </select>
          <label className="f">Subtitle languages (comma-separated)</label>
          <input className="input" value={s.subtitle_langs}
            onChange={(e) => set("subtitle_langs", e.target.value)} placeholder="en,es,fr" />
        </div>
        <div className="card">
          <h2>Behavior</h2>
          {([
            ["auto_retry", "Automatic retry on failure"],
            ["skip_completed", "Skip already-downloaded videos"],
            ["organize_folders", "Organize files into folders"],
            ["auto_queue", "Auto-start queue on launch"],
            ["notifications", "Desktop notifications"],
          ] as [keyof Settings, string][]).map(([k, label]) => (
            <label key={String(k)} className="check-item" style={{ marginBottom: 8 }}>
              <input type="checkbox" checked={!!s[k]} onChange={(e) => set(k, e.target.checked)} />
              <span className="small">{label}</span>
            </label>
          ))}
          <label className="f">Max retries</label>
          <input className="input" type="number" min={0} max={10} value={s.max_retries}
            onChange={(e) => set("max_retries", parseInt(e.target.value) || 0)} />
          <label className="f">Theme</label>
          <select className="input" value={s.theme}
            onChange={(e) => set("theme", e.target.value)}>
            <option value="dark">Dark</option><option value="light">Light</option>
          </select>
        </div>
        <div className="card">
          <h2>Download Presets</h2>
          <div className="muted small" style={{ marginBottom: 10 }}>
            Save quality/format combinations for quick reuse.
          </div>
          {(s.presets || []).map((p: any, i: number) => (
            <div key={i} className="row" style={{ justifyContent: "space-between", padding: "6px 0" }}>
              <span className="small">{p.name} — {p.quality} / {p.audio_format || "video"}</span>
              <button className="btn sm danger" onClick={() => set("presets", s.presets.filter((_: any, j: number) => j !== i))}>✕</button>
            </div>
          ))}
          <button className="btn sm" style={{ marginTop: 8 }} onClick={() => {
            const name = prompt("Preset name:");
            if (name) set("presets", [...(s.presets || []), {
              name, quality: s.default_video_quality,
              audio_format: s.default_audio_format, audio_bitrate: s.audio_bitrate }]);
          }}>+ Save current as preset</button>
        </div>
      </div>

      <div className="row" style={{ marginTop: 18 }}>
        <button className="btn primary" onClick={save}>Save Settings</button>
        <button className="btn danger" onClick={reset}>Restore Defaults</button>
        {msg && <span className="small" style={{ color: "var(--green)" }}>{msg}</span>}
      </div>
    </div>
  );
}
