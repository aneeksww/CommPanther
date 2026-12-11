"""Дымовые тесты реального окна (пропускаются без графической среды)."""

from __future__ import annotations

import pytest

tk = pytest.importorskip("tkinter")
pytest.importorskip("customtkinter")

from commpanther.config import AppSettings, SettingsStore
from commpanther.constants import (
    LABEL_NEEDS_AUTH,
    STATE_ERROR,
    STATE_IDLE,
    STATUS_RUNNING,
    STATUS_STOPPED,
)
from commpanther.ui.main_window import CommPantherWindow
from commpanther.ui.service_bridge import ServiceBridge


class FakeBridge(ServiceBridge):
    def __init__(self, payload: dict | None = None) -> None:
        super().__init__()
        self.payload: dict | None = payload
        self.calls: list[str] = []
        self.store: SettingsStore | None = None

    def status(self) -> dict | None:
        return self.payload

    def start(self) -> dict:
        self.calls.append("start")
        payload = {"state": STATE_IDLE}
        self.payload = payload
        return payload

    def stop(self) -> dict:
        self.calls.append("stop")
        return {"stopping": True}

    def process_now(self) -> dict:
        self.calls.append("process_now")
        return {"accepted": True}

    def update_settings(self, settings: AppSettings) -> AppSettings:
        self.calls.append("update_settings")
        if self.store is not None:
            self.store.save(settings)
        return settings


@pytest.fixture(scope="module")
def window_env(tmp_path_factory):
    store = SettingsStore(tmp_path_factory.mktemp("ui") / "settings.json")
    bridge = FakeBridge(None)
    bridge.store = store
    try:
        window = CommPantherWindow(settings_store=store, service_bridge=bridge)
    except tk.TclError as exc:  # pragma: no cover - зависит от среды
        pytest.skip(f"нет графической среды: {exc}")
    window.update_idletasks()
    yield window, bridge, store

    try:
        window.view.shutdown()
        window.destroy()
    except tk.TclError:  # pragma: no cover
        pass


def reset_env(window_env, payload: dict | None = None):
    """Вернуть окно в исходное состояние перед конкретным тестом."""

    window, bridge, store = window_env
    store.save(AppSettings())
    bridge.payload = payload
    bridge.calls.clear()
    window.view.presenter.initialize()
    return window, bridge, store


def test_window_opens_with_stopped_service(window_env):
    window, _, _ = reset_env(window_env, payload=None)

    assert window.title() == "CommPanther"
    assert window.view.status_label.cget("text") == STATUS_STOPPED
    assert window.view.start_button.cget("state") == "normal"
    assert window.view.stop_button.cget("state") == "disabled"
    assert window.view.process_button.cget("state") == "disabled"


def test_window_shows_running_service(window_env):
    window, _, _ = reset_env(window_env, payload={"state": STATE_IDLE})

    assert window.view.status_label.cget("text") == STATUS_RUNNING
    assert window.view.stop_button.cget("state") == "normal"
    assert window.view.process_button.cget("state") == "normal"


def test_window_shows_needs_auth(window_env):
    window, _, _ = reset_env(
        window_env, payload={"state": STATE_IDLE, "needs_auth": True}
    )

    assert window.view.status_label.cget("text") == LABEL_NEEDS_AUTH
    assert window.view.process_button.cget("state") == "disabled"


def test_window_shows_error(window_env):
    window, _, _ = reset_env(
        window_env, payload={"state": STATE_ERROR, "last_error": "сбой сервиса"}
    )

    assert window.view.status_label.cget("text") == "Ошибка"


def test_window_saves_settings_to_file(window_env):
    window, bridge, store = reset_env(window_env, payload=None)

    window.view.interval_entry.delete(0, "end")
    window.view.interval_entry.insert(0, "45")
    window.view.reminders_var.set("0")
    window.view.calendar_var.set(True)
    window.view._on_save()

    assert "update_settings" in bridge.calls
    saved = store.load()
    assert saved.check_interval_minutes == 45
    assert saved.reminders_count == 0
    assert saved.calendar_enabled is True


def test_window_shows_field_error(window_env):
    window, bridge, _ = reset_env(window_env, payload=None)

    window.view.interval_entry.delete(0, "end")
    window.view.interval_entry.insert(0, "0")
    window.view._on_save()

    assert "update_settings" not in bridge.calls
    assert window.view.interval_error_label.cget("text") != ""


def test_closing_window_does_not_stop_service(window_env, monkeypatch):
    window, bridge, _ = reset_env(window_env, payload={"state": STATE_IDLE})
    monkeypatch.setattr(window, "destroy", lambda: None)

    window._on_close()

    assert "stop" not in bridge.calls
