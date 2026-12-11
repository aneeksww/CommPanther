"""GUI-тесты пользовательских сценариев на тестовых данных (этап 5).

Проверяются реальные виджеты окна: кнопки, поля настроек, сообщения.
Реальный фоновый процесс, OAuth и Google API не используются.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from commpanther.config import DEFAULT_SETTINGS, SettingsStore
from commpanther.constants import (
    ERR_INTERVAL_POSITIVE,
    ERR_REMINDERS_RANGE,
    ERR_SETTINGS_LOADED_DEFAULTS,
    ERR_SETTINGS_SAVED,
    HINT_START_SERVICE_FIRST,
    INFO_PROCESSED,
    INFO_SERVICE_STOPPED,
    LABEL_NEVER,
    STATUS_PROCESSING,
    STATUS_RUNNING,
    STATUS_STOPPED,
)

WindowFactory = Callable[..., object]


def _store(tmp_path: Path) -> SettingsStore:
    return SettingsStore(tmp_path / "settings.json")


class TestWindowState:
    def test_initial_state(self, window_factory: WindowFactory) -> None:
        window = window_factory()

        assert window.status_label.cget("text") == STATUS_STOPPED
        assert window.start_button.cget("state") == "normal"
        assert window.stop_button.cget("state") == "disabled"
        assert window.process_button.cget("state") == "disabled"
        assert window.last_processing_label.cget("text") == LABEL_NEVER

    def test_start_and_stop(self, window_factory: WindowFactory) -> None:
        window = window_factory()

        window._on_start()
        assert window.status_label.cget("text") == STATUS_RUNNING
        assert window.start_button.cget("state") == "disabled"
        assert window.stop_button.cget("state") == "normal"
        assert window.process_button.cget("state") == "normal"

        window._on_stop()
        assert window.status_label.cget("text") == STATUS_STOPPED
        assert window.start_button.cget("state") == "normal"
        assert window.stop_button.cget("state") == "disabled"
        assert window.process_button.cget("state") == "disabled"
        assert window.message_label.cget("text") == INFO_SERVICE_STOPPED

    def test_process_now_requires_running_service(
        self, window_factory: WindowFactory
    ) -> None:
        window = window_factory()

        window._on_process_now()

        assert window.status_label.cget("text") == STATUS_STOPPED
        assert window.message_label.cget("text") == HINT_START_SERVICE_FIRST

    def test_processing_flow(self, window_factory: WindowFactory) -> None:
        window = window_factory()
        window._on_start()

        window._on_process_now()
        assert window.status_label.cget("text") == STATUS_PROCESSING
        assert window.start_button.cget("state") == "disabled"
        assert window.stop_button.cget("state") == "normal"
        assert window.process_button.cget("state") == "disabled"

        window._finish_processing()
        assert window.status_label.cget("text") == STATUS_RUNNING
        assert window.process_button.cget("state") == "normal"
        assert window.last_processing_label.cget("text") != LABEL_NEVER
        assert window.message_label.cget("text") == INFO_PROCESSED

    def test_stop_cancels_processing(self, window_factory: WindowFactory) -> None:
        window = window_factory()
        window._on_start()
        window._on_process_now()

        window._on_stop()
        assert window.status_label.cget("text") == STATUS_STOPPED

        # Запоздавший callback не должен вернуть окно в «Работает».
        window._finish_processing()
        assert window.status_label.cget("text") == STATUS_STOPPED


class TestSettingsForm:
    def test_defaults_are_shown(self, window_factory: WindowFactory) -> None:
        window = window_factory()

        assert window.interval_entry.get() == str(DEFAULT_SETTINGS.check_interval_minutes)
        assert window.reminders_var.get() == str(DEFAULT_SETTINGS.reminders_count)
        assert window.calendar_var.get() is DEFAULT_SETTINGS.calendar_enabled

    def test_valid_settings_are_saved(
        self, tmp_path: Path, window_factory: WindowFactory
    ) -> None:
        store = _store(tmp_path)
        window = window_factory(store)

        window.interval_entry.delete(0, "end")
        window.interval_entry.insert(0, "30")
        window.reminders_var.set("4")
        window.calendar_var.set(False)
        window._on_save()

        saved = store.load()
        assert saved.check_interval_minutes == 30
        assert saved.reminders_count == 4
        assert saved.calendar_enabled is False
        assert window.message_label.cget("text") == ERR_SETTINGS_SAVED

    def test_invalid_interval_is_rejected(
        self, tmp_path: Path, window_factory: WindowFactory
    ) -> None:
        store = _store(tmp_path)
        window = window_factory(store)

        window.interval_entry.delete(0, "end")
        window.interval_entry.insert(0, "0")
        window._on_save()

        assert not store.path.exists()
        assert window.message_label.cget("text") == ERR_INTERVAL_POSITIVE
        assert window.interval_error_label.cget("text") == ERR_INTERVAL_POSITIVE

    def test_invalid_interval_does_not_overwrite_saved_value(
        self, tmp_path: Path, window_factory: WindowFactory
    ) -> None:
        store = _store(tmp_path)
        window = window_factory(store)
        window._on_save()

        window.interval_entry.delete(0, "end")
        window.interval_entry.insert(0, "-5")
        window._on_save()

        assert store.load().check_interval_minutes == DEFAULT_SETTINGS.check_interval_minutes

    def test_invalid_reminders_are_rejected(
        self, tmp_path: Path, window_factory: WindowFactory
    ) -> None:
        store = _store(tmp_path)
        window = window_factory(store)

        window.reminders_var.set("9")
        window._on_save()

        assert not store.path.exists()
        assert window.message_label.cget("text") == ERR_REMINDERS_RANGE
        assert window.reminders_error_label.cget("text") == ERR_REMINDERS_RANGE

    @pytest.mark.parametrize("count", [0, 1, 2, 5])
    def test_all_reminder_values_are_supported(
        self,
        count: int,
        tmp_path: Path,
        window_factory: WindowFactory,
    ) -> None:
        store = _store(tmp_path)
        window = window_factory(store)

        window.reminders_var.set(str(count))
        window._on_save()

        assert store.load().reminders_count == count
        assert window.reminders_error_label.cget("text") == ""

    def test_calendar_can_be_disabled(
        self, tmp_path: Path, window_factory: WindowFactory
    ) -> None:
        store = _store(tmp_path)
        window = window_factory(store)

        window.calendar_var.set(False)
        window._on_save()

        assert store.load().calendar_enabled is False
        assert window.message_label.cget("text") == ERR_SETTINGS_SAVED

    def test_settings_survive_window_restart(
        self, tmp_path: Path, window_factory: WindowFactory
    ) -> None:
        store = _store(tmp_path)
        first = window_factory(store)
        first.interval_entry.delete(0, "end")
        first.interval_entry.insert(0, "40")
        first.reminders_var.set("5")
        first.calendar_var.set(False)
        first._on_save()
        first.shutdown()
        first.destroy()

        second = window_factory(store)
        assert second.interval_entry.get() == "40"
        assert second.reminders_var.get() == "5"
        assert second.calendar_var.get() is False

    def test_reset_shows_defaults_but_does_not_save(
        self, tmp_path: Path, window_factory: WindowFactory
    ) -> None:
        store = _store(tmp_path)
        window = window_factory(store)
        window.interval_entry.delete(0, "end")
        window.interval_entry.insert(0, "42")
        window._on_save()

        window._on_reset()

        assert window.interval_entry.get() == str(DEFAULT_SETTINGS.check_interval_minutes)
        assert window.reminders_var.get() == str(DEFAULT_SETTINGS.reminders_count)
        assert store.load().check_interval_minutes == 42

        window._on_save()
        assert store.load() == DEFAULT_SETTINGS

    def test_corrupted_settings_fall_back_to_defaults(
        self, tmp_path: Path, window_factory: WindowFactory
    ) -> None:
        store = _store(tmp_path)
        store.path.parent.mkdir(parents=True, exist_ok=True)
        store.path.write_text("{broken json", encoding="utf-8")

        window = window_factory(store)

        assert window.interval_entry.get() == str(DEFAULT_SETTINGS.check_interval_minutes)
        message = window.message_label.cget("text")
        assert ERR_SETTINGS_LOADED_DEFAULTS in message

    def test_saved_error_text_has_no_secrets(
        self, tmp_path: Path, window_factory: WindowFactory
    ) -> None:
        store = _store(tmp_path)
        window = window_factory(store)

        window.interval_entry.delete(0, "end")
        window.interval_entry.insert(0, "not-a-number")
        window._on_save()

        message = window.message_label.cget("text").lower()
        for secret in ("token", "secret", "password", "client_id"):
            assert secret not in message
