"""Презентер окна на фейковом мосте, без Tkinter."""

from __future__ import annotations

from commpanther.config import AppSettings, SettingsStore
from commpanther.constants import (
    ERR_PROCESSING_FAILED,
    ERR_SETTINGS_SAVED,
    HINT_START_SERVICE_FIRST,
    INFO_SERVICE_STARTED,
    INFO_SERVICE_STOPPED,
    LABEL_NEEDS_AUTH,
    STATE_ERROR,
    STATE_IDLE,
    STATE_PROCESSING,
    STATE_STOPPED,
    STATUS_ERROR,
    STATUS_PROCESSING,
    STATUS_RUNNING,
    STATUS_STOPPED,
)
from commpanther.ui.presenter import MainWindowPresenter, build_status_view
from commpanther.ui.service_bridge import ServiceBridge
from commpanther.ui.settings_service import SettingsForm, SettingsService


class FakeView:
    def __init__(self, form=None):
        self.form = form or SettingsForm("15", "2", False)
        self.settings = None
        self.statuses = []
        self.messages = []
        self.field_errors = []
        self.cleared = 0

    def render_status(self, status):
        self.statuses.append(status)

    def render_settings(self, settings):
        self.settings = settings

    def render_message(self, text, kind="info"):
        self.messages.append((text, kind))

    def render_field_errors(self, errors):
        self.field_errors.append(dict(errors))

    def clear_field_errors(self):
        self.cleared += 1
        self.field_errors.append({})

    def read_settings_form(self):
        return self.form


class FakeBridge(ServiceBridge):
    def __init__(self, payload: dict | None = None) -> None:
        super().__init__()
        self.payload: dict | None = payload
        self.calls: list[str] = []
        self.updated: AppSettings | None = None

    def status(self) -> dict | None:
        return self.payload

    def start(self) -> dict:
        self.calls.append("start")
        payload = {"state": STATE_IDLE, "processed_count": 0}
        self.payload = payload
        return payload

    def stop(self) -> dict:
        self.calls.append("stop")
        payload = {"state": STATE_STOPPED}
        self.payload = payload
        return payload

    def process_now(self) -> dict:
        self.calls.append("process_now")
        return {"accepted": True}

    def update_settings(self, settings: AppSettings) -> AppSettings:
        self.calls.append("update_settings")
        self.updated = settings
        return settings


def make_presenter(tmp_path, payload=None, form=None):
    view = FakeView(form=form)
    settings = SettingsService(SettingsStore(tmp_path / "settings.json"))
    bridge = FakeBridge(payload)
    return MainWindowPresenter(view, settings, bridge), view, bridge, settings


# ---------------------------------------------------------------------------
# Маппинг состояний
# ---------------------------------------------------------------------------
def test_none_payload_is_stopped():
    view = build_status_view(None)
    assert view.state == STATE_STOPPED
    assert view.label == STATUS_STOPPED
    assert view.can_start is True
    assert view.can_stop is False
    assert view.can_process is False


def test_idle_state_buttons():
    view = build_status_view({"state": STATE_IDLE})
    assert view.label == STATUS_RUNNING
    assert view.can_start is False
    assert view.can_stop is True
    assert view.can_process is True


def test_processing_state_buttons():
    view = build_status_view({"state": STATE_PROCESSING})
    assert view.label == STATUS_PROCESSING
    assert view.can_start is False
    assert view.can_stop is True
    assert view.can_process is False


def test_error_state_buttons_and_message():
    view = build_status_view({"state": STATE_ERROR, "last_error": "boom"})
    assert view.label == STATUS_ERROR
    assert view.error == "boom"
    assert view.can_start is True


def test_needs_auth_disables_processing():
    view = build_status_view({"state": STATE_IDLE, "needs_auth": True})
    assert view.label == LABEL_NEEDS_AUTH
    assert view.can_process is False


def test_last_processed_text():
    view = build_status_view(
        {
            "state": STATE_IDLE,
            "last_run_at": "2026-12-11T10:00:00+00:00",
            "processed_count": 4,
        }
    )
    assert "11.12.2026" in view.last_processed_text
    assert "4" in view.last_processed_text


def test_last_processed_text_ignores_malformed_count():
    view = build_status_view(
        {
            "state": STATE_IDLE,
            "last_run_at": "2026-12-11T10:00:00+00:00",
            "processed_count": "not-a-number",
        }
    )
    assert view.processed_count == 0
    assert "11.12.2026" in view.last_processed_text


def test_invalid_timestamp_is_shown_as_is():
    view = build_status_view({"state": STATE_IDLE, "last_run_at": "вчера"})
    assert view.last_processed_text == "вчера"


# ---------------------------------------------------------------------------
# Инициализация и сервис
# ---------------------------------------------------------------------------
def test_initialize_renders_settings_and_stopped_status(tmp_path):
    presenter, view, _, _ = make_presenter(tmp_path, payload=None)
    presenter.initialize()

    assert view.settings is not None
    assert view.statuses[-1].state == STATE_STOPPED


def test_start_service_calls_bridge(tmp_path):
    presenter, view, bridge, _ = make_presenter(tmp_path, payload=None)
    presenter.initialize()

    presenter.start_service()

    assert "start" in bridge.calls
    assert view.statuses[-1].state == STATE_IDLE
    assert view.messages[-1] == (INFO_SERVICE_STARTED, "info")


def test_stop_service_calls_bridge(tmp_path):
    presenter, view, bridge, _ = make_presenter(
        tmp_path, payload={"state": STATE_IDLE}
    )
    presenter.initialize()

    presenter.stop_service()

    assert "stop" in bridge.calls
    assert view.statuses[-1].state == STATE_STOPPED
    assert view.messages[-1] == (INFO_SERVICE_STOPPED, "info")


def test_process_now_disabled_when_stopped(tmp_path):
    presenter, view, bridge, _ = make_presenter(tmp_path, payload=None)
    presenter.initialize()

    assert presenter.process_now() is False
    assert "process_now" not in bridge.calls
    assert view.messages[-1] == (HINT_START_SERVICE_FIRST, "info")


def test_process_now_starts_and_tick_reports_result(tmp_path):
    presenter, view, bridge, _ = make_presenter(
        tmp_path, payload={"state": STATE_IDLE}
    )
    presenter.initialize()

    assert presenter.process_now() is True
    assert "process_now" in bridge.calls
    assert view.statuses[-1].state == STATE_PROCESSING

    bridge.payload = {
        "state": STATE_IDLE,
        "processed_count": 3,
        "last_run_at": "2026-12-11T10:00:00+00:00",
    }
    presenter.tick()

    assert view.statuses[-1].state == STATE_IDLE
    assert "Обработка завершена" in view.messages[-1][0]


def test_tick_reports_processing_error(tmp_path):
    presenter, view, bridge, _ = make_presenter(
        tmp_path, payload={"state": STATE_IDLE}
    )
    presenter.initialize()
    presenter.process_now()

    bridge.payload = {"state": STATE_ERROR, "last_error": "сбой"}
    presenter.tick()

    assert view.messages[-1] == ("сбой", "error")


def test_error_status_is_shown_once(tmp_path):
    presenter, view, _, _ = make_presenter(
        tmp_path, payload={"state": STATE_ERROR, "last_error": "boom"}
    )
    presenter.initialize()
    presenter.tick()

    error_messages = [m for m in view.messages if m == ("boom", "error")]
    assert len(error_messages) == 1


# ---------------------------------------------------------------------------
# Настройки
# ---------------------------------------------------------------------------
def test_save_settings_valid_calls_bridge(tmp_path):
    form = SettingsForm(interval="30", reminders="5", calendar_enabled=True)
    presenter, view, bridge, _ = make_presenter(tmp_path, payload=None, form=form)
    presenter.initialize()

    presenter.save_settings()

    assert bridge.updated is not None
    assert bridge.updated.check_interval_minutes == 30
    assert bridge.updated.reminders_count == 5
    assert bridge.updated.calendar_enabled is True
    assert view.messages[-1] == (ERR_SETTINGS_SAVED, "success")


def test_save_settings_invalid_shows_field_errors(tmp_path):
    form = SettingsForm(interval="0", reminders="6", calendar_enabled=False)
    presenter, view, bridge, _ = make_presenter(tmp_path, payload=None, form=form)
    presenter.initialize()

    presenter.save_settings()

    assert bridge.updated is None
    assert "check_interval_minutes" in view.field_errors[-1]
    assert "reminders_count" in view.field_errors[-1]


def test_validate_interval_reports_error(tmp_path):
    form = SettingsForm(interval="abc", reminders="2", calendar_enabled=False)
    presenter, view, _, _ = make_presenter(tmp_path, payload=None, form=form)

    presenter.validate_interval()

    assert "check_interval_minutes" in view.field_errors[-1]


def test_reset_settings_shows_defaults(tmp_path):
    presenter, view, _, _ = make_presenter(tmp_path, payload=None)
    presenter.initialize()

    presenter.reset_settings()

    assert view.settings.check_interval_minutes == 15
    assert view.settings.reminders_count == 2


def test_processing_error_without_text_uses_fallback(tmp_path):
    presenter, view, bridge, _ = make_presenter(
        tmp_path, payload={"state": STATE_IDLE}
    )
    presenter.initialize()
    presenter.process_now()

    bridge.payload = {"state": STATE_ERROR, "last_error": None}
    presenter.tick()

    assert view.messages[-1] == (ERR_PROCESSING_FAILED, "error")
