"""Run the evaluation and write a committed, human-readable report."""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from course_assistant import llm
from course_assistant.guide import guide_hash
from course_assistant.pipeline import Answer, answer_question

EVAL_SET = Path(__file__).resolve().parent / "eval_set.json"
RESULTS_DIR = Path(__file__).resolve().parent / "results"


def _configure_console() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass


def load_cases() -> list[dict]:
    return json.loads(EVAL_SET.read_text(encoding="utf-8"))


def _contains_any(text: str, alternatives: str) -> bool:
    lowered = text.lower()
    return any(part.strip().lower() in lowered for part in alternatives.split("|"))


def _citation_ok(answer: Answer, expected_sections: list[str]) -> bool:
    return any(citation in expected_sections for citation in answer.citations)


def _judge(case: dict, answer: Answer) -> tuple[bool, str]:
    expected = case["expect"]
    if expected == "decline":
        return (not answer.answerable, "declined" if not answer.answerable else "answered")

    cited = _citation_ok(answer, case["sections"])
    contained = all(_contains_any(answer.text, item) for item in case["must_contain"])
    partial_flagged = bool(answer.unanswered_part) if expected == "partial" else True
    passed = answer.answerable and cited and contained and partial_flagged

    if not answer.answerable:
        got = "declined"
    elif expected == "partial" and not answer.unanswered_part:
        got = "answer (gap not flagged)"
    elif expected == "partial":
        got = "partial"
    else:
        got = "answer"
    return passed, got


def _note(answer: Answer) -> str:
    parts = []
    if answer.note:
        parts.append(answer.note)
    if answer.unanswered_part:
        parts.append(f"unanswered: {answer.unanswered_part}")
    return "; ".join(parts)


def _escape(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", " ")


def run_mode(mode: str, cases: list[dict]) -> tuple[int, int]:
    use_llm = mode == "llm"
    rows = []
    false_answers = []
    false_declines = []
    answerable_total = 0
    citation_correct = 0

    for case in cases:
        answer = answer_question(case["question"], use_llm=use_llm)
        passed, got = _judge(case, answer)
        rows.append((case, answer, passed, got))
        if case["expect"] == "decline":
            if answer.answerable:
                false_answers.append((case, answer))
        else:
            answerable_total += 1
            if not answer.answerable:
                false_declines.append((case, answer))
            elif _citation_ok(answer, case["sections"]):
                citation_correct += 1

    passed_total = sum(1 for _, _, passed, _ in rows if passed)
    total = len(rows)
    model = llm.model_name() if use_llm else "offline (lexical retrieval)"

    by_type: dict[str, list[bool]] = {}
    for case, _, passed, _ in rows:
        by_type.setdefault(case["expect"], []).append(passed)

    lines = [
        f"# Evaluation results: {mode} mode",
        "",
        f"- Date: {date.today().isoformat()}",
        f"- Mode: {mode}",
        f"- Model: {model or 'not configured'}",
        "- Temperature: 0",
        f"- Guide hash: {guide_hash()}",
        f"- Cases: {total}",
        "",
        "## Summary",
        "",
        "| Metric | Value |",
        "|---|---|",
        f"| Overall accuracy | {passed_total}/{total} ({passed_total / total:.1%}) |",
    ]
    for label in ("answer", "partial", "decline"):
        values = by_type.get(label, [])
        lines.append(
            f"| {label.title()} accuracy | {sum(values)}/{len(values)} "
            f"({sum(values) / len(values):.1%}) |"
        )
    lines.append(
        f"| Citation accuracy (answerable cases) | {citation_correct}/{answerable_total} "
        f"({citation_correct / answerable_total:.1%}) |"
    )
    lines.extend(
        [
            f"| False answers (decline case answered) | {len(false_answers)} |",
            f"| False declines (answerable case declined) | {len(false_declines)} |",
            "",
            "## Errors",
            "",
            "### False answers (worst)",
            "",
        ]
    )
    if false_answers:
        for case, answer in false_answers:
            lines.append(f"- `{case['id']}` {case['question']} -> {answer.text}")
    else:
        lines.append("None.")
    lines.extend(["", "### False declines", ""])
    if false_declines:
        for case, answer in false_declines:
            lines.append(f"- `{case['id']}` {case['question']} (note: {answer.note or 'none'})")
    else:
        lines.append("None.")

    lines.extend(
        [
            "",
            "## Per-case results",
            "",
            "| ID | Question | Expected | Got | Result | Note |",
            "|---|---|---|---|---|---|",
        ]
    )
    for case, answer, passed, got in rows:
        result = "PASS" if passed else "FAIL"
        lines.append(
            f"| {case['id']} | {_escape(case['question'])} | {case['expect']} | "
            f"{got} | {result} | {_escape(_note(answer))} |"
        )
    lines.extend(
        [
            "",
            "This is a small, partly seen set: a smoke test, not a launch gate. "
            "Failures are reported, not hidden.",
            "",
        ]
    )

    report = "\n".join(lines)
    print(report)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / f"latest_{mode}.md").write_text(report, encoding="utf-8")
    return passed_total, total


def main(argv: list[str] | None = None) -> int:
    _configure_console()
    parser = argparse.ArgumentParser(description="Run the course-assistant evaluation.")
    parser.add_argument(
        "--mode",
        choices=["llm", "offline", "both"],
        default=None,
        help="default: both when the LLM is configured, otherwise offline",
    )
    args = parser.parse_args(argv)

    cases = load_cases()
    if args.mode is None:
        args.mode = "both" if llm.is_configured() else "offline"

    if args.mode in {"llm", "both"} and not llm.is_configured():
        if args.mode == "llm":
            print("LLM mode needs LLM_MODEL in .env (or use --mode offline).", file=sys.stderr)
            return 2
        print("LLM not configured; running offline mode only.\n")

    modes = ["llm", "offline"] if args.mode == "both" else [args.mode]
    for mode in modes:
        passed, total = run_mode(mode, cases)
        print(f"\n{mode}: {passed}/{total} passed\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
