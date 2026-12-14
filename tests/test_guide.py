"""The guide must stay exactly the six supplied sections."""
import json
from pathlib import Path

from course_assistant.guide import VALID_IDS, guide_as_prompt_text, guide_hash, load_guide


def test_guide_has_six_sections() -> None:
    guide = load_guide()
    assert len(guide) == 6


def test_section_ids_are_one_to_six() -> None:
    assert VALID_IDS == {"§1", "§2", "§3", "§4", "§5", "§6"}


def test_no_section_text_is_empty() -> None:
    assert all(section.text.strip() for section in load_guide())


def test_prompt_text_contains_every_section() -> None:
    text = guide_as_prompt_text()
    for section_id in VALID_IDS:
        assert section_id in text


def test_hash_is_short_and_stable() -> None:
    first = guide_hash()
    assert len(first) == 8
    assert first == guide_hash()


def test_hash_ignores_line_endings_and_json_formatting(tmp_path: Path) -> None:
    sections = [{"id": s.id, "title": s.title, "text": s.text} for s in load_guide()]
    pretty = tmp_path / "pretty.json"
    pretty.write_text(json.dumps(sections, indent=2).replace("\n", "\r\n"), encoding="utf-8", newline="")
    compact = tmp_path / "compact.json"
    compact.write_text(
        json.dumps(sections, sort_keys=True, separators=(",", ":")), encoding="utf-8"
    )
    assert guide_hash(pretty) == guide_hash(compact) == guide_hash()
