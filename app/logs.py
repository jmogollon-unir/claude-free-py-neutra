import json
import logging
import sys
import time
import uuid
from datetime import UTC, datetime

from fastapi import Request

logger = logging.getLogger("ticketflow")


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {"time": datetime.fromtimestamp(record.created, UTC).isoformat(),
                 "level": record.levelname, "event": record.getMessage(), **getattr(record, "fields", {})}
        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(entry, ensure_ascii=False)


def setup_logging(level: str) -> None:
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(JsonFormatter())
        logger.addHandler(handler)
    logger.setLevel(level)
    logger.propagate = False


async def log_requests(request: Request, call_next):
    start = time.perf_counter()
    # Solo la ruta: la cadena de consulta puede llevar tokens de invitación.
    fields = {"request_id": uuid.uuid4().hex, "method": request.method, "path": request.url.path}
    try:
        response = await call_next(request)
    except Exception:
        logger.exception("request_failed", extra={"fields": fields})
        raise
    fields |= {"status": response.status_code, "duration_ms": round((time.perf_counter() - start) * 1000, 1)}
    logger.info("request", extra={"fields": fields})
    response.headers["X-Request-ID"] = fields["request_id"]
    return response
