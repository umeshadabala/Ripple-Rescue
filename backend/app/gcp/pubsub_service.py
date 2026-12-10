"""Google Cloud Pub/Sub event publisher & idempotent push handler with DLQ routing."""

import base64
import json
import logging
from collections import deque
from datetime import datetime, timezone
from typing import Any, Deque, Dict, Optional, Set

from fastapi import HTTPException, status
from pydantic import BaseModel, Field

from backend.app.core.config import Settings
from backend.app.gcp.cloud_logging import log_structured

logger = logging.getLogger("ripple_rescue.pubsub")


class PubSubPushEnvelope(BaseModel):
    message: Dict[str, Any]
    subscription: str = ""


class PubSubEventPayload(BaseModel):
    event_id: str = Field(..., min_length=1)
    event_type: str = Field(..., min_length=1)
    timestamp: str
    payload: Dict[str, Any] = Field(default_factory=dict)


class PubSubProcessResult(BaseModel):
    message_id: str
    event_id: str
    event_type: str
    status: str
    duplicate: bool = False
    routed_to_dlq: bool = False


class CloudPubSubService:
    """Publishes typed events to Pub/Sub and handles idempotent push delivery + DLQ."""

    def __init__(self, settings: Settings, publisher: Any = None) -> None:
        self.settings = settings
        self._publisher = publisher
        self._processed_ids: Set[str] = set()
        self._processed_order: Deque[str] = deque(maxlen=500)
        self._dlq_records: Deque[Dict[str, Any]] = deque(maxlen=100)

    @property
    def enabled(self) -> bool:
        return bool(
            (self.settings.gcp_project_id or "").strip()
            and (self.settings.pubsub_topic_id or "").strip()
        )

    def _get_publisher(self) -> Any:
        if self._publisher is not None:
            return self._publisher
        import google.cloud.pubsub_v1 as pubsub_v1

        self._publisher = pubsub_v1.PublisherClient()
        return self._publisher

    def publish_event(self, event_id: str, event_type: str, payload: Dict[str, Any]) -> bool:
        """Publish an asynchronous event to Google Cloud Pub/Sub if configured."""
        if not self.enabled:
            return False
        try:
            publisher = self._get_publisher()
            topic_path = publisher.topic_path(
                self.settings.gcp_project_id, self.settings.pubsub_topic_id
            )
            body = json.dumps(
                {
                    "event_id": event_id,
                    "event_type": event_type,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "payload": payload,
                }
            ).encode("utf-8")
            future = publisher.publish(
                topic_path,
                body,
                event_id=event_id,
                event_type=event_type,
            )
            future.result(timeout=3.0)
            return True
        except Exception as exc:
            log_structured(
                logger,
                logging.WARNING,
                "Pub/Sub publish failed; continuing with in-process EventBus",
                event_id=event_id,
                event_type=event_type,
                error=type(exc).__name__,
            )
            return False

    def _send_to_dlq(self, raw_envelope: Dict[str, Any], reason: str) -> None:
        self._dlq_records.append(
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "reason": reason,
                "envelope": raw_envelope,
            }
        )
        if not self.enabled or not self.settings.pubsub_dlq_topic_id:
            return
        try:
            publisher = self._get_publisher()
            dlq_path = publisher.topic_path(
                self.settings.gcp_project_id, self.settings.pubsub_dlq_topic_id
            )
            publisher.publish(
                dlq_path,
                json.dumps({"reason": reason, "envelope": raw_envelope}).encode("utf-8"),
            ).result(timeout=3.0)
        except Exception as exc:
            log_structured(
                logger,
                logging.ERROR,
                "Failed to publish message to DLQ topic",
                error=type(exc).__name__,
            )

    def handle_push(
        self, envelope: PubSubPushEnvelope, verification_token: Optional[str] = None
    ) -> PubSubProcessResult:
        """Validate, deduplicate, and acknowledge a Cloud Pub/Sub push webhook delivery."""
        expected_token = (self.settings.pubsub_verification_token or "").strip()
        if expected_token and verification_token != expected_token:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid Pub/Sub push verification token.",
            )

        msg = envelope.message
        message_id = str(msg.get("messageId") or msg.get("message_id") or "")
        raw_b64 = msg.get("data")
        if not message_id or not isinstance(raw_b64, str):
            self._send_to_dlq(envelope.model_dump(), "missing_message_id_or_data")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Malformed Pub/Sub push message; routed to DLQ.",
            )

        if message_id in self._processed_ids:
            return PubSubProcessResult(
                message_id=message_id,
                event_id=message_id,
                event_type="duplicate",
                status="acknowledged_duplicate",
                duplicate=True,
            )

        try:
            decoded_json = json.loads(base64.b64decode(raw_b64).decode("utf-8"))
            parsed = PubSubEventPayload.model_validate(decoded_json)
        except Exception as exc:
            self._send_to_dlq(envelope.model_dump(), f"invalid_payload:{type(exc).__name__}")
            return PubSubProcessResult(
                message_id=message_id,
                event_id=message_id,
                event_type="invalid",
                status="dead_lettered",
                routed_to_dlq=True,
            )

        if parsed.event_id in self._processed_ids:
            return PubSubProcessResult(
                message_id=message_id,
                event_id=parsed.event_id,
                event_type=parsed.event_type,
                status="acknowledged_duplicate",
                duplicate=True,
            )

        for key in (message_id, parsed.event_id):
            self._processed_ids.add(key)
            self._processed_order.append(key)
        while len(self._processed_ids) > 500 and self._processed_order:
            old = self._processed_order.popleft()
            self._processed_ids.discard(old)

        return PubSubProcessResult(
            message_id=message_id,
            event_id=parsed.event_id,
            event_type=parsed.event_type,
            status="processed",
            duplicate=False,
        )

    def get_dlq_records(self) -> list[Dict[str, Any]]:
        return list(self._dlq_records)
