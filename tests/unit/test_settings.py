"""Настройки: дефолты, пределы, сохранение и загрузка."""

from __future__ import annotations

import json

import pytest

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
from commpanther.ui.settings_service import SettingsForm, SettingsService


def test_defaults():
    assert DEFAULT_SETTINGS.check_interval_minutes == 15
    assert DEFAULT_SETTINGS.calendar_enabled is False
    assert DEFAULT_SETTINGS.reminders_count == 2


@pytest.mark.parametrize("value", [1, 15, 1440, "1", " 1440 "])
def test_parse_interval_accepts(value):
    assert parse_interval(value) in {1, 15, 1440}


@pytest.mark.parametrize("value", [0, -1, 1441, "0", "1441"])
def test_parse_interval_rejects_out_of_range(value):
    with pytest.raises(ValueError):
        parse_interval(value)


@pytest.mark.parametrize("value", ["", "abc", None, 1.5, True])
def test_parse_interval_rejects_non_numbers(value):
    with pytest.raises(ValueError):
        parse_interval(value)


@pytest.mark.parametrize("value", [0, 1, 2, 3, 4, 5, "0", "5"])
def test_parse_reminders_accepts(value):
    assert 0 <= parse_reminders_count(value) <= 5


@pytest.mark.parametrize("value", [-1, 6, "6", "abc", None, True])
def test_parse_reminders_rejects_bad_values(value):
    with pytest.raises(ValueError):
        parse_reminders_count(value)


def test_letters_rejected_with_readable_text():
    with pytest.raises(ValueError) as exc:
        parse_interval("abc")
    assert "целым числом" in str(exc.value)


def test_settings_save_and_load_roundtrip(tmp_path):
    path = tmp_path / "settings.json"
    store = SettingsStore(path)
    settings = AppSettings(
        check_interval_minutes=30,
        calendar_enabled=True,
        reminders_count=5,
    )

    store.save(settings)

    assert path.exists()
    assert not (tmp_path / "settings.json.tmp").exists()
    assert json.loads(path.read_text(encoding="utf-8"))[FIELD_INTERVAL] == 30
    assert store.load() == settings


def test_missing_file_returns_defaults(tmp_path):
    store = SettingsStore(tmp_path / "missing.json")
    assert store.load() == DEFAULT_SETTINGS


def test_corrupted_json_raises_value_error(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(ValueError):
        SettingsStore(path).load()


def test_store_rejects_invalid_settings(tmp_path):
    store = SettingsStore(tmp_path / "settings.json")
    with pytest.raises(ValueError):
        store.save(AppSettings(check_interval_minutes=0))


def test_service_defaults_when_file_missing(tmp_path):
    service = SettingsService(SettingsStore(tmp_path / "settings.json"))
    assert service.load() == DEFAULT_SETTINGS


def test_service_builds_settings_from_form(tmp_path):
    service = SettingsService(SettingsStore(tmp_path / "settings.json"))
    settings = service.build_settings(
        SettingsForm(interval="45", reminders="4", calendar_enabled=True)
    )
    assert settings.check_interval_minutes == 45
    assert settings.reminders_count == 4
    assert settings.calendar_enabled is True


def test_service_rejects_form_with_field_errors(tmp_path):
    service = SettingsService(SettingsStore(tmp_path / "settings.json"))
    with pytest.raises(ConfigValidationError) as exc:
        service.build_settings(
            SettingsForm(interval="0", reminders="6", calendar_enabled=False)
        )
    assert FIELD_INTERVAL in exc.value.errors
    assert FIELD_REMINDERS in exc.value.errors


def test_service_save_form_writes_file(tmp_path):
    path = tmp_path / "settings.json"
    service = SettingsService(SettingsStore(path))

    saved = service.save_form(
        SettingsForm(interval="20", reminders="0", calendar_enabled=False)
    )

    assert path.exists()
    assert SettingsStore(path).load() == saved
    assert service.current() == saved


def test_service_wraps_corrupted_file_into_config_error(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text("{broken", encoding="utf-8")
    service = SettingsService(SettingsStore(path))
    with pytest.raises(ConfigError):
        service.load()


def test_service_validate_interval_reports_field(tmp_path):
    service = SettingsService(SettingsStore(tmp_path / "settings.json"))
    with pytest.raises(ConfigValidationError) as exc:
        service.validate_interval("nope")
    assert FIELD_INTERVAL in exc.value.errors
