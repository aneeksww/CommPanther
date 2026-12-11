import json
import logging
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler

from commpanther.config import paths


SECRET_KEYS = {
    "token", "access_token", "refresh_token", "api_key",
    "client_secret", "authorization", "password", "auth_token",
}


def _redact(value):
    if isinstance(value, dict):
        return {
            key: ("[REDACTED]" if key.lower() in SECRET_KEYS else _redact(item))
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_redact(item) for item in value]
    return value


class JsonFormatter(logging.Formatter):
    def __init__(self, process_name):
        super().__init__()
        self.process_name = process_name

    def format(self, record):
        entry = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "process": self.process_name,
            "component": record.name,
            "message": record.getMessage(),
        }
        details = getattr(record, "extra_data", None)
        if details:
            entry["details"] = _redact(details)
        if record.exc_info:
            entry["traceback"] = self.formatException(record.exc_info)
        return json.dumps(entry, ensure_ascii=False)


def setup_logging(process_name):
    paths.logs_dir.mkdir(parents=True, exist_ok=True)
    log_path = paths.logs_dir / f"{process_name}.log"

    handler = RotatingFileHandler(
        log_path,
        maxBytes=1_000_000,
        backupCount=3,
        encoding="utf-8",
    )
    handler.setFormatter(JsonFormatter(process_name))

    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.handlers.clear()
    root.addHandler(handler)

    return logging.getLogger(process_name)


def log_event(logger, level, message, **details):
    logger.log(level, message, extra={"extra_data": details})