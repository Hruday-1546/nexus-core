"""
Structured logging (Phase 2, Section 9: "Structured logging (JSON with
context)"). Every log line is a single JSON object with a consistent
shape, so logs are grep/jq-able and ready to ship to a log aggregator
later without reformatting.
"""
import json
import logging
import sys
from datetime import datetime

from app.core.tracing import get_trace_id


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.utcfromtimestamp(record.created).isoformat() + "Z",
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "trace_id": get_trace_id() or None,
        }
        # Anything passed via logger.info("msg", extra={"context": {...}}) rides along.
        if hasattr(record, "context"):
            payload["context"] = record.context
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload)


def setup_logging(level: str = "INFO") -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())

    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level)

    # Quiet down noisy third-party loggers that would otherwise double-log
    # in their own (non-JSON) format and clutter the output.
    for noisy in ("uvicorn.access", "sqlalchemy.engine"):
        logging.getLogger(noisy).handlers = [handler]
        logging.getLogger(noisy).propagate = False


app_logger = logging.getLogger("nexus")
