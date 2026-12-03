import pytest

from repair.patch import PatchError, extract_function, function_source, replace_function, same_code

SRC = '''import functools


def top(x):
    return x + 1


class Box:
    @functools.cache
    def size(self, a):
        return a * 2

    def other(self):
        return 0
'''


def test_function_source_includes_decorator_and_indent():
    assert function_source(SRC, "top") == "def top(x):\n    return x + 1\n"
    assert function_source(SRC, "Box.size").startswith("    @functools.cache\n    def size")


def test_extract_from_fenced_reply_with_prose():
    reply = "Bug: off by one.\n\n```python\ndef top(x):\n    return x + 2\n```\nDone."
    assert extract_function(reply, "top") == "def top(x):\n    return x + 2\n"


def test_extract_skips_bad_blocks_and_handles_methods_inside_a_class():
    reply = ("```python\ndef top(:\n```\n"
             "```python\nclass Box:\n    def size(self, a):\n        return a * 3\n```")
    assert extract_function(reply, "size") == "def size(self, a):\n    return a * 3\n"


def test_extract_without_fence_and_failure():
    assert extract_function("def top(x):\n    return 5\n", "top").startswith("def top")
    with pytest.raises(PatchError):
        extract_function("```python\ndef other():\n    pass\n```", "top")


def test_replace_top_level_function():
    out = replace_function(SRC, "top", "def top(x):\n    return x - 1\n")
    assert "return x - 1" in out and "return x + 1" not in out
    assert out.endswith(SRC[SRC.index("\n\nclass Box"):])


def test_replace_method_reindents_and_keeps_neighbours():
    out = replace_function(SRC, "Box.size", "@functools.cache\ndef size(self, a):\n    return a * 4\n")
    assert "    @functools.cache\n    def size(self, a):\n        return a * 4\n" in out
    assert "    def other(self):\n        return 0\n" in out
    assert function_source(out, "Box.other") == function_source(SRC, "Box.other")


def test_replace_rejects_broken_code():
    with pytest.raises(PatchError):
        replace_function(SRC, "top", "def top(x):\n  return x +\n")


def test_same_code_ignores_formatting():
    assert same_code("def f(a):\n    return a+1  # c\n", "def f(a):\n    return (a + 1)\n")
    assert not same_code("def f(a):\n    return a + 1\n", "def f(a):\n    return a - 1\n")
