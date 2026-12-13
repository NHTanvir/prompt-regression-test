"""Small helpers that turn bad input into clear errors."""

import json
from pathlib import Path
from typing import Any

SIDES = ("old", "new")


class SuiteError(Exception):
    """The suite, or a file it points to, can't be used."""


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, ValueError) as error:
        raise SuiteError(f"{path}: can't read the file: {error}") from error


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    data = dict(pairs)
    if len(data) != len(pairs):
        keys = [key for key, _ in pairs]
        raise ValueError(f"key used twice: {next(key for key in keys if keys.count(key) > 1)}")
    return data


def read_json(path: Path) -> Any:
    try:
        return json.loads(read_text(path), object_pairs_hook=_unique)
    except (ValueError, RecursionError) as error:
        raise SuiteError(f"{path}: not valid JSON: {error}") from error


def check_object(
    data: Any, where: str, required: set[str], optional: set[str] = frozenset()
) -> dict[str, Any]:
    """Unknown keys are errors, so a typo can't switch off a check without anyone noticing."""
    if not isinstance(data, dict):
        raise SuiteError(f"{where}: must be an object")
    if missing := sorted(required - data.keys()):
        raise SuiteError(f"{where}: missing {', '.join(missing)}")
    if unknown := sorted(data.keys() - required - optional):
        raise SuiteError(f"{where}: unknown key {', '.join(unknown)}")
    return data


def check_text(value: Any, where: str, empty: bool = False) -> str:
    if not isinstance(value, str) or not (empty or value.strip()):
        raise SuiteError(f"{where}: must be a {'' if empty else 'non-empty '}string")
    return value


def check_int(value: Any, where: str, low: int, high: int) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or not low <= value <= high:
        raise SuiteError(f"{where}: must be a whole number from {low} to {high}")
    return value


def check_number(value: Any, where: str, low: float, high: float) -> float:
    if not isinstance(value, int | float) or isinstance(value, bool) or not low <= value <= high:
        raise SuiteError(f"{where}: must be a number from {low} to {high}")
    return value


def check_answers(data: Any, where: str) -> dict[str, dict[str, str | list[str]]]:
    """Answers by side and case id. A string counts for every run, a list has one text per run."""
    check_object(data, where, set(SIDES))
    for side in SIDES:
        if not isinstance(data[side], dict):
            raise SuiteError(f"{where}.{side}: must be an object")
        for case_id, answer in data[side].items():
            texts = answer if isinstance(answer, list) else [answer]
            if not texts or not all(isinstance(text, str) for text in texts):
                raise SuiteError(f"{where}.{side}.{case_id}: must be a string or a list of strings")
    return data
