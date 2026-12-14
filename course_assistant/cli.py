"""Command-line interface for one-off questions and a small chat loop."""
from __future__ import annotations

import argparse
import sys

from .pipeline import Answer, answer_question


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


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m course_assistant",
        description="Ask questions about the Data Literacy for Managers course guide.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    ask = subparsers.add_parser("ask", help="answer a single question")
    ask.add_argument("question", help="learner question")
    ask.add_argument("--offline", action="store_true", help="force retrieval-only mode")

    chat = subparsers.add_parser("chat", help="interactive question loop")
    chat.add_argument("--offline", action="store_true", help="force retrieval-only mode")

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
        return 0
    if args.command == "chat":
        _chat(use_llm=not args.offline)
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
