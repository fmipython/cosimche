"""Load submissions: discover them and strip boilerplate."""

from __future__ import annotations

import re
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from cosimche.discovery import discover_submissions
from cosimche.preprocess import focus_source, strip_boilerplate


@dataclass
class Submission:
    """One student's solution, with the shared boilerplate stripped."""

    student_id: str
    files: list[str]
    source: str  # stripped source used for comparison
    focus_source: str | None = None  # only the --focus definitions
    parse_error: str | None = None  # set if the file could not be parsed (compared as raw text)


def load_submissions(
    root: Path,
    id_pattern: re.Pattern[str],
    exclude: re.Pattern[str],
    ignore_classes: Collection[str] = frozenset(),
    focus_names: Collection[str] = frozenset(),
) -> tuple[list[Submission], list[str]]:
    """Discover submission folders under `root`, then load them like load_submissions_from_dict.

    Args:
        root: Folder containing one subfolder per submission.
        id_pattern: Regex whose first group captures the student ID from the folder name.
        exclude: Regex for file names to skip.
        ignore_classes: Names of top-level classes to drop before comparing.
        focus_names: Names of top-level classes/functions to also extract on their own.

    Returns:
        (submissions, IDs of students with no files).
    """
    return load_submissions_from_dict(
        dict(discover_submissions(root, id_pattern, exclude)), ignore_classes, focus_names
    )


def load_submissions_from_dict(
    paths: Mapping[str, Sequence[str | Path]],
    ignore_classes: Collection[str] = frozenset(),
    focus_names: Collection[str] = frozenset(),
) -> tuple[list[Submission], list[str]]:
    """Read each student's files, strip the boilerplate and join them into one submission.

    Files that cannot be parsed are kept as raw text and noted in `parse_error`.

    Args:
        paths: Student ID -> paths of their solution files.
        ignore_classes: Names of top-level classes to drop before comparing.
        focus_names: Names of top-level classes/functions to also extract on their own.

    Returns:
        (submissions, IDs of students with no files).
    """
    submissions: list[Submission] = []
    empty: list[str] = []

    for student, files in paths.items():
        if len(files) == 0:
            empty.append(student)
            continue

        stripped_parts, focus_parts, errors = [], [], []

        for file in files:
            src = Path(file).read_text(encoding="utf-8", errors="replace")

            try:
                stripped, tree = strip_boilerplate(src, ignore_classes)
            except SyntaxError as error:
                # Newer syntax than the running interpreter, or a genuinely broken file.
                stripped_parts.append(src)
                errors.append(f"{file}: {error.msg} (line {error.lineno})")
                continue

            stripped_parts.append(stripped)

            focus = focus_source(tree, focus_names)
            if focus is not None:
                focus_parts.append(focus)

        submissions.append(
            Submission(
                student_id=student,
                files=[str(file) for file in files],
                source="\n".join(stripped_parts),
                focus_source="\n".join(focus_parts) if focus_parts != [] else None,
                parse_error="; ".join(errors) if errors != [] else None,
            )
        )
    return submissions, empty
