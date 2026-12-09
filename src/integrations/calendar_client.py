"""Клиент Google Calendar и формирование события.

Модуль разделён на две части:

* чистые функции и dataclass-ы (``build_event``, ``CalendarEvent``) —
  их можно тестировать без сети и без Google API;
* ``GoogleCalendarClient`` — тонкая обёртка над сервисом Google Calendar,
  в который передаётся уже авторизованный ``service``. Авторизацию
  готовит общий модуль ``google_auth`` (зона ответственности С).

Клиент не создаёт события, если Calendar отключён или дедлайн не
подтверждён бизнес-логикой. Перед повторным созданием проверяется
существующий идентификатор события.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from datetime import datetime, timedelta, timezone
from typing import Any, Protocol

from commpanther.config import AppSettings
from commpanther.constants import (
    DEFAULT_EVENT_DURATION_MINUTES,
    ERR_CALENDAR_API,
    ERR_CALENDAR_DISABLED,
    ERR_CALENDAR_EMPTY_RESPONSE,
    ERR_CALENDAR_READ,
    ERR_DEADLINE_REQUIRED,
    ERR_DEADLINE_UNCONFIRMED,
    ERR_EVENT_DURATION,
    ERR_REMINDERS_RANGE,
    MAX_REMINDERS_COUNT,
    MIN_REMINDERS_COUNT,
    REMINDER_MINUTES,
)
from commpanther.errors import (
    CalendarAPIError,
    CalendarSkipped,
    CalendarValidationError,
    ConfigValidationError,
)
from models.calendar import CalendarCreationResult, CalendarEvent
from models.email import EmailMessage

logger = logging.getLogger(__name__)

# Обратная совместимость: раньше сведения о письме назывались EmailInfo.
# Теперь это полноценная доменная модель EmailMessage.
EmailInfo = EmailMessage


class CalendarClient(Protocol):
    """Интерфейс, от которого зависит бизнес-логика."""

    def create_event(self, event: CalendarEvent) -> str:
        """Создать событие и вернуть его идентификатор."""

    def event_exists(self, event_id: str) -> bool:
        """Проверить, существует ли событие с таким идентификатором."""


def reminder_offsets(count: int) -> tuple[int, ...]:
    """Вернуть смещения напоминаний для выбранного количества.

    ``0`` означает «без напоминаний». Google Calendar допускает не
    более пяти пользовательских напоминаний на событие.
    """

    if isinstance(count, bool) or not isinstance(count, int):
        raise CalendarValidationError(ERR_REMINDERS_RANGE)
    if not MIN_REMINDERS_COUNT <= count <= MAX_REMINDERS_COUNT:
        raise CalendarValidationError(ERR_REMINDERS_RANGE)
    return tuple(REMINDER_MINUTES[:count])


def _as_utc(value: datetime) -> datetime:
    """Привести время к UTC.

    Наивное время трактуется как локальное время компьютера — так же,
    как его увидел бы пользователь в интерфейсе.
    """

    if value.tzinfo is None:
        value = value.astimezone()
    return value.astimezone(timezone.utc)


def build_event(
    email: EmailInfo,
    deadline: datetime | None,
    *,
    deadline_confirmed: bool,
    settings: AppSettings,
    duration_minutes: int = DEFAULT_EVENT_DURATION_MINUTES,
    category: str | None = None,
) -> CalendarEvent:
    """Собрать событие из подтверждённого дедлайна.

    :raises CalendarSkipped: Calendar отключён или дедлайн не подтверждён.
    :raises CalendarValidationError: не хватает данных или они некорректны.
    """

    if not settings.calendar_enabled:
        raise CalendarSkipped(ERR_CALENDAR_DISABLED)
    if not deadline_confirmed:
        raise CalendarSkipped(ERR_DEADLINE_UNCONFIRMED)
    if deadline is None:
        raise CalendarValidationError(ERR_DEADLINE_REQUIRED)
    if (
        isinstance(duration_minutes, bool)
        or not isinstance(duration_minutes, int)
        or duration_minutes <= 0
    ):
        raise CalendarValidationError(ERR_EVENT_DURATION)

    try:
        settings.validate()
    except ConfigValidationError as exc:
        raise CalendarValidationError(exc.user_message) from exc

    if not email.message_id.strip():
        raise CalendarValidationError("Не указан идентификатор письма.")

    subject = email.subject.strip() or "Письмо без темы"
    summary = f"[{category}] {subject}" if category else subject

    start = _as_utc(deadline)
    end = start + timedelta(minutes=duration_minutes)

    description_lines = [
        f"Тема: {subject}",
        f"Отправитель: {email.sender.strip() or 'не указан'}",
    ]
    if category:
        description_lines.append(f"Категория: {category}")
    if email.source_url:
        description_lines.append(f"Ссылка на письмо: {email.source_url}")
    description_lines.append(f"Gmail ID: {email.message_id}")

    return CalendarEvent(
        summary=summary,
        start=start,
        end=end,
        description="\n".join(description_lines),
        source_url=email.source_url,
        reminders_minutes=reminder_offsets(settings.reminders_count),
        time_zone="UTC",
    )


def _is_not_found(exc: Exception) -> bool:
    """Распознать ответ 404 от Google API, не импортируя googleapiclient."""

    status = getattr(getattr(exc, "resp", None), "status", None)
    if status is None:
        status = getattr(exc, "status_code", None)
    if str(status) == "404":
        return True
    text = str(exc).lower()
    return "404" in text and "not found" in text


class GoogleCalendarClient:
    """Обёртка над авторизованным сервисом Google Calendar.

    ``service`` — объект, совместимый с
    ``googleapiclient.discovery.build("calendar", "v3", credentials=...)``.
    Он передаётся снаружи, поэтому клиент легко тестировать моками.
    """

    def __init__(
        self,
        service: Any,
        calendar_id: str = "primary",
        *,
        logger_: logging.Logger | None = None,
    ) -> None:
        self._service = service
        self._calendar_id = calendar_id
        self._logger = logger_ or logger

    def create_event(self, event: CalendarEvent) -> str:
        """Создать событие и вернуть его ID."""

        body = event.to_google_body()
        try:
            created = (
                self._service.events()
                .insert(calendarId=self._calendar_id, body=body)
                .execute()
            )
        except Exception as exc:  # noqa: BLE001 — граница внешнего API
            self._logger.exception("Google Calendar: ошибка создания события")
            raise CalendarAPIError(
                f"events.insert: {exc}",
                user_message=ERR_CALENDAR_API,
            ) from exc

        event_id = (created or {}).get("id")
        if not event_id:
            self._logger.error("Google Calendar вернул ответ без id: %r", created)
            raise CalendarAPIError(
                "events.insert: пустой id в ответе",
                user_message=ERR_CALENDAR_EMPTY_RESPONSE,
            )
        return str(event_id)

    def event_exists(self, event_id: str) -> bool:
        """Проверить событие по ID; 404 считается отсутствием."""

        if not event_id:
            return False
        try:
            self._service.events().get(
                calendarId=self._calendar_id,
                eventId=event_id,
            ).execute()
            return True
        except Exception as exc:  # noqa: BLE001 — граница внешнего API
            if _is_not_found(exc):
                return False
            self._logger.exception(
                "Google Calendar: ошибка проверки события %s", event_id
            )
            raise CalendarAPIError(
                f"events.get: {exc}",
                user_message=ERR_CALENDAR_READ,
            ) from exc

    def ensure_event(
        self,
        event: CalendarEvent,
        existing_event_id: str | None = None,
    ) -> CalendarCreationResult:
        """Создать событие, если оно ещё не было создано.

        Если передан ``existing_event_id`` и событие существует, повторный
        запрос в Calendar не выполняется.
        """

        if existing_event_id and self.event_exists(existing_event_id):
            return CalendarCreationResult(event_id=existing_event_id, created=False)

        return CalendarCreationResult(
            event_id=self.create_event(event),
            created=True,
        )


def build_calendar_service(credentials: Any) -> Any:
    """Создать сервис Google Calendar из готовых credentials.

    Импорт выполняется лениво: тесты и интерфейс работают без
    установленных Google-библиотек.
    """

    try:
        from googleapiclient.discovery import build
    except ImportError as exc:  # pragma: no cover - зависит от окружения
        from commpanther.constants import ERR_GOOGLE_LIBS_MISSING
        from commpanther.errors import CalendarAuthError

        raise CalendarAuthError(
            "googleapiclient не установлен",
            user_message=ERR_GOOGLE_LIBS_MISSING,
        ) from exc

    return build("calendar", "v3", credentials=credentials)


__all__: Sequence[str] = (
    "CalendarClient",
    "CalendarCreationResult",
    "CalendarEvent",
    "EmailInfo",
    "GoogleCalendarClient",
    "build_calendar_service",
    "build_event",
    "reminder_offsets",
)
