"""Request IDs and logging.

Every request gets an ID. It's returned in the X-Request-ID header, written on every log line
made while handling the request, and saved on audit rows, so one ID finds everything about a
request. An error the app didn't expect returns the ID as a reference the analyst can quote.

What is logged: method, path (never the query string, which can hold search text), status,
duration, user ID and request ID. Never note text, patient details or request bodies.

LOG_FORMAT=json writes one JSON object per line for a log collector; the default is readable text.
"""

import json
import logging
import re
import time
import uuid
from contextvars import ContextVar

from .config import settings

log = logging.getLogger("app.requests")

_request_id: ContextVar[str | None] = ContextVar("request_id", default=None)
# A caller (a proxy, another service) may send its own ID. Only accept safe ones: it ends up in logs.
_VALID_ID = re.compile(r"[A-Za-z0-9._-]{1,64}")


def current_request_id() -> str | None:
    """The ID of the request being handled, or None outside a request (scripts, tests)."""
    return _request_id.get()


# Every log record, from any library, carries the current request ID.
_default_factory = logging.getLogRecordFactory()


def _record_with_request_id(*args, **kwargs) -> logging.LogRecord:
    record = _default_factory(*args, **kwargs)
    record.request_id = _request_id.get() or "-"
    return record


logging.setLogRecordFactory(_record_with_request_id)


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "time": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": getattr(record, "request_id", "-"),
            **getattr(record, "fields", {}),
        }
        if record.exc_info:
            entry["error"] = self.formatException(record.exc_info)
        return json.dumps(entry, default=str)


class TextFormatter(logging.Formatter):
    def __init__(self):
        super().__init__("%(asctime)s %(levelname)-7s [%(request_id)s] %(name)s: %(message)s", "%Y-%m-%d %H:%M:%S")

    def format(self, record: logging.LogRecord) -> str:
        text = super().format(record)
        fields = getattr(record, "fields", {})
        return f"{text} " + " ".join(f"{k}={v}" for k, v in fields.items()) if fields else text


def setup_logging() -> None:
    root = logging.getLogger()
    if any(getattr(h, "_app_handler", False) for h in root.handlers):
        return  # already set up (the app module was imported twice, e.g. by --reload)
    handler = logging.StreamHandler()
    handler._app_handler = True  # type: ignore[attr-defined]
    handler.setFormatter(JsonFormatter() if settings.log_format == "json" else TextFormatter())
    root.addHandler(handler)
    root.setLevel(logging.INFO)
    # Our request log replaces uvicorn's access log, which includes query strings.
    logging.getLogger("uvicorn.access").disabled = True
    # httpx logs every outgoing request (the model server calls) at INFO; ours are logged in llm.py.
    logging.getLogger("httpx").setLevel(logging.WARNING)


class RequestContextMiddleware:
    """Gives each request an ID, logs one line per request, and turns unexpected errors into a 500 with a reference."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        incoming = dict(scope["headers"]).get(b"x-request-id", b"").decode("latin-1")
        request_id = incoming if _VALID_ID.fullmatch(incoming) else uuid.uuid4().hex
        token = _request_id.set(request_id)
        state = scope.setdefault("state", {})  # request.state; deps.get_current_user puts user_id here
        started = time.perf_counter()
        status, response_started = 500, False

        async def send_with_id(message):
            nonlocal status, response_started
            if message["type"] == "http.response.start":
                response_started, status = True, message["status"]
                message.setdefault("headers", []).append((b"x-request-id", request_id.encode()))
            await send(message)

        try:
            await self.app(scope, receive, send_with_id)
        except Exception:
            log.exception("Unexpected error")
            if not response_started:
                body = json.dumps({"detail": f"Something went wrong on our side. If it keeps happening, "
                                             f"give support this reference: {request_id}"}).encode()
                await send_with_id({"type": "http.response.start", "status": 500,
                                    "headers": [(b"content-type", b"application/json")]})
                await send({"type": "http.response.body", "body": body})
        finally:
            log.info("request", extra={"fields": {
                "method": scope["method"],
                "path": scope["path"],  # no query string
                "status": status,
                "ms": round((time.perf_counter() - started) * 1000),
                "user_id": state.get("user_id"),
                "client": (scope.get("client") or ("-",))[0],
            }})
            _request_id.reset(token)
