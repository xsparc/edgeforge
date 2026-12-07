# Saved repeat summary validation

Date: 2026-12-08. Baseline: `c6aeffb5f3af00d4f42cc346f41fa4df3f664458`.

Windows / Python 3.12: the 38 existing and new functional tests passed, with
3 platform-only skips and 25 unittest subtests. Saved summaries from all three
producer outcomes remained checkable after removal of the source reports.
Changed-file Ruff lint and formatting passed. Full-repository Ruff initially
reported the pre-existing TRY004 finding in `scripts/benchmark_budget.py`;
the new files have no such finding.

The previously missing project governance checker is added for the current
utility boundary, with malformed-registry, missing-reference and overdue-review
regressions. Its checks concern traceability, not the truth of benchmark evidence.
Final static and dated strict results are recorded below.

No runtime, model, network, dependency or workflow change is included.
Independent review, hosted checks and physical-device evidence are not claimed.
Stable operator-controlled input directories are required; a pre-open symlink
check does not provide an atomic cross-platform no-follow guarantee.

Three governance regressions, static governance, and the strict gate dated 2026-12-08 passed.

Snapshot SHA-256: `4aacc49a57d9a1a98822af4af3446c8cd592a9add99a5c41dcb680062f887484`.
Method: sorted relative filenames and canonical LF bytes, each terminated with NUL.
Only platform line endings differ from local test inputs.
Files: `schemas/benchmark-repeat.schema.json`, `scripts/benchmark_repeat_check.py`, `scripts/check_governance.py`, `tests/test_benchmark_repeat_check.py`, `tests/test_governance.py`.
