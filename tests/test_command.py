import sys
import time

import pytest

from prompt_regression_test.compare import compare
from prompt_regression_test.suite import load_suite


def run(write_suite, code, **keys):
    provider = {"type": "command", "argv": [sys.executable, "-c", code], **keys}
    return compare(load_suite(write_suite({"$(id) é": None}, provider=provider)))[0]


def test_prompt_on_stdin_and_model_in_environment(write_suite):
    code = (
        "import os, sys; text = sys.stdin.buffer.read().decode();"
        "sys.stdout.buffer.write((os.environ['PROMPT_REGRESSION_MODEL'] + '|' + text + '\\n').encode())"
    )
    result = run(write_suite, code)
    assert result.old.outputs == ["model-a|Q: $(id) é"]
    assert result.new.outputs == ["model-b|Question: $(id) é"]


def test_failed_command(write_suite):
    result = run(write_suite, "import sys; print('half'); sys.exit('no credit')")
    assert result.verdict == "error"
    assert result.new.error == "the command failed with code 1: no credit"


@pytest.mark.skipif(sys.platform == "win32", reason="process groups are POSIX only")
def test_timeout_also_stops_child_processes(write_suite):
    start = time.monotonic()
    code = "import subprocess, sys; subprocess.run([sys.executable, '-c', 'import time; time.sleep(30)'])"
    result = run(write_suite, code, timeout=0.5)
    assert result.old.error == "no answer after 0.5 seconds"
    assert time.monotonic() - start < 10


def test_missing_program(write_suite):
    provider = {"type": "command", "argv": ["no-such-program-here"]}
    result = compare(load_suite(write_suite({"a": None}, provider=provider)))[0]
    assert "can't start the command" in result.old.error
