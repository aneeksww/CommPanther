"""Настройка логирования приложения.

Логи пишутся в ``%LOCALAPPDATA%\\CommPanther\\logs\\commpanther.log``
(или ``~/.commpanther/logs``). В лог попадают технические подробности,
но не токены и не полные тексты писем.
"""

from __future__ import annotations

import logging
import os
from logging.handlers import RotatingFileHandler
from pathlib import Path

from commpanther.constants import (
    CONFIG_DIR_NAME,
    LOG_BACKUP_COUNT,
    LOG_DIR_NAME,
    LOG_FILE_NAME,
    LOG_MAX_BYTES,
)

_LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"


def default_log_dir() -> Path:
    """Вернуть каталог логов, не создавая его."""

    base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA")
    if base:
        return Path(base) / CONFIG_DIR_NAME / LOG_DIR_NAME
    return Path.home() / ".commpanther" / LOG_DIR_NAME


def configure_logging(level: int = logging.INFO) -> Path:
    """Настроить консольный и файловый обработчики.

    Повторный вызов не добавляет обработчики дважды. Возвращает путь
    к файлу лога.
    """

    root = logging.getLogger()
    root.setLevel(level)

    log_path = default_log_dir() / LOG_FILE_NAME

    already_configured = any(
        isinstance(handler, logging.FileHandler)
        and Path(handler.baseFilename) == log_path
        for handler in root.handlers
    )
    if already_configured:
        return log_path

    formatter = logging.Formatter(_LOG_FORMAT)

    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            log_path,
            maxBytes=LOG_MAX_BYTES,
            backupCount=LOG_BACKUP_COUNT,
            encoding="utf-8",
        )
        file_handler.setFormatter(formatter)
        root.addHandler(file_handler)
    except OSError:
        # Приложение должно запускаться даже при недоступном каталоге логов.
        root.warning("Не удалось открыть файл лога %s", log_path)

    console = logging.StreamHandler()
    console.setFormatter(formatter)
    root.addHandler(console)

    return log_path
