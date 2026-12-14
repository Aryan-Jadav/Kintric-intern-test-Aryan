"""Retrieval should find the obvious section for plain-language questions."""
from course_assistant.retrieval import extractive_answer, rank, tokenize


def top_section(question: str) -> str:
    ranked = rank(question)
    assert ranked, f"expected a match for: {question}"
    return ranked[0][0].id


def test_certificate_question_ranks_certificate_section() -> None:
    assert top_section("How do I get my certificate?") == "§4"


def test_extension_question_ranks_access_section() -> None:
    assert top_section("I need more time. Can I get an extension?") == "§5"


def test_office_hours_question_ranks_help_section() -> None:
    assert top_section("When are the live office hours?") == "§6"


def test_pass_mark_question_ranks_assessment_section() -> None:
    assert top_section("What score do I need to pass a quiz?") == "§3"


def test_module_order_question_ranks_modules_section() -> None:
    assert top_section("Do I have to take the modules in order?") == "§2"


def test_course_length_question_ranks_overview_section() -> None:
    assert top_section("How long does the course usually take?") == "§1"


def test_gibberish_returns_no_match() -> None:
    assert rank("flibbertigibbet zzzqx") == []


def test_tokenizer_joins_simple_plurals() -> None:
    assert "week" in tokenize("weeks")
    assert "quiz" in tokenize("quizzes")


def test_extractive_answer_includes_citation() -> None:
    result = extractive_answer("When are the live office hours?")
    assert result is not None
    text, ids = result
    assert ids == ["§6"]
    assert "(§6)" in text
