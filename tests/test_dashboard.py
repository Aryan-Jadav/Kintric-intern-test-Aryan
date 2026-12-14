"""Dashboard tests: no browser, no network, no real model call."""
import pytest

from course_assistant.pipeline import Answer
from dashboard.app import create_app


@pytest.fixture()
def client():
    app = create_app()
    app.config.update(TESTING=True)
    with app.test_client() as test_client:
        yield test_client


def test_index_renders_the_assistant_and_guide(client) -> None:
    response = client.get("/")
    body = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "Kintric Course Assistant" in body
    assert "Access deadline" in body
    assert "What the guide covers" in body
    assert "§1" in body and "§6" in body


def test_health_reports_mode_and_guide_version(client) -> None:
    response = client.get("/api/health")
    data = response.get_json()
    assert response.status_code == 200
    assert data["ok"] is True
    assert data["llm_configured"] is (data["model"] is not None)
    assert len(data["guide_hash"]) == 8


def test_ask_matches_pipeline_answer(client, monkeypatch) -> None:
    calls = {}

    def fake_answer_question(question: str, *, use_llm: bool | None = None) -> Answer:
        calls["question"] = question
        calls["use_llm"] = use_llm
        return Answer(
            answerable=True,
            text="You get two attempts per quiz (§3).",
            citations=["§3"],
            unanswered_part=None,
            source="llm",
        )

    monkeypatch.setattr("dashboard.app.answer_question", fake_answer_question)
    response = client.post(
        "/api/ask", json={"question": "  How many   attempts do I get?  "}
    )
    data = response.get_json()
    assert response.status_code == 200
    assert calls == {"question": "How many attempts do I get?", "use_llm": None}
    assert data["answerable"] is True
    assert data["citations"] == ["§3"]
    assert data["source"] == "llm"


def test_ask_can_force_offline_mode(client, monkeypatch) -> None:
    calls = {}

    def fake_answer_question(question: str, *, use_llm: bool | None = None) -> Answer:
        calls["use_llm"] = use_llm
        return Answer(True, "Offline answer.", ["§1"], None, "offline")

    monkeypatch.setattr("dashboard.app.answer_question", fake_answer_question)
    response = client.post(
        "/api/ask", json={"question": "How long does it take?", "offline": True}
    )
    assert response.status_code == 200
    assert calls["use_llm"] is False


def test_ask_rejects_missing_question(client) -> None:
    response = client.post("/api/ask", json={"question": "   "})
    assert response.status_code == 400
    assert "enter a question" in response.get_json()["error"].lower()


def test_ask_rejects_overlong_question(client) -> None:
    response = client.post("/api/ask", json={"question": "x" * 501})
    assert response.status_code == 400
    assert "500" in response.get_json()["error"]


def test_ask_rejects_non_json_body(client) -> None:
    response = client.post("/api/ask", data="not json", content_type="text/plain")
    assert response.status_code == 400
    assert "json" in response.get_json()["error"].lower()


def test_offline_answer_works_without_a_model(client) -> None:
    response = client.post(
        "/api/ask",
        json={"question": "What score do I need to pass a quiz?", "offline": True},
    )
    data = response.get_json()
    assert response.status_code == 200
    assert data["answerable"] is True
    assert "70%" in data["text"]
    assert "§3" in data["citations"]
    assert data["source"] == "offline"


def test_access_deadline_is_deterministic(client) -> None:
    response = client.post(
        "/api/access",
        json={"enrolled": "2026-10-01", "today": "2026-12-14"},
    )
    data = response.get_json()
    assert response.status_code == 200
    assert data["access_ends"] == "2026-12-24"
    assert data["access_ends_display"] == "24 December 2026"
    assert data["days_left"] == 10
    assert data["state"] == "closing_soon"
    assert data["citations"] == ["§5"]


def test_access_extension_adds_four_weeks(client) -> None:
    response = client.post(
        "/api/access",
        json={
            "enrolled": "2026-10-01",
            "today": "2026-12-14",
            "extension_used": True,
        },
    )
    data = response.get_json()
    assert response.status_code == 200
    assert data["access_ends"] == "2027-01-21"
    assert data["state"] == "active"


def test_access_rejects_a_future_enrolment(client) -> None:
    response = client.post(
        "/api/access",
        json={"enrolled": "2026-12-15", "today": "2026-12-14"},
    )
    assert response.status_code == 400
    assert "future" in response.get_json()["error"].lower()


def test_access_rejects_a_bad_date(client) -> None:
    response = client.post("/api/access", json={"enrolled": "14/12/2026"})
    assert response.status_code == 400
    assert "YYYY-MM-DD" in response.get_json()["error"]


def test_security_headers_are_present(client) -> None:
    page = client.get("/")
    api = client.post("/api/access", json={"enrolled": "2026-10-01"})
    assert page.headers["X-Content-Type-Options"] == "nosniff"
    assert page.headers["X-Frame-Options"] == "DENY"
    assert "default-src 'self'" in page.headers["Content-Security-Policy"]
    assert api.headers["Cache-Control"] == "no-store"
