import os
import threading


from commpanther import __version__
from commpanther.constants import (
    METHOD_GET_STATUS, METHOD_PING, METHOD_PROCESS_NOW,
    METHOD_START, METHOD_STOP, METHOD_UPDATE_SETTINGS,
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
            value = int(params["interval_minutes"])
            if value < 1:
                raise AppError("SETTINGS_INVALID", "Интервал должен быть не меньше 1 минуты.")
            self.status.interval_minutes = value

        if "calendar_enabled" in params:
            self.status.calendar_enabled = bool(params["calendar_enabled"])

        if "reminders_count" in params:
            value = int(params["reminders_count"])
            if not 1 <= value <= 5:
                raise AppError("SETTINGS_INVALID", "Напоминаний должно быть от 1 до 5.")
            self.status.reminders_count = value