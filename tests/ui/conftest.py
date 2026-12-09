"""Общие фикстуры GUI-тестов.

На весь тестовый сеанс создаётся один Tk-корень, а каждое окно — это
отдельный ``MainWindowView``. Так тесты не зависят от нестабильного
создания и уничтожения множества корневых окон Tk на Windows.

Если окружение без дисплея, GUI-тесты аккуратно пропускаются.
"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from commpanther.config import SettingsStore


@pytest.fixture(scope="session")
def tk_root() -> Iterator[tk.Tk]:
    try:
        root = tk.Tk()
    except tk.TclError as exc:  # pragma: no cover - зависит от окружения
        pytest.skip(f"GUI недоступен: {exc}")

    root.withdraw()
    yield root

    try:
        root.destroy()
    except tk.TclError:
        pass


@pytest.fixture()
def window_factory(
    tk_root: tk.Tk,
    tmp_path: Path,
) -> Iterator[Callable[..., object]]:
    from ui.main_window import MainWindowView

    created: list[MainWindowView] = []

    def factory(store: SettingsStore | None = None) -> MainWindowView:
        settings_store = store or SettingsStore(tmp_path / "settings.json")
        view = MainWindowView(tk_root, settings_store=settings_store)
        view.pack(fill="both", expand=True)
        view.update_idletasks()
        view.update()
        created.append(view)
        return view

    yield factory

    for view in created:
        try:
            view.shutdown()
            view.destroy()
            tk_root.update_idletasks()
        except tk.TclError:
            pass
