"""Пользовательские настройки CommPanther.

Настройки хранятся локально в JSON и не зависят от базы данных и
фонового процесса. Модуль отвечает за:

* значения по умолчанию;
* проверку интервала проверки почты и количества напоминаний;
* загрузку и атомарное сохранение файла настроек.
"""

from __future__ import annotations

import json
import logging
import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from commpanther.constants import (
    CONFIG_DIR_NAME,
    CONFIG_FILE_NAME,
    DEFAULT_CALENDAR_ENABLED,
    DEFAULT_CHECK_INTERVAL_MINUTES,
    DEFAULT_REMINDERS_COUNT,
    ERR_CALENDAR_FLAG,
    ERR_INTERVAL_NOT_NUMBER,
    ERR_INTERVAL_POSITIVE,
    ERR_INTERVAL_REQUIRED,
    ERR_INTERVAL_TOO_LARGE,
    ERR_REMINDERS_NOT_NUMBER,
    ERR_REMINDERS_RANGE,
    ERR_SETTINGS_FORMAT,
    ERR_SETTINGS_READ,
    ERR_SETTINGS_WRITE,
    MAX_CHECK_INTERVAL_MINUTES,
    MAX_REMINDERS_COUNT,
    MIN_CHECK_INTERVAL_MINUTES,
    MIN_REMINDERS_COUNT,
)
from commpanther.errors import ConfigValidationError, SettingsStorageError

logger = logging.getLogger(__name__)

FIELD_INTERVAL = "check_interval_minutes"
FIELD_REMINDERS = "reminders_count"
FIELD_CALENDAR = "calendar_enabled"


def default_settings_path() -> Path:
    """Путь к файлу настроек пользователя."""

    base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA")
    if base:
        return Path(base) / CONFIG_DIR_NAME / CONFIG_FILE_NAME
    return Path.home() / ".commpanther" / CONFIG_FILE_NAME


def _is_int(value: Any) -> bool:
    # bool является подклассом int, но не является корректным значением.
    return isinstance(value, int) and not isinstance(value, bool)


def parse_interval(value: Any) -> int:
    """Проверить и вернуть интервал проверки почты в минутах."""

    if isinstance(value, str):
        text = value.strip()
        if not text:
            raise ConfigValidationError({FIELD_INTERVAL: ERR_INTERVAL_REQUIRED})
        try:
            number = int(text, 10)
        except ValueError as exc:
            raise ConfigValidationError(
                {FIELD_INTERVAL: ERR_INTERVAL_NOT_NUMBER}
            ) from exc
    elif _is_int(value):
        number = value
    else:
        raise ConfigValidationError({FIELD_INTERVAL: ERR_INTERVAL_NOT_NUMBER})

    if number <= 0:
        raise ConfigValidationError({FIELD_INTERVAL: ERR_INTERVAL_POSITIVE})
    if number > MAX_CHECK_INTERVAL_MINUTES:
        raise ConfigValidationError({FIELD_INTERVAL: ERR_INTERVAL_TOO_LARGE})
    return number


def parse_reminders_count(value: Any) -> int:
    """Проверить и вернуть количество напоминаний Calendar."""

    if isinstance(value, str):
        text = value.strip()
        try:
            number = int(text, 10)
        except ValueError as exc:
            raise ConfigValidationError(
                {FIELD_REMINDERS: ERR_REMINDERS_NOT_NUMBER}
            ) from exc
    elif _is_int(value):
        number = value
    else:
        raise ConfigValidationError({FIELD_REMINDERS: ERR_REMINDERS_NOT_NUMBER})

    if not MIN_REMINDERS_COUNT <= number <= MAX_REMINDERS_COUNT:
        raise ConfigValidationError({FIELD_REMINDERS: ERR_REMINDERS_RANGE})
    return number


@dataclass(frozen=True, slots=True)
class AppSettings:
    """Настройки, которыми управляет пользователь."""

    check_interval_minutes: int = DEFAULT_CHECK_INTERVAL_MINUTES
    calendar_enabled: bool = DEFAULT_CALENDAR_ENABLED
    reminders_count: int = DEFAULT_REMINDERS_COUNT

    def validate(self) -> AppSettings:
        """Проверить все поля и выбросить общую ошибку со списком проблем."""

        errors: dict[str, str] = {}
        try:
            parse_interval(self.check_interval_minutes)
        except ConfigValidationError as exc:
            errors.update(exc.errors)

        if not isinstance(self.calendar_enabled, bool):
            errors[FIELD_CALENDAR] = ERR_CALENDAR_FLAG

        try:
            parse_reminders_count(self.reminders_count)
        except ConfigValidationError as exc:
            errors.update(exc.errors)

        if errors:
            raise ConfigValidationError(errors)
        return self

    def to_dict(self) -> dict[str, Any]:
        """Представление для JSON."""

        return {
            FIELD_INTERVAL: self.check_interval_minutes,
            FIELD_CALENDAR: self.calendar_enabled,
            FIELD_REMINDERS: self.reminders_count,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> AppSettings:
        """Собрать настройки из словаря, подставляя значения по умолчанию.

        Неизвестные ключи игнорируются. Некорректные значения не
        заменяются молча: пользователь должен увидеть ошибку.
        """

        if not isinstance(data, Mapping):
            raise ConfigValidationError({"_settings": ERR_SETTINGS_FORMAT})

        errors: dict[str, str] = {}

        raw_interval = data.get(FIELD_INTERVAL, DEFAULT_CHECK_INTERVAL_MINUTES)
        try:
            interval = parse_interval(raw_interval)
        except ConfigValidationError as exc:
            errors.update(exc.errors)
            interval = DEFAULT_CHECK_INTERVAL_MINUTES

        raw_calendar = data.get(FIELD_CALENDAR, DEFAULT_CALENDAR_ENABLED)
        if not isinstance(raw_calendar, bool):
            errors[FIELD_CALENDAR] = ERR_CALENDAR_FLAG
            calendar_enabled = DEFAULT_CALENDAR_ENABLED
        else:
            calendar_enabled = raw_calendar

        raw_reminders = data.get(FIELD_REMINDERS, DEFAULT_REMINDERS_COUNT)
        try:
            reminders = parse_reminders_count(raw_reminders)
        except ConfigValidationError as exc:
            errors.update(exc.errors)
            reminders = DEFAULT_REMINDERS_COUNT

        if errors:
            raise ConfigValidationError(errors)

        return cls(
            check_interval_minutes=interval,
            calendar_enabled=calendar_enabled,
            reminders_count=reminders,
        )


DEFAULT_SETTINGS = AppSettings()


class SettingsStore:
    """Загрузка и атомарное сохранение настроек в JSON-файл."""

    def __init__(self, path: str | Path | None = None) -> None:
        self._path = Path(path) if path is not None else default_settings_path()

    @property
    def path(self) -> Path:
        return self._path

    def load(self) -> AppSettings:
        """Прочитать настройки.

        Если файла ещё нет, возвращаются значения по умолчанию. Ошибки
        чтения и некорректное содержимое выбрасываются наружу, чтобы
        интерфейс мог сообщить о проблеме.
        """

        if not self._path.exists():
            return DEFAULT_SETTINGS

        try:
            raw_text = self._path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            logger.exception("Не удалось прочитать настройки: %s", self._path)
            raise SettingsStorageError(
                f"Не удалось прочитать {self._path}",
                user_message=ERR_SETTINGS_READ,
            ) from exc

        try:
            data = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            logger.exception("Файл настроек повреждён: %s", self._path)
            raise SettingsStorageError(
                f"Некорректный JSON в {self._path}",
                user_message=ERR_SETTINGS_FORMAT,
            ) from exc

        return AppSettings.from_dict(data)

    def save(self, settings: AppSettings) -> None:
        """Проверить и атомарно записать настройки."""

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
                logger.warning("Не удалось удалить временный файл %s", temp_path)
            raise SettingsStorageError(
                f"Не удалось записать {self._path}",
                user_message=ERR_SETTINGS_WRITE,
            ) from exc
