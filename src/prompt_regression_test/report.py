"""Show the results."""

from .compare import VERDICTS, CaseResult, SideResult


def clean(text: str, limit: int | None = None) -> str:
    """One line. Model output may hold newlines and terminal codes."""
    text = " ".join(text.split())
    text = "".join(char if char.isprintable() else f"\\x{ord(char):02x}" for char in text)
    return text if limit is None or len(text) <= limit else text[: limit - 3] + "..."


def detail(result: CaseResult) -> str:
    old, new = result.old, result.new
    if result.verdict == "error":
        return "; ".join(f"{name}: {side.error}" for name, side in (("old", old), ("new", new)) if side.error)
    if result.verdict in ("regressed", "still_failing"):
        return new.failures[0]
    if result.verdict == "fixed":
        return f"was {old.failures[0]}"
    if result.verdict == "changed":
        before, after = next(
            pair for pair in zip(sorted(old.outputs), sorted(new.outputs), strict=True) if pair[0] != pair[1]
        )
        return f'"{clean(before, 40)}" -> "{clean(after, 40)}"'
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
