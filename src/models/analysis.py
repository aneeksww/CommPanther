"""Результат ИИ-анализа письма.

Модель описывает, что бизнес-логика знает о письме после анализа:
категорию, дедлайн и уверенность в нём. Решение о создании события
Calendar принимает не анализатор, а доменная модель и прикладной сервис.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from models.deadline import Deadline


class EmailCategory(str, Enum):
    """Категория письма, которую вернул анализатор."""

    MEETING = "meeting"
    TASK = "task"
    BILLING = "billing"
    NEWSLETTER = "newsletter"
    PERSONAL = "personal"
    OTHER = "other"

    @property
    def label(self) -> str:
        return {
            EmailCategory.MEETING: "Встреча",
            EmailCategory.TASK: "Задача",
            EmailCategory.BILLING: "Счёт",
            EmailCategory.NEWSLETTER: "Рассылка",
            EmailCategory.PERSONAL: "Личное",
            EmailCategory.OTHER: "Прочее",
        }[self]


class DeadlineConfidence(str, Enum):
    """Насколько анализатор уверен в найденном дедлайне."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    NONE = "none"

    @property
    def is_trusted(self) -> bool:
        """Достаточно ли уверенности, чтобы создавать событие."""

        return self in (DeadlineConfidence.HIGH, DeadlineConfidence.MEDIUM)


@dataclass(frozen=True, slots=True)
class AnalysisResult:
    """Результат анализа одного письма.

    Бизнес-правило: событие Calendar создаётся только для дедлайна,
    который подтверждён и найден с достаточной уверенностью.
    """

    category: EmailCategory = EmailCategory.OTHER
    deadline: Deadline = field(default_factory=Deadline.absent)
    confidence: DeadlineConfidence = DeadlineConfidence.NONE
    summary: str = ""
    requires_action: bool = False

    @property
    def has_actionable_deadline(self) -> bool:
        return self.deadline.is_actionable and self.confidence.is_trusted

    @property
    def category_label(self) -> str:
        return self.category.label
