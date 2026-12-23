"""Find code that only a few submissions share.

Every run of k renamed tokens (a k-gram) is counted across the cohort. A k-gram found in
2..max_share submissions is "rare": code the spec did not dictate but a small group wrote
identically. Two students sharing a long stretch of it is a lead even when the rest of
their files differs, which a whole-file ratio would dilute.
"""

from __future__ import annotations

from collections import Counter, defaultdict

Grams = dict[tuple[str, ...], list[int]]  # k-gram -> start positions in the token stream


def rare_kgrams(streams: dict[str, list[str]], k: int, max_share: int) -> dict[str, Grams]:
    """Find, per student, the k-grams that appear in 2..max_share submissions.

    Occurrences that overlap more widely shared code are dropped.

    Args:
        streams: Student ID -> renamed tokens of their submission.
        k: Tokens per k-gram.
        max_share: A k-gram is rare if at most this many submissions contain it.

    Returns:
        Student ID -> their rare k-grams with the start positions of each.
    """
    grams: dict[str, Grams] = {}
    for student, toks in streams.items():
        positions: Grams = defaultdict(list)
        for i in range(len(toks) - k + 1):
            positions[tuple(toks[i : i + k])].append(i)
        grams[student] = positions
    share = Counter(g for positions in grams.values() for g in positions)

    rare: dict[str, Grams] = {}
    for student, positions in grams.items():
        # A k-gram straddling common code and a generic opener ("... ] def ID ( ID") can be
        # rare by accident, so drop occurrences that overlap anything more widely shared.
        common = {
            i for g, pos in positions.items() if share[g] > max_share for start in pos for i in range(start, start + k)
        }

        rare[student] = {}
        for g, pos in positions.items():
            if 2 <= share[g] <= max_share:
                clean = [start for start in pos if common.isdisjoint(range(start, start + k))]
                if clean != []:
                    rare[student][g] = clean
    return rare


def shared_rare(a: Grams, b: Grams, a_tokens: list[str], k: int) -> tuple[int, str | None]:
    """Measure how much rare code two submissions share, and pick out the longest stretch of it.

    Args:
        a: Rare k-grams of the first submission.
        b: Rare k-grams of the second submission.
        a_tokens: Tokens of the first submission, used for the text of the longest stretch.
        k: Tokens per k-gram; must match the value used to build `a` and `b`.

    Returns:
        (number of tokens of `a` covered by shared rare k-grams, longest such stretch as text),
        or (0, None) if they share none.
    """
    covered: set[int] = set()
    for gram in a.keys() & b.keys():
        for start in a[gram]:
            covered.update(range(start, start + k))
    if covered == set():
        return 0, None

    ordered = sorted(covered)
    best, run_start = (0, 0), ordered[0]
    for prev, cur in zip(ordered, ordered[1:] + [-1]):
        if cur != prev + 1:
            if prev + 1 - run_start > best[1] - best[0]:
                best = (run_start, prev + 1)
            run_start = cur
    return len(covered), " ".join(a_tokens[best[0] : best[1]])
