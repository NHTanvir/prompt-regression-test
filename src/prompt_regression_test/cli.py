"""Run the same cases on an old and a new prompt or model and flag what changed."""

import argparse
import sys
import traceback
from pathlib import Path

from . import __version__
from .compare import compare, exit_code
from .report import as_answers, as_json, as_markdown, as_table, clean
from .suite import load_suite
from .validate import SuiteError

EPILOG = "exit codes: 0 no regression, 1 regression, 2 bad suite, an error verdict or an unwritable file"


def _check_outputs(paths: list[Path], inputs: list[Path]) -> None:
    """Find path mistakes before any model call is paid for."""
    seen = {path.resolve() for path in inputs}
    for path in paths:
        if path.resolve() in seen:
            raise SuiteError(f"{path}: is used for more than one file")
        seen.add(path.resolve())
        if path.is_dir() or not path.parent.is_dir():
            raise SuiteError(f"{path}: can't write there")


def _fail(message: str) -> int:
    print(f"error: {clean(message)}", file=sys.stderr)
    return 2


def main(argv: list[str] | None = None) -> int:
    try:
        return _run(argv)
    except Exception:
        # Python would exit with 1, and that means "regression" here.
        traceback.print_exc()
        return 2


def _run(argv: list[str] | None) -> int:
    parser = argparse.ArgumentParser(prog="prompt-regression-test", description=__doc__, epilog=EPILOG)
    parser.add_argument("suite", type=Path, help="JSON suite file")
    parser.add_argument("--save", type=Path, metavar="FILE", help="store the outputs for --replay")
    parser.add_argument(
        "--replay", type=Path, metavar="FILE", help="use stored outputs, not the suite's provider"
    )
    parser.add_argument("--json", type=Path, metavar="FILE", help="write a JSON report")
    parser.add_argument("--markdown", type=Path, metavar="FILE", help="write a Markdown report")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    try:
        suite = load_suite(args.suite, args.replay)
        outputs = [path for path in (args.save, args.json, args.markdown) if path]
        _check_outputs(outputs, [path for path in (args.suite, args.replay) if path])
    except SuiteError as error:
        return _fail(str(error))

    results = compare(suite)
    try:
        if args.save:
            args.save.write_text(as_answers(results), encoding="utf-8")
        if args.json:
            args.json.write_text(as_json(suite, results), encoding="utf-8")
        if args.markdown:
            args.markdown.write_text(as_markdown(results), encoding="utf-8")
    except OSError as error:
        print(as_table(results))
        return _fail(f"can't write a report: {error}")
    print(as_table(results))
    return exit_code(results)


if __name__ == "__main__":
    sys.exit(main())
