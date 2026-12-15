"""Unit-тесты состояний сервиса и доступности кнопок (этап 5)."""

from __future__ import annotations

import pytest

from commpanther.constants import (
    STATUS_ERROR,
    STATUS_PROCESSING,
    STATUS_RUNNING,
    STATUS_STOPPED,
)
from ui.state import ServiceState


@pytest.mark.parametrize(
    ("state", "label"),
    [
        (ServiceState.STOPPED, STATUS_STOPPED),
        (ServiceState.RUNNING, STATUS_RUNNING),
        (ServiceState.PROCESSING, STATUS_PROCESSING),
        (ServiceState.ERROR, STATUS_ERROR),
    ],
)
def test_state_labels(state: ServiceState, label: str) -> None:
    assert state.label == label


@pytest.mark.parametrize(
    ("state", "can_start", "can_stop", "can_process"),
    [
        (ServiceState.STOPPED, True, False, False),
        (ServiceState.RUNNING, False, True, True),
        (ServiceState.PROCESSING, False, True, False),
        (ServiceState.ERROR, True, False, False),
    ],
)
def test_button_availability(
    state: ServiceState,
    can_start: bool,
    can_stop: bool,
    can_process: bool,
) -> None:
    assert state.can_start is can_start
    assert state.can_stop is can_stop
    assert state.can_process_now is can_process


def test_each_state_has_visible_label_and_color() -> None:
    for state in ServiceState:
        assert state.label
        assert state.color.startswith("#")
