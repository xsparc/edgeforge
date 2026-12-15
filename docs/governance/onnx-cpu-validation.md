# ONNX CPU verification evidence

Baseline `f0530c3b4faf2743a718018cca44180f90a93d58`, audited 9 December 2026.
The foundation is healthy: portable bundles merged in PR #25, no open feature
PR needs reconciliation, and baseline tests passed 57 with three existing skips.
Historical PR #2 remains closed; the current branch implements a new bounded
runtime slice independently from main.

`tests/test_inference.py` executes generated real ONNX models for all supported
tensor types, scalar cases, symbolic dimensions, multiple inputs/outputs,
preprocessing, mismatch accounting, exact large integers and finite float64
extremes. Invalid model metadata, nonfinite outputs and unsupported declarations
fail explicitly. Only missing-runtime/provider tests replace adapter discovery;
they are not counted as real execution evidence.

Run `python -m pytest -q`, `ruff check .`, `ruff format --check .`, `python -m mypy`,
`python scripts/check_governance.py --as-of 2026-12-09 --strict` and
`python -m build`. The runnable generated fixture exercises CLI pack/inspect/verify
with real model bytes and references. Repeat that verification using the built
wheel in an isolated environment. Exact observed counts and hosted checks are
recorded in the draft PR. No device benchmark or hardware accelerator is claimed.

Observed on 10 December 2026 with Python 3.12.14, ONNX Runtime 1.32.0, ONNX 1.23.2
and NumPy 2.3.5: 88 tests passed, three existing skips, and 25 subtests passed.
The 31 new tests include real native execution plus explicit dependency/provider
failure contracts. Lint, formatting (39 files), strict typing of the new adapter,
dated strict governance and wheel/sdist builds passed. The generated affine
model's three cases agreed exactly through both the source CLI and installed
wheel. A base-only wheel could inspect the same bundle and reported
`runtime_unavailable` for execution; installing the optional runtime enabled the
identical three-case verification. Inputs were retained without modification.
