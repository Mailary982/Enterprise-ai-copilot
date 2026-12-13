import json
import logging
import sys
from datetime import datetime, timezone

from app.config.settings import get_settings
from app.observability.redaction import redact_mapping, redact_sensitive_text


_RESERVED_LOG_RECORD_FIELDS = {
    "name",
    "msg",
    "args",
    "levelname",
    "levelno",
    "pathname",
    "filename",
    "module",
    "exc_info",
    "exc_text",
    "stack_info",
    "lineno",
    "funcName",
    "created",
    "msecs",
    "relativeCreated",
    "thread",
    "threadName",
    "processName",
    "process",
    "message",
    "asctime",
}


class JSONFormatter(logging.Formatter):
    """
    Serialize log records as JSON.

    Application-specific structured fields supplied
    through `logging`'s `extra` argument are included
    automatically.

    Exception information is included when available.
    Sensitive request bodies, passwords, tokens, and
    API keys are never added by this formatter.
    """

    def format(
        self,
        record: logging.LogRecord,
    ) -> str:

        payload = {
            "timestamp": (
                datetime.fromtimestamp(
                    record.created,
                    tz=timezone.utc,
                ).isoformat()
            ),
            "level": record.levelname,
            "logger": record.name,
            "message": redact_sensitive_text(record.getMessage()),
        }

        # Include application-defined structured fields.
        extra_fields: dict[str, object] = {}
        for key, value in record.__dict__.items():

            if key.startswith("_"):
                continue

            if key in _RESERVED_LOG_RECORD_FIELDS:
                continue

            if key in {
                "exc_info",
                "exc_text",
                "stack_info",
            }:
                continue

            try:
                json.dumps(value)
            except (
                TypeError,
                ValueError,
            ):
                value = str(value)

            extra_fields[key] = value

        payload.update(redact_mapping(extra_fields))

        if record.exc_info is not None:
            payload["exception"] = redact_sensitive_text(
                self.formatException(
                    record.exc_info
                )
            )

        return json.dumps(
            payload,
            ensure_ascii=False,
        )


def configure_logging() -> None:
    """
    Configure application-wide logging.

    Logs are written to stdout so container runtimes
    and process managers can collect them directly.
    """

    settings = get_settings()

    log_level = getattr(
        logging,
        settings.log_level.upper(),
        logging.INFO,
    )

    handler = logging.StreamHandler(
        sys.stdout
    )

    handler.setFormatter(
        JSONFormatter()
    )

    root_logger = logging.getLogger()

    root_logger.handlers.clear()

    root_logger.setLevel(
        log_level
    )

    root_logger.addHandler(
        handler
    )