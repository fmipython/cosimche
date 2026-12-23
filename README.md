# cosimche

**Co**de **Sim**ilarity **Che**ck for Python homework submissions.

cosimche compares every pair of student submissions and points out the pairs worth reading by hand:
code that is the same after renaming identifiers, and stretches of unusual code that only a few students share.
It uses only the standard library.

Requires Python 3.12+.

## How it works

1. **Discover submissions.** One folder per student under a root directory. The student ID is
   taken from the folder name with a regex, after NFC normalisation, so names that macOS stores
   decomposed (`Андрей`, `José`) still match.
2. **Pick the solution files.** Every `.py` file in the folder, skipping junk (`__MACOSX`,
   `.venv`, `__pycache__`, `.git`, …) and helper files (`test_*.py`, `*_test.py`, `try_*.py`,
   `test.py`, `tests.py` by default).
3. **Strip boilerplate everyone shares.** Top-level imports, `if __name__ == "__main__"` blocks,
   module docstrings, and any classes you name (e.g. a stub handed out with the assignment).
   The rest is parsed and re-printed with `ast.unparse`, which normalises formatting and drops
   comments, so reformatting a copy does not hide it.
4. **Compare every pair** with `difflib.SequenceMatcher` on the token stream, twice:
   - `raw`: tokens as written
   - `renamed`: every identifier replaced with `ID`, which catches copy-and-rename

   Comments and docstrings are ignored.
5. **Focus (optional).** Also compare only selected top-level classes or functions. This is
   sharper when most of the file is dictated by the assignment.
6. **Rare shared code.** The renamed token stream is cut into overlapping runs of k tokens
   (default 15). A run that only 2 to `max_share` submissions contain (default 3) is code the
   assignment did not dictate but a few students wrote identically. For each pair, cosimche
   reports how many tokens of such code they share, plus the longest shared stretch. A run that
   overlaps code shared more widely is ignored, so the edge of the common code does not
   register as a match.
7. **Report** the median, 90th percentile and maximum for each metric, and the top pairs, as text or JSON.

### Interpreting the scores

Scores are relative to the cohort, not absolute. A narrow assignment can have a median of 0.5–0.6,
so 0.8 on its own means little. The pairs worth reading are those that:

- score far above the median on `renamed`,
- are also outliers in `focus` mode, and
- share a long stretch of rare code.

A score is a reason to look, not a verdict.

## Installation

```sh
uv tool install git+https://github.com/fmipython/cosimche   # the `cosimche` command
uv add git+https://github.com/fmipython/cosimche            # as a library in a uv project
pip install git+https://github.com/fmipython/cosimche       # or with pip
```

## Command line

```sh
cosimche ROOT [options]
```

`ROOT` is a folder with one subfolder per submission. The default ID pattern matches Moodle's
bulk download layout, `<Name Surname>_<id>_assignsubmission_file`.

| Option | Default | Meaning |
| --- | --- | --- |
| `--id-pattern REGEX` | `^([^_]+)_\d` | regex with one group that extracts the student ID from the folder name |
| `--exclude-files REGEX` | `^(test_.*\|.*_test\|try_.*\|tests?)\.py$` | `.py` file names to skip |
| `--ignore-class NAME …` | none | top-level classes to remove before comparing |
| `--focus NAME …` | none | also compare only these top-level classes or functions |
| `--kgram N` | `15` | tokens per run when looking for rare shared code |
| `--max-share N` | `3` | a run is rare if at most this many submissions contain it; keep it well below the number of submissions |
| `--top N` | `15` | pairs to show per metric |
| `--min-score X` | `0.0` | hide pairs scoring below this (does not apply to `rare`) |
| `--format text\|json` | `text` | output format |

Example:

```sh
cosimche ~/hw2-submissions --ignore-class LLM ScriptedLLM --focus Agent ToolRegistry
```

```text
Submissions: 41  Pairs: 820
No Python files found: Иван Иванов

== raw  (median 0.512, p90 0.634, max 0.912)
  0.91  Ana Petrova  <>  Bob Georgiev   focus 0.88/0.97   rare 212
  …

== renamed  (median 0.588, p90 0.701, max 0.981)
  0.98  Ana Petrova  <>  Bob Georgiev   focus 0.88/0.97   rare 212
  …

== focus_raw  (median 0.604, p90 0.742, max 0.88)
  …

== focus_renamed  (median 0.69, p90 0.811, max 0.97)
  …

== rare  (median 0, p90 0, max 212)
   212  Ana Petrova  <>  Bob Georgiev   renamed 0.98
        def safe_get ( data , key , fallback ) : try : value = data [ key ] if key in data else fallb
  …
```

Each line shows the score, the pair and, where available, its `focus` scores (raw/renamed) and
the number of `rare` tokens it shares. Under `rare`, the line below each pair shows the start of
the longest shared stretch, as tokens. Files that do not parse are still compared, as raw text,
and listed at the top.

The command exits with status 1 if fewer than two submissions contain Python files.

## Python library

```python
import re
from pathlib import Path

from cosimche import (
    DEFAULT_EXCLUDE_FILES,
    DEFAULT_ID_PATTERN,
    build_report,
    compare_all,
    load_submissions,
    print_text,
)

submissions, empty = load_submissions(
    Path("~/hw2-submissions").expanduser(),
    re.compile(DEFAULT_ID_PATTERN),
    re.compile(DEFAULT_EXCLUDE_FILES),
    ignore_classes={"LLM", "ScriptedLLM"},  # optional
    focus_names={"Agent", "ToolRegistry"},  # optional
)
pairs = compare_all(submissions, use_focus=True)  # kgram=15, max_share=3
report = build_report(submissions, empty, pairs, top=15, min_score=0.0)
print_text(report)
```

If your submissions are not laid out as one folder per student, for example because they come
from a database or an LMS API, pass the files directly. No discovery or file filtering happens;
every listed file is read.

```python
from cosimche import load_submissions_from_dict

submissions, empty = load_submissions_from_dict(
    {
        "ana": ["/data/ana/main.py", "/data/ana/utils.py"],
        "bob": ["/data/bob/main.py"],
        "cy": [],  # ends up in `empty`
    },
    ignore_classes={"LLM"},
)
```

### API

| Name | Description |
| --- | --- |
| `load_submissions(root, id_pattern, exclude, ignore_classes=(), focus_names=())` | Discover folders under `root` and load them. Returns `(submissions, ids_without_python_files)`. |
| `load_submissions_from_dict(paths, ignore_classes=(), focus_names=())` | Load `{student_id: [file paths]}`. Same return value. |
| `compare_all(submissions, use_focus, kgram=15, max_share=3)` | Score every pair. Returns `list[PairScore]`. |
| `build_report(submissions, empty, pairs, top, min_score)` | Summary statistics and top pairs as a JSON-serialisable `dict`. |
| `print_text(report)` | Print a report as text. |
| `Submission` | `student_id`, `files`, `source` (stripped), `focus_source`, `parse_error` |
| `PairScore` | `a`, `b`, `raw`, `renamed`, `focus_raw`, `focus_renamed`, `rare`, `rare_snippet` |
| `DEFAULT_ID_PATTERN`, `DEFAULT_EXCLUDE_FILES` | Default regexes (as strings) used by the CLI |

Scores are floats between 0 and 1, rounded to 3 decimal places. `focus_*` is `None` unless both students have the
focused definitions. `rare` is a token count; `rare_snippet` is `None` when it is 0.

### JSON report

`build_report` returns, and `--format json` prints:

```json
{
  "submissions": 41,
  "pairs": 820,
  "no_python_files": ["Иван Иванов"],
  "parse_errors": {"student": "path/to/file.py: invalid syntax (line 3)"},
  "stats": {"raw": {"median": 0.512, "p90": 0.634, "max": 0.912}, "renamed": {}, "rare": {}},
  "top_pairs": {"raw": [{"a": "…", "b": "…", "raw": 0.912, "renamed": 0.981, "focus_raw": null,
                         "focus_renamed": null, "rare": 212, "rare_snippet": "…"}]}
}
```

`stats` and `top_pairs` contain one entry for each metric that has values: `raw`, `renamed`,
`focus_raw`, `focus_renamed` and `rare`.

## Development

```sh
just test              # tests
just lint              # lint, format and type check, fixing what can be fixed
just lint-check        # the same checks without changing files, as run in CI
uv run cosimche ROOT   # run the CLI from the checkout
```

The recipes need [just](https://github.com/casey/just). Every pull request must change the version
(e.g. `uv version --bump patch`); merging to `main` tags it as `v<version>`.

## License

See [LICENSE](LICENSE).
