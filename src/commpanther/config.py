"""Пути данных и пользовательские настройки CommPanther.

Пути (Paths) — где хранятся секреты, состояние, логи.
Настройки (AppSettings / SettingsStore) — что настраивает пользователь.
"""

from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

# ===== Пути (Developer C) =====

@dataclass(frozen=True)
class Paths:
    @property
    def base_dir(self) -> Path:
        local_app_data = os.getenv("LOCALAPPDATA")
        if not local_app_data:
            raise RuntimeError("LOCALAPPDATA environment variable not found.")
        return Path(local_app_data) / "CommPanther"

    @property
    def logs_dir(self) -> Path:
        return self.base_dir / "logs"

    @property
    def runtime_dir(self) -> Path:
        return self.base_dir / "runtime"

    @property
    def auth_dir(self) -> Path:
        return self.base_dir / "auth"

    @property
    def lock_file_path(self) -> Path:
        return self.runtime_dir / "service.lock"

    @property
    def log_file_path(self) -> Path:
        return self.logs_dir / "commpanther.log"

    @property
    def gmail_state_path(self) -> Path:
        return self.runtime_dir / "gmail_state.json"

    @property
    def processed_emails_path(self) -> Path:
        return self.runtime_dir / "processed_emails.json"

    @property
    def settings_path(self) -> Path:
        return self.base_dir / "settings.json"


paths = Paths()


def ensure_dirs_exist() -> None:
    paths.logs_dir.mkdir(parents=True, exist_ok=True)
    paths.runtime_dir.mkdir(parents=True, exist_ok=True)
    paths.auth_dir.mkdir(parents=True, exist_ok=True)


# ===== Настройки (Developer N) =====

logger = logging.getLogger(__name__)

FIELD_INTERVAL = "check_interval_minutes"
FIELD_REMINDERS = "reminders_count"
FIELD_CALENDAR = "calendar_enabled"

DEFAULT_CHECK_INTERVAL_MINUTES = 15
DEFAULT_CALENDAR_ENABLED = False
DEFAULT_REMINDERS_COUNT = 2

MIN_CHECK_INTERVAL_MINUTES = 1
MAX_CHECK_INTERVAL_MINUTES = 1440
MIN_REMINDERS_COUNT = 0
MAX_REMINDERS_COUNT = 5


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def parse_interval(value: Any) -> int:
    if isinstance(value, str):
        text = value.strip()
        if not text:
            raise ValueError("Интервал не указан.")
        try:
            number = int(text, 10)
        except ValueError as exc:
            raise ValueError("Интервал должен быть целым числом минут.") from exc
    elif _is_int(value):
        number = value
    else:
        raise ValueError("Интервал должен быть целым числом минут.")

    if number < MIN_CHECK_INTERVAL_MINUTES:
        raise ValueError("Интервал должен быть больше нуля.")
    if number > MAX_CHECK_INTERVAL_MINUTES:
        raise ValueError(f"Интервал не может превышать {MAX_CHECK_INTERVAL_MINUTES} минут.")
    return number


def parse_reminders_count(value: Any) -> int:
    if isinstance(value, str):
        text = value.strip()
        try:
            number = int(text, 10)
        except ValueError as exc:
            raise ValueError("Количество напоминаний — целое число.") from exc
    elif _is_int(value):
        number = value
    else:
        raise ValueError("Количество напоминаний — целое число.")

    if not MIN_REMINDERS_COUNT <= number <= MAX_REMINDERS_COUNT:
        raise ValueError(
            f"Количество напоминаний от {MIN_REMINDERS_COUNT} до {MAX_REMINDERS_COUNT}."
        )
    return number


@dataclass(frozen=True)
class AppSettings:
    check_interval_minutes: int = DEFAULT_CHECK_INTERVAL_MINUTES
    calendar_enabled: bool = DEFAULT_CALENDAR_ENABLED
    reminders_count: int = DEFAULT_REMINDERS_COUNT

    def validate(self) -> "AppSettings":
        errors: dict[str, str] = {}
        try:
            parse_interval(self.check_interval_minutes)
        except ValueError as exc:
            errors[FIELD_INTERVAL] = str(exc)

        # ``cast`` оставляет проверку достижимой: типы гарантируют bool,
        # но значение может прийти из JSON в обход конструктора.
        if not isinstance(cast(Any, self.calendar_enabled), bool):
            errors[FIELD_CALENDAR] = "Настройка Calendar должна быть true/false."

        try:
            parse_reminders_count(self.reminders_count)
        except ValueError as exc:
            errors[FIELD_REMINDERS] = str(exc)

        if errors:
            raise ValueError(errors)
        return self

    def to_dict(self) -> dict[str, Any]:
        return {
            FIELD_INTERVAL: self.check_interval_minutes,
            FIELD_CALENDAR: self.calendar_enabled,
            FIELD_REMINDERS: self.reminders_count,
        }

    @classmethod
    def from_dict(cls, data: Any) -> "AppSettings":
        if not isinstance(data, dict):
            raise ValueError("Файл настроек неверного формата.")

        errors: dict[str, str] = {}

        raw_interval = data.get(FIELD_INTERVAL, DEFAULT_CHECK_INTERVAL_MINUTES)
        try:
            interval = parse_interval(raw_interval)
        except ValueError as exc:
            errors[FIELD_INTERVAL] = str(exc)
            interval = DEFAULT_CHECK_INTERVAL_MINUTES

        raw_calendar = data.get(FIELD_CALENDAR, DEFAULT_CALENDAR_ENABLED)
        if not isinstance(raw_calendar, bool):
            errors[FIELD_CALENDAR] = "Настройка Calendar должна быть true/false."
            calendar_enabled = DEFAULT_CALENDAR_ENABLED
        else:
            calendar_enabled = raw_calendar

        raw_reminders = data.get(FIELD_REMINDERS, DEFAULT_REMINDERS_COUNT)
        try:
            reminders = parse_reminders_count(raw_reminders)
        except ValueError as exc:
            errors[FIELD_REMINDERS] = str(exc)
            reminders = DEFAULT_REMINDERS_COUNT

        if errors:
            raise ValueError(errors)

        return cls(
            check_interval_minutes=interval,
            calendar_enabled=calendar_enabled,
            reminders_count=reminders,
        )


DEFAULT_SETTINGS = AppSettings()


class SettingsStore:
    """Загрузка и атомарное сохранение настроек в JSON."""

    def __init__(self, path: Path | None = None) -> None:
        self._path = path if path is not None else paths.settings_path

    @property
    def path(self) -> Path:
        return self._path

    def load(self) -> AppSettings:
        if not self._path.exists():
            return DEFAULT_SETTINGS

        try:
            raw_text = self._path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            logger.exception("Не удалось прочитать настройки: %s", self._path)
            raise OSError(f"Не удалось прочитать {self._path}") from exc

        try:
            data = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            logger.exception("Файл настроек повреждён: %s", self._path)
            raise ValueError("Файл настроек неверного формата.") from exc

        return AppSettings.from_dict(data)

    def save(self, settings: AppSettings) -> None:
        settings.validate()

        payload = json.dumps(
            settings.to_dict(),
            ensure_ascii=False,
            indent=2,
        )

        temp_path = self._path.with_name(self._path.name + ".tmp")
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            temp_path.write_text(payload + "\n", encoding="utf-8")
            os.replace(temp_path, self._path)
        except OSError as exc:
            logger.exception("Не удалось сохранить настройки: %s", self._path)
            try:
                temp_path.unlink(missing_ok=True)
            except OSError:
                pass
            raise OSError(f"Не удалось записать {self._path}") from exc
