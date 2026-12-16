import json
from pathlib import Path

import pytest

from cosimche.cli import main


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def test_json_report(tmp_path: Path, capsys):
    write(tmp_path / "Ana_1_x" / "a.py", "import os\nclass LLM:\n    pass\ndef add(a, b):\n    return a + b\n")
    write(tmp_path / "Bob_2_x" / "a.py", "def plus(x, y):\n    return x + y\n")
    (tmp_path / "Cy_3_x").mkdir()

    assert main([str(tmp_path), "--ignore-class", "LLM", "--format", "json"]) == 0

    report = json.loads(capsys.readouterr().out)
    assert report["no_python_files"] == ["Cy"]
    assert report["top_pairs"]["renamed"][0]["renamed"] == 1.0


def test_needs_two_submissions(tmp_path: Path, capsys):
    write(tmp_path / "Ana_1_x" / "a.py", "x = 1\n")
    assert main([str(tmp_path)]) == 1
    assert "at least two" in capsys.readouterr().err


def test_rejects_missing_root(tmp_path: Path):
    with pytest.raises(SystemExit):
        main([str(tmp_path / "nope")])
