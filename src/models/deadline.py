"""Дедлайн как value object."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class Deadline:
    """Дедлайн и его достоверность.

    Бизнес-правило: в Google Calendar попадает только дедлайн с
    ``confirmed=True`` и конкретным временем.
    """

    value: datetime | None = None
    confirmed: bool = False

    @classmethod
    def confirmed_at(cls, value: datetime) -> Deadline:
        return cls(value=value, confirmed=True)

    @classmethod
    def unconfirmed_at(cls, value: datetime | None = None) -> Deadline:
        return cls(value=value, confirmed=False)

    @classmethod
    def absent(cls) -> Deadline:
        return cls(value=None, confirmed=False)

    @property
    def is_actionable(self) -> bool:
        return self.confirmed and self.value is not None

    @property
    def needs_clarification(self) -> bool:
        return not self.confirmed
