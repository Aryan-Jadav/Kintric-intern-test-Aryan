"""Access-deadline tracker: plain date arithmetic, so it cannot hallucinate a date."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

ACCESS_WEEKS = 12
EXTENSION_WEEKS = 4
WARN_DAYS = 14  # assumption: nudge when 14 days or fewer remain


@dataclass
class AccessStatus:
    enrolled: date
    access_ends: date
    days_left: int
    state: str  # "active" | "closing_soon" | "ended"
    extension_used: bool
    message: str
    citations: list[str]


def _days_phrase(days: int) -> str:
    return f"{days} day" if days == 1 else f"{days} days"


def access_status(enrolled: date, today: date, extension_used: bool = False) -> AccessStatus:
    """Compute access state from §5. Raises ValueError for a future enrolment."""
    if enrolled > today:
        raise ValueError("The enrolment date cannot be in the future.")

    weeks = ACCESS_WEEKS + (EXTENSION_WEEKS if extension_used else 0)
    access_ends = enrolled + timedelta(weeks=weeks)
    days_left = (access_ends - today).days

    if today > access_ends:
        state = "ended"
    elif days_left <= WARN_DAYS:
        state = "closing_soon"
    else:
        state = "active"

    end_text = access_ends.strftime("%d %B %Y")
    if state == "ended":
        message = (
            f"Your access ended on {end_text}. Extensions cannot be granted after "
            "access has ended (§5). You can ask a mentor in the course discussion "
            "forum for help (§6)."
        )
        citations = ["§5", "§6"]
    elif state == "closing_soon" and not extension_used:
        message = (
            f"Your access ends on {end_text}, which is {_days_phrase(days_left)} from today. "
            "You can request one 4-week extension through the Help button on the course "
            "page before access ends (§5)."
        )
        citations = ["§5"]
    elif state == "closing_soon" and extension_used:
        message = (
            f"Your access ends on {end_text}, which is {_days_phrase(days_left)} from today. "
            "The course guide allows only one 4-week extension (§5)."
        )
        citations = ["§5"]
    else:
        message = (
            f"Your access is active until {end_text}. That is "
            f"{_days_phrase(days_left)} from today (§5)."
        )
        citations = ["§5"]

    return AccessStatus(
        enrolled=enrolled,
        access_ends=access_ends,
        days_left=days_left,
        state=state,
        extension_used=extension_used,
        message=message,
        citations=citations,
    )
