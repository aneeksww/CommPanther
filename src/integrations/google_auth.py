"""Точка подключения общего механизма авторизации Google.

OAuth 2.0 и хранение токенов реализует участник С. Интерфейсу Н нужен
только готовый объект credentials, поэтому здесь объявлен протокол и
фабрика Calendar-клиента. Это позволяет писать и тестировать
Calendar-модуль, не дожидаясь готовой авторизации.
"""

from __future__ import annotations

from typing import Any, Protocol

from commpanther.constants import ERR_CREDENTIALS_MISSING
from commpanther.errors import CalendarAuthError
from integrations.calendar_client import (
    GoogleCalendarClient,
    build_calendar_service,
)


class CredentialsProvider(Protocol):
    """Источник авторизованных Google credentials."""

    def get_credentials(self) -> Any:
        """Вернуть объект credentials, пригодный для googleapiclient."""


class MissingCredentialsProvider:
    """Заглушка на время, пока OAuth ещё не подключён."""

    def get_credentials(self) -> Any:
        raise CalendarAuthError(
            "Credentials provider не настроен",
            user_message=ERR_CREDENTIALS_MISSING,
        )


def create_calendar_client(
    credentials_provider: CredentialsProvider,
    calendar_id: str = "primary",
) -> GoogleCalendarClient:
    """Собрать Calendar-клиент из провайдера credentials."""

    credentials = credentials_provider.get_credentials()
    service = build_calendar_service(credentials)
    return GoogleCalendarClient(service, calendar_id=calendar_id)
