import logging
import os
import time
from datetime import datetime, timedelta, timezone

from commpanther.config import ensure_dirs_exist
from commpanther.constants import (
    STATE_ERROR, STATE_IDLE, STATE_PROCESSING, STATE_STARTING, STATE_STOPPING,
)
from commpanther.core.gmail_sync import sync_new_emails
from commpanther.errors import AppError
from commpanther.integrations.gmail_client import GmailClient
from commpanther.integrations.google_auth import get_google_credentials
from commpanther.integrations.llm_service import LLMService
from commpanther.logging_setup import log_event, setup_logging
from commpanther.service.controller import Controller
from commpanther.service.ipc_server import IPCServer, is_service_alive, read_lock
from commpanther.storage.local_json import GmailStateStore, ProcessedEmailStore


def now_iso():
    return datetime.now(timezone.utc).isoformat()


class Daemon:
    def __init__(self):
        self.logger = setup_logging("service")
        self.controller = Controller()
        self.ipc = IPCServer(self.controller)

    def run(self):
        if is_service_alive(read_lock()):
            print("Сервис уже запущен.")
            return

        ensure_dirs_exist()
        with self.controller.lock:
            self.controller.status.state = STATE_STARTING
            self.controller.status.pid = os.getpid()
            self.controller.status.started_at = now_iso()

        self.ipc.start()

        with self.controller.lock:
            self.controller.status.state = STATE_IDLE
        log_event(self.logger, logging.INFO, "Сервис запущен", pid=os.getpid(), port=self.ipc.port)

        self._loop()
        self._shutdown()

    def _loop(self):
        next_run = time.monotonic()

        while not self.controller.stop_event.is_set():
            with self.controller.lock:
                interval = self.controller.status.interval_minutes * 60
                auto = self.controller.auto_enabled

            due = time.monotonic() >= next_run
            if self.controller.process_event.is_set() or (auto and due):
                self.controller.process_event.clear()
                self._run_cycle()
                next_run = time.monotonic() + interval
                with self.controller.lock:
                    self.controller.status.next_run_at = (
                        datetime.now(timezone.utc) + timedelta(seconds=interval)
                    ).isoformat()

            self.controller.stop_event.wait(1)

    def _run_cycle(self):
        with self.controller.lock:
            self.controller.status.state = STATE_PROCESSING

        try:
            credentials = get_google_credentials(interactive=False)
            client = GmailClient(credentials)
            email_store = ProcessedEmailStore()

            mode, emails = sync_new_emails(client, GmailStateStore(), email_store)
            llm = self._build_llm()

            for email in emails:
                try:
                    result = llm.analyze_email(email)
                    email_store.save_analysis(email.gmail_id, result)
                except AppError as exc:
                    log_event(self.logger, logging.WARNING, "Ошибка анализа", code=exc.code, gmail_id=email.gmail_id)

            with self.controller.lock:
                self.controller.status.processed_count += len(emails)
                self.controller.status.last_run_at = now_iso()
                self.controller.status.last_error = None
                self.controller.status.needs_auth = False
                self.controller.status.state = STATE_IDLE

            log_event(self.logger, logging.INFO, "Цикл завершён", new=len(emails), mode=mode)

        except AppError as exc:
            with self.controller.lock:
                self.controller.status.last_error = exc.user_message
                self.controller.status.needs_auth = exc.code in {"AUTH_REQUIRED", "AUTH_EXPIRED"}
                self.controller.status.state = STATE_ERROR
            log_event(self.logger, logging.ERROR, "Ошибка цикла", code=exc.code)

    def _build_llm(self):
        return LLMService(
            api_url=os.getenv("LLM_API_URL", "http://localhost:11434/v1/chat/completions"),
            api_key=os.getenv("LLM_API_KEY", "ollama"),
            model=os.getenv("LLM_MODEL", "qwen3:8b"),
            timeout_seconds=float(os.getenv("LLM_TIMEOUT_SECONDS", "180")),
            use_json_format=os.getenv("LLM_USE_JSON_FORMAT", "true").lower() == "true",
        )

    def _shutdown(self):
        with self.controller.lock:
            self.controller.status.state = STATE_STOPPING
        self.ipc.stop()
        log_event(self.logger, logging.INFO, "Сервис остановлен")