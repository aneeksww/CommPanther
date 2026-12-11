"""Unit-тесты презентера без Tkinter.

Проверяется тот же сценарий, что и в GUI-тестах, но представление —
обычный объект. Это доказывает, что логика окна отделена от виджетов.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from commpanther.config import (
    DEFAULT_SETTINGS,
    FIELD_INTERVAL,
    SettingsStore,
)
from commpanther.constants import (
    ERR_SETTINGS_LOADED_DEFAULTS,
    ERR_SETTINGS_SAVED,
    HINT_START_SERVICE_FIRST,
    INFO_PROCESSED,
    INFO_PROCESSING,
    INFO_SERVICE_STARTED,
    INFO_SERVICE_STOPPED,
    INFO_SETTINGS_RESET,
)
from core.service_controller import ServiceController
from core.settings_service import SettingsForm, SettingsService
from models.email import EmailMessage
from models.processing import (
    ProcessingOutcome,
    ProcessingRecord,
    ProcessingReport,
    ProcessingStage,
)
from models.service import ServiceState
from ui.presenter import MainWindowPresenter

NOW = datetime(2026, 12, 5, 10, 0, tzinfo=timezone.utc)


class FixedClock:
    def now(self) -> datetime:
        return NOW


def _processed_report() -> ProcessingReport:
    return ProcessingReport(
        records=(
            ProcessingRecord(
                email=EmailMessage(
                    message_id="demo",
                    subject="Письмо",
                    sender="a@example.com",
                ),
                outcome=ProcessingOutcome.PROCESSED,
                stage=ProcessingStage.CALENDAR_SAVED,
                message="Событие создано.",
                processed_at=NOW,
            ),
        ),
        started_at=NOW,
        finished_at=NOW,
    )


class FakeProcessor:
    def __init__(self, report: ProcessingReport | None = None) -> None:
        self.report = report or _processed_report()
        self.calls = 0

    def process_batch(self, limit: int | None = None) -> ProcessingReport:
        self.calls += 1
        return self.report


class FakeView:
    def __init__(self, form: SettingsForm | None = None) -> None:
        self.form = form or SettingsForm(
            interval=str(DEFAULT_SETTINGS.check_interval_minutes),
            reminders=str(DEFAULT_SETTINGS.reminders_count),
            calendar_enabled=DEFAULT_SETTINGS.calendar_enabled,
        )
        self.settings = None
        self.statuses = []
        self.messages: list[tuple[str, str]] = []
        self.field_errors: list[dict[str, str]] = []
        self.cleared = 0

    def render_status(self, status) -> None:
        self.statuses.append(status)

    def render_settings(self, settings) -> None:
        self.settings = settings

    def render_message(self, text: str, kind: str = "info") -> None:
        self.messages.append((text, kind))

    def render_field_errors(self, errors) -> None:
        self.field_errors.append(dict(errors))

    def clear_field_errors(self) -> None:
        self.cleared += 1

    def read_settings_form(self) -> SettingsForm:
        return self.form


def _presenter(
    tmp_path: Path,
    view: FakeView | None = None,
    processor: FakeProcessor | None = None,
):
    view = view or FakeView()
    settings = SettingsService(SettingsStore(tmp_path / "settings.json"))
    service = ServiceController(processor or FakeProcessor(), clock=FixedClock())
    presenter = MainWindowPresenter(view, settings, service)
    return presenter, view, settings, service


class TestInitialization:
    def test_initialize_renders_settings_and_status(self, tmp_path: Path) -> None:
        presenter, view, _, _ = _presenter(tmp_path)

        presenter.initialize()

        assert view.settings == DEFAULT_SETTINGS
        assert len(view.statuses) == 1
        assert view.statuses[0].state is ServiceState.STOPPED

    def test_corrupted_file_falls_back_to_defaults(self, tmp_path: Path) -> None:
        store = SettingsStore(tmp_path / "settings.json")
        store.path.parent.mkdir(parents=True, exist_ok=True)
        store.path.write_text("{broken", encoding="utf-8")
        view = FakeView()

        presenter, _, _, _ = _presenter(tmp_path, view=view)
        presenter.initialize()

        assert view.settings == DEFAULT_SETTINGS
        text, kind = view.messages[-1]
        assert ERR_SETTINGS_LOADED_DEFAULTS in text
        assert kind == "error"


class TestServiceActions:
    def test_start_and_stop(self, tmp_path: Path) -> None:
        presenter, view, _, _ = _presenter(tmp_path)
        presenter.initialize()

        presenter.start_service()
        assert view.statuses[-1].state is ServiceState.RUNNING
        assert view.messages[-1] == (INFO_SERVICE_STARTED, "info")

        presenter.stop_service()
        assert view.statuses[-1].state is ServiceState.STOPPED
        assert view.messages[-1] == (INFO_SERVICE_STOPPED, "info")

    def test_begin_processing_requires_running(self, tmp_path: Path) -> None:
        presenter, view, _, _ = _presenter(tmp_path)
        presenter.initialize()

        assert presenter.begin_processing() is False
        assert view.messages[-1] == (HINT_START_SERVICE_FIRST, "info")

    def test_processing_and_finish(self, tmp_path: Path) -> None:
        processor = FakeProcessor()
        presenter, view, _, _ = _presenter(
            tmp_path, processor=processor
        )
        presenter.initialize()
        presenter.start_service()

        assert presenter.begin_processing() is True
        assert view.statuses[-1].state is ServiceState.PROCESSING
        assert view.messages[-1] == (INFO_PROCESSING, "info")

        presenter.finish_processing()
        assert view.statuses[-1].state is ServiceState.RUNNING
        assert view.statuses[-1].last_processed_at == NOW
        assert view.messages[-1] == (INFO_PROCESSED, "success")
        assert processor.calls == 1


class TestSettingsActions:
    def test_save_valid_form(self, tmp_path: Path) -> None:
        view = FakeView(
            SettingsForm(interval="30", reminders="4", calendar_enabled=False)
        )
        presenter, _, settings, _ = _presenter(tmp_path, view=view)
        presenter.initialize()

        presenter.save_settings()

        saved = SettingsStore(settings.store.path).load()
        assert saved.check_interval_minutes == 30
        assert saved.calendar_enabled is False
        assert saved.reminders_count == 4
        assert view.messages[-1] == (ERR_SETTINGS_SAVED, "success")
        assert view.cleared == 1

    def test_save_invalid_form_shows_field_errors(self, tmp_path: Path) -> None:
        view = FakeView(
            SettingsForm(interval="0", reminders="9", calendar_enabled=True)
        )
        presenter, _, settings, _ = _presenter(tmp_path, view=view)
        presenter.initialize()

        presenter.save_settings()

        assert settings.store.path.exists() is False
        assert FIELD_INTERVAL in view.field_errors[-1]
        assert view.messages[-1][1] == "error"

    def test_reset_shows_defaults_without_writing(self, tmp_path: Path) -> None:
        view = FakeView(
            SettingsForm(interval="42", reminders="5", calendar_enabled=False)
        )
        presenter, _, settings, _ = _presenter(tmp_path, view=view)
        presenter.initialize()
        presenter.save_settings()

        presenter.reset_settings()

        assert view.settings == DEFAULT_SETTINGS
        assert view.messages[-1] == (INFO_SETTINGS_RESET, "info")
        assert SettingsStore(settings.store.path).load().check_interval_minutes == 42

    def test_validate_interval(self, tmp_path: Path) -> None:
        view = FakeView(
            SettingsForm(interval="abc", reminders="2", calendar_enabled=True)
        )
        presenter, _, _, _ = _presenter(tmp_path, view=view)
        presenter.initialize()

        presenter.validate_interval()
        assert FIELD_INTERVAL in view.field_errors[-1]

        view.form = SettingsForm(
            interval="15", reminders="2", calendar_enabled=True
        )
        presenter.validate_interval()
        assert view.field_errors[-1] == {}
