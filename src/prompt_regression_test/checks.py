"""Checks that decide if one output is good."""

import difflib
import json
import re
from typing import Any

from .validate import SuiteError, check_number, check_object, check_text

# Check type -> required keys, optional keys.
KEYS = {
    "exact": ({"expected"}, set()),
    "regex": ({"pattern"}, set()),
    "json_field": ({"path", "expected"}, set()),
    "similarity": ({"threshold"}, {"expected", "to"}),
}


def validate_check(check: Any, where: str) -> None:
    kind = check.get("type") if isinstance(check, dict) else None
    if not isinstance(kind, str) or kind not in KEYS:
        raise SuiteError(f"{where}.type: must be one of {', '.join(KEYS)}")
    required, optional = KEYS[kind]
    check_object(check, where, {"type"} | required, optional)
    if kind == "exact":
        check_text(check["expected"], f"{where}.expected", empty=True)
    elif kind == "regex":
        try:
            re.compile(check_text(check["pattern"], f"{where}.pattern"))
        except (re.error, RecursionError, OverflowError) as error:
            raise SuiteError(f"{where}.pattern: not a valid regex: {error}") from error
    elif kind == "json_field":
        check_text(check["path"], f"{where}.path")
    else:
        check_number(check["threshold"], f"{where}.threshold", 0, 1)
        if ("expected" in check) == ("to" in check):
            raise SuiteError(f'{where}: needs either "expected" or "to": "old"')
        if "expected" in check:
            check_text(check["expected"], f"{where}.expected")
        elif check["to"] != "old":
            raise SuiteError(f'{where}.to: must be "old"')


def same_json(left: Any, right: Any) -> bool:
    """Like ==, but true is not 1."""
    if isinstance(left, bool) or isinstance(right, bool):
        return left is right
    if isinstance(left, dict) and isinstance(right, dict):
        return left.keys() == right.keys() and all(same_json(left[key], right[key]) for key in left)
    if isinstance(left, list) and isinstance(right, list):
        return len(left) == len(right) and all(map(same_json, left, right))
    return left == right


def _json_field(check: dict[str, Any], output: str) -> str | None:
    try:
        value = json.loads(output)
    except (ValueError, RecursionError):
        return "json_field: the output is not valid JSON"
    for part in check["path"].split("."):
        if isinstance(value, dict) and part in value:
            value = value[part]
        elif isinstance(value, list) and re.fullmatch(r"[0-9]{1,9}", part) and int(part) < len(value):
            value = value[int(part)]
        else:
            return f"json_field: no field {check['path']}"
    if same_json(value, check["expected"]):
        return None
    wanted, found = (json.dumps(item, ensure_ascii=False) for item in (check["expected"], value))
    return f"json_field: {check['path']} is {found}, expected {wanted}"


def similarity(left: str, right: str) -> float:
    return 1.0 if left == right else difflib.SequenceMatcher(None, left, right, autojunk=False).ratio()


def run_check(check: dict[str, Any], output: str, old_outputs: list[str] | None = None) -> str | None:
    """Why the output fails the check, or None if it passes. `old_outputs` is None on the old side."""
    kind = check["type"]
    if kind == "exact":
        return None if output.strip() == check["expected"].strip() else "exact: the text is not as expected"
    if kind == "regex":
        return None if re.search(check["pattern"], output) else f"regex: no match for {check['pattern']}"
    if kind == "json_field":
        return _json_field(check, output)
    if "to" in check:
        if old_outputs is None:
            return None
        score = max(similarity(old.strip(), output.strip()) for old in old_outputs)
    else:
        score = similarity(check["expected"].strip(), output.strip())
    if score >= check["threshold"]:
        return None
    return f"similarity: {score:.3f} is below {check['threshold']}"
