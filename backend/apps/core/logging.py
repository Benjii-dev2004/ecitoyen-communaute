import json
import logging
from contextlib import suppress
from datetime import UTC, datetime


class SafeJsonFormatter(logging.Formatter):
    """Liste blanche : aucun message libre, argument ou traceback sensible ne sort."""

    def format(self, record: logging.LogRecord) -> str:
        event = (
            record.msg
            if record.msg in ("request.completed", "request.failed", "health.failed")
            else "application.event"
        )
        payload: dict[str, object] = {
            "timestamp": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "event": event,
        }
        request_id = getattr(record, "request_id", None)
        if request_id is not None:
            from uuid import UUID

            with suppress(ValueError):
                payload["requestId"] = str(UUID(str(request_id)))
        for key in ("status", "duration_ms"):
            value = getattr(record, key, None)
            if isinstance(value, int):
                payload[key] = value
        return json.dumps(payload, ensure_ascii=False)
