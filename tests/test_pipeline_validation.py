"""Pipeline validation tests use fake model output; no network is involved."""
import pytest

from course_assistant import pipeline
from course_assistant.guardrails import DECLINE_MESSAGE
from course_assistant.llm import LLMError


def fake_llm(monkeypatch, raw: dict) -> None:
    monkeypatch.setattr(pipeline.llm, "is_configured", lambda: True)
    monkeypatch.setattr(pipeline.llm, "complete_json", lambda system, user: raw)


def test_invented_citation_is_declined(monkeypatch) -> None:
    fake_llm(
        monkeypatch,
        {
            "answerable": True,
            "answer": "You can get an extension (§9).",
            "citations": ["§9"],
            "unanswered_part": None,
        },
    )
    result = pipeline.answer_question("Can I get an extension?")
    assert not result.answerable
    assert result.citations == []
    assert result.note and result.note.startswith("invalid_citation")


def test_answerable_without_citations_is_declined(monkeypatch) -> None:
    fake_llm(
        monkeypatch,
        {"answerable": True, "answer": "Yes.", "citations": [], "unanswered_part": None},
    )
    result = pipeline.answer_question("Can I get an extension?")
    assert not result.answerable
    assert result.note == "uncited_answer"


def test_ungrounded_number_is_declined(monkeypatch) -> None:
    fake_llm(
        monkeypatch,
        {
            "answerable": True,
            "answer": "You have 30 days of access left (§5).",
            "citations": ["§5"],
            "unanswered_part": None,
        },
    )
    result = pipeline.answer_question("How long do I have access?")
    assert not result.answerable
    assert result.note and result.note.startswith("ungrounded_number")


def test_grounded_answer_passes(monkeypatch) -> None:
    fake_llm(
        monkeypatch,
        {
            "answerable": True,
            "answer": "The pass mark is 70% (§3).",
            "citations": ["§3"],
            "unanswered_part": None,
        },
    )
    result = pipeline.answer_question("What score do I need to pass a quiz?")
    assert result.answerable
    assert result.citations == ["§3"]
    assert result.source == "llm"


def test_model_decline_always_uses_fixed_message(monkeypatch) -> None:
    fake_llm(
        monkeypatch,
        {
            "answerable": False,
            "answer": "The course costs $100 and refunds are available.",
            "citations": [],
            "unanswered_part": None,
        },
    )
    result = pipeline.answer_question("How much does the course cost?")
    assert not result.answerable
    assert result.text == DECLINE_MESSAGE


def test_llm_error_falls_back_to_offline(monkeypatch) -> None:
    monkeypatch.setattr(pipeline.llm, "is_configured", lambda: True)

    def broken(system: str, user: str) -> dict:
        raise LLMError("timeout")

    monkeypatch.setattr(pipeline.llm, "complete_json", broken)
    result = pipeline.answer_question("When are the live office hours?")
    assert result.answerable
    assert result.source == "offline"
    assert result.note == "llm_error_fallback"
    assert "§6" in result.citations


def test_partial_answer_keeps_unanswered_part(monkeypatch) -> None:
    fake_llm(
        monkeypatch,
        {
            "answerable": True,
            "answer": "Learners get two attempts per quiz (§3).",
            "citations": ["§3"],
            "unanswered_part": "The guide does not say what happens after both attempts fail.",
        },
    )
    result = pipeline.answer_question("What happens if I fail a quiz both times?")
    assert result.answerable
    assert result.unanswered_part
    assert "does not say" in result.unanswered_part


def test_pipeline_appends_missing_citation(monkeypatch) -> None:
    fake_llm(
        monkeypatch,
        {
            "answerable": True,
            "answer": "The pass mark is 70%.",
            "citations": ["§3"],
            "unanswered_part": None,
        },
    )
    result = pipeline.answer_question("What score do I need to pass a quiz?")
    assert result.answerable
    assert "(§3)" in result.text


def test_offline_mode_does_not_need_a_model(monkeypatch) -> None:
    monkeypatch.setattr(pipeline.llm, "is_configured", lambda: False)
    result = pipeline.answer_question("When are the live office hours?")
    assert result.answerable
    assert result.source == "offline"


def test_empty_question_is_declined(monkeypatch) -> None:
    monkeypatch.setattr(pipeline.llm, "is_configured", lambda: False)
    result = pipeline.answer_question("   ")
    assert not result.answerable
    assert result.text == DECLINE_MESSAGE
