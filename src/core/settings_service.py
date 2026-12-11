"""Прикладной сервис настроек.

Сервис — единственный источник истины о настройках для бизнес-логики.
Он загружает и сохраняет JSON, проверяет ввод формы и хранит текущее
значение в памяти. Интерфейс больше не занимается разбором полей.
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
        """Загрузить настройки и запомнить их как текущие."""

        self._current = self._store.load()
        return self._current

    def use_defaults(self) -> AppSettings:
        """Переключиться на значения по умолчанию, не трогая файл."""

        self._current = DEFAULT_SETTINGS
        return self._current

    def current(self) -> AppSettings:
        """Текущие настройки; при первом обращении читаются с диска."""

        if self._current is None:
            self._current = self._store.load()
        return self._current

    def save_form(self, form: SettingsForm) -> AppSettings:
        """Проверить форму и сохранить настройки.

        :raises ConfigValidationError: некорректные значения полей.
        :raises ConfigError: не удалось записать файл.
        """

        settings = self._settings_from_form(form)
        self._store.save(settings)
        self._current = settings
        return settings

    @staticmethod
    def _settings_from_form(form: SettingsForm) -> AppSettings:
        errors: dict[str, str] = {}

        try:
            interval = parse_interval(form.interval)
        except ConfigValidationError as exc:
            errors.update(exc.errors)
            interval = DEFAULT_SETTINGS.check_interval_minutes

        try:
            reminders = parse_reminders_count(form.reminders)
        except ConfigValidationError as exc:
            errors.update(exc.errors)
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

        return parse_interval(value)


__all__ = [
    "FIELD_INTERVAL",
    "FIELD_REMINDERS",
    "ConfigError",
    "SettingsForm",
    "SettingsService",
]
