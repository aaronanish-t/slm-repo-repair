import pytest

from minilib.text import camel_to_snake, is_palindrome, slugify, truncate, wrap


def test_slugify():
    assert slugify("Hello, World!") == "hello-world"
    assert slugify("  Many   spaces  ") == "many-spaces"
    assert slugify("Python 3.13 released") == "python-3-13-released"


def test_truncate_short_text_unchanged():
    assert truncate("short", 10) == "short"
    assert truncate("exactly10!", 10) == "exactly10!"


def test_truncate_long_text():
    assert truncate("hello world", 8) == "hello..."
    assert truncate("hello world", 6, suffix="~") == "hello~"
    assert len(truncate("a" * 50, 20)) == 20


def test_truncate_width_equal_to_suffix():
    assert truncate("hello", 3) == "..."


def test_truncate_rejects_tiny_width():
    with pytest.raises(ValueError):
        truncate("hello", 2)


def test_wrap():
    assert wrap("the quick brown fox jumps", 10) == ["the quick", "brown fox", "jumps"]
    assert wrap("one two", 7) == ["one two"]
    assert wrap("one two", 6) == ["one", "two"]


def test_wrap_long_word_and_empty():
    assert wrap("a extraordinarily b", 5) == ["a", "extraordinarily", "b"]
    assert wrap("", 10) == []


def test_camel_to_snake():
    assert camel_to_snake("camelCase") == "camel_case"
    assert camel_to_snake("CamelCaseName") == "camel_case_name"
    assert camel_to_snake("already_snake") == "already_snake"
    assert camel_to_snake("userID") == "user_id"


def test_is_palindrome():
    assert is_palindrome("A man, a plan, a canal: Panama")
    assert is_palindrome("abba")
    assert not is_palindrome("abca")
    assert not is_palindrome("ab")
