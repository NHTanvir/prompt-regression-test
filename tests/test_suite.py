import json

import pytest

from prompt_regression_test.suite import load_suite, render
from prompt_regression_test.validate import SuiteError


def test_render():
    assert render("{{a}} {{ b }} {{c}} {}", {"a": "{{b}}", "b": 2, "c": ["é"]}) == '{{b}} 2 ["é"] {}'


def test_prompt_file_is_relative_to_the_suite(write_suite, tmp_path):
    path = write_suite({"one": ("a", "a")})
    data = json.loads(path.read_text())
    data["new"] = {"prompt_file": "new.txt", "model": "m"}
    path.write_text(json.dumps(data))
    (tmp_path / "new.txt").write_text("File: {{q}}")
    assert load_suite(path).cases[0].prompts == {"old": "Q: one", "new": "File: one"}


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda data: data["cases"][0].pop("variables"), "case one: old prompt: no value for variable q"),
        (lambda data: data["cases"].append(data["cases"][0]), "id used more than once: one"),
        (lambda data: data["cases"].clear(), "at least one case"),
        (lambda data: data["cases"][0].update(check=[]), "unknown key check"),
        (lambda data: data["cases"][0].update(runs=2, min_passes=3), "min_passes: must be"),
        (lambda data: data["cases"][0].update(runs=True), "runs: must be"),
        (lambda data: data["old"].pop("model"), "old: missing model"),
        (lambda data: data["new"].update(prompt_file="x"), "either prompt or prompt_file"),
        (lambda data: data["provider"].update(type="http"), "provider.type"),
        (lambda data: data["provider"]["answers"]["old"].update(typo="a"), "no case with id typo"),
        (lambda data: data.update(provider={"type": "command", "argv": "echo hi"}), "provider.argv"),
        (lambda data: data.update(provider={"type": "replay", "file": "none.json"}), "can't read"),
        (lambda data: data["new"].update(prompt_file="a\0b") or data["new"].pop("prompt"), "can't read"),
    ],
)
def test_bad_suites(write_suite, change, message):
    path = write_suite({"one": ("a", "a")})
    data = json.loads(path.read_text())
    change(data)
    path.write_text(json.dumps(data))
    with pytest.raises(SuiteError, match=message):
        load_suite(path)
