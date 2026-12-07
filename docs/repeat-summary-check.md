# Check a saved repeat summary

```sh
python scripts/benchmark_repeat_check.py --schema
python scripts/benchmark_repeat_check.py repeat-summary.json
```

The checker accepts the three outcomes emitted by `benchmark_repeat.py`:
`summarized`, `incomparable` and `agreement_failed`. Validity does not mean the
benchmark succeeded: a well-formed failed-agreement record is also valid.
Exit 0 emits `schema_version: 1`, `valid: true` and interpretation
`repeat_summary_validity_only`; invalid or unavailable input exits 2, with a
fixed stderr message and no success JSON.

Input must be a regular UTF-8 JSON file no larger than 4096 bytes. Duplicate and
unknown fields, unsupported claims and nonfinite numbers are rejected. Report
count is 2–16. Successful summaries must have ordered nonnegative min/median/max
values; two-report summaries must use the producer's midpoint arithmetic.
The schema describes shape; the reader also checks numeric relationships.

Only the specified summary is read, and it is never modified. The checker does
not open reports, bundles, models or network connections. It does not establish
the truth of the saved measurements, comparability, numerical agreement or
performance. Use stable operator-controlled directories: final symlink rejection
occurs before opening and is not an atomic cross-platform no-follow guarantee.
