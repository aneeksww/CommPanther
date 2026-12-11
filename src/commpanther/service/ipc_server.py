import json
import os
import secrets
import socket
import threading
from datetime import datetime, timezone

from commpanther import __version__
from commpanther.config import paths
from commpanther.errors import AppError


def read_lock():
    if not paths.lock_file_path.exists():
        return None
    try:
        return json.loads(paths.lock_file_path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return None


def write_lock(port, token):
    paths.runtime_dir.mkdir(parents=True, exist_ok=True)
    data = {
        "pid": os.getpid(),
        "port": port,
        "token": token,
        "started_at": datetime.now(timezone.utc).isoformat(),
        "version": __version__,
    }
    paths.lock_file_path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def remove_lock():
    paths.lock_file_path.unlink(missing_ok=True)


def is_service_alive(lock):
    if not lock:
        return False
    try:
        with socket.create_connection(("127.0.0.1", lock["port"]), timeout=2) as sock:
            request = {"id": "probe", "method": "ping", "params": {}, "auth_token": lock["token"]}
            sock.sendall((json.dumps(request) + "\n").encode("utf-8"))
            raw = sock.makefile("r", encoding="utf-8").readline()
            return json.loads(raw).get("ok") is True
    except (OSError, ValueError, TypeError, KeyError):
        return False


class IPCServer:
    def __init__(self, controller):
        self.controller = controller
        self.token = secrets.token_urlsafe(24)
        self.server_socket = None
        self.port = None
        self.running = False

    def start(self):
        self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.server_socket.bind(("127.0.0.1", 0))
        self.server_socket.listen(5)
        self.server_socket.settimeout(1)
        self.port = self.server_socket.getsockname()[1]

        write_lock(self.port, self.token)
        self.running = True
        threading.Thread(target=self._serve, daemon=True).start()

    def _serve(self):
        while self.running:
            try:
                conn, _ = self.server_socket.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            threading.Thread(target=self._handle, args=(conn,), daemon=True).start()

    def _handle(self, conn):
        with conn:
            conn.settimeout(5)
            try:
                raw = conn.makefile("r", encoding="utf-8").readline()
                request = json.loads(raw)
                response = self._dispatch(request)
            # noinspection PyBroadException
            except Exception:  # noqa: BLE001 - граница IPC-сервера
                response = {
                    "id": None,
                    "ok": False,
                    "error": {
                        "code": "IPC_INVALID_REQUEST",
                        "user_message": "Некорректный запрос.",
                        "retryable": False,
                        "details": {},
                    },
                }
            conn.sendall((json.dumps(response, ensure_ascii=False) + "\n").encode("utf-8"))

    def _dispatch(self, request):
        request_id = request.get("id")

        if request.get("auth_token") != self.token:
            return {
                "id": request_id,
                "ok": False,
                "error": {
                    "code": "IPC_UNAUTHORIZED",
                    "user_message": "Нет доступа к сервису.",
                    "retryable": False,
                    "details": {},
                },
            }

        try:
            result = self.controller.handle(request.get("method"), request.get("params", {}))
            return {"id": request_id, "ok": True, "result": result}
        except AppError as exc:
            return {
                "id": request_id,
                "ok": False,
                "error": {
                    "code": exc.code,
                    "user_message": exc.user_message,
                    "retryable": exc.retryable,
                    "details": exc.details,
                },
            }

    def stop(self):
        self.running = False
        if self.server_socket:
            try:
                self.server_socket.close()
            except OSError:
                pass
        remove_lock()