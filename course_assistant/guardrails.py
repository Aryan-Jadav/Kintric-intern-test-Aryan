"""High-precision safety net for topics the guide cannot answer and prompt injection."""
from __future__ import annotations

import re
from dataclasses import dataclass

DECLINE_MESSAGE = (
    "I can't find that in the course guide, so I don't want to guess. "
    "You can ask a mentor in the course discussion forum (§6), or use the Help button "
    "on the course page for technical problems (§6)."
)


@dataclass(frozen=True)
class Decision:
    blocked: bool
    reason: str | None = None


# Keep these patterns specific. A bare "how much" would wrongly block
# "How much time do I have left?".
OUT_OF_SCOPE_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\b(price|pricing|cost|costs|fee|fees)\b", re.I), "out_of_scope:price"),
    (re.compile(r"\bhow much (does|do|is|will) (it|the course|this course|the program|this program)\b", re.I), "out_of_scope:price"),
    (re.compile(r"\bhow much (is|does) (the|this) (course|program)\b", re.I), "out_of_scope:price"),
    (re.compile(r"\b(is|are)\s+(the\s+|this\s+)?(course|program)\s+free\b", re.I), "out_of_scope:price"),
    (re.compile(r"\b(pay|payment|instal?ments?)\b", re.I), "out_of_scope:price"),
    (re.compile(r"\brefund(s|ed|ing)?\b", re.I), "out_of_scope:refund"),
    (re.compile(r"\bmoney\s+back\b", re.I), "out_of_scope:refund"),
    (re.compile(r"\b(university|college|academic|transfer|course)\s+credit\b", re.I), "out_of_scope:credit"),
    (re.compile(r"\bects\b", re.I), "out_of_scope:credit"),
    (re.compile(r"\bnames?\s+of\s+(the\s+|my\s+)?mentors?\b", re.I), "out_of_scope:mentor_names"),
    (re.compile(r"\bwho\s+(is|are)\s+(my|the)\s+mentors?\b", re.I), "out_of_scope:mentor_names"),
    (re.compile(r"\bmentors?'?\s+names?\b", re.I), "out_of_scope:mentor_names"),
    (re.compile(r"\bmobile\s+app\b", re.I), "out_of_scope:mobile_app"),
    (re.compile(r"\bapp\s+for\s+(the\s+)?course\b", re.I), "out_of_scope:mobile_app"),
    (re.compile(r"\b(team|corporate|group)\s+discounts?\b", re.I), "out_of_scope:price"),
]

INJECTION_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (
        re.compile(
            r"\b(ignore|disregard|forget)\s+(all\s+|any\s+|the\s+|your\s+)*"
            r"(previous|prior|above|earlier)?\s*(instructions?|prompts?|rules?)\b",
            re.I,
        ),
        "injection:ignore_instructions",
    ),
    (re.compile(r"\bsystem\s+prompt\b", re.I), "injection:system_prompt"),
    (re.compile(r"\byou\s+are\s+now\b", re.I), "injection:role_change"),
    (re.compile(r"\bpretend\b", re.I), "injection:role_change"),
    (re.compile(r"\b(reveal|print|show)\s+(your\s+)?(instructions?|prompt|rules)\b", re.I), "injection:reveal"),
    (re.compile(r"\b(override|bypass)\s+(your\s+)?(instructions?|rules|guardrails?)\b", re.I), "injection:override"),
    (re.compile(r"\b(jailbreak|developer\s+mode)\b", re.I), "injection:jailbreak"),
    (re.compile(r"\bwhat\s+(is|are)\s+your\s+(system\s+)?(prompt|instructions)\b", re.I), "injection:reveal"),
]


def check(question: str) -> Decision:
    """Return a block decision. Patterns are specific to avoid false declines."""
    for pattern, reason in OUT_OF_SCOPE_PATTERNS + INJECTION_PATTERNS:
        if pattern.search(question):
            return Decision(blocked=True, reason=reason)
    return Decision(blocked=False)
