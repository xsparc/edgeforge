# Architecture of the retained benchmark utilities

Current main contains four standard-library commands: exact-byte report receipts,
single-report p95 budgets, comparable repeat summaries, and baseline/candidate
repeat regression gates. They read explicitly supplied local artifacts and do
not import a model runtime or perform inference.

The original portable-bundle and runtime foundation PRs #1 and #2 were closed
without merging. Portable bundles were subsequently implemented in merged PR #25.
The response contract in
PR #23 merged into the runtime branch and is not a main-branch prerequisite.

`benchmark_repeat_check.py` validates saved output from `benchmark_repeat.py`.
It reuses bounded local reads and strict JSON member handling; its schema and
semantic checks describe the existing producer contract. Format validation does
not authenticate reports or repeat benchmark measurements.

See [the decision](decisions/0002-repeat-summary-contract.md) for acceptance.

## Package a model and its test vectors

The `edgeforge pack` and `edgeforge inspect` commands transport a model, typed input/output vectors, and a versioned manifest in a deterministic ZIP. Inspection checks member names, lengths, hashes, and bounded numeric tensors in memory. A matching hash establishes integrity relative to the manifest. Model provenance and device inference require separate evidence.

## ONNX CPU execution

`edgeforge verify` loads a checked bundle and executes every reference case using
an explicit CPU provider. The optional runtime is imported only for verification;
retained-report utilities and packaging remain independent. The
[runtime decision](decisions/0003-onnx-cpu-verification.md) defines preprocessing,
comparison, failure categories and the trusted-local-model boundary.

## Compare portable deployment contracts

The offline comparator receives two verified bundles and separates asset-byte
changes from runtime and tensor contract drift. Configuration comparison is
conservative, including positional order and explicit preprocessing. No model
code runs. See `tests/test_bundle_compare.py` for the three CLI outcomes.

The CPU adapter uses one per-session map of named dimensions exposed by
runtime metadata. Repeated names must agree across the declared interface,
following the [ONNX IR shape rules](https://onnx.ai/onnx/repo-docs/IR.html).
Anonymous axes remain independent. Runtime result validation still checks
actual shapes on every case. No graph internals are inferred.

The CPU benchmark repeats the same verification entry point in process,
using a fresh session per sample and a monotonic timer. Only fully agreeing
series expose timings. See [the scope](../onnx-cpu-verification.md).
