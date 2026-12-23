#!/usr/bin/env python3
"""
Cross-submission similarity check for Python homework submissions.

Standalone, standard library only. Meant as a starting point for a pygrader check.

Pipeline
--------
1. Discover submissions: one folder per student under a root directory.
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
6. Find rare shared code: runs of --kgram renamed tokens that only 2..--max-share
   submissions contain. Code the spec did not dictate but a small group wrote the same
   way, e.g. a defensive pattern nobody was asked for. Reported per pair as the number
   of tokens covered, with the longest shared stretch.
7. Report distribution stats (median / p90 / max) and the top pairs, as text or JSON.

Interpreting scores
-------------------
Absolute values depend on how narrow the assignment is. Compare a pair against the
cohort median: a narrow spec may have a median of ~0.5-0.6, so 0.8 alone means
little, while a pair at 0.9+ (renamed) that is also an outlier in --focus mode and
shares a long stretch of rare code is worth reading by hand. The score is a lead, not a verdict.

Usage
-----
    cosimche ROOT [--id-pattern REGEX] [--ignore-class LLM ScriptedLLM]
                  [--focus Agent ToolRegistry] [--kgram 15] [--max-share 3]
                  [--top 15] [--min-score 0.0] [--format text|json]

Example (HW2 2026):
    cosimche ~/homeworks-solutions-2026/hw2/hw2 \
        --ignore-class LLM ScriptedLLM --focus Agent ToolRegistry
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from cosimche.compare import compare_all
from cosimche.discovery import DEFAULT_EXCLUDE_FILES, DEFAULT_ID_PATTERN
from cosimche.report import build_report, print_text
from cosimche.submissions import load_submissions


def main(argv: list[str] | None = None) -> int:
    """Run the command line tool: load the submissions, compare every pair and print the report.

    Args:
        argv: Command line arguments without the program name; None means use sys.argv.

    Returns:
        The exit code: 0 on success, 1 if there are fewer than two submissions to compare.
        Invalid arguments exit through argparse (SystemExit).
    """
    parser = argparse.ArgumentParser(
        description=__doc__.split("\n\n")[1], formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("root", type=Path, help="folder containing one subfolder per submission")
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
    parser.add_argument("--kgram", type=int, default=15, help="tokens per run when looking for rare shared code")
    parser.add_argument(
        "--max-share",
        type=int,
        default=3,
        help="a run is rare if at most this many submissions have it; keep well below the cohort size",
    )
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
    )
    if len(submissions) < 2:
        print("Need at least two submissions with Python files.", file=sys.stderr)
        return 1

    pairs = compare_all(submissions, use_focus=args.focus != [], kgram=args.kgram, max_share=args.max_share)
    report = build_report(submissions, empty, pairs, args.top, args.min_score)

    if args.format == "json":
        json.dump(report, sys.stdout, ensure_ascii=False, indent=2)
        print()
    else:
        print_text(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
