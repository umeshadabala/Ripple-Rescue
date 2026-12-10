"""NASA EONET authoritative public natural-event feed provider with honest status."""

import time
from datetime import datetime, timezone
from typing import List, Optional, Tuple

import httpx

from backend.app.core.config import Settings
from backend.app.models.domain import (
    Coordinates,
    DisasterFeedStatus,
    PublicDisasterFeedItem,
)


class NasaEonetFeedProvider:
    """Fetches open global natural disaster events from NASA EONET v3 (no key required)."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._cached: Optional[Tuple[float, DisasterFeedStatus]] = None

    def clear_cache(self) -> None:
        self._cached = None

    async def get_events(self, force_refresh: bool = False) -> DisasterFeedStatus:
        now_mono = time.monotonic()
        if (
            not force_refresh
            and self._cached is not None
            and (now_mono - self._cached[0]) < self.settings.disaster_feed_cache_ttl_seconds
        ):
            return self._cached[1]

        try:
            async with httpx.AsyncClient(
                timeout=self.settings.external_api_timeout_seconds
            ) as client:
                resp = await client.get(
                    self.settings.disaster_feed_url,
                    params={"status": "open", "limit": 8},
                )
                resp.raise_for_status()
                payload = resp.json()

            raw_events = payload.get("events") or []
            items: List[PublicDisasterFeedItem] = []
            for ev in raw_events:
                categories = ev.get("categories") or []
                cat_title = str(categories[0].get("title") if categories else "Natural Event")
                geoms = ev.get("geometry") or []
                coords: Optional[Coordinates] = None
                pub_at = ""
                if geoms:
                    latest_geom = geoms[-1]
                    pub_at = str(latest_geom.get("date") or "")
                    raw_pts = latest_geom.get("coordinates")
                    if (
                        isinstance(raw_pts, list)
                        and len(raw_pts) >= 2
                        and isinstance(raw_pts[0], (int, float))
                        and isinstance(raw_pts[1], (int, float))
                    ):
                        coords = Coordinates(lat=float(raw_pts[1]), lon=float(raw_pts[0]))
                items.append(
                    PublicDisasterFeedItem(
                        id=str(ev.get("id") or ""),
                        title=str(ev.get("title") or "Untitled Event"),
                        category=cat_title,
                        published_at=pub_at,
                        coordinates=coords,
                        link=str(ev.get("link") or "") or None,
                        source="NASA EONET v3",
                        is_live=True,
                    )
                )

            status_obj = DisasterFeedStatus(
                connected=True,
                source="NASA EONET v3 (Public Natural Events API)",
                last_successful_update=datetime.now(timezone.utc).isoformat(),
                is_stale=False,
                error=None,
                items=items,
            )
            self._cached = (now_mono, status_obj)
            return status_obj
        except Exception as exc:
            err_msg = f"NASA EONET feed unreachable ({type(exc).__name__})."
            if self._cached is not None:
                prev = self._cached[1]
                return prev.model_copy(
                    update={
                        "connected": False,
                        "is_stale": True,
                        "error": f"{err_msg} Showing last known cached feed items.",
                        "items": [i.model_copy(update={"is_live": False}) for i in prev.items],
                    }
                )
            return DisasterFeedStatus(
                connected=False,
                source="NASA EONET v3 (Public Natural Events API)",
                last_successful_update=None,
                is_stale=True,
                error=err_msg,
                items=[],
            )
