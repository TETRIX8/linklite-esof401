"""Structured JSON logging: one log event = one JSON object on stdout."""
import json
import logging
import os
import sys
from datetime import datetime, timezone

STUDENT_NAME = os.getenv("STUDENT_NAME", "Unknown Student")
STUDENT_ID = os.getenv("STUDENT_ID", "00000000000")


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        event = {
            "time": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname.lower(),
            "msg": record.getMessage(),
            "service": "linklite",
            "student": STUDENT_NAME,
            "student_id": STUDENT_ID,
        }
        # Extra fields are passed as: log.info("...", extra={"ctx": {...}})
        event.update(getattr(record, "ctx", {}))
        if record.exc_info:
            event["exception"] = self.formatException(record.exc_info)
        return json.dumps(event, ensure_ascii=False)


def get_logger() -> logging.Logger:
    logger = logging.getLogger("linklite")
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(JsonFormatter())
        logger.addHandler(handler)
        logger.setLevel(os.getenv("LOG_LEVEL", "INFO").upper())
        logger.propagate = False
    return logger
