from prompt_regression_test.compare import compare, exit_code
from prompt_regression_test.suite import load_suite

OK = {"type": "regex", "pattern": "ok"}


def test_verdicts(write_suite):
    answers = {
        "regressed": ("ok", "bad"),
        "fixed": ("bad", "ok"),
        "still_failing": ("bad", "worse"),
        "changed": ("ok", "ok!"),
        "same": ("ok", "ok"),
    }
    results = compare(load_suite(write_suite(answers, [OK])))
    assert [result.verdict for result in results] == list(answers)
    assert exit_code(results) == 1
    assert exit_code(results[1:]) == 0


def test_provider_failure_is_an_error_not_a_regression(write_suite):
    results = compare(load_suite(write_suite({"a": ("ok", None), "b": ("ok", "bad")}, [OK])))
    assert [result.verdict for result in results] == ["error", "regressed"]
    assert results[0].old.passes == 0
    assert exit_code(results) == 2


def test_runs_count_passes_per_side(write_suite):
    answers = {"a": (["ok", "ok", "bad"], ["bad", "ok", "bad"])}
    strict = compare(load_suite(write_suite(answers, [OK], runs=3)))[0]
    assert (strict.verdict, strict.old.passes, strict.new.passes) == ("still_failing", 2, 1)
    assert compare(load_suite(write_suite(answers, [OK], runs=3, min_passes=2)))[0].verdict == "regressed"
    assert compare(load_suite(write_suite(answers, [OK], runs=3, min_passes=1)))[0].verdict == "changed"


def test_too_few_stored_answers_is_an_error(write_suite):
    result = compare(load_suite(write_suite({"a": (["ok"], "ok")}, [OK], runs=2)))[0]
    assert result.verdict == "error"
    assert "run 2" in result.old.error
