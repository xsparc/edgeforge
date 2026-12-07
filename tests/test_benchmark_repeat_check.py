import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import test_benchmark_repeat as repeat_fixture

CLI = Path(__file__).resolve().parents[1] / "scripts" / "benchmark_repeat_check.py"
VALID = {
    "schema_version": 1,
    "report_count": 2,
    "outcome": "summarized",
    "report_p95_ms": {"min": 1, "median": 2, "max": 3},
}


def run(*args):
    return subprocess.run(
        [sys.executable, CLI, *map(str, args)],
        capture_output=True,
        timeout=5,
        check=False,
    )


def test_real_producer_outputs_validate_after_sources_removed(tmp_path):
    producer = repeat_fixture.RepeatBenchmarkCLI()
    producer.setUp()
    try:
        first = producer.report(1, 1)
        for changes, code in (
            ({}, 0),
            ({"cases": 3}, 1),
            ({"agreement": {"passed": False}}, 3),
        ):
            second = producer.report(2, 3, **changes)
            result = producer.run_cli(first, second)
            assert result.returncode == code
            saved = tmp_path / f"saved-{code}.json"
            saved.write_bytes(result.stdout)
        first.unlink()
        second.unlink()
        for saved in tmp_path.iterdir():
            original = saved.read_bytes()
            result = run(saved)
            assert result.returncode == 0 and not result.stderr
            assert json.loads(result.stdout) == {
                "schema_version": 1,
                "valid": True,
                "interpretation": "repeat_summary_validity_only",
            }
            assert saved.read_bytes() == original
    finally:
        producer.doCleanups()


@pytest.mark.parametrize(
    "change",
    [
        {"schema_version": True},
        {"schema_version": 2},
        {"report_count": 1},
        {"report_count": 17},
        {"report_count": 2.0},
        {"report_count": True},
        {"private": 1},
        {"outcome": "private-claim"},
        {"outcome": "incomparable"},
        {"report_p95_ms": {"min": 3, "median": 2, "max": 1}},
        {"report_p95_ms": {"min": 1, "median": 1, "max": 3}},
        {"report_p95_ms": {"min": 1, "median": True, "max": 3}},
        {"report_p95_ms": {"min": 1, "median": 2, "max": float("inf")}},
        {"report_p95_ms": {"min": -1, "median": 2, "max": 3}},
    ],
)
def test_rejects_inconsistent_records_without_echo(tmp_path, change):
    path = tmp_path / "private-input.json"
    raw = json.dumps(VALID | change).encode()
    path.write_bytes(raw)
    result = run(path)
    assert result.returncode == 2 and not result.stdout
    assert b"private" not in result.stderr
    assert path.read_bytes() == raw


def test_bounds_duplicates_schema_and_unsafe_paths(tmp_path):
    path = tmp_path / "private-input.json"
    raw = json.dumps(VALID).encode().ljust(4096, b" ")
    path.write_bytes(raw)
    assert run(path).returncode == 0
    for invalid in (
        raw + b" ",
        b"[]",
        b"\xff",
        b'{"schema_version":1,"schema_version":1}',
        json.dumps(VALID).replace('"min": 1', '"min":1,"m\\u0069n":1').encode(),
    ):
        path.write_bytes(invalid)
        assert run(path).returncode == 2
    for args in (
        (tmp_path,),
        (tmp_path / "private-missing",),
        ("--private",),
        (),
        (path, "--schema"),
    ):
        result = run(*args)
        assert result.returncode == 2 and not result.stdout
        assert b"private" not in result.stderr
    result = run("--schema")
    assert result.returncode == 0
    schema = json.loads(result.stdout)
    assert schema == json.loads(
        (CLI.parents[1] / "schemas/benchmark-repeat.schema.json").read_text()
    )


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="POSIX FIFO required")
def test_fifo_is_rejected_without_blocking(tmp_path):
    path = tmp_path / "pipe"
    os.mkfifo(path)
    assert run(path).returncode == 2


def test_final_symlink_rejected(tmp_path):
    path = tmp_path / "target"
    path.write_text(json.dumps(VALID))
    link = tmp_path / "link"
    try:
        link.symlink_to(path)
    except OSError:
        pytest.skip("symlink creation unavailable")
    assert run(link).returncode == 2
