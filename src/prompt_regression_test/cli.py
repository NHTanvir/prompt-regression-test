"""Command line."""

import argparse
import sys
from pathlib import Path

from . import __version__
from .compare import compare, exit_code
from .report import as_table, clean
from .suite import load_suite
from .validate import SuiteError


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="prompt-regression-test", description=__doc__)
    parser.add_argument("suite", type=Path, help="JSON suite file")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = parser.parse_args(argv)
    try:
        suite = load_suite(args.suite)
    except SuiteError as error:
        print(f"error: {clean(str(error))}", file=sys.stderr)
        return 2
    results = compare(suite)
    print(as_table(results))
    return exit_code(results)


if __name__ == "__main__":
    sys.exit(main())
