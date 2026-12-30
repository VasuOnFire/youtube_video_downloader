# YouTube Downloader Pro

A local-first desktop-style application for downloading YouTube videos, audio,
playlists, and subtitles, plus FFmpeg-based media conversion — with a real
download queue, live progress, history, and settings.

## Architecture

```
frontend/   React + TypeScript + Vite (built to static files)
backend/    FastAPI + yt-dlp + FFmpeg + SQLite
             ├── app/main.py        REST API + SSE stream
             ├── app/ytdlp.py       metadata extraction & downloads
             ├── app/manager.py     queue workers, cancel/pause/retry, events
             ├── app/converter.py   FFmpeg conversion jobs
             ├── app/db.py         SQLite persistence (downloads, playlists)
             ├── app/security.py   URL validation, filename sanitizing
             └── app/config.py     settings (data/settings.json)
```

- **Backend**: `http://127.0.0.1:8000` — also serves the built frontend.
- **Data**: `backend/data/` (SQLite DB, settings, uploads, logs).
- **Downloads**: `~/Downloads/YouTubeDownloader/` organized into
  `Videos/`, `Audio/`, `Playlists/<name>/`, `Subtitles/`, `Thumbnails/`, `Converted/`.

## Requirements

- Python 3.10+, Node 18+ (frontend build only)
- `yt-dlp` and `ffmpeg` on PATH:
  `brew install yt-dlp ffmpeg` (macOS) or see yt-dlp/FFmpeg docs.

## Quick start

```bash
chmod +x start.sh
./start.sh
# open http://127.0.0.1:8000
```

Or manually:

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# optional frontend dev server (hot reload, proxies /api to :8000)
cd frontend && npm install && npm run dev   # http://localhost:5173
```

## Deploy to Render

This app requires a Docker web service with FFmpeg and persistent disk storage.
To deploy, connect this repository to Render as a Blueprint and create the
service from `render.yaml`. Set `APP_PASSWORD` to a unique password of at least
12 characters when prompted; Render generates the session-signing secret.
The persistent disk stores the database, settings, uploads, and downloads.

## Features

- **Video downloader** — metadata preview, quality ladder (144p–4K + best),
  format/size estimates, subtitles, thumbnails, custom filenames.
- **Playlist downloader** — full item listing, per-video selection,
  select all/none, index ranges, audio-only mode, duplicate skipping.
- **Audio downloader** — MP3/M4A/WAV/FLAC/Opus, bitrate selection,
  metadata + artwork embedding, batch URL/TXT import, local file conversion.
- **Download manager** — concurrent queue, pause/resume/cancel/retry,
  auto-retry, live speed/ETA/progress over SSE, bandwidth limits.
- **Converter** — MP4/MKV/WebM/AVI/MOV ↔ MP3/M4A/WAV/FLAC via FFmpeg,
  codec/resolution/bitrate options, file upload or download-folder picker.
- **History** — search/filter/sort, open/reveal files, CSV/JSON export,
  record vs. file deletion with confirmation.
- **Settings** — defaults, concurrency, retries, rate limit, filename
  templates, folder organization, theme, presets, restore defaults.
- **Smart URL detection** — watch, youtu.be, Shorts, live, music, and
  playlist URLs (video+playlist URLs detected as `both`).

## API overview

| Endpoint | Purpose |
|---|---|
| `GET /api/detect?url=` | classify video/playlist/both |
| `GET /api/video?url=` | full metadata + formats + subtitles |
| `GET /api/playlist?url=` | playlist entries (flat, paginated by yt-dlp) |
| `POST /api/downloads` | enqueue download items |
| `POST /api/playlists/download` | enqueue playlist range/selection |
| `GET /api/tasks` `/api/history` | queue & history queries |
| `POST /api/tasks/{id}/{pause,resume,cancel,retry}` | task control |
| `POST /api/convert` | FFmpeg conversion (JSON or file upload) |
| `POST /api/import` `/api/import/file` | batch URL / TXT import |
| `GET /api/events` | SSE progress stream |
| `GET/PUT /api/settings` | persisted settings |
| `GET /api/stats` `/api/disk` `/api/health` | dashboard data |

## Notes & limitations

- Downloads rely on `yt-dlp`; availability of formats depends on YouTube.
  Private, DRM-protected, age-gated, or otherwise restricted content cannot
  be fetched — the app surfaces yt-dlp's error instead of bypassing it.
- "Open / Reveal" uses macOS `open`; on Linux it falls back gracefully
  (uses `xdg-open`/`nautilus` if available — see `app/main.py`).
- Pause of a running download is cooperative: the partial `.part` file is
  kept and the task resumes where it left off.
- System tray, auto-update, and OS notifications are desktop-shell features;
  in this web build, notifications are browser-level via the settings flag.

## Testing

```bash
cd backend && .venv/bin/python -m pytest        # if tests/ exists
# manual smoke:
curl localhost:8000/api/health
curl "localhost:8000/api/detect?url=https://youtu.be/dQw4w9WgXcQ"
```
