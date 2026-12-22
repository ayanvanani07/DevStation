"""Thread-safe pub/sub WebSocket event hub with device-level instant revocation."""

from __future__ import annotations

import asyncio
import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


@dataclass
class _Subscriber:
    loop: asyncio.AbstractEventLoop
    queue: asyncio.Queue
    device_id: Optional[str] = None
    session_jti: Optional[str] = None
    websocket: Any = None


class WebSocketEventHub:
    """Broadcasts JSON events from worker threads and supports instant WebSocket revocation."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._subscribers: List[_Subscriber] = []

    def subscribe(
        self,
        loop: asyncio.AbstractEventLoop,
        *,
        device_id: Optional[str] = None,
        session_jti: Optional[str] = None,
        websocket: Any = None,
    ) -> asyncio.Queue:
        queue: asyncio.Queue = asyncio.Queue(maxsize=256)
        sub = _Subscriber(
            loop=loop,
            queue=queue,
            device_id=device_id,
            session_jti=session_jti,
            websocket=websocket,
        )
        with self._lock:
            self._subscribers.append(sub)
        return queue

    def unsubscribe(self, queue: asyncio.Queue) -> None:
        with self._lock:
            self._subscribers = [item for item in self._subscribers if item.queue is not queue]

    def active_count(self) -> int:
        with self._lock:
            return len(self._subscribers)

    def disconnect_device(self, device_id: str, reason: str = "Device access revoked") -> int:
        """Close and unsubscribe all live WebSocket connections belonging to a revoked paired device."""
        with self._lock:
            matching = [s for s in self._subscribers if s.device_id == device_id]
            self._subscribers = [s for s in self._subscribers if s.device_id != device_id]

        closed = 0
        for sub in matching:
            if sub.loop.is_closed() or sub.websocket is None:
                continue
            try:
                asyncio.run_coroutine_threadsafe(
                    sub.websocket.close(code=4001, reason=reason),
                    sub.loop,
                )
                closed += 1
            except RuntimeError:
                continue
        return closed

    def publish(self, event_type: str, payload: Dict[str, Any]) -> None:
        message = {
            "type": event_type,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            **payload,
        }
        with self._lock:
            targets = list(self._subscribers)

        for sub in targets:
            if sub.loop.is_closed():
                continue
            try:
                sub.loop.call_soon_threadsafe(self._enqueue_drop_oldest, sub.queue, message)
            except RuntimeError:
                continue

    @staticmethod
    def _enqueue_drop_oldest(queue: asyncio.Queue, message: Dict[str, Any]) -> None:
        if queue.full():
            try:
                queue.get_nowait()
            except asyncio.QueueEmpty:
                pass
        try:
            queue.put_nowait(message)
        except asyncio.QueueFull:
            pass


ws_event_hub = WebSocketEventHub()
