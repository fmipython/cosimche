import pytest

from cosimche.preprocess import focus_source, strip_boilerplate

SOURCE = '''"""Module docstring."""
import os
from typing import Any

class LLM:
    pass

class Agent:
    def run(self):  # a comment
        return 'hi'

def helper():
    return 1

if __name__ == "__main__":
    Agent().run()
'''


def test_strip_boilerplate_drops_shared_parts():
    stripped, _ = strip_boilerplate(SOURCE, {"LLM"})

    for gone in ["docstring", "import", "LLM", "__main__", "comment"]:
        assert gone not in stripped, gone
    assert "class Agent" in stripped and "def helper" in stripped
    assert "return 'hi'" in stripped  # ast.unparse normalises quotes


def test_strip_boilerplate_raises_on_syntax_error():
    with pytest.raises(SyntaxError):
        strip_boilerplate("def broken(:\n", set())


def test_focus_source_selects_named_definitions():
    _, tree = strip_boilerplate(SOURCE, set())
    focus = focus_source(tree, {"Agent"})
    assert focus is not None
    assert "class Agent" in focus and "helper" not in focus


def test_focus_source_none_when_nothing_to_focus():
    _, tree = strip_boilerplate(SOURCE, set())
    assert focus_source(tree, set()) is None
    assert focus_source(tree, {"Missing"}) is None
