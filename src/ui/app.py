"""Точка входа графического интерфейса.

Здесь находится composition root: единственное место, где конкретные
реализации (файловые настройки и demo-адаптеры) собираются вместе и
передаются в окно. Остальной код зависит только от абстракций.
"""

from __future__ import annotations

import logging

import customtkinter as ctk

from commpanther.constants import APP_NAME
from commpanther.logging_setup import configure_logging
from core.demo import build_demo_controller
from core.settings_service import SettingsService
from ui.main_window import CommPantherWindow


def build_window() -> CommPantherWindow:
    """Собрать окно со всеми зависимостями."""

    settings_service = SettingsService()
    service_controller = build_demo_controller(settings_service.current)
    return CommPantherWindow(
        settings_service=settings_service,
        service_controller=service_controller,
    )


def main() -> int:
    """Запустить приложение и вернуть код завершения."""

    configure_logging()
    logging.getLogger(__name__).info("Запуск %s", APP_NAME)

    ctk.set_appearance_mode("System")
    ctk.set_default_color_theme("blue")

    window = build_window()
    window.mainloop()
    return 0
