"""Презентер главного окна (MVP) поверх IPC-моста.

Презентер связывает пассивное представление (виджеты) с реальным
фоновым сервисом через :class:`commpanther.ui.service_bridge.ServiceBridge`.
Вся логика «что делать при нажатии» находится здесь, а
``MainWindowView`` только рисует переданные данные.

Состояние сервиса приходит словарём из ``get_status``; здесь же оно
переводится в :class:`ServiceStatusView` по таблице состояний ТЗ.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Protocol

from commpanther.config import AppSettings
from commpanther.constants import (
    ERR_PROCESSING_FAILED,
    ERR_SETTINGS_LOADED_DEFAULTS,
    ERR_SETTINGS_SAVED,
    HINT_START_SERVICE_FIRST,
    INFO_PROCESSED,
    INFO_PROCESSING,
    INFO_SERVICE_STARTED,
    INFO_SERVICE_STOPPED,
    INFO_SETTINGS_RESET,
    LABEL_NEEDS_AUTH,
    LABEL_NEVER,
    STATE_ERROR,
    STATE_IDLE,
    STATE_PROCESSING,
    STATE_STARTING,
    STATE_STOPPED,
    STATE_STOPPING,
    STATUS_ERROR,
    STATUS_PROCESSING,
    STATUS_RUNNING,
    STATUS_STARTING,
    STATUS_STOPPED,
    STATUS_STOPPING,
)
from commpanther.errors import AppError, ConfigError, ConfigValidationError
from commpanther.ui.service_bridge import ServiceBridge
from commpanther.ui.settings_service import SettingsForm, SettingsService

logger = logging.getLogger(__name__)

_STATE_LABELS = {
    STATE_STOPPED: STATUS_STOPPED,
    STATE_STARTING: STATUS_STARTING,
    STATE_IDLE: STATUS_RUNNING,
    STATE_PROCESSING: STATUS_PROCESSING,
    STATE_STOPPING: STATUS_STOPPING,
    STATE_ERROR: STATUS_ERROR,
}


@dataclass(frozen=True, slots=True)
class ServiceStatusView:
    """Готовое к отрисовке состояние сервиса."""

    state: str = STATE_STOPPED
    label: str = STATUS_STOPPED
    can_start: bool = True
    can_stop: bool = False
    can_process: bool = False
    last_processed_text: str = LABEL_NEVER
    processed_count: int = 0
    last_run_at: str = ""
    error: str | None = None
    needs_auth: bool = False


def _format_timestamp(value: str) -> str:
    try:
        moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if moment.tzinfo is not None:
            moment = moment.astimezone()
        return moment.strftime("%d.%m.%Y %H:%M")
    except (TypeError, ValueError):
        return value


def _to_int(value) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def _format_last_processed(payload: Mapping) -> str:
    last_run = str(payload.get("last_run_at") or "").strip()
    if not last_run:
        return LABEL_NEVER

    text = _format_timestamp(last_run)
    count = _to_int(payload.get("processed_count"))
    if count:
        return f"{text} · обработано писем: {count}"
    return text


def build_status_view(payload: Mapping | None) -> ServiceStatusView:
    """Перевести словарь ``get_status`` в состояние для представления."""

    if not payload:
        return ServiceStatusView()

    raw_state = str(payload.get("state") or STATE_STOPPED)
    state = raw_state if raw_state in _STATE_LABELS else STATE_STOPPED
    needs_auth = bool(payload.get("needs_auth"))
    raw_error = payload.get("last_error")
    error = str(raw_error) if raw_error else None

    label = LABEL_NEEDS_AUTH if needs_auth else _STATE_LABELS[state]

    return ServiceStatusView(
        state=state,
        label=label,
        can_start=state in {STATE_STOPPED, STATE_ERROR},
        can_stop=state in {STATE_IDLE, STATE_PROCESSING},
        can_process=state == STATE_IDLE and not needs_auth,
        last_processed_text=_format_last_processed(payload),
        processed_count=_to_int(payload.get("processed_count")),
        last_run_at=str(payload.get("last_run_at") or ""),
        error=error,
        needs_auth=needs_auth,
    )


class MainWindowViewProtocol(Protocol):
    """Интерфейс представления, которое использует презентер."""

    def render_status(self, status: ServiceStatusView) -> None:
        """Показать состояние сервиса и доступность кнопок."""

    def render_settings(self, settings: AppSettings) -> None:
        """Заполнить форму настроек."""

    def render_message(self, text: str, kind: str = "info") -> None:
        """Показать сообщение пользователю."""

    def render_field_errors(self, errors: Mapping[str, str]) -> None:
        """Подсветить ошибки конкретных полей."""

    def clear_field_errors(self) -> None:
        """Убрать подсветку ошибок."""

    def read_settings_form(self) -> SettingsForm:
        """Прочитать сырые значения формы."""


class MainWindowPresenter:
    """Сценарии главного окна поверх IPC-моста и сервиса настроек."""

    def __init__(
        self,
        view: MainWindowViewProtocol,
        settings: SettingsService,
        bridge: ServiceBridge,
    ) -> None:
        self._view = view
        self._settings = settings
        self._bridge = bridge
        self._processing = False
        self._last_error: str | None = None
        self._needs_auth_shown = False

    # ------------------------------------------------------------------
    # Инициализация и периодическое обновление
    # ------------------------------------------------------------------
    def initialize(self) -> None:
        try:
            settings = self._settings.load()
        except ConfigError as exc:
            logger.warning("Настройки не загружены: %s", exc)
            settings = self._settings.use_defaults()
            self._view.render_message(
                f"{ERR_SETTINGS_LOADED_DEFAULTS}\n{exc.user_message}",
                "error",
            )

        self._view.render_settings(settings)
        self.refresh_status()

    def refresh_status(self) -> ServiceStatusView | None:
        view = self._fetch_status()
        if view is None:
            return None
        self._view.render_status(view)
        self._announce_state(view)
        return view

    def tick(self) -> None:
        """Периодический опрос статуса, не блокирующий Tk-поток."""

        view = self._fetch_status()
        if view is None:
            return

        self._view.render_status(view)

        if self._processing and view.state != STATE_PROCESSING:
            self._processing = False
            self._report_result(view)
            return

        if not self._processing:
            self._announce_state(view)

    # ------------------------------------------------------------------
    # Сервис
    # ------------------------------------------------------------------
    def start_service(self) -> None:
        try:
            self._bridge.start()
        except AppError as exc:
            self._view.render_message(exc.user_message, "error")
            return

        self._processing = False
        self._view.render_message(INFO_SERVICE_STARTED, "info")
        self.refresh_status()

    def stop_service(self) -> None:
        try:
            self._bridge.stop()
        except AppError as exc:
            self._view.render_message(exc.user_message, "error")
            return

        self._processing = False
        self._view.render_message(INFO_SERVICE_STOPPED, "info")
        self.refresh_status()

    def process_now(self) -> bool:
        """Отправить команду ручной обработки.

        :return: ``True``, если команда принята; завершение отслеживает
            :meth:`tick` через периодический опрос статуса.
        """

        current = self._fetch_status()
        if current is None:
            return False

        if not current.can_process:
            self._view.render_message(HINT_START_SERVICE_FIRST, "info")
            return False

        try:
            self._bridge.process_now()
        except AppError as exc:
            self._view.render_message(exc.user_message, "error")
            return False

        self._processing = True
        self._view.render_status(
            replace(
                current,
                state=STATE_PROCESSING,
                label=STATUS_PROCESSING,
                can_start=False,
                can_stop=True,
                can_process=False,
            )
        )
        self._view.render_message(INFO_PROCESSING, "info")
        return True

    # ------------------------------------------------------------------
    # Настройки
    # ------------------------------------------------------------------
    def save_settings(self) -> None:
        form = self._view.read_settings_form()
        try:
            settings = self._settings.build_settings(form)
            self._bridge.update_settings(settings)
        except ConfigValidationError as exc:
            self._view.render_field_errors(exc.errors)
            self._view.render_message(exc.user_message, "error")
            return
        except (ConfigError, AppError) as exc:
            logger.exception("Не удалось сохранить настройки")
            self._view.render_message(exc.user_message, "error")
            return

        self._settings.set_current(settings)
        self._view.clear_field_errors()
        self._view.render_message(ERR_SETTINGS_SAVED, "success")

    def reset_settings(self) -> None:
        settings = self._settings.use_defaults()
        self._view.render_settings(settings)
        self._view.render_message(INFO_SETTINGS_RESET, "info")

    def validate_interval(self) -> None:
        form = self._view.read_settings_form()
        try:
            self._settings.validate_interval(form.interval)
        except ConfigValidationError as exc:
            self._view.render_field_errors(exc.errors)
        else:
            self._view.render_field_errors({})

    def shutdown(self) -> None:
        self._processing = False

    # ------------------------------------------------------------------
    # Вспомогательное
    # ------------------------------------------------------------------
    def _fetch_status(self) -> ServiceStatusView | None:
        try:
            payload = self._bridge.status()
        except AppError as exc:
            self._view.render_message(exc.user_message, "error")
            return None
        return build_status_view(payload)

    def _announce_state(self, view: ServiceStatusView) -> None:
        error = view.error
        if error:
            if error != self._last_error:
                self._view.render_message(error, "error")
                self._last_error = error
            return

        self._last_error = None

        if view.needs_auth and not self._needs_auth_shown:
            self._view.render_message(LABEL_NEEDS_AUTH, "info")
            self._needs_auth_shown = True
        elif not view.needs_auth:
            self._needs_auth_shown = False

    def _report_result(self, view: ServiceStatusView) -> None:
        error = view.error
        if error or view.state == STATE_ERROR:
            message = error if error else ERR_PROCESSING_FAILED
            self._view.render_message(message, "error")
            self._last_error = error
            return

        if view.needs_auth:
            self._view.render_message(LABEL_NEEDS_AUTH, "info")
            self._needs_auth_shown = True
            return

        kind = "success" if view.processed_count else "info"
        self._view.render_message(
            f"{INFO_PROCESSED} {view.last_processed_text}",
            kind,
        )


__all__ = [
    "MainWindowPresenter",
    "MainWindowViewProtocol",
    "ServiceStatusView",
    "build_status_view",
]
