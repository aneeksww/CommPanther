"""Письмо как доменная модель."""

from __future__ import annotations

from dataclasses import dataclass

from commpanther.constants import ERR_EMAIL_ID
from commpanther.errors import DomainValidationError

_FALLBACK_SUBJECT = "Письмо без темы"


@dataclass(frozen=True, slots=True)
class EmailMessage:
    """Минимальные данные письма, нужные бизнес-логике."""

    message_id: str
    subject: str
    sender: str
    source_url: str | None = None

    @property
    def display_subject(self) -> str:
        return self.subject.strip() or _FALLBACK_SUBJECT

    @property
    def has_source_url(self) -> bool:
        return bool(self.source_url and self.source_url.strip())

    def validate(self) -> EmailMessage:
        if not self.message_id.strip():
            raise DomainValidationError(ERR_EMAIL_ID)
        return self
