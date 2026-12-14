"""Fixed-date tests for the access tracker; no clock-dependent assertions."""
from datetime import date

import pytest

from course_assistant.access import WARN_DAYS, access_status


def test_twelve_weeks_from_october_first() -> None:
    status = access_status(date(2026, 10, 1), date(2026, 10, 2))
    assert status.access_ends == date(2026, 12, 24)


def test_ten_days_left_is_closing_soon() -> None:
    status = access_status(date(2026, 10, 1), date(2026, 12, 14))
    assert status.access_ends == date(2026, 12, 24)
    assert status.days_left == 10
    assert status.state == "closing_soon"
    assert "one 4-week extension" in status.message
    assert "Help button" in status.message
    assert "before access ends" in status.message
    assert status.citations == ["§5"]


def test_mid_course_is_active() -> None:
    status = access_status(date(2026, 10, 1), date(2026, 11, 1))
    assert status.state == "active"
    assert status.days_left > WARN_DAYS
    assert "active until" in status.message


def test_day_after_access_ends_is_ended() -> None:
    status = access_status(date(2026, 10, 1), date(2026, 12, 25))
    assert status.state == "ended"
    assert status.days_left == -1
    assert "Extensions cannot be granted after access has ended" in status.message
    assert status.citations == ["§5", "§6"]


def test_end_date_itself_is_still_closing_soon() -> None:
    status = access_status(date(2026, 10, 1), date(2026, 12, 24))
    assert status.days_left == 0
    assert status.state == "closing_soon"


def test_warning_boundary_is_inclusive() -> None:
    status = access_status(date(2026, 10, 1), date(2026, 12, 10))
    assert status.days_left == WARN_DAYS
    assert status.state == "closing_soon"


def test_extension_adds_four_weeks() -> None:
    status = access_status(date(2026, 10, 1), date(2026, 12, 14), extension_used=True)
    assert status.access_ends == date(2027, 1, 21)
    assert status.state == "active"


def test_used_extension_does_not_offer_another() -> None:
    status = access_status(date(2026, 10, 1), date(2027, 1, 15), extension_used=True)
    assert status.state == "closing_soon"
    assert "only one 4-week extension" in status.message
    assert "request one" not in status.message


def test_future_enrolment_raises() -> None:
    with pytest.raises(ValueError):
        access_status(date(2026, 12, 15), date(2026, 12, 14))
