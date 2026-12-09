"""Состояния сервиса и правила доступности кнопок.

Исторически модуль назывался ``ui.state``. Сама модель переехала в
доменный слой ``models.service``; здесь оставлен реэкспорт, чтобы
интерфейс и существующие тесты не зависели от пути импорта.
"""

from __future__ import annotations

from models.service import ServiceState, ServiceStatus

__all__ = ["ServiceState", "ServiceStatus"]
