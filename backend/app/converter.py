"""FFmpeg-based media conversion with progress reporting."""
from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path

from .config import get_download_dir, load_settings, UPLOAD_DIR
from .security import sanitize_filename

CONTAINERS = {
    "mp4":  {"v": "libx264", "a": "aac",   "ext": "mp4"},
    "mkv":  {"v": "libx264", "a": "aac",   "ext": "mkv"},
    "webm": {"v": "libvpx-vp9", "a": "libopus", "ext": "webm"},
    "avi":  {"v": "mpeg4", "a": "libmp3lame", "ext": "avi"},
    "mov":  {"v": "libx264", "a": "aac",   "ext": "mov"},
    "mp3":  {"a": "libmp3lame", "ext": "mp3"},
    "m4a":  {"a": "aac",       "ext": "m4a"},
    "wav":  {"a": "pcm_s16le", "ext": "wav"},
    "flac": {"a": "flac",      "ext": "flac"},
}
AUDIO_ONLY = {"mp3", "m4a", "wav", "flac"}


def allowed_media_roots() -> list[Path]:
    s = load_settings()
    return [get_download_dir(s).resolve(), UPLOAD_DIR.resolve()]


def resolve_input(path: str) -> Path:
    p = Path(path).expanduser().resolve()
    for root in allowed_media_roots():
        try:
            p.relative_to(root)
            if p.is_file():
                return p
        except ValueError:
            continue
    raise ValueError("Input file is outside the allowed download/upload directories")


def probe_duration(path: Path) -> float:
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "quiet", "-show_entries", "format=duration",
             "-of", "json", str(path)],
            capture_output=True, text=True, timeout=30)
        return float(json.loads(out.stdout)["format"]["duration"])
    except Exception:
        return 0.0


def build_ffmpeg_args(task: dict, src: Path, dst: Path) -> list[str]:
    opts = task.get("options") or {}
    fmt = (opts.get("output_format") or "mp4").lower()
    if fmt not in CONTAINERS:
        fmt = "mp4"
    conf = CONTAINERS[fmt]

    args = ["ffmpeg", "-y", "-i", str(src), "-hide_banner", "-loglevel", "error",
            "-nostdin", "-progress", "pipe:1", "-nostats"]

    audio_only = fmt in AUDIO_ONLY or opts.get("extract_audio")
    if audio_only:
        args += ["-vn", "-c:a", conf["a"]]
        br = opts.get("audio_bitrate")
        if br and fmt in ("mp3", "m4a", "opus"):
            args += ["-b:a", f"{br}k"]
    else:
        vcodec = opts.get("video_codec") or conf.get("v") or "libx264"
        if vcodec == "copy":
            args += ["-c:v", "copy"]
        else:
            args += ["-c:v", vcodec]
            if vcodec == "libx264":
                crf = opts.get("crf", 23)
                args += ["-preset", "veryfast", "-crf", str(crf)]
            elif vcodec == "libx265":
                args += ["-preset", "veryfast", "-crf", str(opts.get("crf", 28))]
            elif vcodec == "libvpx-vp9":
                args += ["-crf", str(opts.get("crf", 32)), "-b:v", "0"]
        res = opts.get("resolution")
        if res and res != "original":
            try:
                h = int(str(res).replace("p", ""))
                args += ["-vf", f"scale=-2:{h}"]
            except ValueError:
                pass
        acodec = opts.get("audio_codec") or conf.get("a") or "aac"
        args += ["-c:a", acodec]
        abr = opts.get("audio_bitrate")
        if abr and acodec in ("aac", "libmp3lame", "libopus"):
            args += ["-b:a", f"{abr}k"]

    if fmt == "mp4":
        args += ["-movflags", "+faststart"]
    args += ["-map_metadata", "0", str(dst)]
    return args


def convert_task(task: dict, progress_cb, cancel_event) -> dict:
    settings = load_settings()
    opts = task.get("options") or {}
    src = resolve_input(opts.get("input_path") or task.get("url") or "")
    fmt = (opts.get("output_format") or "mp4").lower()
    conf = CONTAINERS.get(fmt, CONTAINERS["mp4"])

    out_dir = get_download_dir(settings) / "Converted"
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = sanitize_filename(opts.get("filename") or src.stem)
    dst = out_dir / f"{stem}.{conf['ext']}"
    if dst == src:
        dst = out_dir / f"{stem}_converted.{conf['ext']}"

    args = build_ffmpeg_args(task, src, dst)
    duration = probe_duration(src)

    proc = subprocess.Popen(
        args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        text=True, bufsize=1)

    last = {"t": 0.0}
    while True:
        if cancel_event.is_set():
            proc.kill()
            raise RuntimeError("Conversion cancelled by user")
        line = proc.stdout.readline()
        if not line:
            break
        line = line.strip()
        if line.startswith("out_time_ms=") or line.startswith("out_time_us="):
            try:
                us = int(line.split("=", 1)[1])
                elapsed = us / 1_000_000.0
                pct = min(99.0, (elapsed / duration * 100.0)) if duration else 0
                now = time.time()
                if now - last["t"] > 0.3:
                    last["t"] = now
                    progress_cb({"status": "downloading", "progress": round(pct, 1),
                                 "downloaded_bytes": int(elapsed * 1e6),
                                 "total_bytes": int(duration * 1e6) if duration else 0,
                                 "speed": 0, "eta": (duration - elapsed) if duration else 0})
            except ValueError:
                pass
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"ffmpeg exited with code {rc}")
    if not dst.is_file():
        raise RuntimeError("Conversion produced no output file")
    progress_cb({"status": "processing"})
    return {"filepath": str(dst), "title": dst.name,
            "size": dst.stat().st_size, "thumbnail": None}
