"""Bounded rotating disk log storage and live subscriber streaming for local servers."""

from __future__ import annotations

import asyncio
from collections import deque
from datetime import datetime, timezone
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import threading
from typing import Deque, Dict, List, Optional, Set

from sqlalchemy import select
from sqlalchemy.orm import Session

from config import settings
from src.models.terminal_server import ServerLogMetadata

logger = logging.getLogger("devstation.servers.logs")

MAX_LOG_BYTES = 2 * 1024 * 1024  # 2 MB per rotating log file
BACKUP_COUNT = 3
MEMORY_RING_LINES = 500


class ServerLogManager:
    """Manages per-server ring buffers, rotating log files, and live stream subscribers."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._rings: Dict[int, Deque[str]] = {}
        self._handlers: Dict[int, RotatingFileHandler] = {}
        self._counts: Dict[int, int] = {}
        self._subscribers: Dict[int, Set[tuple[asyncio.AbstractEventLoop, asyncio.Queue[str]]]] = {}

    def log_path_for(self, server_id: int) -> Path:
        base = settings.resolved_log_dir / "servers"
        base.mkdir(parents=True, exist_ok=True)
        return base / f"server_{server_id}.log"

    def _get_handler(self, server_id: int) -> RotatingFileHandler:
        handler = self._handlers.get(server_id)
        if handler is None:
            path = self.log_path_for(server_id)
            handler = RotatingFileHandler(
                str(path),
                maxBytes=MAX_LOG_BYTES,
                backupCount=BACKUP_COUNT,
                encoding="utf-8",
            )
            self._handlers[server_id] = handler
        return handler

    def append_line(self, server_id: int, line: str, stream_name: str = "stdout") -> None:
        ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        clean = str(line).rstrip("\r\n")
        formatted = f"[{ts}] [{stream_name}] {clean}"
        with self._lock:
            ring = self._rings.setdefault(server_id, deque(maxlen=MEMORY_RING_LINES))
            ring.append(formatted)
            self._counts[server_id] = self._counts.get(server_id, 0) + 1
            handler = self._get_handler(server_id)
            try:
                record = logging.LogRecord(
                    name=f"server.{server_id}",
                    level=logging.INFO,
                    pathname="",
                    lineno=0,
                    msg="%s",
                    args=(formatted,),
                    exc_info=None,
                )
                handler.emit(record)
            except Exception as exc:  # pragma: no cover - defensive IO
                logger.debug("Log write failed for server %s: %s", server_id, exc)
            subs = list(self._subscribers.get(server_id, set()))

        for loop, q in subs:
            if loop.is_closed():
                continue
            try:
                loop.call_soon_threadsafe(self._safe_put, q, formatted)
            except RuntimeError:
                pass

    @staticmethod
    def _safe_put(q: asyncio.Queue[str], line: str) -> None:
        try:
            q.put_nowait(line)
        except asyncio.QueueFull:
            try:
                q.get_nowait()
                q.put_nowait(line)
            except Exception:
                pass

    def subscribe(self, server_id: int, loop: asyncio.AbstractEventLoop) -> asyncio.Queue[str]:
        q: asyncio.Queue[str] = asyncio.Queue(maxsize=300)
        with self._lock:
            self._subscribers.setdefault(server_id, set()).add((loop, q))
        return q

    def unsubscribe(self, server_id: int, loop: asyncio.AbstractEventLoop, q: asyncio.Queue[str]) -> None:
        with self._lock:
            subs = self._subscribers.get(server_id)
            if subs:
                subs.discard((loop, q))

    def tail(self, server_id: int, limit: int = 200, search: Optional[str] = None) -> tuple[List[str], int]:
        path = self.log_path_for(server_id)
        lines: List[str] = []
        with self._lock:
            if server_id in self._rings and not search:
                lines = list(self._rings[server_id])
        if not lines and path.exists():
            try:
                with path.open("r", encoding="utf-8", errors="replace") as fh:
                    dq = deque(fh, maxlen=max(limit * 4 if search else limit, 500))
                lines = [ln.rstrip("\r\n") for ln in dq]
            except OSError as exc:
                logger.debug("Could not read server log %s: %s", path, exc)
        total = len(lines)
        if search:
            needle = search.lower()
            lines = [ln for ln in lines if needle in ln.lower()]
        return lines[-limit:], total

    def export_text(self, server_id: int) -> str:
        path = self.log_path_for(server_id)
        if path.exists():
            try:
                return path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                pass
        lines, _ = self.tail(server_id, limit=MEMORY_RING_LINES)
        return "\n".join(lines)

    def ensure_metadata(self, db: Session, server_id: int) -> ServerLogMetadata:
        row = db.execute(
            select(ServerLogMetadata).where(ServerLogMetadata.server_id == server_id)
        ).scalar_one_or_none()
        path = str(self.log_path_for(server_id))
        if row is None:
            row = ServerLogMetadata(
                server_id=server_id,
                log_file_path=path,
                total_lines=self._counts.get(server_id, 0),
                last_write_at=datetime.now(timezone.utc),
            )
            db.add(row)
            db.commit()
            db.refresh(row)
        else:
            row.log_file_path = path
            row.total_lines = max(row.total_lines, self._counts.get(server_id, 0))
            row.last_write_at = datetime.now(timezone.utc)
            db.commit()
        return row

    def close_handler(self, server_id: int) -> None:
        with self._lock:
            handler = self._handlers.pop(server_id, None)
        if handler is not None:
            try:
                handler.close()
            except Exception:
                pass


server_log_manager = ServerLogManager()
