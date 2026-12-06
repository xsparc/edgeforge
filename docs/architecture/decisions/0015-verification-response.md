# ADR 0015: Verification response

Status: accepted
Date: 2026-12-06

## Decision and acceptance


`edgeforge comparison-bundle-verification-schema` prints the closed v1 response
schema. Bundle and exact HTML/CSV verification emit this model only after checks
succeed. Required fields are schema_version=1, verified=true, boolean
source_checked and identity_checked, and interpretation=local_source_consistency_only.

`read_bundle_verification_response` validates up to 4096 bytes of JSON with strict
literal types and required fields. Unknown/duplicate fields, unsupported claims,
wrong types, malformed JSON and oversized inputs are rejected. Record validity
does not prove that any recorded checks ran; consumers must independently execute
checks against retained sources and identities when evidence is required.

The wire response and normalized bundle encodings are unchanged. No inference,
network access or new dependency is involved. This change targets the existing
runtime-benchmarks foundation branch; the main-branch retained benchmark tools
are independent and remain outside this PR.

Acceptance: the contract and negative cases in `tests/test_verification_response.py` pass,
existing tests and required lint/build checks pass, and strict governance passes.
Scope excludes live services, releases and changing retained encodings.

Research: `docs/governance/verification-response-direction.md`. Verification: `docs/governance/verification-response-validation.md`.
