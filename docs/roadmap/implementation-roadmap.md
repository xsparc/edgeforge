# Retained benchmark utility roadmap

## EF-REPEAT-CHECK: saved repeat summary contracts

Validate retained repeat summaries from current main without running inference
or requiring source reports. Deliver a closed schema, bounded reader, CLI,
producer/consumer regressions and traceable validation evidence.

Acceptance is in [the decision](../architecture/decisions/0002-repeat-summary-contract.md).
Foundation PRs #1 and #2 are closed and unmerged; reviving or replacing that
runtime stack requires its own scope review. The older verification-response
handoff is not implemented on main by this milestone.

Next trigger: review the draft and obtain feedback on retained report workflows
before selecting a further capability. No merge, release or deployment is implied.

## Package a model and its test vectors

The `edgeforge pack` and `edgeforge inspect` commands transport a model, typed input/output vectors, and a versioned manifest in a deterministic ZIP. See [verification](../../tests/test_bundles.py).

## EF-ONNX-CPU: execute reference cases

The 9 December 2026 portfolio mandate adopts an independent runtime slice after
merged PR #25: real ONNX CPU execution and reference agreement through the SDK/CLI.
See the [accepted decision](../architecture/decisions/0003-onnx-cpu-verification.md)
and [evidence](../governance/onnx-cpu-validation.md). No merge dependency on closed
foundation PR #2 exists. Next candidates are measured CPU benchmark receipts or an
ExecuTorch adapter, each requiring its own real-runtime evidence.

## Compare portable deployment contracts

The offline comparator receives two verified bundles and separates asset-byte
changes from runtime and tensor contract drift. Configuration comparison is
conservative, including positional order and explicit preprocessing. No model
code runs. See `tests/test_bundle_compare.py` for the three CLI outcomes.

The CPU benchmark receipt covers complete fresh-session verifications.
Steady-state inference and device benchmarks remain separate work.
