# EdgeForge

EdgeForge explores portable edge AI deployment and reproducible benchmark evidence
for ONNX Runtime and ExecuTorch.

Current main provides offline utilities for retained benchmark reports:
[receipts](docs/benchmark-receipts.md), [p95 budgets](docs/benchmark-budgets.md),
[repeat summaries](docs/benchmark-repeat-runs.md),
[regression gates](docs/benchmark-regression-gate.md), and
[saved-summary checks](docs/repeat-summary-check.md).
Portable bundle packaging and [ONNX CPU reference verification](docs/onnx-cpu-verification.md)
are available below. Target-device benchmarking and ExecuTorch remain future work.

MIT licensed. Model and runtime licenses remain separate.

## Package a model and its test vectors

The `edgeforge pack` and `edgeforge inspect` commands transport a model, typed input/output vectors, and a versioned manifest in a deterministic ZIP. Inspection checks member names, lengths, hashes, and bounded numeric tensors in memory. A matching hash establishes integrity relative to the manifest. Model provenance and device inference require separate evidence.

Install with `python -m pip install .`. Supply the model as opaque bytes and an NPZ with numeric arrays named `input__x` and `output__y`. Each array has a leading case axis. For tensors with per-case shape `[2]`, use a config such as the following.

```json
{"runtime":"onnx","inputs":[{"name":"x","dtype":"float32","shape":[2]}],"outputs":[{"name":"y","dtype":"float32","shape":[2]}]}
```

```sh
edgeforge pack --model model.onnx --vectors vectors.npz --config config.json --output model.efb
edgeforge inspect model.efb
```

Install the optional runtime with `python -m pip install ".[onnx]"` and execute
all reference cases using `edgeforge verify model.efb`. Exit 0 means agreement,
1 means disagreement, and 2 means an input/runtime error. Models are trusted local
artifacts executing in-process. See the [complete runnable example](docs/onnx-cpu-verification.md).

## Check a model upgrade offline

`edgeforge compare baseline.efb candidate.efb` verifies both bundles, then
reports changed runtime, provider, thread count, preprocessing and tensor
names, order, shape or dtype. Exit 1 marks a changed deployment contract, 0
means the declared contract is unchanged, and 2 means an unreadable or invalid
bundle. Model and vector byte changes are reported separately and do not alone
fail the gate. A matching contract does not establish numerical equivalence.
Both bundles must fit in memory. No inference provider is required.
