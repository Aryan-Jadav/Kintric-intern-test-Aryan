"""A small, local-first web dashboard for the course assistant.

The dashboard is deliberately thin: it calls the same `answer_question` and
`access_status` functions as the CLI, so the browser cannot bypass the
guardrails, citation checks, or date arithmetic. It binds to localhost by
default and never exposes provider keys.
"""
from __future__ import annotations

import argparse
from dataclasses import asdict
from datetime import date

from flask import Flask, jsonify, render_template, request

from course_assistant import llm
from course_assistant.access import access_status
from course_assistant.guide import GUIDE, guide_hash
from course_assistant.pipeline import answer_question

MAX_QUESTION_CHARS = 500
MAX_BODY_BYTES = 32 * 1024


def create_app() -> Flask:
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = MAX_BODY_BYTES
    app.json.sort_keys = False

    @app.after_request
    def add_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; base-uri 'none'; form-action 'self'; "
            "frame-ancestors 'none'; img-src 'self' data:; "
            "script-src 'self'; style-src 'self'; connect-src 'self'"
        )
        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/")
    def index():
        return render_template(
            "index.html",
            guide=GUIDE,
            guide_hash=guide_hash(),
            llm_configured=llm.is_configured(),
            model_name=llm.model_name(),
            today=date.today().isoformat(),
        )

    @app.get("/api/health")
    def health():
        return jsonify(
            ok=True,
            llm_configured=llm.is_configured(),
            model=llm.model_name() or None,
            guide_hash=guide_hash(),
        )

    @app.post("/api/ask")
    def api_ask():
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return _error("Send a JSON object with a question.", 400)

        question = payload.get("question")
        if not isinstance(question, str) or not question.strip():
            return _error("Please enter a question.", 400)
        question = " ".join(question.split())
        if len(question) > MAX_QUESTION_CHARS:
            return _error(f"Questions are limited to {MAX_QUESTION_CHARS} characters.", 400)

        offline = payload.get("offline", False)
        if not isinstance(offline, bool):
            return _error("The offline flag must be true or false.", 400)

        try:
            answer = answer_question(question, use_llm=False if offline else None)
        except Exception:  # noqa: BLE001 - do not leak internals to the browser
            app.logger.exception("Dashboard question failed")
            return _error("The assistant could not answer that question.", 500)

        return jsonify(asdict(answer))

    @app.post("/api/access")
    def api_access():
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return _error("Send a JSON object with an enrolment date.", 400)

        try:
            enrolled = _parse_date(payload.get("enrolled"), "Enrolment date")
            as_of = _parse_date(payload.get("today"), "As-of date", required=False)
            extension_used = payload.get("extension_used", False)
            if not isinstance(extension_used, bool):
                raise ValueError("Extension-used must be true or false.")
            status = access_status(enrolled, as_of or date.today(), extension_used)
        except ValueError as exc:
            return _error(str(exc), 400)

        return jsonify(
            enrolled=status.enrolled.isoformat(),
            access_ends=status.access_ends.isoformat(),
            access_ends_display=status.access_ends.strftime("%d %B %Y"),
            days_left=status.days_left,
            state=status.state,
            extension_used=status.extension_used,
            message=status.message,
            citations=status.citations,
        )

    return app


def _parse_date(value, label: str, *, required: bool = True) -> date | None:
    if value is None or value == "":
        if required:
            raise ValueError(f"{label} is required.")
        return None
    if not isinstance(value, str):
        raise ValueError(f"{label} must be a date in YYYY-MM-DD format.")
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ValueError(f"{label} must be a date in YYYY-MM-DD format.") from None


def _error(message: str, status_code: int):
    return jsonify(error=message), status_code


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the course assistant dashboard.")
    parser.add_argument("--host", default="127.0.0.1", help="bind address (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="port (default: 8000)")
    parser.add_argument("--debug", action="store_true", help="enable Flask debug mode")
    args = parser.parse_args(argv)

    app = create_app()
    print(f"Dashboard: http://{args.host}:{args.port}")
    app.run(host=args.host, port=args.port, debug=args.debug, use_reloader=args.debug)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
