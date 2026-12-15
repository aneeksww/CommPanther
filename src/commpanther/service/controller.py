import os
import threading


from commpanther import __version__
from commpanther.constants import (
    MAX_CHECK_INTERVAL_MINUTES,
    MAX_REMINDERS_COUNT,
    METHOD_GET_STATUS,
    METHOD_PING,
    METHOD_PROCESS_NOW,
    METHOD_START,
    METHOD_STOP,
    METHOD_UPDATE_SETTINGS,
    MIN_CHECK_INTERVAL_MINUTES,
    MIN_REMINDERS_COUNT,
)
from commpanther.config import AppSettings, SettingsStore
from commpanther.errors import AppError
from commpanther.models.status import ServiceStatus


class Controller:
    def __init__(self):
        self.lock = threading.Lock()
        self.status = ServiceStatus()
        self.stop_event = threading.Event()
        self.process_event = threading.Event()
        self.auto_enabled = True

        self.settings_store = SettingsStore()
        try:
            saved = self.settings_store.load()
        except (ValueError, OSError):
            saved = AppSettings()
        self.status.interval_minutes = saved.check_interval_minutes
        self.status.calendar_enabled = saved.calendar_enabled
        self.status.reminders_count = saved.reminders_count

    def handle(self, method, params):
        if method == METHOD_PING:
            return {"pong": True, "pid": os.getpid(), "version": __version__}

        if method == METHOD_GET_STATUS:
            with self.lock:
                return self.status.to_dict()

        if method == METHOD_START:
            with self.lock:
                self.auto_enabled = True
            return {"started": True}

        if method == METHOD_STOP:
            self.stop_event.set()
            return {"stopping": True}

        if method == METHOD_PROCESS_NOW:
            self.process_event.set()
            return {"accepted": True}

        if method == METHOD_UPDATE_SETTINGS:
            with self.lock:
                self._update_settings(params)
            return {"updated": True}

        raise AppError(
            code="IPC_UNKNOWN_METHOD",
            user_message="Неизвестная команда.",
            details={"method": method},
        )

    def _update_settings(self, params):
        if "interval_minutes" in params:
            try:
                value = int(params["interval_minutes"])
            except (TypeError, ValueError) as exc:
                raise AppError(
                    "SETTINGS_INVALID",
                    "Интервал должен быть целым числом минут.",
                ) from exc
            if not MIN_CHECK_INTERVAL_MINUTES <= value <= MAX_CHECK_INTERVAL_MINUTES:
                raise AppError(
                    "SETTINGS_INVALID",
                    f"Интервал должен быть от {MIN_CHECK_INTERVAL_MINUTES} "
                    f"до {MAX_CHECK_INTERVAL_MINUTES} минут.",
                )
            self.status.interval_minutes = value

        if "calendar_enabled" in params:
            self.status.calendar_enabled = bool(params["calendar_enabled"])

        if "reminders_count" in params:
            try:
                value = int(params["reminders_count"])
            except (TypeError, ValueError) as exc:
                raise AppError(
                    "SETTINGS_INVALID",
                    "Количество напоминаний должно быть целым числом.",
                ) from exc
            if not MIN_REMINDERS_COUNT <= value <= MAX_REMINDERS_COUNT:
                raise AppError(
                    "SETTINGS_INVALID",
                    f"Напоминаний должно быть от {MIN_REMINDERS_COUNT} "
                    f"до {MAX_REMINDERS_COUNT}.",
                )
            self.status.reminders_count = value