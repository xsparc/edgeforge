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
