from cosimche import PairScore, Submission, build_report, print_text
from cosimche.report import distribution


def test_distribution():
    assert distribution([]) == {}
    assert distribution([0.1 * i for i in range(10)]) == {"median": 0.45, "p90": 0.9, "max": 0.9}


def make_report(min_score=0.0, top=15):
    subs = [Submission("ana", [], ""), Submission("bob", [], "", parse_error="b.py: oops"), Submission("cy", [], "")]
    pairs = [
        PairScore("ana", "bob", 0.9, 1.0, rare=40, rare_snippet="def safe_get ( d )"),
        PairScore("ana", "cy", 0.2, 0.3),
        PairScore("bob", "cy", 0.5, 0.6),
    ]
    return build_report(subs, ["dee"], pairs, top, min_score)


def test_build_report_ranks_and_filters():
    report = make_report(min_score=0.4, top=2)

    assert report["submissions"] == 3 and report["pairs"] == 3
    assert report["no_python_files"] == ["dee"]
    assert report["parse_errors"] == {"bob": "b.py: oops"}
    assert [(p["a"], p["b"]) for p in report["top_pairs"]["raw"]] == [("ana", "bob"), ("bob", "cy")]
    assert "focus_raw" not in report["stats"]  # no pair has focus scores


def test_build_report_rare_hides_pairs_sharing_nothing():
    report = make_report()
    assert [(p["a"], p["b"]) for p in report["top_pairs"]["rare"]] == [("ana", "bob")]


def test_print_text(capsys):
    print_text(make_report())
    out = capsys.readouterr().out
    assert "No Python files found: dee" in out
    assert "bob: b.py: oops" in out
    assert "0.90  ana  <>  bob   rare 40" in out
    assert "def safe_get ( d )" in out
