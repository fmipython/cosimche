"""Summarise pair scores and print them."""

from __future__ import annotations

import statistics
from dataclasses import asdict

from cosimche.compare import PairScore
from cosimche.submissions import Submission


def distribution(values: list[float]) -> dict[str, float]:
    """Summarise a list of scores across the cohort.

    Args:
        values: The scores of all pairs for one metric.

    Returns:
        The "median", "p90" and "max", rounded to 3 decimals; an empty dict if there are no values.
    """
    if values == []:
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
    """Collect the cohort statistics and the top pairs per metric into a JSON-serialisable report.

    Args:
        submissions: The compared submissions.
        empty: IDs of students with no Python files.
        pairs: The scores of all pairs.
        top: Maximum number of pairs to list per metric.
        min_score: Hide pairs below this score; not applied to "rare", which is a token count.

    Returns:
        A dict with the submission and pair counts, students without files, parse errors, and the
        "stats" and "top_pairs" per metric. Metrics with no values are left out.
    """
    metrics = ["raw", "renamed", "focus_raw", "focus_renamed", "rare"]
    stats = {}
    top_pairs = {}
    for metric in metrics:
        values = [getattr(p, metric) for p in pairs if getattr(p, metric) is not None]
        if values == []:
            continue

        stats[metric] = distribution(values)

        ranked = sorted(
            (p for p in pairs if getattr(p, metric) is not None), key=lambda p: getattr(p, metric), reverse=True
        )
        floor = 1 if metric == "rare" else min_score  # rare is a token count; 0 means nothing shared
        top_pairs[metric] = [asdict(p) for p in ranked[:top] if getattr(p, metric) >= floor]

    return {
        "submissions": len(submissions),
        "pairs": len(pairs),
        "no_python_files": empty,
        "parse_errors": {s.student_id: s.parse_error for s in submissions if s.parse_error is not None},
        "stats": stats,
        "top_pairs": top_pairs,
    }


def print_text(report: dict) -> None:
    """Print a report to stdout in human-readable form.

    Args:
        report: The report, as returned by build_report.
    """
    print(f"Submissions: {report['submissions']}  Pairs: {report['pairs']}")
    if report["no_python_files"] != []:
        print(f"No Python files found: {', '.join(report['no_python_files'])}")
    if report["parse_errors"] != {}:
        print("Could not parse (compared as raw text):")
        for student, error in report["parse_errors"].items():
            print(f"  {student}: {error}")

    for metric, stats in report["stats"].items():
        print(f"\n== {metric}  (median {stats['median']}, p90 {stats['p90']}, max {stats['max']})")
        for p in report["top_pairs"][metric]:
            if metric == "rare":
                print(f"  {p['rare']:4d}  {p['a']}  <>  {p['b']}   renamed {p['renamed']:.2f}")
                print(f"        {p['rare_snippet'][:100]}")
                continue

            extra = ""
            if p["focus_raw"] is not None and not metric.startswith("focus"):
                extra = f"   focus {p['focus_raw']:.2f}/{p['focus_renamed']:.2f}"
            if p["rare"] != 0:
                extra += f"   rare {p['rare']}"

            print(f"  {p[metric]:.2f}  {p['a']}  <>  {p['b']}{extra}")
