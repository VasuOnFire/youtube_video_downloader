"""Download queue manager: workers, progress events (SSE), cancel/pause/retry."""
from __future__ import annotations

import asyncio
import threading
import time

from . import db
from .config import load_settings
from .converter import convert_task
from .ytdlp import DownloadCancelled, download_task

ACTIVE = {"queued", "downloading", "paused"}


class DownloadManager:
    def __init__(self) -> None:
        self.events: asyncio.Queue = asyncio.Queue(maxsize=2000)
        self.cancel_events: dict[int, threading.Event] = {}
        self._workers: list[asyncio.Task] = []
        self._running = False
        self._loop: asyncio.AbstractEventLoop | None = None

    # ---------- lifecycle ----------
    async def start(self) -> None:
        db.init_db()
        # Recover interrupted tasks after restart
        for t in db.list_downloads(status="downloading"):
            db.update_download(t["id"], status="queued", progress=0, speed=0, eta=0)
        self._running = True
        self._loop = asyncio.get_running_loop()
        settings = load_settings()
        n = max(1, min(int(settings.get("max_concurrent", 2)), 8))
        self._workers = [asyncio.create_task(self._worker()) for _ in range(n)]
        await self.publish({"type": "manager_started", "workers": n})

    async def stop(self) -> None:
        self._running = False
        for ev in self.cancel_events.values():
            ev.set()
        for w in self._workers:
            w.cancel()
        self._workers.clear()

    # ---------- event bus ----------
    async def publish(self, event: dict) -> None:
        event.setdefault("ts", time.time())
        try:
            self.events.put_nowait(event)
        except asyncio.QueueFull:
            try:
                self.events.get_nowait()
            except asyncio.QueueEmpty:
                pass
            self.events.put_nowait(event)

    def publish_threadsafe(self, event: dict) -> None:
        if self._loop:
            self._loop.call_soon_threadsafe(
                lambda: asyncio.ensure_future(self.publish(event)))

    async def event_stream(self):
        while True:
            try:
                event = await asyncio.wait_for(self.events.get(), timeout=15)
                yield f"data: {event}\n\n"
            except asyncio.TimeoutError:
                yield ": keepalive\n\n"
            except asyncio.CancelledError:
                break

    # ---------- task control ----------
    def request_cancel(self, task_id: int) -> bool:
        ev = self.cancel_events.get(task_id)
        if ev:
            ev.set()
        t = db.get_download(task_id)
        if t and t["status"] in ("queued", "paused"):
            db.update_download(task_id, status="cancelled", speed=0, eta=0)
            self.publish_threadsafe({"type": "task", "task": db.get_download(task_id)})
            return True
        return ev is not None

    def pause_task(self, task_id: int) -> bool:
        t = db.get_download(task_id)
        if not t:
            return False
        if t["status"] == "queued":
            db.update_download(task_id, status="paused")
            self.publish_threadsafe({"type": "task", "task": db.get_download(task_id)})
            return True
        if t["status"] == "downloading":
            # cooperative cancel -> requeue as paused (partial .part kept by yt-dlp)
            ev = self.cancel_events.get(task_id)
            if ev:
                ev.set()
            db.update_download(task_id, status="paused", speed=0, eta=0)
            return True
        return False

    def resume_task(self, task_id: int) -> bool:
        t = db.get_download(task_id)
        if t and t["status"] == "paused":
            db.update_download(task_id, status="queued", progress=0, speed=0, eta=0)
            self.publish_threadsafe({"type": "task", "task": db.get_download(task_id)})
            return True
        return False

    def retry_task(self, task_id: int) -> bool:
        t = db.get_download(task_id)
        if t and t["status"] in ("failed", "cancelled"):
            db.update_download(task_id, status="queued", retries=0,
                               progress=0, speed=0, eta=0, error=None)
            self.publish_threadsafe({"type": "task", "task": db.get_download(task_id)})
            return True
        return False

    # ---------- worker ----------
    async def _claim_next(self) -> dict | None:
        candidates = db.list_downloads(status="queued", limit=20)
        for t in candidates:
            # atomic claim
            with db.conn() as c:
                cur = c.execute(
                    "UPDATE downloads SET status='downloading', updated_at=? "
                    "WHERE id=? AND status='queued'",
                    (time.time(), t["id"]))
                if cur.rowcount == 1:
                    return db.get_download(t["id"])
        return None

    async def _worker(self) -> None:
        while self._running:
            task = await self._claim_next()
            if not task:
                await asyncio.sleep(0.6)
                continue
            await self._execute(task)

    async def _execute(self, task: dict) -> None:
        tid = task["id"]
        cancel_ev = threading.Event()
        self.cancel_events[tid] = cancel_ev
        settings = load_settings()

        def on_progress(p: dict):
            fields = {"speed": p.get("speed") or 0, "eta": p.get("eta") or 0,
                      "downloaded_bytes": p.get("downloaded_bytes") or 0,
                      "total_bytes": p.get("total_bytes") or 0}
            if "progress" in p:
                fields["progress"] = p["progress"]
            elif fields["total_bytes"]:
                fields["progress"] = round(
                    min(99.9, fields["downloaded_bytes"] / fields["total_bytes"] * 100), 1)
            db.update_download(tid, **fields)
            self.publish_threadsafe({"type": "progress", "id": tid, **fields})

        try:
            if task.get("kind") == "conversion":
                result = await asyncio.to_thread(convert_task, task, on_progress, cancel_ev)
            else:
                result = await asyncio.to_thread(download_task, task, cancel_ev, on_progress)
            status = "paused" if task.get("_paused_after") else "completed"
            db.update_download(
                tid, status="completed", progress=100.0, speed=0, eta=0,
                filepath=result.get("filepath"), title=result.get("title") or task.get("title"),
                thumbnail=result.get("thumbnail") or task.get("thumbnail"))
            if result.get("size"):
                db.update_download(tid, downloaded_bytes=result["size"], total_bytes=result["size"])
            await self.publish({"type": "task_done", "id": tid,
                                "task": db.get_download(tid)})
        except DownloadCancelled:
            # paused-vs-cancelled decided by DB status set in pause_task
            cur = db.get_download(tid) or {}
            if cur.get("status") != "paused":
                db.update_download(tid, status="cancelled", speed=0, eta=0)
            await self.publish({"type": "task_done", "id": tid,
                                "task": db.get_download(tid), "cancelled": True})
        except Exception as e:  # noqa: BLE001
            cur = db.get_download(tid) or {}
            if cur.get("status") == "paused":
                pass  # user paused mid-flight
            else:
                retries = int(task.get("retries") or 0)
                max_retries = int(settings.get("max_retries", 3)) if settings.get("auto_retry") else 0
                if retries < max_retries:
                    db.update_download(tid, status="queued", retries=retries + 1,
                                       progress=0, speed=0, eta=0,
                                       error=f"retry {retries + 1}: {e}")
                else:
                    db.update_download(tid, status="failed", speed=0, eta=0,
                                       error=str(e)[:1000])
            await self.publish({"type": "task_done", "id": tid,
                                "task": db.get_download(tid), "error": str(e)[:500]})
        finally:
            self.cancel_events.pop(tid, None)
            await self.publish({"type": "queue"})


manager = DownloadManager()
