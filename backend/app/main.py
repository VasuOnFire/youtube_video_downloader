"""YouTube Downloader Pro — FastAPI backend."""
from __future__ import annotations

import csv
import hashlib
import hmac
import io
import json
import os
import re
import shutil
import subprocess
import time
import uuid
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, Query, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import db
from .config import (FRONTEND_DIST, UPLOAD_DIR, ensure_dirs, get_download_dir,
                     load_settings, save_settings)
from .converter import CONTAINERS, AUDIO_ONLY, resolve_input
from .manager import manager
from .security import sanitize_filename, validate_youtube_url
from . import ytdlp

app = FastAPI(title="YouTube Downloader Pro", version="1.0.0")

APP_PASSWORD = os.environ.get("APP_PASSWORD")
APP_SESSION_SECRET = os.environ.get("APP_SESSION_SECRET")
SESSION_MAX_AGE = 12 * 60 * 60

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def _session_signature(issued_at: str) -> str:
    message = f"{APP_PASSWORD}:{issued_at}".encode()
    return hmac.new(APP_SESSION_SECRET.encode(), message, hashlib.sha256).hexdigest()


def _valid_session(value: str | None) -> bool:
    if not value or not APP_PASSWORD or not APP_SESSION_SECRET:
        return False
    try:
        issued_at, signature = value.split(".", 1)
        timestamp = int(issued_at)
    except (ValueError, TypeError):
        return False
    now = int(time.time())
    return (now - SESSION_MAX_AGE <= timestamp <= now
            and hmac.compare_digest(signature, _session_signature(issued_at)))


@app.middleware("http")
async def protect_api(request: Request, call_next):
    if (APP_PASSWORD and request.url.path.startswith("/api/")
            and request.url.path not in {"/api/auth/login", "/api/health"}
            and request.method != "OPTIONS"
            and not _valid_session(request.cookies.get("ydp_session"))):
        return JSONResponse(status_code=401, content={"detail": "Authentication required"})
    return await call_next(request)


@app.on_event("startup")
async def startup() -> None:
    if bool(APP_PASSWORD) != bool(APP_SESSION_SECRET):
        raise RuntimeError("APP_PASSWORD and APP_SESSION_SECRET must both be configured")
    if APP_PASSWORD and len(APP_PASSWORD) < 12:
        raise RuntimeError("APP_PASSWORD must be at least 12 characters")
    ensure_dirs()
    await manager.start()


@app.on_event("shutdown")
async def shutdown() -> None:
    await manager.stop()


# ---------------- health / stats ----------------

class LoginRequest(BaseModel):
    password: str


@app.post("/api/auth/login")
def login(body: LoginRequest, request: Request, response: Response):
    if not APP_PASSWORD or not APP_SESSION_SECRET:
        raise HTTPException(503, "Password protection is not configured")
    if not hmac.compare_digest(body.password.encode("utf-8"), APP_PASSWORD.encode("utf-8")):
        raise HTTPException(401, "Incorrect password")
    issued_at = str(int(time.time()))
    response.set_cookie(
        "ydp_session", f"{issued_at}.{_session_signature(issued_at)}",
        max_age=SESSION_MAX_AGE, httponly=True,
        secure=request.url.scheme == "https", samesite="strict", path="/")
    return {"ok": True}


@app.get("/api/health")
def health():
    return {"ok": True, "ffmpeg": shutil.which("ffmpeg") is not None,
            "yt_dlp": shutil.which("yt-dlp") is not None}


@app.get("/api/stats")
def stats():
    s = db.stats()
    active_speed = sum(t.get("speed") or 0 for t in
                       db.list_downloads(status="downloading", limit=100))
    recent = db.list_downloads(status="completed", limit=8)
    s["current_speed"] = active_speed
    s["recent"] = recent
    return s


@app.get("/api/disk")
def disk():
    s = load_settings()
    d = get_download_dir(s)
    d.mkdir(parents=True, exist_ok=True)
    usage = shutil.disk_usage(d)
    size = sum(f.stat().st_size for f in d.rglob("*") if f.is_file())
    return {"path": str(d), "total": usage.total, "used": usage.used,
            "free": usage.free, "downloaded_bytes": size}


# ---------------- settings ----------------

@app.get("/api/settings")
def get_settings():
    return load_settings()


@app.put("/api/settings")
def put_settings(body: dict):
    return save_settings(body)


# ---------------- URL detection & info ----------------

@app.get("/api/detect")
def detect(url: str = Query(...)):
    v = validate_youtube_url(url)
    if not v["ok"]:
        return {"ok": False, "error": v["error"], "type": "invalid"}
    try:
        info = ytdlp.detect_url_info(v["url"])
    except Exception as e:  # noqa: BLE001
        # Fall back to static URL parsing
        return {"ok": True, "type": v["type"], "video_id": v.get("video_id"),
                "playlist_id": v.get("playlist_id"), "url": v["url"],
                "warning": str(e)[:200]}
    return {"ok": True, "url_type": v["type"], "url": v["url"], **info}


@app.get("/api/video")
def video(url: str = Query(...)):
    v = validate_youtube_url(url)
    if not v["ok"]:
        raise HTTPException(400, v["error"])
    try:
        return ytdlp.video_info(v["url"])
    except Exception as e:  # noqa: BLE001
        raise HTTPException(400, str(e)[:500])


@app.get("/api/playlist")
def playlist(url: str = Query(...), max_items: int = Query(10000, le=50000)):
    v = validate_youtube_url(url)
    if not v["ok"]:
        raise HTTPException(400, v["error"])
    try:
        return ytdlp.playlist_info(v["url"], max_items=max_items)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(400, str(e)[:500])


# ---------------- downloads / queue ----------------

class DownloadItem(BaseModel):
    url: str
    kind: str = "video"           # video | audio | subtitle | thumbnail
    title: str | None = None
    thumbnail: str | None = None
    item_index: int | None = None
    playlist_id: int | None = None
    options: dict = {}


class DownloadRequest(BaseModel):
    items: list[DownloadItem]


@app.post("/api/downloads")
def create_downloads(body: DownloadRequest):
    settings = load_settings()
    created = []
    skipped = []
    for it in body.items:
        check = validate_youtube_url(it.url)
        if not check["ok"]:
            skipped.append({"url": it.url, "error": check["error"]})
            continue
        opts = dict(it.options or {})
        opts.setdefault("quality", settings.get("default_video_quality", "best"))
        if it.kind == "audio":
            opts.setdefault("audio_format", settings.get("default_audio_format", "mp3"))
            opts.setdefault("audio_bitrate", settings.get("audio_bitrate", "192"))
        # duplicate protection
        if settings.get("skip_completed"):
            dup = next((d for d in db.list_downloads(kind=it.kind, limit=2000)
                        if d["url"] == it.url and d["status"] == "completed"), None)
            if dup:
                skipped.append({"url": it.url, "error": "already downloaded", "id": dup["id"]})
                continue
        did = db.insert_download(
            kind=it.kind, url=check["url"], title=it.title,
            status="queued", thumbnail=it.thumbnail,
            playlist_id=it.playlist_id, item_index=it.item_index,
            options=opts)
        created.append(db.get_download(did))
    if created:
        manager.publish_threadsafe({"type": "queue"})
    return {"created": created, "skipped": skipped, "count": len(created)}


@app.get("/api/tasks")
def list_tasks(status: str | None = None, search: str | None = None,
               kind: str | None = None, limit: int = 500):
    return db.list_downloads(status=status, search=search, kind=kind, limit=limit)


@app.get("/api/history")
def history(search: str | None = None, kind: str | None = None,
            sort: str = "date", order: str = "desc", limit: int = 1000):
    rows = db.list_downloads(search=search, kind=kind, limit=limit)
    # include failed/cancelled too for management, exclude active
    active = {"queued", "downloading", "paused"}
    rows = [r for r in rows if r["status"] not in active or search]
    key = {"date": "created_at", "name": "title", "size": "total_bytes"}.get(sort, "created_at")
    rows.sort(key=lambda r: (r.get(key) or 0) if key != "title" else (r.get("title") or "").lower(),
              reverse=(order == "desc"))
    return rows


@app.get("/api/history/export")
def export_history(format: str = "csv"):
    rows = db.list_downloads(limit=100000)
    if format == "json":
        return JSONResponse(rows)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["id", "kind", "title", "url", "status", "filepath",
                "total_bytes", "created_at"])
    for r in rows:
        w.writerow([r["id"], r["kind"], r["title"], r["url"], r["status"],
                    r["filepath"], r["total_bytes"], r["created_at"]])
    return StreamingResponse(io.BytesIO(buf.getvalue().encode()),
                             media_type="text/csv",
                             headers={"Content-Disposition":
                                      "attachment; filename=history.csv"})


@app.post("/api/tasks/{tid}/cancel")
def cancel_task(tid: int):
    return {"ok": manager.request_cancel(tid)}


@app.post("/api/tasks/{tid}/pause")
def pause_task(tid: int):
    return {"ok": manager.pause_task(tid)}


@app.post("/api/tasks/{tid}/resume")
def resume_task(tid: int):
    return {"ok": manager.resume_task(tid)}


@app.post("/api/tasks/{tid}/retry")
def retry_task(tid: int):
    return {"ok": manager.retry_task(tid)}


@app.delete("/api/tasks/{tid}")
def delete_task(tid: int, delete_file: bool = Query(False)):
    t = db.get_download(tid)
    if not t:
        raise HTTPException(404, "Not found")
    if delete_file and t.get("filepath"):
        p = Path(t["filepath"]).expanduser()
        try:
            p.resolve().relative_to(get_download_dir(load_settings()).resolve())
            if p.is_file():
                p.unlink()
        except (ValueError, OSError):
            pass
    db.delete_download(tid)
    return {"ok": True}


def _open_path(t: dict, reveal: bool) -> dict:
    fp = t.get("filepath")
    if not fp:
        raise HTTPException(404, "No file associated")
    p = Path(fp).expanduser()
    if reveal:
        subprocess.run(["open", "-R", str(p)], check=False)
    else:
        subprocess.run(["open", str(p)], check=False)
    return {"ok": True}


@app.post("/api/tasks/{tid}/open")
def open_task(tid: int):
    t = db.get_download(tid)
    if not t:
        raise HTTPException(404, "Not found")
    return _open_path(t, reveal=False)


@app.post("/api/tasks/{tid}/reveal")
def reveal_task(tid: int):
    t = db.get_download(tid)
    if not t:
        raise HTTPException(404, "Not found")
    return _open_path(t, reveal=True)


# ---------------- playlists ----------------

class PlaylistDownloadRequest(BaseModel):
    playlist_url: str
    playlist_title: str | None = None
    items: list[dict] = []          # [{url,title,thumbnail,index}]
    start: int | None = None        # 1-based index range
    end: int | None = None
    kind: str = "video"             # video | audio
    quality: str | None = None
    options: dict = {}


@app.post("/api/playlists/download")
def playlist_download(body: PlaylistDownloadRequest):
    settings = load_settings()
    pid = db.insert_playlist(body.playlist_url, body.playlist_title, None, None,
                             len(body.items), None)
    items = body.items
    if body.start or body.end:
        s = body.start or 1
        e = body.end or len(items)
        items = [it for it in items if s <= (it.get("index") or 0) <= e]
    created, skipped = [], []
    for it in items:
        check = validate_youtube_url(it["url"])
        if not check["ok"]:
            skipped.append({"url": it["url"], "error": check["error"]})
            continue
        if settings.get("skip_completed"):
            dup = next((d for d in db.list_downloads(kind="playlist_item", limit=5000)
                        if d["url"] == check["url"] and d["status"] == "completed"), None)
            if dup:
                skipped.append({"url": it["url"], "error": "already downloaded", "id": dup["id"]})
                continue
        opts = dict(body.options or {})
        opts["quality"] = body.quality or settings.get("default_video_quality", "best")
        opts["playlist_title"] = body.playlist_title
        did = db.insert_download(
            kind="playlist_item" if body.kind == "video" else "audio",
            url=check["url"], title=it.get("title"), thumbnail=it.get("thumbnail"),
            status="queued", playlist_id=pid, item_index=it.get("index"), options=opts)
        created.append(did)
    import asyncio
    manager.publish_threadsafe({"type": "queue"})
    return {"playlist_id": pid, "created": len(created), "skipped": skipped,
            "task_ids": created}


@app.get("/api/playlists")
def playlists():
    return db.list_playlists()


# ---------------- batch URL import ----------------

_URL_RE = re.compile(r"https?://[^\s\"'<>]+")


class ImportRequest(BaseModel):
    text: str | None = None
    kind: str = "video"
    options: dict = {}


@app.post("/api/import")
def import_urls(body: ImportRequest):
    settings = load_settings()
    text = body.text or ""
    urls = _URL_RE.findall(text)
    # dedupe preserve order
    seen, uniq = set(), []
    for u in urls:
        if u not in seen:
            seen.add(u)
            uniq.append(u)
    items = [DownloadItem(url=u, kind=body.kind, options=body.options) for u in uniq]
    return create_downloads(DownloadRequest(items=items))


@app.post("/api/import/file")
async def import_file(file: UploadFile = File(...), kind: str = "video"):
    raw = await file.read()
    if len(raw) > 2_000_000:
        raise HTTPException(400, "File too large")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        text = raw.decode("latin-1")
    return import_urls(ImportRequest(text=text, kind=kind))


# ---------------- converter ----------------

class ConvertRequest(BaseModel):
    input_path: str | None = None
    output_format: str = "mp4"
    video_codec: str | None = None
    audio_codec: str | None = None
    audio_bitrate: str | None = None
    resolution: str | None = None
    extract_audio: bool = False
    filename: str | None = None


@app.get("/api/convert/formats")
def convert_formats():
    return {"containers": CONTAINERS, "audio_only": sorted(AUDIO_ONLY)}


@app.post("/api/convert")
async def convert(req: ConvertRequest | None = None,
                  file: UploadFile | None = File(None)):
    opts = {}
    if file is not None:
        ensure_dirs()
        safe = sanitize_filename(file.filename or "input.bin")
        dest = UPLOAD_DIR / f"{uuid.uuid4().hex[:8]}_{safe}"
        dest.write_bytes(await file.read())
        opts["input_path"] = str(dest)
        if req:
            opts.update(req.model_dump(exclude={"input_path"}, exclude_none=True))
    elif req and req.input_path:
        opts = req.model_dump(exclude_none=True)
    else:
        raise HTTPException(400, "Provide input_path or upload a file")

    # validate input early for clear errors
    try:
        resolve_input(opts["input_path"])
    except ValueError as e:
        raise HTTPException(400, str(e))

    did = db.insert_download(
        kind="conversion", url=opts["input_path"],
        title=Path(opts["input_path"]).name, status="queued", options=opts)
    import asyncio
    manager.publish_threadsafe({"type": "queue"})
    return {"id": did, "task": db.get_download(did)}


@app.get("/api/files/browse")
def browse_files():
    s = load_settings()
    base = get_download_dir(s)
    base.mkdir(parents=True, exist_ok=True)
    files = []
    for p in sorted(base.rglob("*")):
        if p.is_file() and p.suffix.lower() in (
                ".mp4", ".mkv", ".webm", ".avi", ".mov", ".mp3", ".m4a",
                ".wav", ".flac", ".ogg", ".opus"):
            try:
                files.append({"path": str(p), "name": p.name,
                              "size": p.stat().st_size,
                              "rel": str(p.relative_to(base))})
            except OSError:
                pass
        if len(files) >= 2000:
            break
    return {"dir": str(base), "files": files}


# ---------------- SSE ----------------

@app.get("/api/events")
async def events():
    return StreamingResponse(
        manager.event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# ---------------- static frontend ----------------

if FRONTEND_DIST.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="static")
