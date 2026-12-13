import json
from pathlib import Path

import pytest

from prompt_regression_test.cli import main

EXAMPLES = Path(__file__).parent.parent / "examples"
OK = {"type": "regex", "pattern": "ok"}


def test_example(capsys):
    assert main([str(EXAMPLES / "support-bot.json")]) == 1
    out = capsys.readouterr().out
    assert "refund-window  regressed  1/1  0/1  regex: no match for 30 days\n" in out
    assert out.endswith("4 case(s): 1 regressed, 1 fixed, 1 changed, 1 same\n")


def test_save_then_replay(write_suite, tmp_path, capsys):
    path = str(write_suite({"a": (["ok", "ok 2"], ["bad", "ok"]), "b": ("ok", None)}, [OK], runs=2))
    saved = tmp_path / "saved.json"
    assert main([path, "--save", str(saved)]) == 2
    first = capsys.readouterr().out
    assert json.loads(saved.read_text()) == {
        "old": {"a": ["ok", "ok 2"], "b": ["ok", "ok"]},
        "new": {"a": ["bad", "ok"]},
    }
    assert main([path, "--replay", str(saved)]) == 2
    assert capsys.readouterr().out == first


def test_json_report(write_suite, tmp_path):
    report = tmp_path / "report.json"
    assert main([str(write_suite({"a": ("ok", "bad")}, [OK])), "--json", str(report)]) == 1
    data = json.loads(report.read_text())
    assert (data["exit_code"], data["summary"]["regressed"]) == (1, 1)
    assert data["models"] == {"old": "model-a", "new": "model-b"}
    assert data["cases"][0]["new"] == {
        "passes": 0,
        "outputs": ["bad"],
        "failures": ["regex: no match for ok"],
        "error": None,
    }


def test_markdown_is_escaped(write_suite, tmp_path):
    report = tmp_path / "report.md"
    main([str(write_suite({"a|b": ("x", "1 | 2\n<b> \\| `c`")})), "--markdown", str(report)])
    row = report.read_text().splitlines()[-1]
    assert row == '| a\\|b | changed | 1/1 | 1/1 | "x" -&gt; "1 \\| 2 &lt;b&gt; &#92;\\| \\`c\\`" |'


def test_terminal_codes_are_not_printed(write_suite, capsys):
    assert main([str(write_suite({"a": ("x", "\x1b[2Jy\ud800")}))]) == 0
    assert '"x" -> "\\x1b[2Jy\\xd800"' in capsys.readouterr().out


@pytest.mark.parametrize("option", ["--save", "--json", "--markdown"])
def test_bad_output_path_stops_before_any_call(write_suite, tmp_path, capsys, option):
    marker = tmp_path / "called"
    provider = {"type": "command", "argv": ["touch", str(marker)]}
    path = write_suite({"a": None}, provider=provider)
    before = path.read_text()
    assert main([str(path), option, str(path)]) == 2
    assert main([str(path), option, str(tmp_path / "none" / "x")]) == 2
    assert "can't write there" in capsys.readouterr().err
    assert path.read_text() == before
    assert not marker.exists()


@pytest.mark.parametrize(
    ("old", "new", "shown"),
    [
        ("ok", "ok \n", "only spaces or line breaks differ"),
        ("a" * 50 + " yes", "a" * 50 + " no", '"...aaaaaaaaaaaaaa yes" -> "...aaaaaaaaaaaaaa no"'),
    ],
)
def test_changed_shows_the_difference(write_suite, capsys, old, new, shown):
    assert main([str(write_suite({"a": (old, new)}))]) == 0
    assert f"changed  1/1  1/1  {shown}\n" in capsys.readouterr().out


def test_error_wins_over_regression(write_suite):
    assert main([str(write_suite({"a": ("ok", "bad"), "b": ("ok", None)}, [OK]))]) == 2


def test_a_crash_is_not_reported_as_a_regression(write_suite, monkeypatch, capsys):
    monkeypatch.setattr("prompt_regression_test.cli.compare", lambda suite: 1 / 0)
    assert main([str(write_suite({"a": ("ok", "ok")}))]) == 2
    assert "ZeroDivisionError" in capsys.readouterr().err


def test_a_key_used_twice_is_an_error(tmp_path, capsys):
    path = tmp_path / "suite.json"
    path.write_text('{"cases": [{"id": "a", "checks": [1], "checks": []}]}')
    assert main([str(path)]) == 2
    assert "key used twice: checks" in capsys.readouterr().err


def test_bad_suite(tmp_path, capsys):
    path = tmp_path / "suite.json"
    path.write_text("{")
    assert main([str(path)]) == 2
    assert "not valid JSON" in capsys.readouterr().err
