from pathlib import Path

from cosimche import load_submissions_from_dict


def test_load_submissions_from_dict(tmp_path: Path):
    (tmp_path / "a.py").write_text("import os\nclass Stub:\n    pass\ndef f(x):\n    return x\n")
    (tmp_path / "b.py").write_text("def g(:\n")

    subs, empty = load_submissions_from_dict({"ana": [tmp_path / "a.py", str(tmp_path / "b.py")], "bob": []}, {"Stub"})

    assert empty == ["bob"]
    [ana] = subs
    assert ana.files == [str(tmp_path / "a.py"), str(tmp_path / "b.py")]
    assert "def f(x)" in ana.source and "import" not in ana.source and "Stub" not in ana.source
    assert ana.parse_error is not None
    assert "b.py" in ana.parse_error
