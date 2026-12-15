"""Unit-тесты прикладного сервиса настроек."""

from __future__ import annotations

from pathlib import Path

import pytest

from commpanther.config import (
    DEFAULT_SETTINGS,
    FIELD_INTERVAL,
    FIELD_REMINDERS,
    AppSettings,
    SettingsStore,
)
from commpanther.errors import ConfigValidationError
from core.settings_service import SettingsForm, SettingsService


def _service(tmp_path: Path) -> SettingsService:
    return SettingsService(SettingsStore(tmp_path / "settings.json"))


class TestLoading:
    def test_missing_file_gives_defaults(self, tmp_path: Path) -> None:
        service = _service(tmp_path)
        assert service.load() == DEFAULT_SETTINGS
        assert service.store.path.exists() is False

    def test_current_loads_lazily(self, tmp_path: Path) -> None:
        service = _service(tmp_path)
        assert service.current() == DEFAULT_SETTINGS

    def test_use_defaults_does_not_touch_file(self, tmp_path: Path) -> None:
        service = _service(tmp_path)
        service.use_defaults()
        assert service.current() == DEFAULT_SETTINGS
        assert service.store.path.exists() is False


class TestSaving:
    def test_valid_form_is_saved(self, tmp_path: Path) -> None:
        service = _service(tmp_path)
        settings = service.save_form(
            SettingsForm(
                interval="30",
                reminders="4",
                calendar_enabled=False,
            )
        )

        assert settings == AppSettings(
            check_interval_minutes=30,
            calendar_enabled=False,
            reminders_count=4,
        )
        assert service.current() == settings
        assert SettingsStore(service.store.path).load() == settings

    def test_invalid_fields_are_reported_together(self, tmp_path: Path) -> None:
        service = _service(tmp_path)

        with pytest.raises(ConfigValidationError) as exc_info:
            service.save_form(
                SettingsForm(
                    interval="0",
                    reminders="9",
                    calendar_enabled=True,
                )
            )

        errors = exc_info.value.errors
        assert FIELD_INTERVAL in errors
        assert FIELD_REMINDERS in errors
        assert service.store.path.exists() is False

    def test_invalid_form_keeps_previous_current(self, tmp_path: Path) -> None:
        service = _service(tmp_path)
        service.save_form(
            SettingsForm(interval="20", reminders="1", calendar_enabled=True)
        )

        with pytest.raises(ConfigValidationError):
            service.save_form(
                SettingsForm(interval="abc", reminders="2", calendar_enabled=True)
            )

        assert service.current().check_interval_minutes == 20
        assert SettingsStore(service.store.path).load().check_interval_minutes == 20

    def test_reset_then_save_persists_defaults(self, tmp_path: Path) -> None:
        service = _service(tmp_path)
        service.save_form(
            SettingsForm(interval="42", reminders="5", calendar_enabled=False)
        )

        service.use_defaults()
        assert SettingsStore(service.store.path).load().check_interval_minutes == 42

        service.save_form(
            SettingsForm(
                interval=str(DEFAULT_SETTINGS.check_interval_minutes),
                reminders=str(DEFAULT_SETTINGS.reminders_count),
                calendar_enabled=DEFAULT_SETTINGS.calendar_enabled,
            )
        )
        assert SettingsStore(service.store.path).load() == DEFAULT_SETTINGS


class TestValidation:
    @pytest.mark.parametrize("value", ["1", "15", "1440"])
    def test_valid_interval(self, value: str) -> None:
        assert SettingsService.validate_interval(value) == int(value)

    @pytest.mark.parametrize("value", ["", "0", "-5", "abc", "1441"])
    def test_invalid_interval(self, value: str) -> None:
        with pytest.raises(ConfigValidationError):
            SettingsService.validate_interval(value)
