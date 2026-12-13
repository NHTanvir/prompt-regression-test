import pytest

from prompt_regression_test.checks import run_check, validate_check
from prompt_regression_test.validate import SuiteError


def field(path, expected):
    return {"type": "json_field", "path": path, "expected": expected}


@pytest.mark.parametrize(
    ("check", "output", "passes"),
    [
        ({"type": "exact", "expected": "yes"}, " yes\n", True),
        ({"type": "exact", "expected": "yes"}, "Yes", False),
        ({"type": "regex", "pattern": r"\b30 days\b"}, "Within 30 days.", True),
        ({"type": "regex", "pattern": r"\b30 days\b"}, "Within 130 days.", False),
        (field("items.1.name", "b"), '{"items": [{"name": "a"}, {"name": "b"}]}', True),
        (field("items.2.name", "b"), '{"items": []}', False),
        (field("ok", True), '{"ok": 1}', False),
        (field("ok", None), "{}", False),
        (field("ok", [1, {"a": False}]), '{"ok": [1, {"a": 0}]}', False),
        (field("ok", True), "Sure! Here it is", False),
        ({"type": "similarity", "expected": "abcd", "threshold": 0.75}, "abcx", True),
        ({"type": "similarity", "expected": "abcd", "threshold": 0.76}, "abcx", False),
    ],
)
def test_checks(check, output, passes):
    validate_check(check, "check")
    assert (run_check(check, output) is None) is passes


def test_similarity_to_old_uses_the_closest_old_output():
    check = {"type": "similarity", "to": "old", "threshold": 0.9}
    assert run_check(check, "anything") is None
    assert run_check(check, "hello", ["bye", "hello"]) is None
    assert run_check(check, "hello", ["bye"]).startswith("similarity: ")


@pytest.mark.parametrize(
    "check",
    [
        "exact",
        {"type": ["exact"]},
        {"type": "exact", "expected": "a", "extra": 1},
        {"type": "regex", "pattern": "("},
        {"type": "similarity", "threshold": 0.5},
        {"type": "similarity", "threshold": 0.5, "to": "old", "expected": "a"},
        {"type": "similarity", "threshold": float("nan"), "to": "old"},
        {"type": "similarity", "threshold": True, "to": "old"},
    ],
)
def test_bad_checks(check):
    with pytest.raises(SuiteError):
        validate_check(check, "check")
