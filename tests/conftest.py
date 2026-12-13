import json

import pytest


@pytest.fixture
def write_suite(tmp_path):
    """Write a suite with one case per (old answer, new answer) and return its path."""

    def write(answers, checks=(), provider=None, **case_keys):
        suite = {
            "old": {"prompt": "Q: {{q}}", "model": "model-a"},
            "new": {"prompt": "Question: {{q}}", "model": "model-b"},
            "cases": [
                {"id": key, "variables": {"q": key}, "checks": list(checks), **case_keys} for key in answers
            ],
            "provider": provider
            or {
                "type": "fake",
                "answers": {
                    side: {key: pair[index] for key, pair in answers.items() if pair[index] is not None}
                    for index, side in enumerate(("old", "new"))
                },
            },
        }
        path = tmp_path / "suite.json"
        path.write_text(json.dumps(suite))
        return path

    return write
