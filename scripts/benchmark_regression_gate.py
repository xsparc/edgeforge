"""Gate retained EdgeForge p95 results against a comparable baseline group."""

from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

from benchmark_repeat import MAX_RUNS, load_run

# Keep decimal parsing and ratio arithmetic bounded independently of the inputs.
LIMIT_SYNTAX = re.compile(r"[0-9]{1,4}(?:\.[0-9]{1,6})?")


class QuietParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        self.exit(2, "gate: invalid arguments; use --help\n")


def limit(value: str) -> Fraction:
    if LIMIT_SYNTAX.fullmatch(value) is None:
        raise ValueError
    return Fraction(Decimal(value))


def median_p95(runs: list[tuple]) -> Fraction:
    values = sorted(Fraction(str(run[2])) for run in runs)
    return (values[(len(values) - 1) // 2] + values[len(values) // 2]) / 2


def gate(
    baseline_paths: list[Path],
    candidate_paths: list[Path],
    max_regression_percent: Fraction,
    max_candidate_p95_ms: Fraction | None,
) -> tuple[int, str]:
    if not (
        2 <= len(baseline_paths) <= MAX_RUNS and 2 <= len(candidate_paths) <= MAX_RUNS
    ):
        raise ValueError
    baseline = [load_run(path) for path in baseline_paths]
    candidate = [load_run(path) for path in candidate_paths]
    combined = baseline + candidate
    if len({run[1] for run in combined}) != len(combined):
        return 2, "timestamps_not_distinct"
    if any(not run[3] for run in combined):
        return 3, "agreement_failed"
    if any(run[0] != combined[0][0] for run in combined[1:]):
        return 4, "incomparable"
    base = median_p95(baseline)
    trial = median_p95(candidate)
    if base <= 0:
        return 2, "baseline_median_not_positive"
    fraction_limit = 1 + max_regression_percent / 100
    if trial > base * fraction_limit:
        return 1, "relative_limit_exceeded"
    if max_candidate_p95_ms is not None and trial > max_candidate_p95_ms:
        return 1, "absolute_limit_exceeded"
    return 0, "within_limits"


def main(argv: list[str] | None = None) -> int:
    parser = QuietParser(description=__doc__, allow_abbrev=False)
    parser.add_argument(
        "--baseline", type=Path, nargs="+", required=True, metavar="REPORT"
    )
    parser.add_argument(
        "--candidate", type=Path, nargs="+", required=True, metavar="REPORT"
    )
    parser.add_argument("--max-regression-percent", required=True, metavar="PERCENT")
    parser.add_argument("--max-candidate-p95-ms", metavar="MILLISECONDS")
    args = parser.parse_args(argv)
    try:
        max_regression = limit(args.max_regression_percent)
        absolute = (
            None
            if args.max_candidate_p95_ms is None
            else limit(args.max_candidate_p95_ms)
        )
        if max_regression > 1000 or (absolute is not None and absolute <= 0):
            raise ValueError
        code, outcome = gate(args.baseline, args.candidate, max_regression, absolute)
    except (KeyError, OSError, OverflowError, RecursionError, TypeError, ValueError):
        print(
            "gate: invalid, unsupported, or unavailable report or limit",
            file=sys.stderr,
        )
        return 2
    print(json.dumps({"schema_version": 1, "outcome": outcome}, separators=(",", ":")))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
