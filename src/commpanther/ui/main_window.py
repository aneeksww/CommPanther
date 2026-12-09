import customtkinter as ctk

from commpanther.errors import AppError
from commpanther.launcher import launch_service_process
from commpanther.service.ipc_server import is_service_alive, read_lock
from commpanther.ui.ipc_client import IPCClient


class MainWindow(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("CommPanther")
        self.geometry("420x460")
        ctk.set_appearance_mode("dark")

        self.status_label = ctk.CTkLabel(self, text="Статус: ...", font=("", 18))
        self.status_label.pack(pady=10)
        self.info_label = ctk.CTkLabel(self, text="")
        self.info_label.pack()

        ctk.CTkButton(self, text="Запустить сервис", command=self.start_service).pack(pady=4)
        ctk.CTkButton(self, text="Обработать сейчас", command=self.process_now).pack(pady=4)
        ctk.CTkButton(self, text="Остановить сервис", command=self.stop_service).pack(pady=4)

        self.interval_entry = ctk.CTkEntry(self, placeholder_text="Интервал, мин")
        self.interval_entry.pack(pady=4)
        self.calendar_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(self, text="Создавать события Calendar", variable=self.calendar_var).pack()
        self.reminders_menu = ctk.CTkOptionMenu(self, values=["1", "2", "3", "4", "5"])
        self.reminders_menu.set("2")
        self.reminders_menu.pack(pady=4)
        ctk.CTkButton(self, text="Применить настройки", command=self.apply_settings).pack(pady=4)

        self.after(1000, self.refresh)

    def start_service(self):
        if not is_service_alive(read_lock()):
            launch_service_process()
        self.after(1500, self.refresh)

    def process_now(self):
        try:
            IPCClient().call("process_now")
        except AppError as exc:
            self.info_label.configure(text=exc.user_message)

    def stop_service(self):
        try:
            IPCClient().call("stop")
        except AppError as exc:
            self.info_label.configure(text=exc.user_message)

    def apply_settings(self):
        params = {
            "calendar_enabled": self.calendar_var.get(),
            "reminders_count": int(self.reminders_menu.get()),
        }
        if self.interval_entry.get():
            params["interval_minutes"] = int(self.interval_entry.get())
        try:
            IPCClient().call("update_settings", params)
            self.info_label.configure(text="Настройки применены")
        except AppError as exc:
            self.info_label.configure(text=exc.user_message)

    def refresh(self):
        try:
            status = IPCClient().call("get_status", timeout=2)
            self.status_label.configure(text=f"Статус: {status['state']}")
            self.info_label.configure(
                text=f"Обработано: {status['processed_count']} | интервал: {status['interval_minutes']} мин"
            )
        except AppError:
            self.status_label.configure(text="Статус: сервис не запущен")
        self.after(2000, self.refresh)