# Architecture of the retained benchmark utilities

Current main contains four standard-library commands: exact-byte report receipts,
single-report p95 budgets, comparable repeat summaries, and baseline/candidate
repeat regression gates. They read explicitly supplied local artifacts and do
not import a model runtime or perform inference.

The portable-bundle and runtime foundation PRs #1 and #2 were closed without
merging. Their implementation remains outside main. The response contract in
PR #23 merged into the runtime branch and is not a main-branch prerequisite.

`benchmark_repeat_check.py` validates saved output from `benchmark_repeat.py`.
It reuses bounded local reads and strict JSON member handling; its schema and
semantic checks describe the existing producer contract. Format validation does
not authenticate reports or repeat benchmark measurements.

See [the decision](decisions/0002-repeat-summary-contract.md) for acceptance.

## Package a model and its test vectors

The `edgeforge pack` and `edgeforge inspect` commands transport a model, typed input/output vectors, and a versioned manifest in a deterministic ZIP. Inspection checks member names, lengths, hashes, and bounded numeric tensors in memory. A matching hash establishes integrity relative to the manifest. Model provenance and device inference require separate evidence.
