"""Show the results."""

import html
import json
import os
import re
from typing import Any

from .compare import VERDICTS, CaseResult, SideResult, exit_code
from .suite import Suite


def clean(text: str, limit: int | None = None) -> str:
    """One line. Model output may hold newlines and terminal codes."""
    text = " ".join(text.split())
    text = "".join(char if char.isprintable() else f"\\x{ord(char):02x}" for char in text)
    return text if limit is None or len(text) <= limit else text[: limit - 3] + "..."


def _difference(old: list[str], new: list[str]) -> str:
    """The part around the first difference."""
    pairs = [(clean(left), clean(right)) for left, right in zip(sorted(old), sorted(new), strict=True)]
    before, after = next((pair for pair in pairs if pair[0] != pair[1]), ("", ""))
    if before == after:
        return "only spaces or line breaks differ"
    start = len(os.path.commonprefix([before, after])) - 15
    texts = (f"...{text[start:]}" if start > 3 else text for text in (before, after))
    return " -> ".join(f'"{clean(text, 40)}"' for text in texts)


def detail(result: CaseResult) -> str:
    old, new = result.old, result.new
    if result.verdict == "error":
        return "; ".join(f"{name}: {side.error}" for name, side in (("old", old), ("new", new)) if side.error)
    if result.verdict in ("regressed", "still_failing"):
        return new.failures[0]
    if result.verdict == "fixed":
        return f"was {old.failures[0]}"
    if result.verdict == "changed":
        return _difference(old.outputs, new.outputs)
    return ""


def score(result: CaseResult, side: SideResult) -> str:
    return "-" if result.verdict == "error" else f"{side.passes}/{result.case.runs}"


def summary(results: list[CaseResult]) -> dict[str, int]:
    return {verdict: sum(result.verdict == verdict for result in results) for verdict in VERDICTS}


def summary_line(results: list[CaseResult]) -> str:
    counts = ", ".join(f"{count} {verdict}" for verdict, count in summary(results).items() if count)
    return f"{len(results)} case(s): {counts}"


def as_table(results: list[CaseResult]) -> str:
    rows = [("CASE", "VERDICT", "OLD", "NEW", "DETAIL")]
    for item in results:
        rows.append(
            (
                clean(item.case.id),
                item.verdict,
                score(item, item.old),
                score(item, item.new),
                clean(detail(item), 100),
            )
        )
    widths = [max(len(row[column]) for row in rows) for column in range(4)]
    lines = [
        "  ".join([*(cell.ljust(width) for cell, width in zip(row, widths, strict=False)), row[4]]).rstrip()
        for row in rows
    ]
    return "\n".join([*lines, "", summary_line(results)])


def _cell(text: str) -> str:
    """Model output must not break the table or add its own markup."""
    text = html.escape(text, quote=False).replace("\\", "&#92;")
    return re.sub(r"([|`*_~\[\]])", r"\\\1", text)


def as_markdown(results: list[CaseResult]) -> str:
    lines = ["# Prompt regression report", "", summary_line(results).replace("_", " "), ""]
    lines += ["| Case | Verdict | Old | New | Detail |", "|---|---|---|---|---|"]
    for item in results:
        verdict = item.verdict.replace("_", " ")
        shown = f"**{verdict}**" if item.verdict in ("regressed", "error") else verdict
        cells = [_cell(clean(item.case.id)), shown, score(item, item.old), score(item, item.new)]
        lines.append(f"| {' | '.join([*cells, _cell(clean(detail(item), 300))])} |")
    return "\n".join(lines) + "\n"


def as_json(suite: Suite, results: list[CaseResult]) -> str:
    def side(result: SideResult) -> dict[str, Any]:
        return {
            "passes": result.passes,
            "outputs": result.outputs,
            "failures": result.failures,
            "error": result.error,
        }

    cases = [
        {
            "id": item.case.id,
            "verdict": item.verdict,
            "runs": item.case.runs,
            "min_passes": item.case.min_passes,
            "old": side(item.old),
            "new": side(item.new),
        }
        for item in results
    ]
    report = {
        "exit_code": exit_code(results),
        "models": suite.models,
        "summary": summary(results),
        "cases": cases,
    }
    return json.dumps(report, indent=2) + "\n"


def as_answers(results: list[CaseResult]) -> str:
    """Outputs in the form the replay provider reads. Sides with an error are left out."""
    answers = {
        name: {item.case.id: side.outputs for item in results if not (side := getattr(item, name)).error}
        for name in ("old", "new")
    }
    return json.dumps(answers, indent=2) + "\n"
