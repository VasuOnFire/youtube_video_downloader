"""yt-dlp integration: metadata extraction, format listing, and downloads."""
from __future__ import annotations

import asyncio
import time
from pathlib import Path

import yt_dlp

from .config import get_download_dir, load_settings
from .security import sanitize_filename

YDLP_BASE = {
    "noplaylist": False,
    "ignoreerrors": True,
    "no_warnings": True,
    "quiet": True,
    "noprogress": True,
    "socket_timeout": 30,
    "retries": 3,
    "fragment_retries": 3,
    "continuedl": True,
    "overwrites": False,
    "restrictfilenames": False,
}


class DownloadCancelled(Exception):
    pass


def ydl_extract(url: str, extra: dict | None = None) -> dict:
    opts = dict(YDLP_BASE)
    opts.update(extra or {})
    with yt_dlp.YoutubeDL(opts) as ydl:
        return ydl.extract_info(url, download=False)


def detect_url_info(url: str) -> dict:
    """Lightweight detection + basic info without full format extraction."""
    info = ydl_extract(url, {"extract_flat": True, "playlistend": 1})
    ie = (info or {}).get("_type") or ""
    entries = (info or {}).get("entries") or []
    is_playlist = ie == "playlist" or (entries and isinstance(entries[0], dict)
                                     and entries[0].get("ie_key") in ("Youtube", "YoutubeTab"))
    if is_playlist:
        return {"kind": "playlist", "title": info.get("title"),
                "channel": (info.get("channel") or info.get("uploader")),
                "thumbnail": info.get("thumbnail"),
                "count_hint": info.get("playlist_count")}
    return {"kind": "video", "id": info.get("id"), "title": info.get("title"),
            "duration": info.get("duration"), "thumbnail": info.get("thumbnail")}


def video_info(url: str) -> dict:
    info = ydl_extract(url, {"extract_flat": False})
    if not info:
        raise ValueError("Could not fetch video info (private, deleted, or unavailable)")
    if info.get("_type") == "playlist" or info.get("entries"):
        raise ValueError("URL points to a playlist — use the Playlist Downloader")

    formats = []
    for f in info.get("formats") or []:
        if not f.get("url") and not f.get("manifest_url"):
            continue
        h = f.get("height") or 0
        vcodec = f.get("vcodec")
        acodec = f.get("acodec")
        size = f.get("filesize") or f.get("filesize_approx")
        if size is None and f.get("tbr") and info.get("duration"):
            size = int(f["tbr"] * 1000 / 8 * info["duration"])
        formats.append({
            "format_id": f.get("format_id"),
            "ext": f.get("ext"),
            "height": h,
            "width": f.get("width"),
            "fps": f.get("fps"),
            "vcodec": vcodec,
            "acodec": acodec,
            "abr": f.get("abr"),
            "tbr": f.get("tbr"),
            "filesize": size,
            "protocol": f.get("protocol"),
            "has_video": vcodec not in (None, "none"),
            "has_audio": acodec not in (None, "none"),
        })

    # Build quality ladder for combined/best downloads
    heights = sorted({f["height"] for f in formats
                      if f["has_video"] and f["height"]}, reverse=True)
    qualities = [{"label": "Original / Best", "value": "best", "height": None}]
    for h in heights:
        if h <= 4320:
            label = {144: "144p", 240: "240p", 360: "360p", 480: "480p",
                     720: "720p HD", 1080: "1080p Full HD",
                     1440: "1440p 2K", 2160: "2160p 4K"}.get(h, f"{h}p")
            qualities.append({"label": label, "value": str(h), "height": h})

    audio_formats = [f for f in formats if f["has_audio"] and not f["has_video"]]
    subs = list((info.get("subtitles") or {}).keys())
    auto_subs = list((info.get("automatic_captions") or {}).keys())

    return {
        "id": info.get("id"),
        "title": info.get("title"),
        "description": (info.get("description") or "")[:4000],
        "channel": info.get("channel") or info.get("uploader"),
        "uploader_id": info.get("uploader_id"),
        "duration": info.get("duration"),
        "upload_date": info.get("upload_date"),
        "view_count": info.get("view_count"),
        "like_count": info.get("like_count"),
        "thumbnail": info.get("thumbnail"),
        "duration_string": info.get("duration_string"),
        "webpage_url": info.get("webpage_url"),
        "is_live": info.get("is_live"),
        "was_live": info.get("was_live"),
        "formats": formats,
        "qualities": qualities,
        "audio_formats": audio_formats,
        "subtitles": subs,
        "automatic_captions": auto_subs[:50],
        "tags": info.get("tags") or [],
        "categories": info.get("categories") or [],
    }


def playlist_info(url: str, max_items: int = 10000) -> dict:
    opts = dict(YDLP_BASE)
    opts["extract_flat"] = True
    opts["playlistend"] = max_items
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=False)
    if not info:
        raise ValueError("Could not fetch playlist info")
    entries = []
    for i, e in enumerate(info.get("entries") or [], start=1):
        if not isinstance(e, dict):
            continue
        vid = e.get("id") or (e.get("url", "").split("v=")[-1] if "v=" in str(e.get("url")) else None)
        if not vid:
            continue
        entries.append({
            "index": i,
            "id": vid,
            "title": e.get("title") or f"Video {vid}",
            "url": f"https://www.youtube.com/watch?v={vid}",
            "duration": e.get("duration"),
            "thumbnail": (e.get("thumbnails") or [{}])[-1].get("url")
                         if e.get("thumbnails") else f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg",
        })
    if not entries:
        raise ValueError("Playlist is empty or all entries are unavailable")
    return {
        "id": info.get("id"),
        "title": info.get("title"),
        "channel": info.get("channel") or info.get("uploader"),
        "description": (info.get("description") or "")[:2000],
        "thumbnail": info.get("thumbnail"),
        "url": info.get("webpage_url") or url,
        "item_count": len(entries),
        "entries": entries,
    }


def build_format_selector(kind: str, quality: str) -> str:
    """kind: video|audio ; quality: 'best' or height string."""
    if kind == "audio":
        return "bestaudio/best"
    if quality in ("best", "", None):
        return "bv*+ba/b"
    h = int(quality)
    return f"bestvideo[height<={h}]+bestaudio/best[height<={h}]/b[height<={h}]/bv*+ba/b"


def build_outtmpl(task: dict, settings: dict) -> str:
    base = get_download_dir(settings)
    opts = task.get("options") or {}
    organize = settings.get("organize_folders", True)
    kind = task.get("kind", "video")

    folder_map = {
        "video": "Videos", "audio": "Audio", "subtitle": "Subtitles",
        "thumbnail": "Thumbnails", "conversion": "Converted",
        "playlist_item": "Playlists",
    }
    folder = folder_map.get(kind, "Videos")

    playlist_folder = ""
    if kind == "playlist_item" and organize:
        pf = sanitize_filename(opts.get("playlist_title") or f"Playlist_{task.get('playlist_id') or 'misc'}")
        playlist_folder = f"/{pf}"

    template = opts.get("template") or settings.get("filename_template") or "{title}"
    # Convert friendly placeholders to yt-dlp fields
    repl = {
        "{title}": "%(title)s", "{id}": "%(id)s", "{channel}": "%(channel)s",
        "{uploader}": "%(uploader)s", "{index}": "%(playlist_index)s",
        "{upload_date}": "%(upload_date>%Y-%m-%d)s",
        "{height}": "%(height)s", "{ext}": "%(ext)s",
    }
    for k, v in repl.items():
        template = template.replace(k, v)
    template = sanitize_filename(template.replace("%", "_")) if "%(" not in template else template
    if "%(" in template:
        name = template
    else:
        name = sanitize_filename(template)
    # yt-dlp outtmpl: literal dirs + template + uniqueness suffix
    out = f"{base}/{folder}{playlist_folder}/{name} [%(id)s].%(ext)s"
    return out


def _find_output(ydl, info: dict, expected: str, outtmpl: str) -> str | None:
    " robustly locate the produced file (extension may change after post-processing)."""
    p = Path(expected)
    if p.is_file() and p.suffix not in (".part", ".ytdl"):
        return str(p)
    directory = p.parent
    if not directory.is_dir():
        return None
    vid = info.get("id")
    candidates = []
    if vid:
        # our outtmpl always ends with " [id].ext"
        candidates = [f for f in directory.glob(f"*[{vid}].*")
                      if f.is_file() and f.suffix not in (".part", ".ytdl", ".json")]
    if not candidates:
        # fall back: any recent file in the target dir
        try:
            cutoff = time.time() - 600
            candidates = [f for f in directory.iterdir()
                          if f.is_file() and f.stat().st_mtime > cutoff
                          and f.suffix not in (".part", ".ytdl", ".json")]
        except OSError:
            candidates = []
    if not candidates:
        return None
    media = [f for f in candidates
             if f.suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp")]
    pool = media or candidates
    pool.sort(key=lambda f: (f.stat().st_size, f.stat().st_mtime), reverse=True)
    return str(pool[0])


def download_task(task: dict, cancel_event, progress_cb) -> dict:
    """Execute a download task. progress_cb(dict) is called from the worker thread.

    Returns {'filepath': str, 'title': str, 'thumbnail': str|None, 'size': int}.
    """
    settings = load_settings()
    opts = task.get("options") or {}
    kind = task.get("kind", "video")
    url = task["url"]

    ydl_opts = dict(YDLP_BASE)
    ydl_opts.update({
        "outtmpl": build_outtmpl(task, settings),
        "writethumbnail": bool(opts.get("thumbnail", kind != "subtitle")),
        "writeinfojson": False,
        "noplaylist": True,
        "continuedl": True,
        "overwrites": False,
    })

    rl = settings.get("rate_limit_kbps") or opts.get("rate_limit_kbps") or 0
    if rl:
        ydl_opts["ratelimit"] = int(rl) * 1024

    subs_wanted = opts.get("subtitles") or opts.get("subtitle_langs")
    if subs_wanted:
        langs = opts.get("subtitle_langs") or settings.get("subtitle_langs") or "en"
        if isinstance(langs, str):
            langs = [l.strip() for l in langs.split(",") if l.strip()]
        ydl_opts.update({
            "writesubtitles": True,
            "writeautomaticsub": bool(opts.get("auto_subs", False)),
            "subtitleslangs": langs,
            "subtitlesformat": settings.get("subtitle_format", "srt"),
        })

    if kind == "subtitle":
        ydl_opts["skip_download"] = True
        ydl_opts["writesubtitles"] = True
        ydl_opts["subtitleslangs"] = ([opts.get("lang")] if opts.get("lang")
                                    else [l.strip() for l in (settings.get("subtitle_langs") or "en").split(",") if l.strip()])
        ydl_opts["subtitlesformat"] = settings.get("subtitle_format", "srt")
        ydl_opts["writeautomaticsub"] = False
    elif kind == "thumbnail":
        ydl_opts["skip_download"] = True
        ydl_opts["writethumbnail"] = True
    elif kind == "audio":
        ydl_opts["format"] = build_format_selector("audio", "")
        codec = settings.get("default_audio_format", "mp3")
        ydl_opts["postprocessors"] = [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": codec,
            "preferredquality": str(settings.get("audio_bitrate", "192")),
        }]
        if codec in ("mp3", "m4a", "opus") and opts.get("embed_metadata", True):
            ydl_opts["postprocessors"].append({"key": "FFmpegMetadata"})
            ydl_opts["postprocessors"].append({"key": "EmbedThumbnail"})
    else:
        quality = opts.get("quality") or settings.get("default_video_quality") or "best"
        ydl_opts["format"] = build_format_selector("video", str(quality))
        ydl_opts["merge_output_format"] = "mp4"
        # Remux fallback handled by yt-dlp; ensure h264/aac preference via format sort
        ydl_opts["format_sort"] = ["res", "ext", "br", "proto"]
        if opts.get("subtitles"):
            pass  # already configured above

    last_emit = {"t": 0.0}

    def hook(d):
        if cancel_event.is_set():
            raise DownloadCancelled("Download cancelled by user")
        st = d.get("status")
        if st == "downloading":
            now = time.time()
            if now - last_emit["t"] < 0.35:
                return
            last_emit["t"] = now
            progress_cb({
                "status": "downloading",
                "downloaded_bytes": d.get("downloaded_bytes") or 0,
                "total_bytes": d.get("total_bytes") or d.get("total_bytes_estimate") or 0,
                "speed": d.get("speed") or 0,
                "eta": d.get("eta") or 0,
                "filename": d.get("filename"),
            })
        elif st == "finished":
            progress_cb({"status": "processing", "filename": d.get("filename")})

    ydl_opts["progress_hooks"] = [hook]

    result = {}
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        if not info:
            raise ValueError("Download failed: no info returned")
        # info may be a playlist entry dict; find the real one
        if info.get("entries"):
            entries = [e for e in info["entries"] if e]
            info = entries[0] if entries else info
        expected = ydl.prepare_filename(info)
        filepath = _find_output(ydl, info, expected, ydl_opts.get("outtmpl"))
        result = {
            "filepath": filepath,
            "title": info.get("title") or task.get("title"),
            "thumbnail": info.get("thumbnail") or task.get("thumbnail"),
            "size": (filepath and Path(filepath).stat().st_size) or info.get("filesize") or 0,
            "webpage_url": info.get("webpage_url"),
        }
    return result
