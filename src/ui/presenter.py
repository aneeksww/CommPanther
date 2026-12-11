"""Презентер главного окна (MVP).

Презентер связывает пассивное представление (виджеты) с прикладными
сервисами. Вся логика «что делать при нажатии» находится здесь, а
``MainWindowView`` только рисует переданные данные. Благодаря этому:

* бизнес-логику можно тестировать без Tkinter;
* окно не знает о файлах, состояниях и Calendar;
* один и тот же презентер можно подключить к другому представлению.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Protocol

from commpanther.config import AppSettings
from commpanther.constants import (
    ERR_PROCESSING_FAILED,
    ERR_SETTINGS_LOADED_DEFAULTS,
    ERR_SETTINGS_SAVED,
    HINT_START_SERVICE_FIRST,
    INFO_PROCESSING,
    INFO_SERVICE_STARTED,
    INFO_SERVICE_STOPPED,
    INFO_SETTINGS_RESET,
)
from commpanther.errors import ConfigError, ConfigValidationError
from core.service_controller import ServiceController
from core.settings_service import SettingsForm, SettingsService
from models.service import ServiceState, ServiceStatus

logger = logging.getLogger(__name__)


class MainWindowViewProtocol(Protocol):
    """Интерфейс представления, которое использует презентер."""

    def render_status(self, status: ServiceStatus) -> None:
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
    """Сценарии главного окна поверх прикладных сервисов."""

    def __init__(
        self,
        view: MainWindowViewProtocol,
        settings: SettingsService,
        service: ServiceController,
    ) -> None:
        self._view = view
        self._settings = settings
        self._service = service

    # ------------------------------------------------------------------
    # Инициализация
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
        self._view.render_status(self._service.status())

    # ------------------------------------------------------------------
    # Сервис
    # ------------------------------------------------------------------
    def start_service(self) -> None:
        if not self._service.status().state.can_start:
            return
        status = self._service.start()
        self._view.render_status(status)
        self._view.render_message(INFO_SERVICE_STARTED, "info")

    def stop_service(self) -> None:
        if not self._service.status().state.can_stop:
            return
        status = self._service.stop()
        self._view.render_status(status)
        self._view.render_message(INFO_SERVICE_STOPPED, "info")

    def begin_processing(self) -> bool:
        """Начать ручную обработку.

        :return: ``True``, если обработка действительно началась. Тогда
            представление планирует завершение через ``after``.
        """

        if not self._service.status().state.can_process_now:
            self._view.render_message(HINT_START_SERVICE_FIRST, "info")
            return False

        status = self._service.begin_processing()
        self._view.render_status(status)
        self._view.render_message(INFO_PROCESSING, "info")
        return True

    def finish_processing(self) -> None:
        status, report = self._service.finish_processing()
        self._view.render_status(status)

        if status.state is ServiceState.ERROR:
            self._view.render_message(
                status.error or ERR_PROCESSING_FAILED,
                "error",
            )
            return

        if report is not None:
            if not report.is_success:
                kind = "error"
            elif report.processed:
                kind = "success"
            else:
                kind = "info"
            self._view.render_message(report.summary_text(), kind)

    # ------------------------------------------------------------------
    # Настройки
    # ------------------------------------------------------------------
    def save_settings(self) -> None:
        form = self._view.read_settings_form()
        try:
            self._settings.save_form(form)
        except ConfigValidationError as exc:
            self._view.render_field_errors(exc.errors)
            self._view.render_message(exc.user_message, "error")
            return
        except ConfigError as exc:
            logger.exception("Не удалось сохранить настройки")
            self._view.render_message(exc.user_message, "error")
            return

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


__all__ = ["MainWindowPresenter", "MainWindowViewProtocol"]
