"""IPC-мост: мёртвый сервис, запуск и синхронизация настроек."""

from __future__ import annotations

import pytest

import commpanther.ui.service_bridge as bridge_module
from commpanther.config import AppSettings, SettingsStore
from commpanther.errors import AppError
from commpanther.ui.service_bridge import ServiceBridge


class FakeClient:
    def __init__(self, result=None, error=None):
        self.result = result
        self.error = error
        self.calls = []

    def call(self, method, params=None, timeout=10):
        self.calls.append((method, params, timeout))
        if self.error is not None:
            raise self.error
        return self.result


def test_status_returns_none_when_service_not_running():
    for code in ("SERVICE_NOT_RUNNING", "IPC_CONNECTION_FAILED", "IPC_TIMEOUT"):
        client = FakeClient(error=AppError(code, "нет сервиса"))
        bridge = ServiceBridge(client_factory=lambda: client)
        assert bridge.status() is None


def test_status_propagates_other_errors():
    client = FakeClient(error=AppError("IPC_UNAUTHORIZED", "нет доступа"))
    bridge = ServiceBridge(client_factory=lambda: client)
    with pytest.raises(AppError):
        bridge.status()


def test_status_returns_payload():
    payload = {"state": "idle", "processed_count": 2}
    bridge = ServiceBridge(client_factory=lambda: FakeClient(result=payload))
    assert bridge.status() == payload


def test_start_does_not_launch_second_instance(monkeypatch):
    launches = []
    monkeypatch.setattr("commpanther.ui.service_bridge.is_service_alive", lambda lock: True)
    monkeypatch.setattr("commpanther.ui.service_bridge.read_lock", lambda: {"pid": 1})
    monkeypatch.setattr(
        "commpanther.ui.service_bridge.launch_service_process",
        lambda: launches.append(1),
    )

    client = FakeClient(result={"state": "idle"})
    bridge = ServiceBridge(client_factory=lambda: client)

    assert bridge.start() == {"state": "idle"}
    assert launches == []


def test_start_launches_when_not_running(monkeypatch):
    launches = []
    alive = [False, True]
    monkeypatch.setattr(
        "commpanther.ui.service_bridge.is_service_alive",
        lambda lock: alive.pop(0) if alive else True,
    )
    monkeypatch.setattr("commpanther.ui.service_bridge.read_lock", lambda: None)
    monkeypatch.setattr(
        "commpanther.ui.service_bridge.launch_service_process",
        lambda: launches.append(1),
    )
    monkeypatch.setattr(bridge_module.time, "sleep", lambda *_: None)

    client = FakeClient(result={"state": "idle"})
    bridge = ServiceBridge(client_factory=lambda: client)

    assert bridge.start() == {"state": "idle"}
    assert launches == [1]


def test_start_reports_launch_failure(monkeypatch):
    def broken_launch():
        raise OSError("cannot spawn")

    monkeypatch.setattr("commpanther.ui.service_bridge.is_service_alive", lambda lock: False)
    monkeypatch.setattr("commpanther.ui.service_bridge.read_lock", lambda: None)
    monkeypatch.setattr("commpanther.ui.service_bridge.launch_service_process", broken_launch)

    bridge = ServiceBridge(client_factory=lambda: FakeClient(result={}))
    with pytest.raises(AppError) as exc:
        bridge.start()
    assert exc.value.code == "SERVICE_START_FAILED"
    assert exc.value.retryable is True


def test_start_raises_when_service_never_answers(monkeypatch):
    monkeypatch.setattr("commpanther.ui.service_bridge.is_service_alive", lambda lock: False)
    monkeypatch.setattr("commpanther.ui.service_bridge.read_lock", lambda: None)
    monkeypatch.setattr("commpanther.ui.service_bridge.launch_service_process", lambda: None)
    monkeypatch.setattr(bridge_module.time, "sleep", lambda *_: None)

    bridge = ServiceBridge(client_factory=lambda: FakeClient(result={}))
    with pytest.raises(AppError) as exc:
        bridge.start()
    assert exc.value.code == "SERVICE_START_TIMEOUT"


def test_stop_and_process_now_use_ipc():
    client = FakeClient(result={"ok": True})
    bridge = ServiceBridge(client_factory=lambda: client)

    bridge.stop()
    bridge.process_now()

    assert [call[0] for call in client.calls] == ["stop", "process_now"]


def test_update_settings_writes_file_when_service_dead(tmp_path, monkeypatch):
    path = tmp_path / "settings.json"
    monkeypatch.setattr("commpanther.ui.service_bridge.SettingsStore", lambda: SettingsStore(path))
    monkeypatch.setattr("commpanther.ui.service_bridge.is_service_alive", lambda lock: False)

    client = FakeClient()
    bridge = ServiceBridge(client_factory=lambda: client)
    settings = AppSettings(
        check_interval_minutes=25,
        calendar_enabled=True,
        reminders_count=4,
    )

    assert bridge.update_settings(settings) == settings
    assert path.exists()
    assert SettingsStore(path).load() == settings
    assert client.calls == []


def test_update_settings_sends_ipc_when_service_alive(tmp_path, monkeypatch):
    path = tmp_path / "settings.json"
    monkeypatch.setattr("commpanther.ui.service_bridge.SettingsStore", lambda: SettingsStore(path))
    monkeypatch.setattr("commpanther.ui.service_bridge.is_service_alive", lambda lock: True)

    client = FakeClient(result={"updated": True})
    bridge = ServiceBridge(client_factory=lambda: client)
    settings = AppSettings(
        check_interval_minutes=40,
        calendar_enabled=False,
        reminders_count=0,
    )

    bridge.update_settings(settings)

    method, params, _ = client.calls[-1]
    assert method == "update_settings"
    assert params == {
        "interval_minutes": 40,
        "calendar_enabled": False,
        "reminders_count": 0,
    }


def test_update_settings_reports_write_error(tmp_path, monkeypatch):
    class BrokenStore:
        def save(self, settings):
            raise OSError("disk full")

    monkeypatch.setattr("commpanther.ui.service_bridge.SettingsStore", lambda: BrokenStore())
    monkeypatch.setattr("commpanther.ui.service_bridge.is_service_alive", lambda lock: False)

    bridge = ServiceBridge(client_factory=lambda: FakeClient())
    with pytest.raises(Exception) as exc:
        bridge.update_settings(AppSettings())
    assert "Настройки" in str(exc.value) or "сохранить" in str(exc.value).lower()


def test_wait_finished_returns_when_not_processing(monkeypatch):
    bridge = ServiceBridge(client_factory=lambda: FakeClient())
    statuses = iter([{"state": "processing"}, {"state": "idle"}])
    monkeypatch.setattr(bridge, "status", lambda: next(statuses))
    monkeypatch.setattr(bridge_module.time, "sleep", lambda *_: None)

    assert bridge.wait_finished(timeout=5) == {"state": "idle"}
