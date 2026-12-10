"""Central real-time event bus with sequence numbers, deduplication IDs, and bounded history."""

import asyncio
from collections import deque
from datetime import datetime, timezone
from typing import Any, Callable, Deque, Dict, List, Optional, Set

from backend.app.models.domain import RealtimeEvent


class EventBus:
    """In-process pub/sub event bus broadcasting typed updates to WebSocket clients."""

    def __init__(
        self,
        history_limit: int = 100,
        external_sink: Optional[Callable[[str, str, Dict[str, Any]], bool]] = None,
    ) -> None:
        self._subscribers: Set[asyncio.Queue[RealtimeEvent]] = set()
        self._history: Deque[RealtimeEvent] = deque(maxlen=history_limit)
        self._sequence: int = 0
        self._lock = asyncio.Lock()
        self._external_sink = external_sink

    def subscribe(self) -> asyncio.Queue[RealtimeEvent]:
        """Register a new subscriber queue."""
        q: asyncio.Queue[RealtimeEvent] = asyncio.Queue(maxsize=128)
        self._subscribers.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue[RealtimeEvent]) -> None:
        """Remove a subscriber queue."""
        self._subscribers.discard(q)

    def get_history(self) -> List[RealtimeEvent]:
        """Return recent events for initial sync or reconnect catch-up."""
        return list(self._history)

    async def publish(self, event_type: str, payload: Dict[str, Any]) -> RealtimeEvent:
        """Create and broadcast a sequenced real-time event."""
        async with self._lock:
            self._sequence += 1
            seq = self._sequence
            event = RealtimeEvent(
                event_id=f"EVT-{seq:06d}",
                sequence=seq,
                event_type=event_type,
                timestamp=datetime.now(timezone.utc).isoformat(),
                payload=payload,
            )
            self._history.append(event)

            stale: List[asyncio.Queue[RealtimeEvent]] = []
            for q in self._subscribers:
                try:
                    q.put_nowait(event)
                except asyncio.QueueFull:
                    stale.append(q)
            for q in stale:
                self._subscribers.discard(q)
        if self._external_sink is not None:
            self._external_sink(event.event_id, event.event_type, event.payload)
        return event
