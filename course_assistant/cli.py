"""Command-line interface for one-off questions and a small chat loop."""
from __future__ import annotations

import argparse
import re
import sys
from datetime import date

from .access import AccessStatus, access_status
from .pipeline import Answer, answer_question

ACCESS_TOPIC = re.compile(
    r"\b(deadline|access|extension|expire|expires|expired|time\s+left|more\s+time|ended|enrol)\b",
    re.I,
)


def _configure_console() -> None:
    """Keep the section sign readable on Windows terminals that default to cp1252."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass


def _print_answer(question: str, answer: Answer) -> None:
    sources = ", ".join(answer.citations) if answer.citations else "none"
    print(f"Q: {question}")
    print(f"A: {answer.text}")
    print(f"Sources: {sources}            (mode: {answer.source})")


def _print_access(status: AccessStatus) -> None:
    print(f"Access ends: {status.access_ends.isoformat()} ({status.days_left} days left)")
    print(f"Status: {status.state}")
    print(status.message)


def _parse_date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("use YYYY-MM-DD") from exc


def _maybe_access(
    question: str,
    enrolled: date | None,
    today: date | None,
    extension_used: bool,
) -> None:
    """Only add the nudge when the question is about deadlines or access."""
    if enrolled is None or not ACCESS_TOPIC.search(question):
        return
    try:
        status = access_status(enrolled, today or date.today(), extension_used)
    except ValueError as exc:
        print(f"\nAccess check: {exc}")
        return
    print()
    _print_access(status)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m course_assistant",
        description="Ask questions about the Data Literacy for Managers course guide.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    ask = subparsers.add_parser("ask", help="answer a single question")
    ask.add_argument("question", help="learner question")
    ask.add_argument("--offline", action="store_true", help="force retrieval-only mode")
    ask.add_argument("--enrolled", type=_parse_date, help="enrolment date (YYYY-MM-DD)")
    ask.add_argument("--today", type=_parse_date, help="override today (YYYY-MM-DD)")
    ask.add_argument("--extension-used", action="store_true")

    chat = subparsers.add_parser("chat", help="interactive question loop")
    chat.add_argument("--offline", action="store_true", help="force retrieval-only mode")

    access = subparsers.add_parser("access", help="check an access deadline")
    access.add_argument("--enrolled", type=_parse_date, required=True, help="YYYY-MM-DD")
    access.add_argument("--today", type=_parse_date, help="override today (YYYY-MM-DD)")
    access.add_argument("--extension-used", action="store_true")

    return parser


def _chat(use_llm: bool) -> None:
    print("Ask about the course guide. Blank line or 'quit' exits.")
    while True:
        try:
            question = input("Q: ")
        except (EOFError, KeyboardInterrupt):
            print()
            return
        if not question.strip() or question.strip().lower() in {"quit", "exit"}:
            return
        _print_answer(question, answer_question(question, use_llm=use_llm))
        print()


def main(argv: list[str] | None = None) -> int:
    _configure_console()
    args = _build_parser().parse_args(argv)
    if args.command == "ask":
        _print_answer(args.question, answer_question(args.question, use_llm=not args.offline))
        _maybe_access(args.question, args.enrolled, args.today, args.extension_used)
        return 0
    if args.command == "chat":
        _chat(use_llm=not args.offline)
        return 0
    if args.command == "access":
        try:
            status = access_status(
                args.enrolled, args.today or date.today(), args.extension_used
            )
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 2
        _print_access(status)
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
