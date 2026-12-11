"""Прикладной сервис настроек для интерфейса.

Сервис — единственный источник истины о настройках для UI. Он читает и
пишет JSON через :class:`commpanther.config.SettingsStore`, проверяет
значения формы и хранит текущий снимок в памяти.

Важно: файл настроек — источник истины. Даже если фоновый сервис не
запущен, сохранение всё равно записывает файл; IPC-команда отправляется
отдельно (см. :class:`commpanther.ui.service_bridge.ServiceBridge`).
"""

from __future__ import annotations

from dataclasses import dataclass

from commpanther.config import (
    DEFAULT_SETTINGS,
    FIELD_INTERVAL,
    FIELD_REMINDERS,
    AppSettings,
    SettingsStore,
    parse_interval,
    parse_reminders_count,
)
from commpanther.constants import (
    ERR_SETTINGS_FORMAT,
    ERR_SETTINGS_READ,
    ERR_SETTINGS_WRITE,
)
from commpanther.errors import ConfigError, ConfigValidationError


@dataclass(frozen=True, slots=True)
class SettingsForm:
    """Сырые значения формы настроек, как их ввёл пользователь."""

    interval: str
    reminders: str
    calendar_enabled: bool


class SettingsService:
    """Загрузка, проверка и сохранение пользовательских настроек."""

    def __init__(self, store: SettingsStore | None = None) -> None:
        self._store = store or SettingsStore()
        self._current: AppSettings | None = None

    @property
    def store(self) -> SettingsStore:
        return self._store

    def load(self) -> AppSettings:
        """Загрузить настройки с диска и запомнить их как текущие."""

        try:
            settings = self._store.load()
        except ValueError as exc:
            raise ConfigError(str(exc), user_message=ERR_SETTINGS_FORMAT) from exc
        except OSError as exc:
            raise ConfigError(str(exc), user_message=ERR_SETTINGS_READ) from exc
        self._current = settings
        return settings

    def use_defaults(self) -> AppSettings:
        """Переключиться на значения по умолчанию, не трогая файл."""

        self._current = DEFAULT_SETTINGS
        return DEFAULT_SETTINGS

    def current(self) -> AppSettings:
        """Текущие настройки; при первом обращении читаются с диска."""

        settings = self._current
        if settings is None:
            return self.load()
        return settings

    def set_current(self, settings: AppSettings) -> None:
        """Запомнить настройки, которые уже сохранены снаружи."""

        self._current = settings

    def build_settings(self, form: SettingsForm) -> AppSettings:
        """Проверить форму и вернуть настройки, но не сохранять их.

        :raises ConfigValidationError: некорректные значения полей.
        """

        return self._settings_from_form(form)

    def save_form(self, form: SettingsForm) -> AppSettings:
        """Проверить форму и сохранить настройки в файл.

        :raises ConfigValidationError: некорректные значения полей.
        :raises ConfigError: не удалось записать файл.
        """

        settings = self._settings_from_form(form)
        try:
            self._store.save(settings)
        except ValueError as exc:
            raise ConfigError(str(exc), user_message=ERR_SETTINGS_FORMAT) from exc
        except OSError as exc:
            raise ConfigError(str(exc), user_message=ERR_SETTINGS_WRITE) from exc
        self._current = settings
        return settings

    @staticmethod
    def _settings_from_form(form: SettingsForm) -> AppSettings:
        errors: dict[str, str] = {}

        try:
            interval = parse_interval(form.interval)
        except ValueError as exc:
            errors[FIELD_INTERVAL] = str(exc)
            interval = DEFAULT_SETTINGS.check_interval_minutes

        try:
            reminders = parse_reminders_count(form.reminders)
        except ValueError as exc:
            errors[FIELD_REMINDERS] = str(exc)
            reminders = DEFAULT_SETTINGS.reminders_count

        if errors:
            raise ConfigValidationError(errors)

        return AppSettings(
            check_interval_minutes=interval,
            calendar_enabled=bool(form.calendar_enabled),
            reminders_count=reminders,
        )

    @staticmethod
    def validate_interval(value: str) -> int:
        """Проверить только поле интервала (для подсветки при потере фокуса)."""

        try:
            return parse_interval(value)
        except ValueError as exc:
            raise ConfigValidationError({FIELD_INTERVAL: str(exc)}) from exc


__all__ = [
    "FIELD_INTERVAL",
    "FIELD_REMINDERS",
    "ConfigError",
    "SettingsForm",
    "SettingsService",
]
