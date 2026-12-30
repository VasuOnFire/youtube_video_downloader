"""URL validation and filesystem safety helpers."""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ALLOWED_HOSTS = {
    "youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com",
    "youtube-nocookie.com", "www.youtube-nocookie.com", "youtu.be",
}

VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
PLAYLIST_ID_RE = re.compile(r"^[A-Za-z0-9_-]{10,100}$")


def validate_youtube_url(url: str) -> dict:
    """Return {'ok': bool, 'type': 'video'|'playlist'|'both'|'invalid', ...}."""
    url = (url or "").strip()
    if not url:
        return {"ok": False, "type": "invalid", "error": "Empty URL"}
    if not url.lower().startswith(("http://", "https://")):
        url = "https://" + url
    try:
        parsed = urlparse(url)
    except Exception:
        return {"ok": False, "type": "invalid", "error": "Malformed URL"}
    host = (parsed.hostname or "").lower()
    if host not in ALLOWED_HOSTS:
        return {"ok": False, "type": "invalid",
                "error": f"Only YouTube URLs are supported (got host '{host}')"}

    qs = parse_qs(parsed.query)
    video_id = qs.get("v", [None])[0]
    playlist_id = qs.get("list", [None])[0]

    # youtu.be/<id>
    if host == "youtu.be":
        parts = [p for p in parsed.path.split("/") if p]
        if parts and VIDEO_ID_RE.match(parts[0]):
            video_id = video_id or parts[0]

    # /shorts/<id>, /live/<id>, /embed/<id>
    parts = [p for p in parsed.path.split("/") if p]
    if len(parts) >= 2 and parts[0] in ("shorts", "live", "embed", "v"):
        if VIDEO_ID_RE.match(parts[1]):
            video_id = video_id or parts[1]

    # /playlist?list=...
    if parts and parts[0] == "playlist" and playlist_id:
        pass

    if video_id and not VIDEO_ID_RE.match(video_id):
        video_id = None
    if playlist_id and not PLAYLIST_ID_RE.match(playlist_id):
        playlist_id = None

    if video_id and playlist_id:
        kind = "both"
    elif playlist_id:
        kind = "playlist"
    elif video_id:
        kind = "video"
    else:
        return {"ok": False, "type": "invalid",
                "error": "Could not find a video or playlist ID in this URL"}

    return {"ok": True, "type": kind, "video_id": video_id,
            "playlist_id": playlist_id, "url": url}


def sanitize_filename(name: str, max_len: int = 120) -> str:
    """Make a string safe for use as a filename on macOS/Linux/Windows."""
    if not name:
        return "untitled"
    name = unicodedata.normalize("NFKC", name)
    name = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", name)
    name = re.sub(r"\s+", " ", name).strip().strip(".")
    name = name[:max_len].rstrip(" .") or "untitled"
    return name
