from cosimche import Submission, compare_all
from cosimche.rare import Grams, rare_kgrams, shared_rare

SPEC = """
def load(path):
    with open(path) as handle:
        return [line.strip() for line in handle if line.strip()]
"""  # everyone writes this: shared by 5 > max_share, so not rare

HELPER_A = """
def safe_get(data, key, fallback):
    try:
        value = data[key] if key in data else fallback
    except (KeyError, TypeError, AttributeError):
        value = fallback
    return value if value is not None else fallback
"""
HELPER_B = HELPER_A.replace("safe_get", "fetch").replace("data", "d").replace("value", "v")  # copy + rename


def test_rare_shared_code_pairs_the_copiers_only():
    own = [
        "def total(rows):\n    return sum(len(r) for r in rows)\n",
        "class Counter:\n    def __init__(self):\n        self.n = 0\n",
        "while True:\n    break\n",
    ]
    subs = [
        Submission("Ana", [], SPEC + HELPER_A),
        Submission("Bob", [], SPEC + HELPER_B),
        Submission("Cy", [], SPEC + own[0]),
        Submission("Dee", [], SPEC + own[1]),
        Submission("Eve", [], SPEC + own[2]),
    ]
    pairs = {(p.a, p.b): p for p in compare_all(subs, use_focus=False, kgram=10, max_share=3)}

    copied = pairs["Ana", "Bob"]
    assert copied.rare > 30, copied
    assert copied.rare_snippet is not None
    assert "safe_get" in copied.rare_snippet and "open" not in copied.rare_snippet, copied.rare_snippet
    assert all(p.rare == 0 and p.rare_snippet is None for key, p in pairs.items() if key != ("Ana", "Bob"))


def test_rare_kgrams():
    # "xy" is in a, c, d, e: common. "ab" is in a and b only: rare.
    # "yz" is in a and e only, but overlaps the common "xy": dropped as a boundary artefact.
    streams = {"a": list("xyzab"), "b": list("pqab"), "c": list("xyw"), "d": list("xyv"), "e": list("xyz")}
    rare = rare_kgrams(streams, k=2, max_share=2)
    assert rare["a"] == {("a", "b"): [3]}
    assert rare["b"] == {("a", "b"): [2]}
    assert rare["c"] == rare["d"] == rare["e"] == {}


def test_rare_kgrams_counts_submissions_not_repeats():
    rare = rare_kgrams({"a": list("abab"), "b": list("ab")}, k=2, max_share=2)
    assert rare["a"][("a", "b")] == [0, 2]  # twice in a, but only 2 submissions share it


def test_shared_rare_counts_covered_tokens_and_picks_longest_run():
    a_tokens = list("abcdefghij")
    a: Grams = {("a", "b"): [0], ("b", "c"): [1], ("g", "h"): [6], ("x", "y"): [8]}
    b: Grams = {("a", "b"): [5], ("b", "c"): [6], ("g", "h"): [0]}
    assert shared_rare(a, b, a_tokens, k=2) == (5, "a b c")  # covers 0-2 and 6-7; ("x","y") not in b
    assert shared_rare(a, {}, a_tokens, k=2) == (0, None)
