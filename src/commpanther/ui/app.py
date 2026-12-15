import customtkinter as ctk

from commpanther.constants import APP_NAME
from commpanther.logging_setup import setup_logging
from commpanther.ui.main_window import CommPantherWindow
from commpanther.ui.service_bridge import ServiceBridge
from commpanther.ui.settings_service import SettingsService


def build_window() -> CommPantherWindow:
    settings_service = SettingsService()
    bridge = ServiceBridge()
    return CommPantherWindow(
        settings_service=settings_service,
        service_bridge=bridge,
    )


def main() -> int:
    logger = setup_logging("ui")
    logger.info("Запуск %s", APP_NAME)

    ctk.set_appearance_mode("System")
    ctk.set_default_color_theme("blue")

    window = build_window()
    window.mainloop()
    return 0