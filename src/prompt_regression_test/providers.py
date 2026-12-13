"""Where the answers come from: a table, saved outputs, or any command."""

import os
import signal
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from .validate import SuiteError, check_answers, check_number, check_object, check_text, read_json

MODEL_VARIABLE = "PROMPT_REGRESSION_MODEL"
TYPES = ("fake", "replay", "command")


class ProviderError(Exception):
    """No answer for one run. Never counted as a failed check."""


class Provider(Protocol):
    def ask(self, side: str, case_id: str, run: int, model: str, prompt: str) -> str: ...


@dataclass(frozen=True)
class TableProvider:
    answers: dict[str, dict[str, str | list[str]]]

    def ask(self, side: str, case_id: str, run: int, model: str, prompt: str) -> str:
        answer = self.answers[side].get(case_id)
        if answer is None:
            raise ProviderError("no stored answer")
        if isinstance(answer, str):
            return answer
        if run >= len(answer):
            raise ProviderError(f"only {len(answer)} stored answer(s), run {run + 1} needs one more")
        return answer[run]


@dataclass(frozen=True)
class CommandProvider:
    argv: list[str]
    timeout: float
    folder: Path

    def ask(self, side: str, case_id: str, run: int, model: str, prompt: str) -> str:
        try:
            question = prompt.encode("utf-8")
            process = subprocess.Popen(
                self.argv,
                cwd=self.folder,
                env={**os.environ, MODEL_VARIABLE: model},
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                start_new_session=True,
            )
        except (OSError, ValueError) as error:
            raise ProviderError(f"can't start the command: {error}") from error
        try:
            out, err = process.communicate(question, timeout=self.timeout)
        except subprocess.TimeoutExpired as error:
            raise ProviderError(f"no answer after {self.timeout:g} seconds") from error
        finally:
            if process.returncode is None:
                _stop(process)
        if process.returncode:
            reason = err.decode("utf-8", "replace").strip()[-300:] or "no error text"
            raise ProviderError(f"the command failed with code {process.returncode}: {reason}")
        try:
            return out.decode("utf-8").rstrip("\r\n")
        except UnicodeDecodeError as error:
            raise ProviderError("the answer is not UTF-8 text") from error


def _stop(process: subprocess.Popen) -> None:
    """Also stop what the command started, or its open pipes could block us."""
    if hasattr(os, "killpg"):
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
    else:
        process.kill()
    for pipe in (process.stdout, process.stderr):
        pipe.close()
    process.wait()


def load_provider(data: Any, folder: Path, case_ids: set[str]) -> Provider:
    kind = data.get("type") if isinstance(data, dict) else None
    if kind == "fake":
        check_object(data, "provider", {"type", "answers"})
        answers = check_answers(data["answers"], "provider.answers")
        if unknown := sorted((answers["old"].keys() | answers["new"].keys()) - case_ids):
            raise SuiteError(f"provider.answers: no case with id {', '.join(unknown)}")
        return TableProvider(answers)
    if kind == "replay":
        check_object(data, "provider", {"type", "file"})
        path = folder / check_text(data["file"], "provider.file")
        return TableProvider(check_answers(read_json(path), str(path)))
    if kind == "command":
        check_object(data, "provider", {"type", "argv"}, {"timeout"})
        argv = data["argv"]
        if not isinstance(argv, list) or not argv:
            raise SuiteError("provider.argv: must be a list with the program and its arguments")
        for index, part in enumerate(argv):
            check_text(part, f"provider.argv[{index}]", empty=index > 0)
        timeout = check_number(data.get("timeout", 120), "provider.timeout", 0.1, 3600)
        return CommandProvider(argv, timeout, folder)
    raise SuiteError(f"provider.type: must be one of {', '.join(TYPES)}")
