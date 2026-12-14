"""Load the course guide and expose its sections as citation-keyed data."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

GUIDE_PATH = Path(__file__).resolve().parent.parent / "data" / "course_guide.json"


@dataclass(frozen=True)
class Section:
    id: str
    title: str
    text: str


def load_guide() -> list[Section]:
    """Read the JSON guide once per call so the file is the single source of truth."""
    raw = json.loads(GUIDE_PATH.read_text(encoding="utf-8"))
    return [Section(**item) for item in raw]


GUIDE = load_guide()
VALID_IDS = frozenset(section.id for section in GUIDE)


def guide_as_prompt_text() -> str:
    """Render the whole guide for full-context prompting."""
    return "\n\n".join(f"{s.id} {s.title}: {s.text}" for s in GUIDE)


def guide_hash(path: Path | None = None) -> str:
    """Short content hash, stable across checkout line endings and JSON formatting."""
    raw = json.loads((path or GUIDE_PATH).read_text(encoding="utf-8"))
    canonical = json.dumps(raw, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:8]
