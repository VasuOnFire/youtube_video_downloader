"""Application configuration: paths, defaults, persisted user settings."""
from __future__ import annotations

import json
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent          # backend/
DATA_DIR = Path(os.environ.get("APP_DATA_DIR", BASE_DIR / "data"))
DB_PATH = DATA_DIR / "app.db"
SETTINGS_PATH = DATA_DIR / "settings.json"
UPLOAD_DIR = DATA_DIR / "uploads"
LOG_DIR = DATA_DIR / "logs"

FRONTEND_DIST = BASE_DIR.parent / "frontend" / "dist"

DEFAULT_SETTINGS: dict = {
    "download_dir": os.environ.get(
        "DOWNLOAD_DIR", str(Path.home() / "Downloads" / "YouTubeDownloader")),
    "max_concurrent": 2,
    "default_video_quality": "best",          # 144..2160 or "best"
    "default_audio_format": "mp3",            # mp3 | m4a | wav | flac | opus
    "audio_bitrate": "192",
    "auto_retry": True,
    "max_retries": 3,
    "rate_limit_kbps": 0,                     # 0 = unlimited
    "theme": "dark",
    "notifications": True,
    "filename_template": "{title}",
    "skip_completed": True,
    "auto_queue": True,
    "organize_folders": True,
    "subtitle_format": "srt",
    "subtitle_langs": "en",
    "presets": [],
}

QUALITY_HEIGHTS = {"144": 144, "240": 240, "360": 360, "480": 480,
                   "720": 720, "1080": 1080, "1440": 1440, "2160": 2160}


def ensure_dirs() -> None:
    for d in (DATA_DIR, UPLOAD_DIR, LOG_DIR):
        d.mkdir(parents=True, exist_ok=True)
    Path(SETTINGS_PATH.parent).mkdir(parents=True, exist_ok=True)


def get_download_dir(settings: dict | None = None) -> Path:
    s = settings or load_settings()
    p = Path(s["download_dir"]).expanduser()
    return p


def load_settings() -> dict:
    ensure_dirs()
    if SETTINGS_PATH.exists():
        try:
            data = json.loads(SETTINGS_PATH.read_text())
            merged = dict(DEFAULT_SETTINGS)
            merged.update({k: v for k, v in data.items() if k in DEFAULT_SETTINGS})
            return merged
        except Exception:
            pass
    return dict(DEFAULT_SETTINGS)


def save_settings(settings: dict) -> dict:
    ensure_dirs()
    clean = {k: settings.get(k, DEFAULT_SETTINGS[k]) for k in DEFAULT_SETTINGS}
    SETTINGS_PATH.write_text(json.dumps(clean, indent=2))
    return clean
