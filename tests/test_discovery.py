import re
import unicodedata
from pathlib import Path

from cosimche.discovery import (
    DEFAULT_EXCLUDE_FILES,
    DEFAULT_ID_PATTERN,
    discover_submissions,
    student_id_from,
    submission_files,
)

ID = re.compile(DEFAULT_ID_PATTERN)
EXCLUDE = re.compile(DEFAULT_EXCLUDE_FILES)


def touch(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("x = 1\n")
    return path


def test_student_id_from_moodle_folder_name():
    assert student_id_from("Ana Petrova_123_assignsubmission_file", ID) == "Ana Petrova"


def test_student_id_from_decomposed_macos_name():
    decomposed = unicodedata.normalize("NFD", "Йордан_1_x")
    assert decomposed != "Йордан_1_x"
    assert student_id_from(decomposed, ID) == "Йордан"


def test_student_id_from_falls_back_to_whole_name():
    assert student_id_from("no-id-here", ID) == "no-id-here"


def test_submission_files_skips_junk_helpers_and_non_python(tmp_path: Path):
    keep = [touch(tmp_path / "main.py"), touch(tmp_path / "pkg" / "util.py")]
    for junk in [
        "__MACOSX/main.py",
        ".venv/lib/x.py",
        "test_main.py",
        "main_test.py",
        "try_it.py",
        "tests.py",
        "notes.txt",
    ]:
        touch(tmp_path / junk)
    assert submission_files(tmp_path, EXCLUDE) == sorted(keep)


def test_discover_submissions_yields_sorted_folders_only(tmp_path: Path):
    touch(tmp_path / "Bob_2_x" / "a.py")
    touch(tmp_path / "Ana_1_x" / "a.py")
    (tmp_path / "Cy_3_x").mkdir()  # no files: still reported, with an empty list
    touch(tmp_path / "__MACOSX" / "a.py")
    touch(tmp_path / "loose.py")

    found = list(discover_submissions(tmp_path, ID, EXCLUDE))

    assert [student for student, _ in found] == ["Ana", "Bob", "Cy"]
    assert found[0][1] == [tmp_path / "Ana_1_x" / "a.py"]
    assert found[2][1] == []
