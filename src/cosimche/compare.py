"""Tokenise submissions and score every pair."""

from __future__ import annotations

import io
import itertools
import keyword
import tokenize
from dataclasses import dataclass
from difflib import SequenceMatcher

from cosimche.rare import rare_kgrams, shared_rare
from cosimche.submissions import Submission

TOKEN_SKIP = {
    tokenize.COMMENT,
    tokenize.NL,
    tokenize.NEWLINE,
    tokenize.INDENT,
    tokenize.DEDENT,
    tokenize.ENCODING,
    tokenize.ENDMARKER,
}


def compare_all(submissions: list[Submission], use_focus: bool, kgram: int = 15, max_share: int = 3) -> list[PairScore]:
    """Score every pair of submissions, both as written and with identifiers renamed, and find their rare shared code.

    Args:
        submissions: The submissions to compare.
        use_focus: Whether to also score the --focus definitions on their own.
        kgram: Tokens per run when looking for rare shared code.
        max_share: A run is rare if at most this many submissions contain it.

    Returns:
        One PairScore per unordered pair, in input order. The focus scores are None when `use_focus`
        is off or either submission has no focus code.
    """
    raw = {s.student_id: tokens(s.source, rename=False) for s in submissions}
    ren = {s.student_id: tokens(s.source, rename=True) for s in submissions}
    rare = rare_kgrams(ren, kgram, max_share)

    if use_focus:
        focus = {s.student_id: s.focus_source if s.focus_source is not None else "" for s in submissions}
        f_raw = {student: tokens(source, rename=False) for student, source in focus.items()}
        f_ren = {student: tokens(source, rename=True) for student, source in focus.items()}

    pairs = []
    for x, y in itertools.combinations(submissions, 2):
        a, b = x.student_id, y.student_id
        score = PairScore(a, b, round(similarity(raw[a], raw[b]), 3), round(similarity(ren[a], ren[b]), 3))

        if use_focus and f_raw[a] != [] and f_raw[b] != []:
            score.focus_raw = round(similarity(f_raw[a], f_raw[b]), 3)
            score.focus_renamed = round(similarity(f_ren[a], f_ren[b]), 3)

        # raw and renamed streams align token for token, so positions found on `ren` index `raw`.
        score.rare, score.rare_snippet = shared_rare(rare[a], rare[b], raw[a], kgram)
        pairs.append(score)
    return pairs


@dataclass
class PairScore:
    """Similarity scores of one pair of submissions, `a` and `b`."""

    a: str
    b: str
    raw: float
    renamed: float
    focus_raw: float | None = None
    focus_renamed: float | None = None
    rare: int = 0  # tokens of `a` in code only a few submissions share with `b`
    rare_snippet: str | None = None  # longest such stretch, as written by `a`


def tokens(source: str, rename: bool) -> list[str]:
    """Split Python source into tokens, ignoring comments, layout and triple-quoted strings.

    Args:
        source: The Python source; if it is malformed, the tokens before the error are kept.
        rename: Whether to replace every identifier with "ID", so renamed copies still match.

    Returns:
        The token texts in source order.
    """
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
    except (tokenize.TokenError, IndentationError, SyntaxError):
        pass  # keep whatever was tokenised so far
    return out


def similarity(a: list[str], b: list[str]) -> float:
    """Measure how similar two token streams are with difflib.SequenceMatcher.

    Args:
        a: Tokens of the first submission.
        b: Tokens of the second submission.

    Returns:
        A ratio from 0.0 (nothing in common) to 1.0 (identical); 0.0 if either stream is empty.
    """
    if a == [] or b == []:
        return 0.0
    return SequenceMatcher(None, a, b, autojunk=False).ratio()
