"""Мост между презентером и реальным фоновым сервисом.

Заменяет прежний in-process ``ServiceController`` теми же сценариями,
но поверх локального TCP-IPC и detached-запуска:

* ``status`` — статус сервиса или ``None``, если сервис не запущен;
* ``start`` — запуск отдельного процесса и ожидание готовности;
* ``stop`` / ``process_now`` — команды IPC;
* ``update_settings`` — файл настроек всегда, IPC — только если жив.

Ключи намеренно разные: в файле ``check_interval_minutes``, в IPC —
``interval_minutes``. Мост переводит их сам.
"""

from __future__ import annotations

import time

from commpanther.config import AppSettings, SettingsStore
from commpanther.constants import ERR_SETTINGS_WRITE
from commpanther.errors import AppError, ConfigError
from commpanther.launcher import launch_service_process
from commpanther.service.ipc_server import is_service_alive, read_lock
from commpanther.ui.ipc_client import IPCClient

_SERVICE_GONE_CODES = {
    "SERVICE_NOT_RUNNING",
    "IPC_CONNECTION_FAILED",
    "IPC_TIMEOUT",
}


class ServiceBridge:
    """Сценарии управления сервисом для UI."""

    def __init__(self, client_factory=IPCClient) -> None:
        # ``client_factory`` удобно подменять в unit-тестах без сети.
        self._client_factory = client_factory

    def status(self) -> dict | None:
        """Вернуть статус сервиса или ``None``, если он не запущен."""

        try:
            return self._client_factory().call("get_status", timeout=3)
        except AppError as exc:
            if exc.code in _SERVICE_GONE_CODES:
                return None
            raise

    @staticmethod
    def is_running() -> bool:
        return is_service_alive(read_lock())

    def start(self) -> dict | None:
        """Запустить сервис, если он ещё не работает, и дождаться ответа."""

        if self.is_running():
            return self.status()

        try:
            launch_service_process()
        except OSError as exc:
            raise AppError(
                "SERVICE_START_FAILED",
                "Не удалось запустить фоновый сервис.",
                True,
            ) from exc

        for _ in range(20):
            time.sleep(0.5)
            if self.is_running():
                return self.status()
        raise AppError(
            "SERVICE_START_TIMEOUT",
            "Сервис не запустился за 10 секунд.",
            True,
        )

    def stop(self) -> dict:
        return self._client_factory().call("stop")

    def process_now(self) -> dict:
        return self._client_factory().call("process_now")

    def wait_finished(self, timeout: int = 180) -> dict | None:
        """Дождаться окончания обработки (для CLI, не для Tk-потока)."""

        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            status = self.status()
            if status is None or status.get("state") != "processing":
                return status
            time.sleep(1)
        return self.status()

    def update_settings(self, settings: AppSettings) -> AppSettings:
        """Сохранить настройки в файл и синхронизировать живой сервис."""

        try:
            SettingsStore().save(settings)
        except (OSError, ValueError) as exc:
            raise ConfigError(str(exc), user_message=ERR_SETTINGS_WRITE) from exc

        if self.is_running():
            self._client_factory().call(
                "update_settings",
                {
                    "interval_minutes": settings.check_interval_minutes,
                    "calendar_enabled": settings.calendar_enabled,
                    "reminders_count": settings.reminders_count,
                },
            )
        return settings


__all__ = ["ServiceBridge"]
