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
    _ok(f"commpanther {getattr(module, '__version__', '?')} ({Path(module.__file__).parent})")
    return True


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
        from commpanther.config import default_settings_path

        path = default_settings_path()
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
        SRC / "ui" / "main_window.py",
        SRC / "commpanther" / "config.py",
        SRC / "integrations" / "calendar_client.py",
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

    results = [
        check_python(),
        check_customtkinter(),
        check_package(),
        check_settings_dir(),
        check_files(),
        check_tk(),
    ]

    print("-" * 60)
    if all(results):
        print("Итог: окружение готово. Можно запускать main.py и тесты.")
        return 0

    print("Итог: есть проблемы. Исправьте пункты с [ERR] и повторите проверку.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
