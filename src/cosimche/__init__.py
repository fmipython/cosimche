"""Cross-submission similarity check for Python homework submissions."""

from cosimche.compare import PairScore, compare_all
from cosimche.discovery import DEFAULT_EXCLUDE_FILES, DEFAULT_ID_PATTERN
from cosimche.report import build_report, print_text
from cosimche.submissions import Submission, load_submissions, load_submissions_from_dict

__all__ = [
    "DEFAULT_EXCLUDE_FILES",
    "DEFAULT_ID_PATTERN",
    "PairScore",
    "Submission",
    "build_report",
    "compare_all",
    "load_submissions",
    "load_submissions_from_dict",
    "print_text",
]
