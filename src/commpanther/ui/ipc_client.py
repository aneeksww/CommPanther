import json
import socket

from commpanther.errors import AppError
from commpanther.service.ipc_server import read_lock


class IPCClient:
    def __init__(self, lock=None):
        self.lock = lock or read_lock()

    def call(self, method, params=None, timeout=10):
        if not self.lock:
            raise AppError("SERVICE_NOT_RUNNING", "Фоновый сервис не запущен.")

        request = {
            "id": "req",
            "method": method,
            "params": params or {},
            "auth_token": self.lock["token"],
        }

        try:
            with socket.create_connection(
                ("127.0.0.1", self.lock["port"]), timeout=timeout
            ) as sock:
                sock.sendall((json.dumps(request) + "\n").encode("utf-8"))
                raw = sock.makefile("r", encoding="utf-8").readline()
        except OSError as exc:
            raise AppError(
                "IPC_CONNECTION_FAILED",
                "Не удалось подключиться к сервису.",
                True,
            ) from exc

        if not raw:
            raise AppError("IPC_TIMEOUT", "Сервис не ответил.", True)

        response = json.loads(raw)
        if not response.get("ok"):
            error = response.get("error", {})
            raise AppError(
                error.get("code", "IPC_ERROR"),
                error.get("user_message", "Ошибка сервиса."),
                error.get("retryable", False),
                error.get("details"),
            )
        return response.get("result")