import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CLI = Path(__file__).resolve().parents[1] / "scripts" / "benchmark_regression_gate.py"


class BenchmarkRegressionGateCLI(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def report(self, index, p95, **changes):
        path = self.root / f"private-report-{index}.json"
        report = {
            "schema_version": 1,
            "bundle_sha256": "a" * 64,
            "edgeforge_version": "0.1.0",
            "runtime": "onnx",
            "runtime_version": "example-1",
            "requested_provider": "CPUExecutionProvider",
            "active_providers": ["CPUExecutionProvider"],
            "options": {"warmup": 5, "iterations": 50, "atol": 1e-5, "rtol": 1e-4},
            "measurement_scope": "adapter",
            "cases": 2,
            "threads": 1,
            "device": {"descriptor": "private-device-marker"},
            "measured_at": f"2026-01-01T00:00:{index:02}+00:00",
            "latency_ms": {"p95": p95},
            "agreement": {"passed": True},
            **changes,
        }
        path.write_text(json.dumps(report), encoding="utf-8")
        return path

    def run_gate(self, baseline, candidate, percent="5", *extra):
        return subprocess.run(
            [
                sys.executable,
                CLI,
                "--baseline",
                *baseline,
                "--candidate",
                *candidate,
                "--max-regression-percent",
                percent,
                *extra,
            ],
            check=False,
            capture_output=True,
            timeout=5,
        )

    def check_result(self, result, code, outcome):
        self.assertEqual(result.returncode, code)
        self.assertEqual(
            json.loads(result.stdout), {"schema_version": 1, "outcome": outcome}
        )
        self.assertEqual(result.stderr, b"")
        self.assertNotIn(b"private-", result.stdout)

    def test_inclusive_relative_boundary_and_order_independence(self):
        baseline = [self.report(1, 0.1), self.report(2, 0.3)]
        candidate = [self.report(3, 0.21), self.report(4, 0.21)]
        original = [p.read_bytes() for p in baseline + candidate]
        result = self.run_gate(baseline, candidate)
        self.check_result(result, 0, "within_limits")
        self.assertEqual(
            result.stdout, self.run_gate(baseline[::-1], candidate[::-1]).stdout
        )
        self.assertEqual([p.read_bytes() for p in baseline + candidate], original)
        self.check_result(
            self.run_gate(baseline, candidate, "4.999999"), 1, "relative_limit_exceeded"
        )

    def test_absolute_limit_independent_of_relative_limit(self):
        baseline = [self.report(1, 2), self.report(2, 2)]
        candidate = [self.report(3, 1), self.report(4, 3), self.report(5, 2)]
        for cap, code, outcome in (
            ("2", 0, "within_limits"),
            ("1.99", 1, "absolute_limit_exceeded"),
        ):
            with self.subTest(cap=cap):
                self.check_result(
                    self.run_gate(
                        baseline, candidate, "0", "--max-candidate-p95-ms", cap
                    ),
                    code,
                    outcome,
                )

    def test_cross_group_mismatch_and_numerical_agreement(self):
        baseline = [self.report(1, 1), self.report(2, 1)]
        first = self.report(3, 1)
        for changes, code, outcome in (
            ({"device": {"descriptor": "other-private-device"}}, 4, "incomparable"),
            ({"agreement": {"passed": False}}, 3, "agreement_failed"),
        ):
            with self.subTest(changes=changes):
                self.check_result(
                    self.run_gate(baseline, [first, self.report(4, 1, **changes)]),
                    code,
                    outcome,
                )

    def test_zero_baseline_and_reused_instant_are_not_valid_comparisons(self):
        baseline = [self.report(1, 0), self.report(2, 0)]
        candidate = [self.report(3, 0), self.report(4, 0)]
        self.check_result(
            self.run_gate(baseline, candidate), 2, "baseline_median_not_positive"
        )
        duplicate = self.report(4, 1, measured_at="2026-01-01T08:00:01+08:00")
        self.check_result(
            self.run_gate(baseline, [candidate[0], duplicate]),
            2,
            "timestamps_not_distinct",
        )

    def test_bad_limits_input_and_excess_reports_fail_without_details(self):
        base = [self.report(1, 1), self.report(2, 1)]
        trial = [self.report(3, 1), self.report(4, 1)]
        for baseline, candidate, limit in (
            (base, trial, "private-marker"),
            (base, trial, "1000.000001"),
            (base, trial, "1e0"),
            (base, trial + [trial[0]] * 15, "5"),
            (base, trial[:1], "5"),
            (base, trial[:1] + [self.root / "private-missing"], "5"),
        ):
            with self.subTest(limit=limit, count=len(candidate)):
                result = self.run_gate(baseline, candidate, limit)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, b"")
                self.assertNotIn(b"private-", result.stderr)

    def test_duplicate_keys_and_size_cap(self):
        baseline = [self.report(1, 1), self.report(2, 1)]
        candidate = [self.report(3, 1), self.report(4, 1)]
        for body in (
            b'{"schema_version": 1, "schema_version": 1}',
            b" " * (256 * 1024 + 1),
        ):
            candidate[-1].write_bytes(body)
            result = self.run_gate(baseline, candidate)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, b"")
