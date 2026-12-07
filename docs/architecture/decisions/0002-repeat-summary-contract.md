# Validate retained repeat summaries

Status: accepted
Date: 2026-12-08

The next milestone targets current main. The older saved verification-response
task depends on a foundation stack whose PRs were closed without merging.
Do not restore that stack as part of this change.

Add a dependency-free offline summary checker and a closed Draft 2020-12 schema
for actual `benchmark_repeat.py` output. Accept all three existing outcomes;
metrics occur only with `summarized`. Require 2–16 reports, finite nonnegative
ordered min/median/max values and the producer's two-report median arithmetic.
Reject duplicate/unknown fields, unsupported versions, trailing JSON, invalid
UTF-8, oversized and nonregular inputs. Cap reads at 4096 bytes plus a sentinel.
Output only validity and a fixed interpretation; never echo paths or metrics.

The alternative is rerunning a summary over original reports. A saved summary
often outlives access to those reports, so this format check is independently
useful. It does not substitute for that rerun or prove comparability, agreement,
source identity, device performance or provenance. Final symlink checks are
pre-open checks; directories must remain under stable operator control.

The JSON Schema [object contract](https://json-schema.org/understanding-json-schema/reference/object)
supports explicit required fields and closed objects. Arithmetic remains a
reader check. The direction brief and observed validation live in governance.

Acceptance: generated success, incomparable and failed-agreement summaries pass
after source removal; invalid cases fail with sanitized diagnostics and no
success JSON; input bytes are preserved; tracked schema matches CLI output.
