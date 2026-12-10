"""Structured observability with optional Google Cloud Logging integration."""

import contextvars
import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from backend.app.core.config import Settings

request_id_ctx: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar(
    "request_id", default=None
)
incident_id_ctx: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar(
    "incident_id", default=None
)
agent_execution_id_ctx: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar(
    "agent_execution_id", default=None
)

REDACT_KEYS = {"password", "token", "secret", "api_key", "authorization", "credential"}


def sanitize_log_fields(data: Dict[str, Any]) -> Dict[str, Any]:
    """Strip sensitive keys before emitting structured logs."""
    cleaned: Dict[str, Any] = {}
    for k, v in data.items():
        lowered = k.lower()
        if any(bad in lowered for bad in REDACT_KEYS):
            cleaned[k] = "[REDACTED]"
        elif isinstance(v, dict):
            cleaned[k] = sanitize_log_fields(v)
        else:
            cleaned[k] = v
    return cleaned


class StructuredJsonFormatter(logging.Formatter):
    """Cloud Logging compatible single-line JSON log formatter."""

    def format(self, record: logging.LogRecord) -> str:
        payload: Dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "severity": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        req_id = request_id_ctx.get()
        inc_id = incident_id_ctx.get()
        agt_id = agent_execution_id_ctx.get()
        if req_id:
            payload["request_id"] = req_id
        if inc_id:
            payload["incident_id"] = inc_id
        if agt_id:
            payload["agent_execution_id"] = agt_id

        extra_fields = getattr(record, "structured_fields", None)
        if isinstance(extra_fields, dict):
            payload.update(sanitize_log_fields(extra_fields))

        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload)


def configure_cloud_logging(settings: Settings) -> str:
    """Attach Google Cloud Logging handler when explicitly enabled & credentials exist."""
    root_logger = logging.getLogger("ripple_rescue")
    root_logger.setLevel(logging.INFO)
    if not root_logger.handlers:
        stream_handler = logging.StreamHandler()
        stream_handler.setFormatter(StructuredJsonFormatter())
        root_logger.addHandler(stream_handler)
    root_logger.propagate = False

    if not settings.cloud_logging_enabled:
        return "local-structured-json"

    try:
        from google.cloud import logging as gcp_logging

        client = gcp_logging.Client(project=settings.gcp_project_id or None)
        client.setup_logging(log_level=logging.INFO)
        return "google-cloud-logging-active"
    except Exception as exc:
        root_logger.warning(
            "Cloud Logging unavailable (%s); continuing with local JSON stderr.",
            type(exc).__name__,
        )
        return "local-structured-json-fallback"


def log_structured(
    logger: logging.Logger,
    level: int,
    message: str,
    **fields: Any,
) -> None:
    """Emit a structured log record with automatic trace context and redaction."""
    logger.log(level, message, extra={"structured_fields": fields})
