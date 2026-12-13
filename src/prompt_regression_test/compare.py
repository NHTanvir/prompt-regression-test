"""Run every case on both sides and give it a verdict."""

from dataclasses import dataclass, field

from .checks import run_check
from .providers import Provider, ProviderError
from .suite import Case, Suite
from .validate import SIDES

VERDICTS = ("regressed", "fixed", "still_failing", "changed", "same", "error")


@dataclass
class SideResult:
    outputs: list[str] = field(default_factory=list)
    passes: int = 0
    failures: list[str] = field(default_factory=list)  # one text per failed run
    error: str | None = None


@dataclass(frozen=True)
class CaseResult:
    case: Case
    verdict: str
    old: SideResult
    new: SideResult


def _ask(suite: Suite, provider: Provider, case: Case, side: str) -> SideResult:
    result = SideResult()
    for run in range(case.runs):
        try:
            answer = provider.ask(side, case.id, run, suite.models[side], case.prompts[side])
        except ProviderError as error:
            result.error = f"run {run + 1}: {error}" if case.runs > 1 else str(error)
            break
        result.outputs.append(answer)
    return result


def _judge(case: Case, result: SideResult, old_outputs: list[str] | None) -> None:
    for output in result.outputs:
        reasons = [reason for check in case.checks if (reason := run_check(check, output, old_outputs))]
        if reasons:
            result.failures.append("; ".join(reasons))
        else:
            result.passes += 1


def _verdict(case: Case, old: SideResult, new: SideResult) -> str:
    if old.error or new.error:
        return "error"
    old_ok, new_ok = old.passes >= case.min_passes, new.passes >= case.min_passes
    if old_ok != new_ok:
        return "regressed" if old_ok else "fixed"
    if not new_ok:
        return "still_failing"
    return "same" if sorted(old.outputs) == sorted(new.outputs) else "changed"


def compare(suite: Suite) -> list[CaseResult]:
    results = []
    for case in suite.cases:
        old, new = (_ask(suite, suite.provider, case, side) for side in SIDES)
        if not old.error and not new.error:
            _judge(case, old, None)
            _judge(case, new, old.outputs)
        results.append(CaseResult(case, _verdict(case, old, new), old, new))
    return results


def exit_code(results: list[CaseResult]) -> int:
    verdicts = {result.verdict for result in results}
    return 2 if "error" in verdicts else 1 if "regressed" in verdicts else 0
