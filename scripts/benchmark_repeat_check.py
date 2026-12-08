"""Validate a saved repeat summary's format without reading benchmark evidence."""

from __future__ import annotations

import argparse
import json
import math
import stat
import sys
from pathlib import Path
from typing import Never

from benchmark_budget import reject_constant, unique_object
from benchmark_receipt import read_bounded
from benchmark_repeat import MAX_RUNS

MAX_SUMMARY_BYTES = 4096


def schema() -> dict:
    common = {
        "schema_version": {"type": "integer", "const": 1},
        "report_count": {"type": "integer", "minimum": 2, "maximum": MAX_RUNS},
    }
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": "EdgeForge retained repeat summary v1",
        "oneOf": [
            {
                "type": "object",
                "additionalProperties": False,
                "required": [
                    "schema_version",
                    "report_count",
                    "outcome",
                    "report_p95_ms",
                ],
                "properties": {
                    **common,
                    "outcome": {"const": "summarized"},
                    "report_p95_ms": {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["min", "median", "max"],
                        "properties": {
                            key: {"type": "number", "minimum": 0}
                            for key in ("min", "median", "max")
                        },
                    },
                },
            },
            {
                "type": "object",
                "additionalProperties": False,
                "required": ["schema_version", "report_count", "outcome"],
                "properties": {
                    **common,
                    "outcome": {"enum": ["incomparable", "agreement_failed"]},
                },
            },
        ],
    }


def check_summary(raw: bytes) -> None:
    if len(raw) > MAX_SUMMARY_BYTES:
        raise ValueError
    record = json.loads(
        raw.decode("utf-8"),
        object_pairs_hook=unique_object,
        parse_constant=reject_constant,
    )
    if not isinstance(record, dict) or type(record.get("schema_version")) is not int:
        raise ValueError
    if record["schema_version"] != 1 or type(record.get("report_count")) is not int:
        raise ValueError
    if not 2 <= record["report_count"] <= MAX_RUNS:
        raise ValueError
    common = {"schema_version", "report_count", "outcome"}
    if record.get("outcome") == "summarized":
        if set(record) != common | {"report_p95_ms"}:
            raise ValueError
        metrics = record["report_p95_ms"]
        if not isinstance(metrics, dict) or set(metrics) != {"min", "median", "max"}:
            raise ValueError
        if any(
            type(value) not in (int, float) or not math.isfinite(value) or value < 0
            for value in metrics.values()
        ):
            raise ValueError
        if not metrics["min"] <= metrics["median"] <= metrics["max"]:
            raise ValueError
        if record["report_count"] == 2 and metrics["median"] != (
            metrics["min"] + (metrics["max"] - metrics["min"]) / 2
        ):
            raise ValueError
    elif record.get("outcome") not in ("incomparable", "agreement_failed") or set(record) != common:
        raise ValueError


class QuietParser(argparse.ArgumentParser):
    def error(self, message: str) -> Never:
        self.exit(2, "repeat-check: invalid arguments; use --help\n")


def main(argv: list[str] | None = None) -> int:
    parser = QuietParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("summary", type=Path, nargs="?")
    parser.add_argument("--schema", action="store_true")
    args = parser.parse_args(argv)
    if args.schema:
        if args.summary is not None:
            parser.error("schema takes no file")
        print(json.dumps(schema(), indent=2))
        return 0
    if args.summary is None:
        parser.error("summary required")
    try:
        # Final symlinks are rejected. Use stable operator-controlled directories;
        # this pre-open check is not an atomic cross-platform no-follow guarantee.
        if not stat.S_ISREG(args.summary.lstat().st_mode):
            raise ValueError
        check_summary(read_bounded(args.summary, MAX_SUMMARY_BYTES))
    except (OSError, ValueError, TypeError, OverflowError, RecursionError):
        print(
            "repeat-check: invalid, unsupported, or unavailable summary",
            file=sys.stderr,
        )
        return 2
    print(
        json.dumps(
            {
                "schema_version": 1,
                "valid": True,
                "interpretation": "repeat_summary_validity_only",
            },
            separators=(",", ":"),
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
