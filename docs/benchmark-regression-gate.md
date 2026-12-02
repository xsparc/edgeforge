# Gate retained benchmark repeats

Use Python 3.11 or newer from a checkout, with two sets of 2–16 saved
EdgeForge v1 benchmark reports from the same declared technical conditions:

```sh
python scripts/benchmark_regression_gate.py \
  --baseline baseline-a.json baseline-b.json \
  --candidate candidate-a.json candidate-b.json \
  --max-regression-percent 5 --max-candidate-p95-ms 20
```

The optional absolute limit caps the candidate group's **median of report-level
p95s**, not every run. The relative limit allows the candidate median up to
baseline median × (1 + percent / 100), inclusive. The baseline median must be
positive. Set the percent to zero to disallow any increase. Limits use plain
decimal notation (up to four digits before the decimal point and up to six
after), with a relative limit between 0 and 1000 percent and a positive
absolute limit. The arithmetic uses fractions of the validated report values'
decimal representations, without rounding the comparison to a display precision.

| Outcome | Exit code |
| --- | ---: |
| `within_limits` | 0 |
| `relative_limit_exceeded` or `absolute_limit_exceeded` | 1 |
| Invalid/missing input, `timestamps_not_distinct` or `baseline_median_not_positive` | 2 |
| `agreement_failed` | 3 |
| `incomparable` | 4 |

Reports are checked with the same bounded reader as the repeat summary. All
timestamps must represent distinct instants across both groups, and all reports
must pass their declared numerical agreement and match declared technical
descriptors, including bundle digest. These checks do not prove independent
executions or equivalent hardware. This is not a cross-model gate, a pooled
latency percentile, or a statistical significance test. It does not run
inference or modify the reports. The gate emits no paths, measurements,
thresholds, or machine descriptors. A pass/fail still conveys limited timing
information; only share outcomes if that is acceptable.
