# KRT-05 Final Evaluation

**Status: NOT ACCEPTED — DEFERRED**

## Scope delivered

KRT-05 adds production `QueryEngine` evaluation, reviewed route and disposition checks, evidence provenance and citation-membership checks, fail-closed conversation clarification, optional grounded live synthesis, compact evidence references, bounded retrieval context, and claim-count guidance. The final synthesis contract also requires exact source identifiers, direct evidence for caller relationships, local-versus-global control-flow distinctions, and evidence for execution order and call arguments. Focused prompt-contract regressions cover these instructions.

## Validation

- `env UV_CACHE_DIR=/tmp/kms-uv-cache uv run pytest -q tests/test_grounded_synthesis_refs.py` — **6 passed**.
- Live production-path benchmark, using the requested `krt05-grounded-synthesis-v3` configuration — **failed before synthesis**. `scip-python` exited because it could not find a `pip` command in its isolated `PATH`; no final live report or run capture was produced.
- Deterministic production-path fallback — **failed at the same SCIP indexing setup**, before evaluation. No current-commit deterministic report was produced.
- Existing `nlp/artifacts/evaluation/krt05-live-synthesis-v5.json` — **24/24 automated cases passed**, with zero route/evaluation failures, citation-membership violations, or evidence-provenance violations. Its execution metadata identifies commit `b21cf89`; it is a prior run, not validation of this final prompt change. The report keeps semantic claim support as `not_evaluated`.

## Human claim review and limits

Review of the recorded v5 claims confirms unresolved semantic failures: `seed-decl-04` changes `calculate_subtotal` to `calculate_subtotals`; `seed-call-02` asserts normalization-before-availability without sufficient caller/order evidence; `seed-call-03` does not establish the requested caller; `seed-passage-01` makes unsupported negative and conditional call claims; and `seed-passage-02` cites the availability implementation for the claim that the normalized SKU is passed to it. Citation IDs belong to retrieved evidence, but that membership check does not prove semantic entailment.

The prompt improvements are guidance, not a guarantee. Their effect has not been checked in a new live run, and the known v5 claims include unsupported behavior in code relationship and control-flow answers. KRT-05 is therefore **deferred** until the production-path benchmark can run on the final commit and an independent review confirms these claims are handled safely. No automated semantic validation is claimed.
