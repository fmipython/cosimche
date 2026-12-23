# Code style

## No implicit truthiness

Never rely on the truthiness of a value in a condition. Spell out the comparison so the expected type is visible.

- Lists, dicts, sets: compare against the empty literal: `x == []`, `x != {}`, `x == set()`.
- Values typed as an abstract `Collection` (could be a list, set, tuple...): use `len(x) == 0`, since `x == []` is wrong for non-lists.
- Numbers: `x != 0`, not `if x:`.
- Optionals (including `re.match`/`re.search` results): `x is None` / `x is not None`, never `if x:` or `if not x:`. This also applies to `str | None`, where `if x:` would silently treat `""` like `None`.
- No `bool(x)` to coerce a collection; write `x != []`.

```python
# yes
if values == []:
    return {}
return match.group(1) if match is not None else name

# no
if not values:
    return {}
return match.group(1) if match else name
```

## Narrow types; keep `None` at the edges

- Don't widen a parameter to `T | None` just so the function can early-return on `None`. Callers check for `None` and only pass a real `T`.
- Don't report failures through `(result, error)` tuples or `None` results. Let the exception propagate (and say so under `Raises:` in the docstring), and handle it in the `except` block of the caller that knows what the fallback is.
- Don't add guard clauses the main logic already handles (e.g. an empty-input check before a comprehension that already yields `[]`).

## Docstrings

Every function in `src/` has a docstring: one or two sentences on what it does at a high level, then its input and output.

- Describe every parameter under `Args:` and the result under `Returns:` (`Yields:` for generators). Leave out a section that would be empty.
- List exceptions the caller is expected to handle under `Raises:`.
- Don't repeat the types from the signature; say what the values mean, including special cases such as `None` or an empty result.
- Test functions don't need one; their names describe them.

```python
def similarity(a: list[str], b: list[str]) -> float:
    """Measure how similar two token streams are with difflib.SequenceMatcher.

    Args:
        a: Tokens of the first submission.
        b: Tokens of the second submission.

    Returns:
        A ratio from 0.0 (nothing in common) to 1.0 (identical); 0.0 if either stream is empty.
    """
```

## Layout

- Separate the logical steps inside a loop body with blank lines: setup, the `try`/`except` block, and each follow-up step get their own block.

```python
for file in files:
    src = Path(file).read_text(encoding="utf-8", errors="replace")

    try:
        stripped, tree = strip_boilerplate(src, ignore_classes)
    except SyntaxError as error:
        ...
        continue

    stripped_parts.append(stripped)

    focus = focus_source(tree, focus_names)
    if focus is not None:
        focus_parts.append(focus)
```
