"""Unit-тесты настроек (этап 3)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from commpanther.config import (
    DEFAULT_SETTINGS,
    FIELD_CALENDAR,
    FIELD_INTERVAL,
    FIELD_REMINDERS,
    AppSettings,
    SettingsStore,
    parse_interval,
    parse_reminders_count,
)
from commpanther.constants import (
    DEFAULT_CALENDAR_ENABLED,
    DEFAULT_CHECK_INTERVAL_MINUTES,
    DEFAULT_REMINDERS_COUNT,
    ERR_INTERVAL_NOT_NUMBER,
    ERR_INTERVAL_POSITIVE,
    ERR_INTERVAL_REQUIRED,
    ERR_INTERVAL_TOO_LARGE,
    ERR_REMINDERS_NOT_NUMBER,
    ERR_REMINDERS_RANGE,
    ERR_SETTINGS_FORMAT,
    ERR_SETTINGS_READ,
)
from commpanther.errors import ConfigValidationError, SettingsStorageError


@pytest.fixture()
def store(tmp_path: Path) -> SettingsStore:
    return SettingsStore(tmp_path / "nested" / "settings.json")


class TestDefaults:
    def test_default_values(self) -> None:
        assert DEFAULT_SETTINGS.check_interval_minutes == DEFAULT_CHECK_INTERVAL_MINUTES
        assert DEFAULT_SETTINGS.calendar_enabled is DEFAULT_CALENDAR_ENABLED
        assert DEFAULT_SETTINGS.reminders_count == DEFAULT_REMINDERS_COUNT

    def test_missing_file_returns_defaults(self, store: SettingsStore) -> None:
        assert store.load() == DEFAULT_SETTINGS
        assert not store.path.exists()

    def test_defaults_are_valid(self) -> None:
        assert DEFAULT_SETTINGS.validate() is DEFAULT_SETTINGS


class TestIntervalParsing:
    @pytest.mark.parametrize("value", [1, 15, 1440, "1", " 15 ", "1440"])
    def test_valid_values(self, value: object) -> None:
        assert parse_interval(value) >= 1

    @pytest.mark.parametrize(
        ("value", "message"),
        [
            (0, ERR_INTERVAL_POSITIVE),
            (-5, ERR_INTERVAL_POSITIVE),
            (1441, ERR_INTERVAL_TOO_LARGE),
            ("abc", ERR_INTERVAL_NOT_NUMBER),
            ("", ERR_INTERVAL_REQUIRED),
            ("   ", ERR_INTERVAL_REQUIRED),
            (15.5, ERR_INTERVAL_NOT_NUMBER),
            (None, ERR_INTERVAL_NOT_NUMBER),
            (True, ERR_INTERVAL_NOT_NUMBER),
        ],
    )
    def test_invalid_values(self, value: object, message: str) -> None:
        with pytest.raises(ConfigValidationError) as exc_info:
            parse_interval(value)
        assert exc_info.value.errors[FIELD_INTERVAL] == message


class TestRemindersParsing:
    @pytest.mark.parametrize("value", [0, 1, 5, "0", " 5 "])
    def test_valid_values(self, value: object) -> None:
        assert 0 <= parse_reminders_count(value) <= 5

    @pytest.mark.parametrize(
        ("value", "message"),
        [
            (-1, ERR_REMINDERS_RANGE),
            (6, ERR_REMINDERS_RANGE),
            ("abc", ERR_REMINDERS_NOT_NUMBER),
            ("", ERR_REMINDERS_NOT_NUMBER),
            (None, ERR_REMINDERS_NOT_NUMBER),
            (True, ERR_REMINDERS_NOT_NUMBER),
        ],
    )
    def test_invalid_values(self, value: object, message: str) -> None:
        with pytest.raises(ConfigValidationError) as exc_info:
            parse_reminders_count(value)
        assert exc_info.value.errors[FIELD_REMINDERS] == message


class TestAppSettingsValidation:
    @pytest.mark.parametrize("interval", [0, -1, 1441])
    def test_invalid_interval_is_rejected(self, interval: int) -> None:
        with pytest.raises(ConfigValidationError) as exc_info:
            AppSettings(check_interval_minutes=interval).validate()
        assert FIELD_INTERVAL in exc_info.value.errors

    @pytest.mark.parametrize("count", [-1, 6])
    def test_invalid_reminders_are_rejected(self, count: int) -> None:
        with pytest.raises(ConfigValidationError) as exc_info:
            AppSettings(reminders_count=count).validate()
        assert FIELD_REMINDERS in exc_info.value.errors

    def test_calendar_flag_must_be_bool(self) -> None:
        settings = AppSettings(calendar_enabled="yes")  # type: ignore[arg-type]
        with pytest.raises(ConfigValidationError) as exc_info:
            settings.validate()
        assert FIELD_CALENDAR in exc_info.value.errors

    def test_all_errors_are_collected(self) -> None:
        settings = AppSettings(
            check_interval_minutes=0,
            calendar_enabled=1,  # type: ignore[arg-type]
            reminders_count=99,
        )
        with pytest.raises(ConfigValidationError) as exc_info:
            settings.validate()
        assert set(exc_info.value.errors) == {
            FIELD_INTERVAL,
            FIELD_CALENDAR,
            FIELD_REMINDERS,
        }


class TestFromDict:
    def test_missing_keys_use_defaults(self) -> None:
        assert AppSettings.from_dict({}) == DEFAULT_SETTINGS

    def test_unknown_keys_are_ignored(self) -> None:
        settings = AppSettings.from_dict(
            {
                FIELD_INTERVAL: 30,
                "unknown": "value",
            }
        )
        assert settings.check_interval_minutes == 30

    def test_invalid_content_is_reported(self) -> None:
        with pytest.raises(ConfigValidationError) as exc_info:
            AppSettings.from_dict({FIELD_INTERVAL: 0, FIELD_REMINDERS: -2})
        assert set(exc_info.value.errors) == {FIELD_INTERVAL, FIELD_REMINDERS}

    def test_non_mapping_is_reported(self) -> None:
        with pytest.raises(ConfigValidationError) as exc_info:
            AppSettings.from_dict([])  # type: ignore[arg-type]
        assert exc_info.value.errors["_settings"] == ERR_SETTINGS_FORMAT


class TestSettingsStore:
    def test_save_and_load_roundtrip(self, store: SettingsStore) -> None:
        settings = AppSettings(
            check_interval_minutes=42,
            calendar_enabled=False,
            reminders_count=4,
        )
        store.save(settings)
        assert store.load() == settings

    def test_parent_directories_are_created(self, store: SettingsStore) -> None:
        store.save(DEFAULT_SETTINGS)
        assert store.path.exists()
        assert store.path.parent.is_dir()

    def test_file_is_valid_json(self, store: SettingsStore) -> None:
        store.save(AppSettings(check_interval_minutes=7))
        data = json.loads(store.path.read_text(encoding="utf-8"))
        assert data == {
            FIELD_INTERVAL: 7,
            FIELD_CALENDAR: DEFAULT_CALENDAR_ENABLED,
            FIELD_REMINDERS: DEFAULT_REMINDERS_COUNT,
        }

    def test_save_overwrites_previous_values(self, store: SettingsStore) -> None:
        store.save(AppSettings(check_interval_minutes=5))
        store.save(AppSettings(check_interval_minutes=10))
        assert store.load().check_interval_minutes == 10

    def test_save_rejects_invalid_settings(self, store: SettingsStore) -> None:
        with pytest.raises(ConfigValidationError):
            store.save(AppSettings(check_interval_minutes=0))
        assert not store.path.exists()

    def test_no_temporary_file_remains(self, store: SettingsStore) -> None:
        store.save(DEFAULT_SETTINGS)
        assert list(store.path.parent.glob("*.tmp")) == []

    def test_corrupted_json_raises_storage_error(self, store: SettingsStore) -> None:
        store.path.parent.mkdir(parents=True)
        store.path.write_text("{not json", encoding="utf-8")

        with pytest.raises(SettingsStorageError) as exc_info:
            store.load()
        assert exc_info.value.user_message == ERR_SETTINGS_FORMAT

    def test_unreadable_path_raises_storage_error(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        target = tmp_path / "settings.json"
        target.write_text("{}", encoding="utf-8")

        def broken_read(*_args: object, **_kwargs: object) -> str:
            raise OSError("access denied")

        monkeypatch.setattr(Path, "read_text", broken_read)
        store = SettingsStore(target)
        with pytest.raises(SettingsStorageError) as exc_info:
            store.load()
        assert exc_info.value.user_message == ERR_SETTINGS_READ

    def test_invalid_values_in_file_raise_validation_error(
        self, store: SettingsStore
    ) -> None:
        store.path.parent.mkdir(parents=True)
        store.path.write_text(
            json.dumps({FIELD_INTERVAL: 0, FIELD_REMINDERS: 10}),
            encoding="utf-8",
        )
        with pytest.raises(ConfigValidationError) as exc_info:
            store.load()
        assert set(exc_info.value.errors) == {FIELD_INTERVAL, FIELD_REMINDERS}

    def test_utf8_content_is_written(self, store: SettingsStore) -> None:
        store.save(DEFAULT_SETTINGS)
        text = store.path.read_text(encoding="utf-8")
        assert text.endswith("\n")

    def test_path_property(self, tmp_path: Path) -> None:
        target = tmp_path / "custom.json"
        assert SettingsStore(target).path == target
