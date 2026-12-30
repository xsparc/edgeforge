# Verify an ONNX bundle on the CPU

Install `python -m pip install ".[onnx]"`, then run:

```sh
edgeforge verify model.efb
edgeforge verify model.efb --atol 0 --rtol 0
```

Each vector case executes once through ONNX Runtime's CPUExecutionProvider. The
NPZ leading case axis is removed before feeding the model; a model batch dimension
must be declared explicitly in the tensor shape. Configured floating-point affine
preprocessing runs before inference. Outputs must match their exact declared
names, dtypes and concrete shapes and contain only finite values.

Float outputs use `abs(actual-reference) <= atol + rtol*abs(reference)`, with
defaults of 1e-5 for both tolerances. Integer/boolean outputs compare exactly.
The JSON report records digests, runtime version, provider, thread count, cases,
tolerances and per-output mismatch counts. It contains no model outputs or paths.
Exit 0 means agreement, 1 means disagreement, and 2 means an input/runtime error.
`runtime_unavailable` means install the optional runtime and check CPU support;
`runtime_error` means model loading, execution or the output contract failed.

## Run a complete local example

The fixture generator needs `onnx==1.23.2` in addition to the runtime extra.
Use a new directory and output file; existing artifacts are never overwritten.

```sh
python -m pip install ".[onnx]" onnx==1.23.2
python examples/make_cpu_fixture.py --output example-artifacts
edgeforge pack --model example-artifacts/model.onnx --vectors example-artifacts/vectors.npz --config example-artifacts/config.json --output example-artifacts/model.efb
edgeforge inspect example-artifacts/model.efb
edgeforge verify example-artifacts/model.efb --atol 0 --rtol 0
```

The generated model computes `y=2*x+1`. Three independently specified cases must
agree exactly. Change a reference tensor before packing to exercise exit 1.

Only trusted, self-contained local ONNX models are supported. Execution is native
and in-process, with no sandbox, deadline or resource quota. External weight
files, overridable initializers, custom providers, ExecuTorch and accelerators
are unsupported. Bundle hashes establish integrity relative to the manifest,
not authorship or model trust. CPU agreement does not establish target-device
performance, accuracy on unseen inputs or cross-provider equivalence.

See the [decision](architecture/decisions/0003-onnx-cpu-verification.md) and
[verification record](governance/onnx-cpu-validation.md).

## Checking a candidate

Run `edgeforge compare original.bundle candidate.bundle` to check the declared
interface. Follow it with `edgeforge verify candidate.bundle` only for a trusted
model. A candidate can keep its interface and change reference values.
The execution gate exits 1 for numerical disagreement even when comparison
exits 0. Treat exit 2 as an input, dependency or execution failure.

## Inclusive tolerance boundaries

The comparison uses float64 differences and the reference's absolute value.
For example, 3 versus 2 passes with absolute tolerance 1 and relative
tolerance 0. The next larger float64 fails. When both the difference and
allowance overflow, the comparison halves the operands before subtraction
and scales the allowance by the same factor. Integer outputs remain exact.

## Named dynamic axes

A model declaring two axes named width promises the same concrete size for
both. A 2 by 3 reference tensor cannot satisfy [width, width]. Use different
names or anonymous dimensions when sizes vary independently. Verification
checks the symbols exposed by ONNX Runtime across inputs and outputs before
running any case. Each verification starts with an empty binding table.
The NPZ case count remains outside these model axes.

## Measure repeat verification cost

Run `edgeforge benchmark model.bundle --repeats 3` on a trusted model.
One untimed verification precedes 1–20 measured runs. Each sample covers
in-memory unpacking, fresh CPU session creation, preprocessing, inference
and agreement over every case at default tolerances. File I/O and JSON
printing are excluded. A mismatch returns 1 with no samples and the failed
verification. Setup and execution failures return 2. Compare raw nanoseconds
only under controlled conditions with matching bundles, runtime and threads.
This measures the full verification workflow. It cannot estimate isolated
operator latency or performance on a target device.
