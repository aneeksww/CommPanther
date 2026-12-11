"""Проверка окружения перед запуском и демонстрацией CommPanther.

Запуск:

    .\\.venv\\Scripts\\python.exe scripts\\check_environment.py

Скрипт ничего не меняет в проекте: проверяет версию Python,
зависимости, доступность Tkinter и запись в каталог настроек.
"""

from __future__ import annotations

import importlib
import platform
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def _ok(message: str) -> None:
    print(f"[OK]   {message}")


def _error(message: str) -> None:
    print(f"[ERR]  {message}")


def _warn(message: str) -> None:
    print(f"[WARN] {message}")


def check_python() -> bool:
    version = sys.version_info
    _ok(f"Python {platform.python_version()} ({sys.executable})")
    if version < (3, 11):
        _error("Нужен Python 3.11 или новее.")
        return False
    return True


def check_customtkinter() -> bool:
    try:
        module = importlib.import_module("customtkinter")
    except Exception as exc:  # noqa: BLE001 - проверка окружения
        _error(f"customtkinter не импортируется: {exc}")
        return False
    _ok(f"customtkinter {getattr(module, '__version__', 'неизвестная версия')}")
    return True


def check_package() -> bool:
    try:
        module = importlib.import_module("commpanther")
    except Exception as exc:  # noqa: BLE001 - проверка окружения
        _error(f"Пакет commpanther не импортируется: {exc}")
        return False
    module_file = getattr(module, "__file__", None)
    location = Path(module_file).parent if module_file else "?"
    _ok(f"commpanther {getattr(module, '__version__', '?')} ({location})")
    return True


def check_optional_deps() -> bool:
    """Google/LLM зависимости нужны для боевого сервиса, но не для окна."""

    modules = {
        "pydantic": "pydantic",
        "googleapiclient": "google-api-python-client",
        "google.auth": "google-auth",
        "httpx": "httpx",
    }
    all_ok = True
    for module_name, package_name in modules.items():
        try:
            importlib.import_module(module_name)
        except Exception as exc:  # noqa: BLE001 - проверка окружения
            _warn(f"{package_name} не импортируется: {exc}")
            all_ok = False
        else:
            _ok(package_name)
    return all_ok


def check_tk() -> bool:
    try:
        import tkinter as tk

        root = tk.Tk()
        root.withdraw()
        root.update_idletasks()
        root.destroy()
    except Exception as exc:  # noqa: BLE001 - проверка окружения
        _error(f"Tkinter недоступен: {exc}")
        return False
    _ok("Tkinter и графическая среда доступны")
    return True


def check_settings_dir() -> bool:
    try:
        from commpanther.config import paths

        path = paths.settings_path
        path.parent.mkdir(parents=True, exist_ok=True)
        probe = path.parent / f".write-check-{uuid.uuid4().hex}.tmp"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
    except Exception as exc:  # noqa: BLE001 - проверка окружения
        _error(f"Каталог настроек недоступен для записи: {exc}")
        return False
    _ok(f"Каталог настроек доступен для записи: {path.parent}")
    return True


def check_files() -> bool:
    required = [
        ROOT / "main.py",
        ROOT / "pyproject.toml",
        SRC / "commpanther" / "config.py",
        SRC / "commpanther" / "launcher.py",
        SRC / "commpanther" / "service" / "ipc_server.py",
        SRC / "commpanther" / "ui" / "main_window.py",
        SRC / "commpanther" / "ui" / "service_bridge.py",
        SRC / "commpanther" / "integrations" / "calendar_client.py",
    ]
    missing = [str(path.relative_to(ROOT)) for path in required if not path.exists()]
    if missing:
        _error("Не найдены файлы: " + ", ".join(missing))
        return False
    _ok("Файлы проекта на месте")
    return True


def main() -> int:
    print("CommPanther — проверка окружения")
    print(f"ОС: {platform.platform()}")
    print("-" * 60)

    required_results = [
        check_python(),
        check_customtkinter(),
        check_package(),
        check_settings_dir(),
        check_files(),
        check_tk(),
    ]
    print("-" * 60)
    optional_ok = check_optional_deps()

    print("-" * 60)
    if all(required_results) and optional_ok:
        print("Итог: окружение готово. Можно запускать UI, сервис и тесты.")
        return 0
    if all(required_results):
        print("Итог: UI и тесты готовы; для сервиса установите Google/LLM зависимости.")
        return 0

    print("Итог: есть проблемы. Исправьте пункты с [ERR] и повторите проверку.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
