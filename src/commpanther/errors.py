"""Иерархия ошибок приложения.

Правило проекта: пользователю показывается понятное сообщение из
``user_message``, а технические подробности пишутся в лог. Секреты,
токены и содержимое писем в сообщения интерфейса не попадают.
"""

from __future__ import annotations

from collections.abc import Mapping


class CommPantherError(Exception):
    """Базовая ошибка приложения с безопасным текстом для пользователя."""

    def __init__(self, message: str, *, user_message: str | None = None) -> None:
        super().__init__(message)
        self.user_message = user_message or message


class ConfigError(CommPantherError):
    """Ошибка загрузки или сохранения настроек."""


class ConfigValidationError(ConfigError):
    """Ошибка проверки значений настроек.

    Хранит сообщения по каждому полю, чтобы интерфейс мог подсветить
    конкретный ввод, а не показывать одну общую ошибку.
    """

    def __init__(self, errors: Mapping[str, str]) -> None:
        self.errors: dict[str, str] = dict(errors)
        unique_messages = list(dict.fromkeys(self.errors.values()))
        super().__init__("; ".join(unique_messages))
        self.user_message = "\n".join(unique_messages)


class SettingsStorageError(ConfigError):
    """Не удалось прочитать или записать файл настроек."""


class DomainValidationError(CommPantherError):
    """Нарушено бизнес-правило доменной модели."""


class CalendarError(CommPantherError):
    """Базовая ошибка интеграции с Google Calendar."""


class CalendarValidationError(CalendarError):
    """Некорректные данные для события Calendar."""


class CalendarSkipped(CalendarError):
    """Событие не создаётся по правилам бизнес-логики.

    Например, Calendar выключен или дедлайн не подтверждён. Это не сбой,
    а ожидаемый пропуск операции.
    """


class CalendarAPIError(CalendarError):
    """Ошибка при обращении к Google Calendar API."""


class CalendarAuthError(CalendarError):
    """Ошибка авторизации или настройки доступа к Google Calendar."""
