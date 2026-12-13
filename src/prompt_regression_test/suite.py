"""Load a suite file and check all of it before anything runs."""

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .checks import validate_check
from .providers import Provider, load_provider
from .validate import SIDES, SuiteError, check_int, check_object, check_text, read_json, read_text

VARIABLE = re.compile(r"\{\{[ \t]*([^{}\s](?:[^{}\n]*[^{}\s])?)[ \t]*\}\}")


@dataclass(frozen=True)
class Case:
    id: str
    checks: list[dict[str, Any]]
    runs: int
    min_passes: int
    prompts: dict[str, str]


@dataclass(frozen=True)
class Suite:
    models: dict[str, str]
    cases: list[Case]
    provider: Provider


def render(template: str, variables: dict[str, Any]) -> str:
    """Fill in {{name}}. Values are put in as they are, also if they contain {{...}}."""
    missing = sorted({name for name in VARIABLE.findall(template) if name not in variables})
    if missing:
        raise SuiteError(f"no value for variable {', '.join(missing)}")

    def value(match: re.Match[str]) -> str:
        found = variables[match[1]]
        return found if isinstance(found, str) else json.dumps(found, ensure_ascii=False)

    return VARIABLE.sub(value, template)


def _side(data: Any, name: str, folder: Path) -> tuple[str, str]:
    check_object(data, name, {"model"}, {"prompt", "prompt_file"})
    if ("prompt" in data) == ("prompt_file" in data):
        raise SuiteError(f"{name}: needs either prompt or prompt_file")
    model = check_text(data["model"], f"{name}.model")
    if "prompt" in data:
        return model, check_text(data["prompt"], f"{name}.prompt")
    path = folder / check_text(data["prompt_file"], f"{name}.prompt_file")
    return model, check_text(read_text(path), str(path))


def _case(data: Any, where: str, templates: dict[str, str]) -> Case:
    check_object(data, where, {"id"}, {"variables", "checks", "runs", "min_passes"})
    case_id = check_text(data["id"], f"{where}.id")
    where = f"case {case_id}"
    variables, checks = data.get("variables", {}), data.get("checks", [])
    if not isinstance(variables, dict):
        raise SuiteError(f"{where}: variables must be an object")
    if not isinstance(checks, list):
        raise SuiteError(f"{where}: checks must be a list")
    for index, check in enumerate(checks):
        validate_check(check, f"{where}: checks[{index}]")
    runs = check_int(data.get("runs", 1), f"{where}: runs", 1, 1000)
    min_passes = check_int(data.get("min_passes", runs), f"{where}: min_passes", 1, runs)
    prompts = {}
    for side, template in templates.items():
        try:
            prompts[side] = render(template, variables)
        except SuiteError as error:
            raise SuiteError(f"{where}: {side} prompt: {error}") from error
    return Case(case_id, checks, runs, min_passes, prompts)


def load_suite(path: Path, replay: Path | None = None) -> Suite:
    """With `replay`, saved outputs are used instead of the provider in the suite."""
    data = check_object(read_json(path), str(path), {*SIDES, "cases", "provider"})
    models, templates = {}, {}
    for side in SIDES:
        models[side], templates[side] = _side(data[side], side, path.parent)
    if not isinstance(data["cases"], list) or not data["cases"]:
        raise SuiteError("cases: must be a list with at least one case")
    cases = [_case(item, f"cases[{index}]", templates) for index, item in enumerate(data["cases"])]
    ids = [case.id for case in cases]
    if double := sorted({case_id for case_id in ids if ids.count(case_id) > 1}):
        raise SuiteError(f"cases: id used more than once: {', '.join(double)}")
    provider = load_provider(data["provider"], path.parent, set(ids))
    if replay is not None:
        provider = load_provider({"type": "replay", "file": str(replay.absolute())}, path.parent, set(ids))
    return Suite(models, cases, provider)
