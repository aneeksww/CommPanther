"""Точка входа для запуска из PyCharm и терминала.

Эквивалент ``python -m commpanther.ui``. Добавляет ``src`` в ``sys.path``,
чтобы пакет запускался без установки в окружение.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from commpanther.ui.app import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
