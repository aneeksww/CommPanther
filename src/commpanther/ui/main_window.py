"""Главное окно CommPanther.

Окно разделено на две части:

* ``CommPantherWindow`` — тонкая обёртка Tk-корня;
* ``MainWindowView`` — пассивное представление (виджеты). Оно не
  принимает бизнес-решений: действия делегируются
  ``MainWindowPresenter``, а данные приходят через методы ``render_*``.

Презентер работает поверх :class:`ServiceBridge` и локального IPC,
поэтому окно не запускает сервис автоматически и не останавливает его
при закрытии крестиком.
"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Mapping

import customtkinter as ctk

from commpanther.config import (
    DEFAULT_SETTINGS,
    FIELD_INTERVAL,
    FIELD_REMINDERS,
    AppSettings,
    SettingsStore,
)
from commpanther.constants import (
    APP_VERSION,
    BUTTON_PROCESS_NOW,
    BUTTON_RESET_SETTINGS,
    BUTTON_SAVE_SETTINGS,
    BUTTON_START,
    BUTTON_STOP,
    LABEL_CALENDAR,
    LABEL_INTERVAL,
    LABEL_INTERVAL_HINT,
    LABEL_LAST_PROCESSING,
    LABEL_NEVER,
    LABEL_REMINDERS,
    LABEL_REMINDERS_HINT,
    LABEL_SERVICE_STATUS,
    LABEL_SETTINGS,
    REMINDER_CHOICES,
    STATE_ERROR,
    STATE_IDLE,
    STATE_PROCESSING,
    STATE_STARTING,
    STATE_STOPPED,
    STATE_STOPPING,
    UI_SUBTITLE,
    UI_TITLE,
)
from commpanther.ui.presenter import (
    MainWindowPresenter,
    ServiceStatusView,
)
from commpanther.ui.service_bridge import ServiceBridge
from commpanther.ui.settings_service import SettingsForm, SettingsService

_PAD = 16
_ERROR_COLOR = ("#c0392b", "#ff7b72")
_SUCCESS_COLOR = ("#1e7e34", "#56d364")
_INFO_COLOR = ("#1f6aa5", "#58a6ff")
_MUTED_COLOR = ("#5f6368", "#9aa0a6")
_CARD_COLOR = ("#f4f4f5", "#242424")

_STATE_COLORS = {
    STATE_STOPPED: _MUTED_COLOR,
    STATE_STARTING: _INFO_COLOR,
    STATE_IDLE: _SUCCESS_COLOR,
    STATE_PROCESSING: _INFO_COLOR,
    STATE_STOPPING: _INFO_COLOR,
    STATE_ERROR: _ERROR_COLOR,
}


class MainWindowView(ctk.CTkFrame):
    """Пассивное представление главного окна."""

    def __init__(
        self,
        master: tk.Misc,
        settings_store: SettingsStore | None = None,
        *,
        settings_service: SettingsService | None = None,
        service_bridge: ServiceBridge | None = None,
    ) -> None:
        super().__init__(master)

        self._settings = settings_service or SettingsService(settings_store)
        self._bridge = service_bridge or ServiceBridge()
        self._presenter = MainWindowPresenter(self, self._settings, self._bridge)
        self._tick_job: str | None = None
        self._default_border_color = "#979da2"

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(4, weight=1)

        self._build_ui()
        self._presenter.initialize()
        self._schedule_tick()

    @property
    def presenter(self) -> MainWindowPresenter:
        """Презентер окна (для тестов и диагностики)."""

        return self._presenter

    # ------------------------------------------------------------------
    # Построение интерфейса
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        self._build_header()
        self._build_status_card()
        self._build_controls()
        self._build_settings_card()
        self._build_messages_card()
        self._build_footer()

    def _build_header(self) -> None:
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=_PAD, pady=(_PAD, 8))
        header.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            header,
            text=UI_TITLE,
            font=ctk.CTkFont(size=28, weight="bold"),
            anchor="w",
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkLabel(
            header,
            text=UI_SUBTITLE,
            font=ctk.CTkFont(size=13),
            text_color=_MUTED_COLOR,
            anchor="w",
        ).grid(row=1, column=0, sticky="w", pady=(2, 0))

    def _build_status_card(self) -> None:
        card = ctk.CTkFrame(self, corner_radius=12, fg_color=_CARD_COLOR)
        card.grid(row=1, column=0, sticky="ew", padx=_PAD, pady=(0, 10))
        card.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            card,
            text=LABEL_SERVICE_STATUS,
            text_color=_MUTED_COLOR,
            anchor="w",
        ).grid(row=0, column=0, sticky="w", padx=(16, 10), pady=(12, 0))

        self.status_dot = ctk.CTkLabel(
            card,
            text="●",
            width=18,
            font=ctk.CTkFont(size=16),
        )
        self.status_dot.grid(row=0, column=1, sticky="w", pady=(12, 0))

        self.status_label = ctk.CTkLabel(
            card,
            text=STATE_STOPPED,
            font=ctk.CTkFont(size=15, weight="bold"),
            anchor="w",
        )
        self.status_label.grid(row=0, column=2, sticky="w", padx=(0, 16), pady=(12, 0))

        ctk.CTkLabel(
            card,
            text=f"{LABEL_LAST_PROCESSING}:",
            text_color=_MUTED_COLOR,
            anchor="w",
        ).grid(row=1, column=0, sticky="w", padx=(16, 10), pady=(4, 12))

        self.last_processing_label = ctk.CTkLabel(
            card,
            text=LABEL_NEVER,
            anchor="w",
        )
        self.last_processing_label.grid(
            row=1,
            column=1,
            columnspan=2,
            sticky="w",
            padx=(0, 16),
            pady=(4, 12),
        )

    def _build_controls(self) -> None:
        controls = ctk.CTkFrame(self, fg_color="transparent")
        controls.grid(row=2, column=0, sticky="ew", padx=_PAD, pady=(0, 10))
        for column in range(3):
            controls.grid_columnconfigure(column, weight=1, uniform="controls")

        self.start_button = ctk.CTkButton(
            controls,
            text=BUTTON_START,
            height=38,
            command=self._on_start,
        )
        self.start_button.grid(row=0, column=0, sticky="ew", padx=(0, 6))

        self.stop_button = ctk.CTkButton(
            controls,
            text=BUTTON_STOP,
            height=38,
            fg_color=("#b5493f", "#8f3a32"),
            hover_color=("#9c3d34", "#7a302a"),
            command=self._on_stop,
        )
        self.stop_button.grid(row=0, column=1, sticky="ew", padx=6)

        self.process_button = ctk.CTkButton(
            controls,
            text=BUTTON_PROCESS_NOW,
            height=38,
            command=self._on_process_now,
        )
        self.process_button.grid(row=0, column=2, sticky="ew", padx=(6, 0))

    def _build_settings_card(self) -> None:
        card = ctk.CTkFrame(self, corner_radius=12, fg_color=_CARD_COLOR)
        card.grid(row=3, column=0, sticky="ew", padx=_PAD, pady=(0, 10))
        card.grid_columnconfigure(1, weight=1)
        card.grid_columnconfigure(2, weight=0)

        ctk.CTkLabel(
            card,
            text=LABEL_SETTINGS,
            font=ctk.CTkFont(size=16, weight="bold"),
            anchor="w",
        ).grid(row=0, column=0, columnspan=3, sticky="w", padx=16, pady=(12, 6))

        ctk.CTkLabel(card, text=LABEL_INTERVAL, anchor="w").grid(
            row=1, column=0, sticky="w", padx=(16, 10), pady=(4, 0)
        )

        self.interval_entry = ctk.CTkEntry(card, width=110, justify="center")
        self.interval_entry.grid(row=1, column=1, sticky="w", pady=(4, 0))
        try:
            self._default_border_color = self.interval_entry.cget("border_color")
        except (ValueError, tk.TclError):
            pass
        self.interval_entry.bind("<FocusOut>", self._on_interval_focus_out)

        ctk.CTkLabel(
            card,
            text=LABEL_INTERVAL_HINT,
            text_color=_MUTED_COLOR,
            anchor="w",
        ).grid(row=1, column=2, sticky="w", padx=(10, 16), pady=(4, 0))

        self.interval_error_label = ctk.CTkLabel(
            card,
            text="",
            text_color=_ERROR_COLOR,
            anchor="w",
        )
        self.interval_error_label.grid(
            row=2, column=1, columnspan=2, sticky="w", pady=(0, 4)
        )

        self.calendar_var = tk.BooleanVar(value=DEFAULT_SETTINGS.calendar_enabled)
        self.calendar_switch = ctk.CTkSwitch(
            card,
            text=LABEL_CALENDAR,
            variable=self.calendar_var,
            onvalue=True,
            offvalue=False,
        )
        self.calendar_switch.grid(
            row=3, column=0, columnspan=3, sticky="w", padx=16, pady=(6, 6)
        )

        ctk.CTkLabel(card, text=LABEL_REMINDERS, anchor="w").grid(
            row=4, column=0, sticky="w", padx=(16, 10), pady=(4, 0)
        )

        self.reminders_var = tk.StringVar(value=str(DEFAULT_SETTINGS.reminders_count))
        self.reminders_menu = ctk.CTkOptionMenu(
            card,
            values=[str(value) for value in REMINDER_CHOICES],
            variable=self.reminders_var,
            width=110,
        )
        self.reminders_menu.grid(row=4, column=1, sticky="w", pady=(4, 0))

        ctk.CTkLabel(
            card,
            text=LABEL_REMINDERS_HINT,
            text_color=_MUTED_COLOR,
            anchor="w",
        ).grid(row=4, column=2, sticky="w", padx=(10, 16), pady=(4, 0))

        self.reminders_error_label = ctk.CTkLabel(
            card,
            text="",
            text_color=_ERROR_COLOR,
            anchor="w",
        )
        self.reminders_error_label.grid(
            row=5, column=1, columnspan=2, sticky="w", pady=(0, 4)
        )

        buttons = ctk.CTkFrame(card, fg_color="transparent")
        buttons.grid(row=6, column=0, columnspan=3, sticky="ew", padx=16, pady=(6, 14))
        buttons.grid_columnconfigure(0, weight=0)
        buttons.grid_columnconfigure(1, weight=1)

        self.save_button = ctk.CTkButton(
            buttons,
            text=BUTTON_SAVE_SETTINGS,
            width=190,
            command=self._on_save,
        )
        self.save_button.grid(row=0, column=0, sticky="w")

        self.reset_button = ctk.CTkButton(
            buttons,
            text=BUTTON_RESET_SETTINGS,
            width=190,
            fg_color="transparent",
            border_width=1,
            text_color=("#333333", "#e6e6e6"),
            hover_color=("#e2e2e2", "#333333"),
            command=self._on_reset,
        )
        self.reset_button.grid(row=0, column=1, sticky="e")

    def _build_messages_card(self) -> None:
        self.messages_card = ctk.CTkFrame(
            self,
            corner_radius=12,
            fg_color=_CARD_COLOR,
        )
        self.messages_card.grid(
            row=4, column=0, sticky="nsew", padx=_PAD, pady=(0, 10)
        )
        self.messages_card.grid_columnconfigure(0, weight=1)
        self.messages_card.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(
            self.messages_card,
            text="Сообщения",
            font=ctk.CTkFont(size=14, weight="bold"),
            anchor="w",
        ).grid(row=0, column=0, sticky="w", padx=16, pady=(10, 2))

        self.message_label = ctk.CTkLabel(
            self.messages_card,
            text="",
            anchor="nw",
            justify="left",
            wraplength=700,
        )
        self.message_label.grid(
            row=1, column=0, sticky="nsew", padx=16, pady=(0, 12)
        )
        self.message_label.bind("<Configure>", self._on_message_resize)

    def _build_footer(self) -> None:
        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.grid(row=5, column=0, sticky="ew", padx=_PAD, pady=(0, _PAD))
        footer.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            footer,
            text=f"Версия {APP_VERSION} · фоновый сервис через локальный IPC",
            text_color=_MUTED_COLOR,
            font=ctk.CTkFont(size=11),
            anchor="w",
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkLabel(
            footer,
            text=f"Настройки: {self._settings.store.path}",
            text_color=_MUTED_COLOR,
            font=ctk.CTkFont(size=11),
            anchor="e",
            justify="right",
            wraplength=360,
        ).grid(row=0, column=1, sticky="e")

    # ------------------------------------------------------------------
    # Методы представления (вызываются презентером)
    # ------------------------------------------------------------------
    def render_status(self, status: ServiceStatusView) -> None:
        color = _STATE_COLORS.get(status.state, _MUTED_COLOR)
        self.status_label.configure(text=status.label, text_color=color)
        self.status_dot.configure(text_color=color)

        self.start_button.configure(
            state="normal" if status.can_start else "disabled"
        )
        self.stop_button.configure(
            state="normal" if status.can_stop else "disabled"
        )
        self.process_button.configure(
            state="normal" if status.can_process else "disabled"
        )
        self.last_processing_label.configure(text=status.last_processed_text)

    def render_settings(self, settings: AppSettings) -> None:
        self.interval_entry.delete(0, "end")
        self.interval_entry.insert(0, str(settings.check_interval_minutes))
        self.calendar_var.set(settings.calendar_enabled)
        self.reminders_var.set(str(settings.reminders_count))
        self.clear_field_errors()

    def render_message(self, text: str, kind: str = "info") -> None:
        self._show_message(text, kind)

    def render_field_errors(self, errors: Mapping[str, str]) -> None:
        self._show_field_errors(errors)

    def clear_field_errors(self) -> None:
        self._set_field_error(FIELD_INTERVAL, None)
        self._set_field_error(FIELD_REMINDERS, None)

    def read_settings_form(self) -> SettingsForm:
        return SettingsForm(
            interval=self.interval_entry.get(),
            reminders=self.reminders_var.get(),
            calendar_enabled=bool(self.calendar_var.get()),
        )

    # ------------------------------------------------------------------
    # Действия пользователя: только делегирование презентеру
    # ------------------------------------------------------------------
    def _on_start(self) -> None:
        self._presenter.start_service()

    def _on_stop(self) -> None:
        self._presenter.stop_service()

    def _on_process_now(self) -> None:
        self._presenter.process_now()

    def _on_save(self) -> None:
        self._presenter.save_settings()

    def _on_reset(self) -> None:
        self._presenter.reset_settings()

    def _on_interval_focus_out(self, _event: tk.Event | None = None) -> None:
        self._presenter.validate_interval()

    # ------------------------------------------------------------------
    # Периодический опрос статуса
    # ------------------------------------------------------------------
    def _schedule_tick(self) -> None:
        self._tick_job = self.after(1000, self._tick)

    def _tick(self) -> None:
        try:
            self._presenter.tick()
        finally:
            self._tick_job = self.after(1000, self._tick)

    def _cancel_tick(self) -> None:
        if self._tick_job is not None:
            try:
                self.after_cancel(self._tick_job)
            except (ValueError, tk.TclError):
                pass
            self._tick_job = None

    # ------------------------------------------------------------------
    # Вспомогательное отображение
    # ------------------------------------------------------------------
    def _show_field_errors(self, errors: Mapping[str, str]) -> None:
        self._set_field_error(FIELD_INTERVAL, errors.get(FIELD_INTERVAL))
        self._set_field_error(FIELD_REMINDERS, errors.get(FIELD_REMINDERS))

    def _set_field_error(self, field: str, message: str | None) -> None:
        if field == FIELD_INTERVAL:
            self.interval_error_label.configure(text=message or "")
            self.interval_entry.configure(
                border_color=_ERROR_COLOR[0] if message else self._default_border_color
            )
        elif field == FIELD_REMINDERS:
            self.reminders_error_label.configure(text=message or "")

    def _show_message(self, text: str, kind: str = "info") -> None:
        color = {
            "error": _ERROR_COLOR,
            "success": _SUCCESS_COLOR,
            "info": _INFO_COLOR,
        }.get(kind, _INFO_COLOR)
        self.message_label.configure(text=text, text_color=color)

    def _on_message_resize(self, event: tk.Event) -> None:
        width = max(int(event.width) - 8, 200)
        self.message_label.configure(wraplength=width)

    # ------------------------------------------------------------------
    # Завершение работы
    # ------------------------------------------------------------------
    def shutdown(self) -> None:
        """Остановить отложенные вызовы перед уничтожением окна.

        Сервис при этом НЕ останавливается: окно можно закрыть, а
        фоновый процесс продолжит работу.
        """

        self._cancel_tick()
        self._presenter.shutdown()


class CommPantherWindow(ctk.CTk):
    """Корневое окно приложения."""

    def __init__(
        self,
        settings_store: SettingsStore | None = None,
        *,
        settings_service: SettingsService | None = None,
        service_bridge: ServiceBridge | None = None,
    ) -> None:
        super().__init__()

        self.title(UI_TITLE)
        self.geometry("780x720")
        self.minsize(720, 660)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.view = MainWindowView(
            self,
            settings_store=settings_store,
            settings_service=settings_service,
            service_bridge=service_bridge,
        )
        self.view.grid(row=0, column=0, sticky="nsew")

        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _on_close(self) -> None:
        self.view.shutdown()
        self.destroy()


__all__ = ["CommPantherWindow", "MainWindowView"]
