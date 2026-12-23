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
    """NFC-normalise, so decomposed (macOS) names match \\w and compare equal.

    Args:
        text: The text to normalise, e.g. a folder name.

    Returns:
        The text in NFC form.
    """
    return unicodedata.normalize("NFC", text)


def student_id_from(name: str, id_pattern: re.Pattern[str]) -> str:
    """Extract the student ID from a submission folder name.

    Args:
        name: The folder name; it is NFC-normalised before matching.
        id_pattern: Regex whose first group captures the ID.

    Returns:
        The captured ID without surrounding whitespace, or the whole normalised name if nothing matches.
    """
    name = normalise(name)
    match = id_pattern.search(name)
    return match.group(1).strip() if match is not None else name


def _wanted(path: str, exclude: re.Pattern[str]) -> bool:
    """Decide whether a file is part of the solution, rather than junk or a helper file.

    Args:
        path: File path relative to the submission folder.
        exclude: Regex for file names to skip.

    Returns:
        True for a .py file outside the SKIP_PARTS folders whose name does not match `exclude`.
    """
    parts = Path(path).parts
    return path.endswith(".py") and not any(p in SKIP_PARTS for p in parts) and exclude.match(Path(path).name) is None


def submission_files(entry: Path, exclude: re.Pattern[str]) -> list[Path]:
    """Find the solution files in a submission folder, searching recursively.

    Args:
        entry: The submission folder.
        exclude: Regex for file names to skip.

    Returns:
        The paths of the solution files, sorted.
    """
    return [
        path for path in sorted(entry.rglob("*")) if path.is_file() and _wanted(str(path.relative_to(entry)), exclude)
    ]


def discover_submissions(
    root: Path, id_pattern: re.Pattern[str], exclude: re.Pattern[str]
) -> Iterator[tuple[str, list[Path]]]:
    """Walk the submission folders directly under `root`, skipping junk folders and loose files.

    Args:
        root: Folder containing one subfolder per submission.
        id_pattern: Regex whose first group captures the student ID from the folder name.
        exclude: Regex for file names to skip.

    Yields:
        (student_id, solution file paths) per submission folder; the list may be empty.
    """
    for entry in sorted(root.iterdir(), key=lambda p: normalise(p.name)):
        if not entry.is_dir() or entry.name in SKIP_PARTS:
            continue
        yield student_id_from(entry.name, id_pattern), submission_files(entry, exclude)
