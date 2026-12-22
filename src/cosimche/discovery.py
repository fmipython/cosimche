"""Find submissions under a root folder and pick each student's solution files."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterator
from pathlib import Path

SKIP_PARTS = {"__MACOSX", ".venv", "venv", ".idea", ".vscode", ".mypy_cache", "__pycache__", ".git", ".pytest_cache"}
DEFAULT_EXCLUDE_FILES = r"^(test_.*|.*_test|try_.*|tests?)\.py$"
DEFAULT_ID_PATTERN = r"^([^_]+)_\d"  # Moodle: "<Name Surname>_<id>_assignsubmission_file"


def normalise(text: str) -> str:
    """NFC-normalise, so decomposed (macOS) names match \\w and compare equal."""
    return unicodedata.normalize("NFC", text)


def student_id_from(name: str, id_pattern: re.Pattern[str]) -> str:
    name = normalise(name)
    match = id_pattern.search(name)
    return match.group(1).strip() if match is not None else name


def _wanted(path: str, exclude: re.Pattern[str]) -> bool:
    parts = Path(path).parts
    return path.endswith(".py") and not any(p in SKIP_PARTS for p in parts) and exclude.match(Path(path).name) is None


def submission_files(entry: Path, exclude: re.Pattern[str]) -> list[Path]:
    """The solution files in a submission folder, sorted."""
    return [
        path for path in sorted(entry.rglob("*")) if path.is_file() and _wanted(str(path.relative_to(entry)), exclude)
    ]


def discover_submissions(
    root: Path, id_pattern: re.Pattern[str], exclude: re.Pattern[str]
) -> Iterator[tuple[str, list[Path]]]:
    """Yield (student_id, solution file paths) per submission folder; the list may be empty."""
    for entry in sorted(root.iterdir(), key=lambda p: normalise(p.name)):
        if not entry.is_dir() or entry.name in SKIP_PARTS:
            continue
        yield student_id_from(entry.name, id_pattern), submission_files(entry, exclude)
