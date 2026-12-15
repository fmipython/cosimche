#!/usr/bin/env python3
"""
Cross-submission similarity check for Python homework submissions.

Standalone, standard library only. Meant as a starting point for a pygrader check.

Pipeline
--------
1. Discover submissions: one folder (or .zip) per student under a root directory.
   The student ID is taken from the folder name with a regex (NFC-normalised first,
   so macOS decomposed names such as "Андрей" still match).
2. Pick the solution file(s) per submission, skipping junk (__MACOSX, .venv, caches)
   and helper files (test_*.py, try_*.py by default).
3. Strip boilerplate that every student shares: imports, `if __name__ == "__main__"`
   blocks and any classes listed in --ignore-class (e.g. the provided LLM stub and the
   ScriptedLLM pasted from the spec).
4. Tokenise and compare every pair with difflib.SequenceMatcher, twice:
     raw      - tokens as written
     renamed  - every identifier replaced with "ID" (catches copy + rename)
   Comments and docstrings are ignored.
5. Optionally compare only selected classes/functions (--focus Agent ToolRegistry),
   which is sharper when most of the file is dictated by the assignment.
6. Optionally count "fingerprint" idioms (regexes) to find clusters that share
   unusual code, e.g. the same defensive pattern nobody was asked to write.
7. Report distribution stats (median / p90 / max) and the top pairs, as text or JSON.

Interpreting scores
-------------------
Absolute values depend on how narrow the assignment is. Compare a pair against the
cohort median: a narrow spec may have a median of ~0.5-0.6, so 0.8 alone means
little, while a pair at 0.9+ (renamed) that is also an outlier in --focus mode and
shares rare idioms is worth reading by hand. The score is a lead, not a verdict.

Usage
-----
    python similarity_check.py ROOT [--id-pattern REGEX] [--ignore-class LLM ScriptedLLM]
                               [--focus Agent ToolRegistry] [--fingerprints FILE.json]
                               [--top 15] [--min-score 0.0] [--format text|json]

Example (HW2 2026):
    python similarity_check.py ~/homeworks-solutions-2026/hw2/hw2 \
        --ignore-class LLM ScriptedLLM --focus Agent ToolRegistry \
        --fingerprints fingerprints_hw2.json
"""

from __future__ import annotations

import argparse
import ast
import io
import itertools
import json
import keyword
import re
import statistics
import sys
import tokenize
import unicodedata
import zipfile
from dataclasses import asdict, dataclass, field
from difflib import SequenceMatcher
from pathlib import Path

SKIP_PARTS = {"__MACOSX", ".venv", "venv", ".idea", ".vscode", ".mypy_cache", "__pycache__", ".git", ".pytest_cache"}
DEFAULT_EXCLUDE_FILES = r"^(test_.*|.*_test|try_.*|tests?)\.py$"
DEFAULT_ID_PATTERN = r"^([^_]+)_\d"  # Moodle: "<Name Surname>_<id>_assignsubmission_file"
TOKEN_SKIP = {
    tokenize.COMMENT,
    tokenize.NL,
    tokenize.NEWLINE,
    tokenize.INDENT,
    tokenize.DEDENT,
    tokenize.ENCODING,
    tokenize.ENDMARKER,
}


# --------------------------------------------------------------------------- data


@dataclass
class Submission:
    student_id: str
    files: list[str]
    source: str  # stripped source used for comparison
    focus_source: str | None = None  # only the --focus definitions
    parse_error: str | None = None  # set if the file could not be parsed (compared as raw text)
    fingerprints: list[str] = field(default_factory=list)


@dataclass
class PairScore:
    a: str
    b: str
    raw: float
    renamed: float
    focus_raw: float | None = None
    focus_renamed: float | None = None


# ---------------------------------------------------------------------- discovery


def normalise(text: str) -> str:
    """NFC-normalise, so decomposed (macOS) names match \\w and compare equal."""
    return unicodedata.normalize("NFC", text)


def student_id_from(name: str, id_pattern: re.Pattern[str]) -> str:
    name = normalise(name)
    match = id_pattern.search(name)
    return match.group(1).strip() if match else name


def _wanted(path: str, exclude: re.Pattern[str]) -> bool:
    parts = Path(path).parts
    return path.endswith(".py") and not any(p in SKIP_PARTS for p in parts) and not exclude.match(Path(path).name)


def read_submission_files(entry: Path, exclude: re.Pattern[str]) -> dict[str, str]:
    """Return {relative_path: source} for a submission folder or .zip (zips inside folders included)."""
    files: dict[str, str] = {}

    def from_zip(zip_path: Path, prefix: str = "") -> None:
        try:
            with zipfile.ZipFile(zip_path) as zf:
                for info in zf.infolist():
                    if not info.is_dir() and _wanted(info.filename, exclude):
                        files[prefix + info.filename] = zf.read(info).decode("utf-8", errors="replace")
        except zipfile.BadZipFile:
            pass

    if entry.is_file() and entry.suffix == ".zip":
        from_zip(entry)
        return files

    for path in sorted(entry.rglob("*")):
        rel = str(path.relative_to(entry))
        if path.is_file() and _wanted(rel, exclude):
            files[rel] = path.read_text(encoding="utf-8", errors="replace")

    # Only fall back to archives if the folder had no extracted .py files.
    if not files:
        for zip_path in sorted(entry.rglob("*.zip")):
            from_zip(zip_path, prefix=f"{zip_path.name}:")
    return files


# ----------------------------------------------------------------- preprocessing


def strip_boilerplate(source: str, ignore_classes: set[str]) -> tuple[str, ast.Module | None, str | None]:
    """Drop imports, __main__ blocks and ignored classes. Returns (source, tree, parse_error)."""
    try:
        tree = ast.parse(source)
    except SyntaxError as error:
        # Newer syntax than the running interpreter, or a genuinely broken file.
        return source, None, f"{error.msg} (line {error.lineno})"

    kept = []
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            continue
        if isinstance(node, ast.If) and "__main__" in ast.unparse(node.test):
            continue
        if isinstance(node, ast.ClassDef) and node.name in ignore_classes:
            continue
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            continue  # module docstring / commented-out code in a string
        kept.append(node)
    tree.body = kept
    # ast.unparse normalises formatting (quotes, spacing, line breaks) and drops comments.
    return ast.unparse(tree), tree, None


def focus_source(tree: ast.Module | None, names: set[str]) -> str | None:
    if tree is None or not names:
        return None
    nodes = [n for n in tree.body if isinstance(n, (ast.ClassDef, ast.FunctionDef)) and n.name in names]
    return ast.unparse(nodes) if nodes else None


def tokens(source: str, rename: bool) -> list[str]:
    out: list[str] = []
    try:
        for tok in tokenize.generate_tokens(io.StringIO(source).readline):
            if tok.type in TOKEN_SKIP:
                continue
            text = tok.string
            if tok.type == tokenize.STRING and text.lstrip("rbfuRBFU")[:3] in ('"""', "'''"):
                continue  # docstrings
            if rename and tok.type == tokenize.NAME and not keyword.iskeyword(text):
                text = "ID"
            out.append(text)
    except tokenize.TokenError, IndentationError, SyntaxError:
        pass  # keep whatever was tokenised so far
    return out


def similarity(a: list[str], b: list[str]) -> float:
    if not a or not b:
        return 0.0
    return SequenceMatcher(None, a, b, autojunk=False).ratio()


# ------------------------------------------------------------------- fingerprints


def load_fingerprints(path: str | None) -> dict[str, re.Pattern[str]]:
    """JSON file: {"label": "regex", ...}. Matched against the original (unstripped) source."""
    if not path:
        return {}
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return {label: re.compile(pattern, re.MULTILINE) for label, pattern in data.items()}


# --------------------------------------------------------------------------- core


def load_submissions(
    root: Path,
    id_pattern: re.Pattern[str],
    exclude: re.Pattern[str],
    ignore_classes: set[str],
    focus_names: set[str],
    fingerprints: dict[str, re.Pattern[str]],
) -> tuple[list[Submission], list[str]]:
    submissions: list[Submission] = []
    empty: list[str] = []

    for entry in sorted(root.iterdir(), key=lambda p: normalise(p.name)):
        if not (entry.is_dir() or entry.suffix == ".zip") or entry.name in SKIP_PARTS:
            continue
        student = student_id_from(entry.name, id_pattern)
        files = read_submission_files(entry, exclude)
        if not files:
            empty.append(student)
            continue

        stripped_parts, focus_parts, errors = [], [], []
        original = "\n".join(files.values())
        for rel, src in files.items():
            stripped, tree, error = strip_boilerplate(src, ignore_classes)
            stripped_parts.append(stripped)
            if error:
                errors.append(f"{rel}: {error}")
            focus = focus_source(tree, focus_names)
            if focus:
                focus_parts.append(focus)

        submissions.append(
            Submission(
                student_id=student,
                files=list(files),
                source="\n".join(stripped_parts),
                focus_source="\n".join(focus_parts) or None,
                parse_error="; ".join(errors) or None,
                fingerprints=[label for label, rx in fingerprints.items() if rx.search(original)],
            )
        )
    return submissions, empty


def compare_all(submissions: list[Submission], use_focus: bool) -> list[PairScore]:
    raw = {s.student_id: tokens(s.source, rename=False) for s in submissions}
    ren = {s.student_id: tokens(s.source, rename=True) for s in submissions}
    if use_focus:
        f_raw = {s.student_id: tokens(s.focus_source or "", rename=False) for s in submissions}
        f_ren = {s.student_id: tokens(s.focus_source or "", rename=True) for s in submissions}

    pairs = []
    for x, y in itertools.combinations(submissions, 2):
        a, b = x.student_id, y.student_id
        score = PairScore(a, b, round(similarity(raw[a], raw[b]), 3), round(similarity(ren[a], ren[b]), 3))
        if use_focus and f_raw[a] and f_raw[b]:
            score.focus_raw = round(similarity(f_raw[a], f_raw[b]), 3)
            score.focus_renamed = round(similarity(f_ren[a], f_ren[b]), 3)
        pairs.append(score)
    return pairs


def distribution(values: list[float]) -> dict[str, float]:
    if not values:
        return {}
    ordered = sorted(values)
    p90 = ordered[min(len(ordered) - 1, int(0.9 * len(ordered)))]
    return {
        "median": round(statistics.median(ordered), 3),
        "p90": round(p90, 3),
        "max": round(ordered[-1], 3),
    }


def build_report(
    submissions: list[Submission], empty: list[str], pairs: list[PairScore], top: int, min_score: float
) -> dict:
    metrics = ["raw", "renamed", "focus_raw", "focus_renamed"]
    stats = {}
    top_pairs = {}
    for metric in metrics:
        values = [getattr(p, metric) for p in pairs if getattr(p, metric) is not None]
        if not values:
            continue
        stats[metric] = distribution(values)
        ranked = sorted(
            (p for p in pairs if getattr(p, metric) is not None), key=lambda p: getattr(p, metric), reverse=True
        )
        top_pairs[metric] = [asdict(p) for p in ranked[:top] if getattr(p, metric) >= min_score]

    clusters: dict[str, list[str]] = {}
    for s in submissions:
        for label in s.fingerprints:
            clusters.setdefault(label, []).append(s.student_id)

    return {
        "submissions": len(submissions),
        "pairs": len(pairs),
        "no_python_files": empty,
        "parse_errors": {s.student_id: s.parse_error for s in submissions if s.parse_error},
        "stats": stats,
        "top_pairs": top_pairs,
        "fingerprint_clusters": clusters,
    }


def print_text(report: dict) -> None:
    print(f"Submissions: {report['submissions']}  Pairs: {report['pairs']}")
    if report["no_python_files"]:
        print(f"No Python files found: {', '.join(report['no_python_files'])}")
    if report["parse_errors"]:
        print("Could not parse (compared as raw text):")
        for student, error in report["parse_errors"].items():
            print(f"  {student}: {error}")

    for metric, stats in report["stats"].items():
        print(f"\n== {metric}  (median {stats['median']}, p90 {stats['p90']}, max {stats['max']})")
        for p in report["top_pairs"][metric]:
            extra = ""
            if p["focus_raw"] is not None and not metric.startswith("focus"):
                extra = f"   focus {p['focus_raw']:.2f}/{p['focus_renamed']:.2f}"
            print(f"  {p[metric]:.2f}  {p['a']}  <>  {p['b']}{extra}")

    if report["fingerprint_clusters"]:
        print("\n== fingerprints")
        for label, students in sorted(report["fingerprint_clusters"].items(), key=lambda kv: -len(kv[1])):
            print(f"  {label} ({len(students)}): {', '.join(students)}")


# ---------------------------------------------------------------------------- CLI


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__.split("\n\n")[1], formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("root", type=Path, help="folder containing one subfolder or .zip per submission")
    parser.add_argument(
        "--id-pattern",
        default=DEFAULT_ID_PATTERN,
        help="regex with one group, applied to the NFC-normalised folder name",
    )
    parser.add_argument("--exclude-files", default=DEFAULT_EXCLUDE_FILES, help="regex for .py file names to skip")
    parser.add_argument(
        "--ignore-class",
        nargs="*",
        default=[],
        help="top-level classes to drop before comparing (provided stubs, spec examples)",
    )
    parser.add_argument("--focus", nargs="*", default=[], help="also compare only these top-level classes/functions")
    parser.add_argument("--fingerprints", help='JSON file {"label": "regex"} of idioms to count')
    parser.add_argument("--top", type=int, default=15, help="pairs to show per metric")
    parser.add_argument("--min-score", type=float, default=0.0, help="hide pairs below this score")
    parser.add_argument("--format", choices=["text", "json"], default="text")
    args = parser.parse_args(argv)

    if not args.root.is_dir():
        parser.error(f"not a directory: {args.root}")

    submissions, empty = load_submissions(
        args.root,
        re.compile(args.id_pattern),
        re.compile(args.exclude_files),
        set(args.ignore_class),
        set(args.focus),
        load_fingerprints(args.fingerprints),
    )
    if len(submissions) < 2:
        print("Need at least two submissions with Python files.", file=sys.stderr)
        return 1

    pairs = compare_all(submissions, use_focus=bool(args.focus))
    report = build_report(submissions, empty, pairs, args.top, args.min_score)

    if args.format == "json":
        json.dump(report, sys.stdout, ensure_ascii=False, indent=2)
        print()
    else:
        print_text(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
