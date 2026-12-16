from cosimche import Submission, compare_all
from cosimche.compare import similarity, tokens

SOURCE = 'def add(a, b):\n    """Docs."""\n    # comment\n    return a + b\n'


def test_tokens_drop_comments_docstrings_and_layout():
    assert tokens(SOURCE, rename=False) == ["def", "add", "(", "a", ",", "b", ")", ":", "return", "a", "+", "b"]


def test_tokens_rename_identifiers_but_not_keywords():
    assert tokens(SOURCE, rename=True) == ["def", "ID", "(", "ID", ",", "ID", ")", ":", "return", "ID", "+", "ID"]


def test_raw_and_renamed_tokens_align():
    # rare.py relies on this: positions found in renamed tokens index the raw ones.
    assert len(tokens(SOURCE, rename=False)) == len(tokens(SOURCE, rename=True))


def test_tokens_keep_what_was_read_before_an_error():
    assert tokens("x = (1,\n", rename=False)[:2] == ["x", "="]


def test_similarity_bounds():
    assert similarity([], ["a"]) == 0.0
    assert similarity(["a", "b"], ["a", "b"]) == 1.0
    assert similarity(["a"], ["b"]) == 0.0


def test_compare_all_renamed_catches_copy_with_new_names():
    subs = [
        Submission("ana", [], "def add(a, b):\n    return a + b\n"),
        Submission("bob", [], "def plus(x, y):\n    return x + y\n"),
    ]
    [pair] = compare_all(subs, use_focus=False)
    assert (pair.a, pair.b) == ("ana", "bob")
    assert pair.raw < 1.0 and pair.renamed == 1.0
    assert pair.focus_raw is None and pair.focus_renamed is None


def test_compare_all_focus_only_when_both_have_it():
    subs = [
        Submission("ana", [], "x = 1", focus_source="class A:\n    pass\n"),
        Submission("bob", [], "x = 1", focus_source="class B:\n    pass\n"),
        Submission("cy", [], "x = 1"),
    ]
    pairs = {(p.a, p.b): p for p in compare_all(subs, use_focus=True)}
    assert pairs["ana", "bob"].focus_renamed == 1.0
    assert pairs["ana", "cy"].focus_raw is None
