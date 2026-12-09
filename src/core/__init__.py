"""Прикладной слой CommPanther.

Пакет содержит бизнес-логику, не зависящую от интерфейса и внешних
сервисов:

* ``ports`` — интерфейсы (Protocol), через которые подключаются адаптеры;
* ``email_processing`` — конвейер обработки писем;
* ``service_controller`` — машина состояний сервиса;
* ``settings_service`` — проверка и сохранение настроек;
* ``demo`` — тестовые адаптеры для запуска без Gmail, LLM и Google.
"""

from __future__ import annotations

from core.email_processing import EmailProcessingService
from core.ports import (
    CalendarGateway,
    Clock,
    EmailAnalyzer,
    EmailGateway,
    ProcessingService,
    SettingsProvider,
    SystemClock,
)
from core.service_controller import ServiceController
from core.settings_service import SettingsForm, SettingsService

__all__ = [
    "CalendarGateway",
    "Clock",
    "EmailAnalyzer",
    "EmailGateway",
    "EmailProcessingService",
    "ProcessingService",
    "ServiceController",
    "SettingsForm",
    "SettingsProvider",
    "SettingsService",
    "SystemClock",
]
