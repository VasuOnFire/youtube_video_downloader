"""SQLite persistence for downloads, playlists, and conversion jobs."""
from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path

from .config import DB_PATH, ensure_dirs

SCHEMA = """
CREATE TABLE IF NOT EXISTS downloads (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL DEFAULT 'video',        -- video|audio|playlist_item|subtitle|thumbnail|conversion
    url TEXT NOT NULL,
    title TEXT,
    status TEXT NOT NULL DEFAULT 'queued',     -- queued|downloading|paused|completed|failed|cancelled
    progress REAL DEFAULT 0,
    downloaded_bytes INTEGER DEFAULT 0,
    total_bytes INTEGER DEFAULT 0,
    speed REAL DEFAULT 0,
    eta REAL DEFAULT 0,
    filepath TEXT,
    thumbnail TEXT,
    error TEXT,
    playlist_id INTEGER,
    item_index INTEGER,
    options TEXT DEFAULT '{}',
    priority INTEGER DEFAULT 0,
    retries INTEGER DEFAULT 0,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_dl_status ON downloads(status);
CREATE INDEX IF NOT EXISTS idx_dl_playlist ON downloads(playlist_id);

CREATE TABLE IF NOT EXISTS playlists (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    url TEXT NOT NULL,
    title TEXT,
    channel TEXT,
    thumbnail TEXT,
    item_count INTEGER DEFAULT 0,
    folder TEXT,
    created_at REAL NOT NULL
);
"""


def conn() -> sqlite3.Connection:
    ensure_dirs()
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    return c


def init_db() -> None:
    with conn() as c:
        c.executescript(SCHEMA)


def now() -> float:
    return time.time()


def row_to_dict(r: sqlite3.Row) -> dict:
    d = dict(r)
    try:
        d["options"] = json.loads(d.get("options") or "{}")
    except Exception:
        d["options"] = {}
    return d


def insert_download(**kw) -> int:
    cols = ["kind", "url", "title", "status", "progress", "downloaded_bytes",
            "total_bytes", "speed", "eta", "filepath", "thumbnail", "error",
            "playlist_id", "item_index", "options", "priority", "retries",
            "created_at", "updated_at"]
    vals = []
    for k in cols:
        v = kw.get(k)
        if k == "options" and not isinstance(v, str):
            v = json.dumps(v or {})
        if v is None:
            v = now() if k in ("created_at", "updated_at") else (
                0 if k in ("progress", "downloaded_bytes", "total_bytes", "speed",
                           "eta", "priority", "retries", "playlist_id", "item_index")
                else None)
        vals.append(v)
    with conn() as c:
        cur = c.execute(
            f"INSERT INTO downloads ({','.join(cols)}) VALUES ({','.join('?'*len(cols))})",
            vals)
        return cur.lastrowid


def update_download(did: int, **fields) -> None:
    if not fields:
        return
    if "options" in fields and not isinstance(fields["options"], str):
        fields["options"] = json.dumps(fields["options"])
    fields["updated_at"] = now()
    sets = ", ".join(f"{k}=?" for k in fields)
    with conn() as c:
        c.execute(f"UPDATE downloads SET {sets} WHERE id=?", (*fields.values(), did))


def get_download(did: int) -> dict | None:
    with conn() as c:
        r = c.execute("SELECT * FROM downloads WHERE id=?", (did,)).fetchone()
        return row_to_dict(r) if r else None


def list_downloads(status: str | None = None, playlist_id: int | None = None,
                   search: str | None = None, kind: str | None = None,
                   limit: int = 500) -> list[dict]:
    q = "SELECT * FROM downloads WHERE 1=1"
    args: list = []
    if status:
        q += " AND status=?"; args.append(status)
    if playlist_id is not None:
        q += " AND playlist_id=?"; args.append(playlist_id)
    if kind:
        q += " AND kind=?"; args.append(kind)
    if search:
        q += " AND (title LIKE ? OR url LIKE ?)"
        args += [f"%{search}%", f"%{search}%"]
    q += " ORDER BY created_at DESC LIMIT ?"
    args.append(limit)
    with conn() as c:
        return [row_to_dict(r) for r in c.execute(q, args).fetchall()]


def delete_download(did: int) -> None:
    with conn() as c:
        c.execute("DELETE FROM downloads WHERE id=?", (did,))


def stats() -> dict:
    with conn() as c:
        rows = c.execute(
            "SELECT status, COUNT(*) n, COALESCE(SUM(downloaded_bytes),0) bytes "
            "FROM downloads GROUP BY status").fetchall()
        by = {r["status"]: {"count": r["n"], "bytes": r["bytes"]} for r in rows}
        total_bytes = c.execute(
            "SELECT COALESCE(SUM(total_bytes),0) FROM downloads WHERE status='completed'"
        ).fetchone()[0]
    counts = {s: by.get(s, {}).get("count", 0)
              for s in ("queued", "downloading", "paused", "completed", "failed", "cancelled")}
    return {"counts": counts, "storage_bytes": total_bytes, "by_status": by}


def insert_playlist(url: str, title: str | None, channel: str | None,
                    thumbnail: str | None, item_count: int, folder: str | None) -> int:
    with conn() as c:
        cur = c.execute(
            "INSERT INTO playlists (url,title,channel,thumbnail,item_count,folder,created_at) "
            "VALUES (?,?,?,?,?,?,?)",
            (url, title, channel, thumbnail, item_count, folder, now()))
        return cur.lastrowid


def get_playlist(pid: int) -> dict | None:
    with conn() as c:
        r = c.execute("SELECT * FROM playlists WHERE id=?", (pid,)).fetchone()
        return dict(r) if r else None


def list_playlists() -> list[dict]:
    with conn() as c:
        return [dict(r) for r in c.execute(
            "SELECT * FROM playlists ORDER BY created_at DESC").fetchall()]
