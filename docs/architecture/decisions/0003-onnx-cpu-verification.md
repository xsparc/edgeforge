# Execute portable bundles with ONNX CPU

Status: adopted for draft implementation by the complete portfolio development
mandate of 9 December 2026. EF-ONNX-CPU follows merged portable-bundle PR #25.

Current main can transport and inspect model/reference-vector bundles but cannot
execute them. Close that core workflow gap with an explicit optional ONNX Runtime
CPU adapter and `edgeforge verify`. The closed runtime PR #2 is historical work;
this is an independent implementation from current main, not a stacked revival.

Verify bundle integrity and tensor contracts before loading model bytes. Require
the declared ONNX runtime and CPUExecutionProvider; request only that provider,
disable fallback, set declared intra-op threads and sequential graph execution.
Compare model input/output names, dtypes and known dimensions with the bundle.
Dynamic dimensions are allowed only when actual output arrays match the concrete
declared shape. No implicit batch axis is introduced: each NPZ case is one run.

Apply declared affine preprocessing in float64, cast to the input dtype, and
reject nonfinite values. Floating outputs use
`abs(actual-reference) <= atol + rtol*abs(reference)`, normalized before arithmetic
to avoid overflow at finite float64 extremes. Integer and boolean outputs use
exact equality regardless of tolerances. Count every mismatch across every case
and output. Reports bind bundle/model digests, runtime version, provider, threads,
case count, tolerances and agreement counts. No timing/performance claim is made.

Exit 0 means all cases agreed, 1 means a completed execution disagreed, and 2
means invalid input, missing runtime or execution failure. Failures emit stable
error categories without Python exception details. Do not write model outputs or
modify the input bundle. The optional runtime remains absent from pack/inspect.

These are trusted local models executing native code in the current process.
This is not a sandbox, timeout, memory quota, authenticity check or safety proof.
ExecuTorch, accelerators, quantization, external model weights, overridable
initializers, device benchmarks and services are outside this milestone. Models
must be self-contained ONNX bytes. No custom-op library or provider is loaded by
EdgeForge. Imported graph content does not authorize filesystem/network actions.

The [ONNX Runtime Python API](https://onnxruntime.ai/docs/api/python/api_summary.html)
defines byte-backed sessions, explicit provider selection and output execution.
Its [threading documentation](https://onnxruntime.ai/docs/performance/tune-performance/threading.html)
describes intra-op limits and sequential graph execution. Dependency versions
are pinned for the runtime/model test generator; NumPy stays below 2.4 so typing
and all supported Python 3.11 environments share compatible stubs.

Acceptance: real CPU tests cover all six tensor types, scalars, multiple inputs
and outputs, dynamic shapes, preprocessing, tolerance mismatch, exact int64
comparisons, malformed models, nonfinite results and recovery. Run the generated
model through CLI pack/inspect/verify and repeat verification from an installed
wheel. Mocked provider-unavailable tests are separate from real model execution.
