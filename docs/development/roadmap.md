# KMS Development Roadmap

> Canonical execution ledger for KMS product development.
> Product contract: `docs/product/ramp-prd.md`.
> Current intelligence objects: `docs/product/ramp-intelligence-model.md`.
> Current Ramp runtime: `docs/architecture/ramp.md`.
> Scoring spec vs implemented subset: `docs/product/ramp-candidate-scoring.md`.

**Last updated:** 2026-11-29
**Current branch:** `feat/krt-05-hybrid-answerability`
**Current milestone:** Integration and release-readiness
**Current objective:** Integrate the code-intelligence/evaluation branch into `feat/krt-05-evaluation`, keep KRT-05 explicitly deferred, and close the verified Supabase schema/security and frontend dependency gaps before treating Ramp as production-ready.

---

## Documentation map

| Document | Authority |
|---|---|
| `docs/product/ramp-prd.md` | Customer outcome and product contract |
| `docs/product/ramp-redesign.md` | Accepted design direction (historical RID plan; not execution status) |
| `docs/product/ramp-intelligence-model.md` | Current evidence/candidate objects and epistemic rules |
| `docs/product/ramp-candidate-scoring.md` | Scoring/sequencing spec; notes where code differs |
| `docs/architecture/ramp.md` | Current Ramp intelligence and API boundary |
| `docs/product/ramp-candidate-evaluation-2026-09-20.md` | Read-only live candidate-quality snapshot |
| `docs/decisions/ADR-003-deterministic-ramp.md` | Deterministic fact/selection layer |
| `docs/decisions/ADR-004-imports-are-not-workflows.md` | Import edges are structural, not behavioral proof |
| `docs/architecture/knowledge-reliability.md` | Current knowledge-pipeline audit and target architecture |
| `docs/development/milestones/2026-11-22-krt-03-hybrid-retrieval-design.md` | KRT-03 retrieval design, sequence, and acceptance criteria |
| `docs/development/milestones/2026-11-26-krt-04-authenticated-repository-routing.md` | KRT-04.8 authenticated repository propagation and production routing |
| `docs/development/milestones/2026-11-26-krt-05-evaluation-design.md` | KRT-05 evaluation strategy, metrics, dataset, and implementation sequence |
| `docs/development/milestones/2026-11-14-knowledge-reliability.md` | Specified implementation milestone and acceptance criteria |
| this file | Task state, verified status, selected next work |

Do not copy pipeline diagrams into every document. Link here or to the intelligence model.

---

## Execution rules

```text
PLANNED → SPECIFIED → IN_PROGRESS → IMPLEMENTED → VERIFIED → ACCEPTED
                              ├→ BLOCKED
                              ├→ DEFERRED
                              └→ REJECTED
```

Implementation is not verification. Acceptance requires appropriate tests, runtime/manual verification, and review against the task's acceptance criteria. Do not advance a state without evidence in this repository or a dated evaluation artifact.

---

## Product direction

Ramp is an evidence-backed progression of bounded engineering outcomes:

```text
ORIENT → BUILD MENTAL MODEL → UNDERSTAND ROLE SURFACE
      → TRACE A REAL WORKFLOW → LEARN HOW CHANGES HAPPEN
      → MAKE A SAFE CONTRIBUTION → BECOME INDEPENDENTLY USEFUL
```

The First 7 Days framing is a time horizon, not a requirement to produce seven filler steps.

The central product question is:

> Given everything KMS knows about a company and a new engineer's role, what is the smallest sequence of understanding and real work that gets that engineer to their first safe, meaningful contribution?

A Ramp step is a learning/work outcome. Files, modules, and import edges are evidence, not the unit of onboarding.

An `IMPORTS` edge (`A imports B`) is a structural dependency. It does not, by itself, prove runtime execution order, a business workflow, ownership, or that a path is useful to a new engineer. See `docs/decisions/ADR-004-imports-are-not-workflows.md`.

---

## Current status

| Area | Status | Notes |
|---|---|---|
| KRT-02 code intelligence | VERIFIED | Tree-sitter declarations and persisted SCIP occurrences; Python, Go, and TypeScript integrations exercised separately. See `docs/development/milestones/2026-11-22-krt-02-code-intelligence.md`. |
| KRT-03 hybrid retrieval | VERIFIED — bounded deterministic retrieval foundation; semantic/fusion scope deferred | Task-aware routing, snapshot-scoped lexical source chunks, symbol lookup, SCIP occurrence retrieval, and Supabase tenant/snapshot integration are verified. Latest full NLP suite: **310 passed, 8 skipped, 6 warnings, 4 subtests passed**; router Supabase integration: **1 passed**. See the acceptance review in the KRT-03 design note. The original semantic-code-retrieval + RRF acceptance criteria were not implemented and are explicitly deferred; this milestone does not claim a complete semantic hybrid retriever. |
| KRT-04 typed query planning and grounded synthesis | MERGED — PR #29 | Typed query planning, bounded evidence gathering, claim-level citation membership validation, and authenticated repository routing; semantic claim support remains unevaluated. |
| KRT-05 evaluation and observability | IMPLEMENTED — acceptance review in progress | Latest deterministic production-path report: 24/24 reviewed cases passed; zero execution errors, provenance violations, or citation-membership violations. Semantic synthesis and human claim-support review remain unverified. The opt-in live-synthesis path is implemented but awaits local execution. |
| Reliability Batch 1 | ACCEPTED | Tenant/failure semantics hardened. Unchanged by this branch; not re-verified on 2026-09-21. |
| Reliability Batch 2 | ACCEPTED | Redis pending-message recovery/ACK semantics hardened. Not re-verified on 2026-09-21. |
| Reliability Batch 3 | ACCEPTED | Durable codebase-analysis lifecycle and failure propagation. Not re-verified on 2026-09-21. |
| Ramp progress | ACCEPTED | User-specific progress persists and hydrates (code + prior tests). Not re-verified on 2026-09-21. |
| Ramp contextual Ask | IMPLEMENTED | Query engine can pass Ramp context into synthesis (`nlp/tests/test_query_engine_context.py`). Live worker usefulness is unverified. |
| Ramp frontend rendering | UNVERIFIED | Frontend lives in `kms-frontend`, outside this repository. |
| RID-01 evidence model | ACCEPTED | Target reasoning objects and evidence strength defined. |
| RID-02 evidence inventory | ACCEPTED | Existing KMS evidence and limitations mapped; inventory has grown since acceptance (see RID-05). |
| RID-03 real KMS proof | ACCEPTED | GitHub ingestion is a manual proof of a real workflow. Generated candidates are not this proof. |
| RID-04 candidate scoring + sequencing | ACCEPTED (spec) / IMPLEMENTED (subset) | Spec remains authoritative. Weighted learning scores, learning/contribution gates, and prerequisite-aware selection exist. See scoring gaps below. |
| RID-05 clean Ramp intelligence rewrite | IN_PROGRESS | Production path is `RampPlanner`. Workflow candidates are bounded import-path graphs, not validated workflows. |
| RID-06 legacy before/after fixture | REJECTED | The module-first generator is gone, so a before/after vs that output cannot be reproduced. Superseded by the 2026-09-20 live candidate evaluation. |
| Live candidate-quality evaluation | VERIFIED (structural snapshot) | `docs/product/ramp-candidate-evaluation-2026-09-20.md`. Human usefulness is not validated. |
| RID-07 Go route/handler corroboration | VERIFIED | Read-only extractor + focused tests + dated evaluation. Local verification: 3 route-evidence tests and 9 Ramp-v2 tests passed. Not yet accepted for product usefulness. No graph or plan writes. |
| Customer validation | NOT STARTED | No repository evidence of an engineer-who-did-not-build-KMS using Ramp. |
| Live DB/schema reconciliation | PLANNED | Live Supabase schema is ahead of repo SQL; not a current Ramp blocker. |
| RLS/security reconciliation | PLANNED | Required before broad customer exposure. |
| Canonical migration workflow | PLANNED | Required before future schema changes accumulate. |

---

## Ramp rewrite decision

The previous implementation strategy was incremental extension of `RampPlanGenerator`. That strategy remains rejected.

**Decision:** rewrite the Ramp intelligence layer around normalized evidence, workflow *candidates*, deterministic gates/scoring/sequencing, and a thin persistence/API boundary.

`RampPlanner` (`nlp/ramp/generator_v2.py`) is the production intelligence entrypoint, instantiated from `nlp/api.py`. There is no `nlp/ramp/generator.py` compatibility module on this branch.

---

## RID-01 — Target evidence model — ACCEPTED

Defined internal reasoning objects for company context, implementation surfaces, implementation relationships, capabilities, workflows, ownership/history, risk/verification, role relevance, learning candidates, and contribution candidates.

Evidence strength is classified as `direct`, `derived`, `inferred`, or `missing`.

---

## RID-02 — Current evidence inventory — ACCEPTED

KMS provides company-scoped repositories/files/modules, ownership edges, GitHub-derived `raw_data`, and (as of this branch) deterministic Python/Go `IMPORTS` edges written during baseline sync.

It still does not provide route/handler/call/queue/persistence/test evidence that would distinguish a structural dependency path from a runtime workflow. Do not invent that intelligence.

---

## RID-03 — Real KMS workflow proof — ACCEPTED

The GitHub ingestion path is a **manually established** behavioral proof:

```text
GitHub webhook
  → request/signature validation
  → event validation
  → core ingestion
  → idempotency check
  → events persistence
  → raw_data persistence
  → Redis github_jobs publication
```

This supports a backend learning outcome such as tracing one GitHub event through those boundaries.

It does **not** mean `WorkflowDiscoverer` currently emits this chain. Live candidates on 2026-09-20 were import paths labeled `api implementation flow` / `nlp implementation flow`, not this ingestion sequence.

It does **not** justify an autonomous first coding task.

---

## RID-04 — Candidate scoring + sequencing — ACCEPTED (spec)

Defined deterministic learning gates, weighted scoring, contribution readiness gates, prerequisite ordering, stage progression, redundancy handling, risk blocking, and explainability metadata.

Implemented subset (code, 2026-09-21):

- weighted 0–100 learning score on `RampCandidate`;
- learning eligibility gates (company scope, evidence, action, verification, non-high/unknown risk);
- contribution eligibility gates; the planner emits **no** contribution candidates;
- prerequisite + stage-order selection.

Not implemented (do not claim otherwise):

- evidence corroboration bonus;
- role-relevance trust ladder beyond path/module keyword tokens;
- contribution readiness score and 70/100 threshold;
- redundancy penalty;
- explicit shorter-sequence cap (selection currently keeps every eligible candidate whose prerequisites are satisfied);
- LLM explanation (`polish_why` is accepted by the API and unused by `RampPlanner`).

---

## RID-05 — Clean Ramp intelligence rewrite — IN_PROGRESS

### Architecture

See `docs/architecture/ramp.md` and `docs/product/ramp-intelligence-model.md`. Short form:

```text
KMS indexed knowledge
        ↓
  RampEvidenceStore
        ↓
 WorkflowDiscoverer (bounded directed import paths)
        ↓
  RampCandidateEngine
        ↓
     RampPlanner → RampStore / API
```

### Verified on this branch

| Claim | Evidence |
|---|---|
| Production API uses `RampPlanner` | `nlp/api.py` |
| No module-first generator on the production path | no `nlp/ramp/generator.py`; planner does not inherit a legacy generator |
| Company scoping at evidence extraction | `RampEvidenceStore` filters by `company_id` |
| Contribution candidates are not emitted | `RampPlanner._build_candidates` |
| Bounded directed paths, caps, cycle fallback, isolated-file ignore, weak-relation abstention | `nlp/ramp/workflows.py` + `nlp/tests/test_ramp_v2.py` |
| Python/Go `IMPORTS` extraction and indexing | `nlp/codebase/relationships.py`, `relationship_indexer.py`, `nlp/tests/test_relationships.py`; indexer called from baseline sync |
| Planner does not invent workflows without relationship evidence | `test_planner_does_not_fabricate_workflow_without_relationship_evidence` |

### Current limitation (verified)

Workflow *candidates* are bounded directed paths over graph edges whose endpoints are FILE entities, excluding `PART_OF` and `OWNS`. On the live evaluation snapshot, every supporting signal was a direct `IMPORTS` edge.

`IMPORTS` with extractor confidence `1.0` is stored as a direct graph fact. `WorkflowDiscoverer` then labels the path `<first-module-segment> implementation flow` and sets workflow confidence from relation strength (`direct` when confidence ≥ 0.8). That confidence describes the **import edges**, not a verified control/data-flow workflow.

Go package imports resolve to the first sorted non-test `.go` file in the package, not a specific symbol. Unresolved/external imports are dropped, not stored as inferred facts.

`RampCandidateEngine.select` does not cap sequence length or penalize redundant shared-leaf paths. A company with many import paths can therefore receive many workflow-learning steps.

Role surface selection still uses path/module keyword tokens. That is a discovery heuristic, not ownership proof. The generated action text says so; scoring still treats a keyword match as high role relevance.

### Acceptance criteria (unchanged; not all met)

RID-05 is accepted only when:

1. the production API uses the new planner;
2. no production Ramp intelligence inherits from the deleted module-first generator;
3. company scoping is enforced at evidence extraction and persistence boundaries;
4. selected steps are outcomes, not directory tours;
5. evidence strength is truthful and uncertainty is explicit;
6. prerequisite ordering is deterministic;
7. unsupported contribution candidates are not emitted;
8. stable step IDs and existing progress behavior continue to work;
9. focused and relevant backend tests pass locally;
10. a real populated company smoke test produces a coherent Ramp with customer-indexed evidence **that a new engineer can use as onboarding, not merely an import-path dump**.

Items 1–3, 6–7, and 9 have repository evidence. Item 4 is partial (titles are outcome-shaped; workflow names are module-segment labels). Item 5 is partial (import facts are direct; calling the path a workflow is not). Item 8 is implemented in code (UUID5 step IDs, `RampStore` progress) but not re-verified in this pass. Item 10 fails the 2026-09-20 snapshot: no candidate was a confirmed recognizable responsibility.

---

## RID-06 — Legacy before/after evaluation fixture — REJECTED

Original plan: compare module-first generator output to the new planner.

That comparison is no longer possible: the legacy generator is gone and its output is not checked in.

**Superseding artifact:** `docs/product/ramp-candidate-evaluation-2026-09-20.md` (read-only live snapshot for company `comp_1785181837594`, repository `nahom-zewdu/KMS`). Structural classification only. Human usefulness is explicitly not validated.

---

## RID-08 — Go handler → direct service-call corroboration — IMPLEMENTED

Chosen because the largest evidence-backed gap is not missing path heuristics. It is that Ramp cannot yet tell a new engineer **what a component does** or **what to inspect next** with evidence stronger than `A imports B`. The 2026-09-20 snapshot classified all live candidates as fragments, ordinary dependency chains, or merely potentially useful exploration paths. Adding more import-ranking rules would not close that gap.

### Objective

Determine whether explicit direct calls from an already-resolved HTTP handler through its declared dependency fields provide materially stronger onboarding evidence than `IMPORTS` or route→handler evidence, without claiming a full workflow and without writing to the graph or Ramp plans.

### Scope

In:

- already-resolved Go HTTP handlers from RID-07;
- direct `h.<field>.<method>(...)` calls through fields declared on the handler struct;
- a **read-only** extractor, focused tests, and dated evaluation report.

Out:

- generic Go call graphs;
- SSA/CFG/DFG analysis;
- interface implementation resolution;
- new graph relation types in production indexing;
- changes to `WorkflowDiscoverer`, scoring, or persistence;
- contribution candidates;
- mutating the live Supabase project.

### Acceptance criteria

1. The extractor reports handler symbol, declared receiver field, called method, source file, and line for direct dependency calls when those facts are present.
2. It abstains rather than guessing unresolved handler fields, methods, or implementations.
3. Tests cover direct detection, unrelated package calls, missing fields, multiple calls, and interface-boundary non-resolution.
4. The dated evaluation compares `IMPORTS` → route→handler → route→handler→direct-operation evidence.
5. No production data or Ramp behavior is mutated.
6. The evaluation states whether the signal is strong enough for a narrow promotion and identifies the smallest next product experiment.

### Verification method

- Focused handler-call extractor tests.
- Existing RID-07 route-evidence tests.
- Existing focused Ramp-v2 tests.
- `git diff` review confirming no planner/indexer/persistence behavior change.

### Non-goal

Do not treat a direct interface call as proof of the concrete implementation, complete workflow, ownership, or safe contribution.

---

## RID-09 — Route → handler → direct-operation evidence composition — IMPLEMENTED

RID-07 and RID-08 established two read-only source signals: explicit Gin route → handler resolution and explicit handler-field → dependency-method calls. RID-09 composes those facts without changing graph indexing, WorkflowDiscoverer, scoring, planner behavior, or persistence.

### Objective

Test whether:

```text
HTTP route → concrete handler → explicitly called dependency operation
```

forms a more actionable onboarding boundary than import paths or route-only evidence.

### Scope

In:

- composition of `RouteEvidence` + `HandlerCallEvidence`;
- deterministic joins on handler symbol and handler source file;
- source-backed next-inspection target equal to the observed dependency field/method;
- focused unit tests and a dated structural evaluation.

Out:

- interface implementation resolution;
- generic call graphs / SSA / CFG / DFG;
- runtime ordering;
- ownership or contribution-safety inference;
- graph writes, Ramp-plan writes, planner/scoring changes.

### Current status

Implemented as `nlp/ramp/evidence_composition.py` with focused tests in `nlp/tests/test_evidence_composition.py`.

The evaluation artifact is `docs/product/ramp-evidence-composition-evaluation-2026-09-22.md`.

The structural decision is **PROMOTE TO HUMAN USEFULNESS TEST, not production integration**. The signal is most useful for domain-service boundaries such as GitHub ingestion and baseline synchronization; shared Redis operations are weaker because they describe transport mechanics rather than business responsibility.

### Verification / acceptance

Local execution is still required before marking RID-09 VERIFIED. Acceptance additionally requires a dated human usefulness evaluation with an engineer who did not build KMS. Until then the composition layer remains read-only and unintegrated.

---

## Known limitations and unresolved questions

| Item | State |
|---|---|
| Import paths as Ramp workflow steps | Implemented; **not** validated as useful onboarding |
| Semantic correctness of candidate labels | Labels are first module-path segment + `implementation flow` |
| Live full `RampPlanner.generate` output for the evaluated company | Unverified in this pass; evaluation inspected discoverer inputs/outputs, not a persisted plan |
| Frontend rendering of v2 step shapes | Unverified (separate repo) |
| Contextual Ask live usefulness | Unverified |
| Customer / new-engineer validation | Not started |
| `company_id` API fallback `"default"` | Present in `nlp/api.py`; production tenant-safety of that fallback is unverified here |
| Score weights and contribution threshold | Calibration parameters; not empirically tuned |

---

## Deferred infrastructure

Live Supabase schema reconciliation, RLS/security hardening, and canonical migration workflow remain separate workstreams. Do not pull them into RID-07, RID-08, or RID-09.


---

# 2026-11-14 — Milestone transition: KMS Knowledge Reliability & Trust

**Current branch:** `feat/implementation-relations`  
**Current milestone:** MVP-1 Ramp intelligence/evidence work — handoff pending  
**Next milestone:** KRT — Knowledge Reliability & Trust  
**Status:** SPECIFIED; implementation has not started  
**Specification:** `docs/development/milestones/2026-11-14-knowledge-reliability.md`

## Current milestone record

The current branch extends the Ramp intelligence model with Python/Go import indexing, read-only Go route/handler evidence, direct handler-operation evidence, and evidence composition. The roadmap and related evaluation artifacts explicitly distinguish structural dependencies from behavioral proof.

The work is not accepted as customer-ready Ramp intelligence. RID-05 remains in progress; RID-09's structural evidence composition is implemented but still requires local verification and a human usefulness test. Customer validation remains not started. See the task sections and dated evaluation artifacts above for exact boundaries.

## Branch and merge gate

The next repository integration step is to merge `feat/implementation-relations` **into** `feat/ramp`. PR #20 is not that merge: it merged `feat/ramp` into `feat/implementation-relations`.

Do not start KRT implementation on this branch. After the requested merge:
1. Verify the updated `feat/ramp` head and relevant backend/frontend checks.
2. Create a fresh KRT implementation branch from that merged `feat/ramp` head.
3. Start KRT-00 (tenant isolation/security) only.

## KRT milestone overview

| ID | Workstream | Priority | Status | Exit condition |
|---|---|---:|---|---|
| KRT-00 | Supabase tenant isolation and RPC security | P0 | SPECIFIED | Cross-tenant access is denied and covered by role-aware tests |
| KRT-01 | Durable source snapshots and provenance | P1 | PLANNED | Source is retrievable by exact commit/path/hash and stale deletions reconcile |
| KRT-02 | Code intelligence (symbols and semantic references) | P1 | VERIFIED | Source-backed symbol/reference evidence is available for supported languages |
| KRT-03 | Bounded deterministic retrieval foundation (SQL, lexical, path, SCIP/graph evidence) | P1 | VERIFIED — bounded scope | Snapshot-scoped lexical retrieval, exact declaration lookup, SCIP reference navigation, deterministic task routing, and tenant/snapshot integration verified. Semantic code vectors and rank fusion deferred; see KRT-03 acceptance review. |
| KRT-04 | Typed query planning and grounded synthesis | P1 | SPECIFIED | Validated typed query plan; safe task routing; bounded evidence gathering; claim-level citations validated against retrieved evidence; reliable abstention; follow-up scope tests. First slice: introduce a pure typed query-plan contract and validation tests without changing production routing or synthesis. |
| KRT-05 | Evaluation and observability | P1 | PLANNED | Versioned benchmark and end-to-end traces gate query changes |

**Why KRT-00 comes first:** the live Supabase audit reported RLS/grant/RPC configurations that may permit cross-tenant access. This must be re-verified against the active project and corrected before adding more retrieval surfaces or exposing real customer data.

**Architecture decision:** retain the existing Go, Python, Redis Streams, Supabase/Postgres, and pgvector stack. Improve data contracts, provenance, indexing, retrieval orchestration, and evaluation before considering new infrastructure.

**Scope discipline:** this is not a commitment to build every phase at once. KRT-00 is the only first implementation batch. Each later phase is activated only after the prior acceptance gate and an updated review of the evidence.


---

# KRT execution update — 2026-11-14

**Backend repository:** `nahom-zewdu/KMS`  
**Backend branch:** `feat/krt-00-tenant-isolation`  
**Base commit:** `68ad38f4d2b40f9e9cb535243f1a2dab4ab1ea9b`  
**Frontend repository:** `nahom-zewdu/kms-frontend`  
**Frontend branch:** `feat/krt-00-tenant-isolation`  
**KRT-00 status:** IN_PROGRESS — critical findings confirmed; frontend hardening and database migration/test changes committed; none have been runtime-verified or applied to live Supabase.

## Verified merge and branch state

PR #21 merged successfully. The resulting `feat/ramp` head is `68ad38f4d2b40f9e9cb535243f1a2dab4ab1ea9b`. GitHub compare confirms the new backend branch was created from that exact head. A separate frontend branch was created from its `feat/ramp` head.

## KRT-00 live audit — 2026-11-14

The active Supabase project `iqafzuthrjfykfxndres` was audited read-only. Security Advisor reports 11 public tables with RLS disabled:
`events`, `raw_data`, `edges`, `contributions`, `pull_requests`, `issues`, `query_logs`, `repositories`, `codebase_files`, `file_entity_links`, and `codebase_modules`.

Confirmed policy/RPC defects:
- `company_members` permits self-insert (`WITH CHECK auth.uid() = user_id`) and self-update without a restrictive `WITH CHECK`; a user may be able to self-enroll or alter their own membership role/company.
- `entities` has two permissive `FOR ALL USING (true)` policies.
- `playbooks` has a permissive public `FOR ALL USING (true)` policy.
- `companies` is readable by the public through `USING (true)`.
- `match_documents` is callable by `anon` and `authenticated`, allows a NULL company filter, and has mutable search_path.
- `search_edges_by_entity(text,text[])` is callable by `anon` and `authenticated`, has no company filter, and has mutable search_path. The current Python caller passes a third company filter, so the deployed signature does not match.
- `reconcile_repository_files(uuid,text,text[])` and `replace_implementation_edges(text,uuid[],jsonb)` are callable by browser roles. The former does not verify that the supplied repository belongs to the supplied company before deleting stale rows.
- Integration table grants expose direct browser-role table privileges even though it contains access tokens, refresh tokens, and webhook secrets. This table must become backend-only.

Security Advisor additionally reports mutable search_path on both query RPCs and leaked-password protection disabled. Password protection is tracked separately from the KRT data-boundary gate.

## Live data-integrity snapshot

Read-only counts/consistency checks:
- 2 companies; 2 company memberships, both admins.
- 422 entities; zero null/default company IDs.
- 611 edges; zero null company IDs and zero source/target company mismatches.
- 153 raw_data rows; zero null/default company IDs.
- 149 events; zero null/default company IDs.
- 237 codebase files and 96 modules; no missing repository references.
- 0 file_entity_links.
- 0 contributions; live `contributions` table lacks `company_id`, although current application code expects it.

These are dated audit counts, not durable product metrics. The empty contributions table makes a tenant-column migration feasible without a historical row backfill, but the migration still needs an explicit constraint and verification plan.

## Application access-path findings

- Frontend `GET /api/codebase` used the public anon client without authentication or company/repository scope. It is now changed on the frontend KRT branch to require a verified user and filter file inventory through repositories belonging to the active company.
- Frontend `/api/integrations` now uses the server-only admin client only after membership/role checks and selects non-secret integration metadata.
- Legacy `/onboard/[slug]` queried public playbooks by role only, which could return another company's latest playbook. It now requires a verified session and filters by active company. Public role-slug sharing is disabled until a revocable, unguessable share-token design exists.
- Go/Python workers use service-role credentials; database access must remain service-role-only for raw events, outbox, query logs, legacy analytics, and integration secrets.
- Frontend server routes using the admin client must continue to perform explicit membership and role checks because service_role bypasses RLS.

## Work committed so far

Frontend branch `feat/krt-00-tenant-isolation` (draft PR #3):
- `app/api/codebase/route.ts`: authentication + active-company repository scope; no anon-client query.
- `app/api/integrations/route.ts`: admin-client use behind membership/admin checks; no credential columns in responses.
- `app/onboard/[slug]/page.tsx`: authenticated active-company playbook query.
- Slack OAuth state is now HMAC-signed/time-limited and callback rechecks the authenticated initiating user and company-admin role.
- Active-company switching now verifies the requested company belongs to the authenticated user.
- Added Slack OAuth state tests and frontend security docs.

Backend branch now includes `supabase/migrations/20261114150000_enforce_company_tenant_isolation.sql` and expanded `schema/tests/tenant_rls.sql`. The migration is authored but not run; the SQL harness, frontend lint/build, and backend suites remain unverified. No live database DDL or data/policy changes have been made.

## Remaining KRT-00 work

1. Design and commit one canonical Supabase migration: correct membership/company/playbook/entity policies; enable RLS on all exposed public tables; revoke browser grants on backend-only tables and integration secrets; grant only required member reads; restrict all sensitive RPCs to service_role; fix graph RPC tenant signature; harden repository reconciliation ownership checks and search_path.
2. Resolve schema drift: add `contributions.company_id` with a safe FK/unique key; verify events/raw_data/entities/edges ownership constraints and composite edge endpoint constraints.
3. Extend `schema/tests/tenant_rls.sql` to cover anon denial, membership self-enrollment/self-promotion, cross-company reads/writes, RPC execute privileges, and repository ownership checks.
4. Run migration + SQL harness against disposable PostgreSQL, then run backend and frontend suites/builds.
5. Apply the reviewed migration to the active Supabase project only after disposable verification and explicit deployment approval; re-run Advisors and role-based live checks.
6. Update both roadmaps and open coordinated PRs only when code/tests/docs are ready.

**Do not mark KRT-00 VERIFIED or ACCEPTED until the migration is tested and live database role checks prove the boundary.**


### 2026-11-14 implementation checkpoint

- Supabase remediation migration authored: `supabase/migrations/20261114150000_enforce_company_tenant_isolation.sql`.
- Migration scope: remove permissive company/member/entity/playbook policies; deny self-enrollment/self-promotion; enable RLS on all public tenant/knowledge tables; revoke browser access to integration credentials, raw events, analytics, and worker queues; grant only scoped member reads; require company ID for vector/graph RPCs; restrict sensitive RPCs to service_role; verify repository ownership before file reconciliation; add tenant and composite ownership constraints; add missing `contributions.company_id`.
- Test harness now includes the migration plus anonymous denial, RPC privilege, tenant-scoped graph, membership self-insert, and self-promotion assertions.
- The migration and test harness have **not** been executed. Do not infer correctness from successful GitHub file writes.
- Frontend hardening continues in the separate draft PR #3: Slack OAuth callback authorization and active-company switch validation were added after the initial codebase/playbook changes.


### Pull request tracking

- Backend: [PR #22 — KRT-00 database tenant isolation](https://github.com/nahom-zewdu/KMS/pull/22) — draft; migration and SQL harness require runtime verification.
- Frontend: [PR #3 — KRT-00 frontend access hardening](https://github.com/nahom-zewdu/kms-frontend/pull/3) — draft; lint/build and OAuth tests require runtime verification.
- The two PRs are a coordinated release unit. Neither should merge independently.


### Verification update — 2026-11-15 (user-reported local runs)

- Backend Python suite: **184 passed, 5 warnings, 16.40s**. Warnings are deprecations in `pythonjsonlogger` and PyGithub's `login_or_token` argument; no test failures.
- Frontend: `npm run lint` passed.
- Frontend: `npm run build` passed on Next.js 16.4.3; TypeScript and all 35 static-generation pages completed.
- The user-provided terminal excerpt does not show `git branch --show-current` or the backend/frontend commit SHAs. These results are recorded as local verification evidence, but exact branch/commit association still needs confirmation.
- Still outstanding: execute `schema/tests/tenant_rls.sql` on disposable PostgreSQL; run the dedicated Slack OAuth state tests; review the migration; obtain approval before any live Supabase deployment.
- No live Supabase migration or policy change is recorded.


## KRT-02 execution checkpoint — 2026-11-17

**Status:** IN_PROGRESS  
**Branch:** `feat/krt-02-code-intelligence`  
**Base:** merged `feat/ramp` at `08af5e2987c104a2b9f0523fcbd35bb95e409fe7`  
**KRT-01:** PR #23 merged into `feat/ramp`; local Python suite reported 191 passed and snapshot SQL integration passed. Live baseline snapshot publication was verified before merge.

### First implementation slice: syntax-aware symbol declarations

- Added `nlp/codebase/symbols.py` with Tree-sitter grammars for Python, Go, JavaScript, TypeScript, and TSX.
- Added revision-pinned declaration records with repository ID, path, language, qualified name, kind, exact byte/line spans, content hash, source revision, and extractor version.
- Added deterministic symbol identity and explicit parser-error reporting. Unsupported languages or missing source revisions are not indexed.
- Added focused tests in `nlp/tests/test_symbols.py` for Python, Go, TypeScript, JavaScript, identity/provenance, unsupported languages, and syntax errors.
- Added Tree-sitter runtime and grammar dependencies to `nlp/pyproject.toml`.

### SCIP evaluation

SCIP is the selected candidate for semantic definitions/references, not a replacement for Tree-sitter. Its protocol is language-agnostic and has maintained indexers for Go, TypeScript/JavaScript, and Python. The indexers require language-specific project/toolchain context; they should be invoked as bounded indexing jobs and their output normalized into KMS provenance records, not assumed available for every repository. See the [SCIP protocol](https://github.com/scip-code/scip) and [Sourcegraph indexer support matrix](https://sourcegraph.com/docs/code-navigation/writing-an-indexer).

### Repository-shape validation checkpoint — 2026-11-17

The extractor was reviewed against representative source declarations from:
- KMS Go: `api/handlers/github.go` (`GitHubHandler`, constructor, receiver method).
- KMS Python: `nlp/codebase/baseline.py` (`CodebaseBaselineSync`, methods, nested helpers).
- KMS frontend TSX: `app/dashboard/settings/UserList.tsx` (`User` interface and default component).

Added regression fixtures for these shapes in `nlp/tests/test_symbols.py`. These fixtures preserve representative declarations rather than vendoring full application files. Commit: `e2bc047e02255cc82de22be99010d43fa2fafca7`.

The user reported **198 passed** for the full suite after the Go receiver and TypeScript interface-signature fixes, before these three repository-shape fixtures were added. The new fixtures have not yet been executed, so they are not verification evidence yet.

### Not yet verified / next bounded work

1. Run the focused symbol tests and full Python suite with the three new repository-shape fixtures. Fix genuine parser/test failures only.
2. Validate extraction coverage against complete representative KMS Go, Python, and frontend TypeScript/TSX files; record supported/unsupported declarations and parser-error rates rather than guessing.
3. Define and migrate tenant-scoped, snapshot-scoped symbol persistence with uniqueness and source-provenance constraints; add disposable-Postgres integration coverage.
4. Only then integrate symbol records into navigation and ingest SCIP definitions/references. Do not create speculative call-graph edges.

**Current state is IMPLEMENTED (initial parser slice), not VERIFIED or ACCEPTED.** Symbol persistence, SCIP ingestion, references, and end-to-end navigation remain outstanding.


### Symbol persistence and navigation implementation — 2026-11-17

**Status:** IMPLEMENTED; runtime verification pending.

Commits on `feat/krt-02-code-intelligence`:

- `bbafc309` — snapshot-scoped symbol persistence migration.
- `ddb78c11` — disposable-Postgres tenant/revision integration harness.
- `1ed67f6c` — bounded symbol indexer.
- `a3d93e56` — oversized-file and deterministic write-count handling.
- `9b6f88b0` — baseline snapshot integration.
- `5e10d185` — explicit unavailable-source coverage.
- `c144dfbc` — indexer tests.
- `f263cf20` — published symbol rows cannot be updated/deleted through normal service-role grants.
- `dac2f8c9` — active-snapshot symbol navigation.
- `caa78b3b` — navigation scope tests.
- `e7da6ca8` — batch persistence cleanup.
- `76a0b240` / `aad58167` — baseline integration test and multiline source fixture.
- `bc3f5c08` — TSX and modern JavaScript language metadata.
- `a4b07c86` — assert symbol coverage is stored before snapshot publication.
- `65f6be6d` — serialize symbol writes against concurrent snapshot publication.

The implementation now includes:

1. `public.code_symbols`, keyed by immutable snapshot + deterministic symbol ID, with tenant/repository/file composite foreign keys, source revision/content hash, byte/line spans, language, kind, and extractor version.
2. Database trigger validation that accepts symbol writes only while the owning snapshot is building, serializes symbol writes against publication with a row lock, and rejects source-revision mismatches. Snapshot publication checks the persisted symbol count.
3. Service-role-only table access; browser roles receive no table grants. Published symbol rows are not mutable through the granted service-role operations.
4. Bounded per-file Tree-sitter extraction and batched idempotent upserts, with explicit coverage for syntax errors, unsupported languages, oversized files, and unavailable GitHub content.
5. Baseline sync integration using the same pinned Git revision and snapshot as file indexing; symbol coverage metadata is written before publication.
6. `CodeSymbolRetriever` for exact qualified-name lookup, file declaration listing, and name search. Every query resolves the repository through both company and repository IDs, then filters by the active snapshot.

New tests:
- `nlp/tests/test_code_symbol_indexer.py`
- `nlp/tests/test_code_symbol_retriever.py`
- additional baseline source-forwarding and snapshot-coverage assertions in `nlp/tests/test_repository_updates_are_scoped.py`
- `schema/tests/code_symbols.sql`

**Important boundaries:** these changes do not implement SCIP, semantic references, call graphs, or behavioral inference. Syntax declarations are not runtime evidence. The SQL migration and integration harness have not been run against disposable PostgreSQL, and the new Python tests have not yet been executed. The user's latest reported full-suite result was **201 passed, 6 warnings** before this implementation batch; it does not verify these new commits.

### Next implementation batch

1. Run the focused indexer/retriever/baseline tests and full Python suite; fix only actual failures.
2. Run `schema/tests/code_symbols.sql` and the existing repository snapshot SQL harness against disposable PostgreSQL after applying migrations in order.
3. Add a full-file coverage report for representative KMS Go/Python/TSX sources, including unsupported declaration forms and parser errors.
4. Add SCIP job capability detection and a bounded adapter contract (tool version, language/toolchain prerequisites, source revision, timeout/output limits, failure status); do not claim semantic indexing until an actual indexer run is validated.
5. Integrate SCIP definitions/references into source navigation with explicit provenance and no inferred call edges.

**KRT-02 remains IN_PROGRESS, not VERIFIED or ACCEPTED.**

### Python verification and SQL harness correction — 2026-11-18

- User-reported full Python suite: **212 passed, 6 warnings** after fixing the stale logging reference in `symbol_indexer.py` (commit `71329122751c4b4283964761fe4a6bdb9335dcf9`).
- This verifies the Python suite at the user's checked-out revision; it does not verify the SQL migration or Postgres integration.
- Static review found the cross-tenant SQL test expected only a foreign-key violation, although the earlier snapshot guard correctly raises an insufficient-privilege error. Corrected the test to accept either enforcement path.
- Added a negative publication test: publishing with a stored symbol count different from the persisted row count must fail and leave the snapshot in `building`; then the valid count is published.
- SQL test correction commit: `831c311b7c983757cd4ebfd32ce6500d3d8b11ea`.
- Still required: execute the complete migrations in order, then `schema/tests/repository_snapshots.sql` and `schema/tests/code_symbols.sql` against a disposable PostgreSQL database. No live Supabase DDL has been run.




### PostgreSQL integration verification — 2026-11-19

- The existing local Podman PostgreSQL 16 test container `kms-krt-test-db` was restarted; the existing database `kms_krt_test` and volume were preserved. PostgreSQL reported ready and the connection identity was verified.
- Applied `supabase/migrations/20261117110000_add_code_symbol_persistence.sql` successfully. The transaction completed with `COMMIT`.
- `schema/tests/repository_snapshots.sql` passed; its integration-check notice was emitted and the test transaction rolled back.
- The first `schema/tests/code_symbols.sql` run exposed a stale fixture reference to nonexistent `codebase_files.file_name`. The fixture was corrected to insert only the actual columns (`id`, `repository_id`, `file_path`, `snapshot_id`) in commit `988140b4242cd71534886e30b1f1f8a325bfa3e2`.
- The corrected `schema/tests/code_symbols.sql` passed; its integration-check notice was emitted and the test transaction rolled back.
- These are local PostgreSQL integration results, not a live Supabase deployment or production-data verification. No live Supabase DDL was run.
- The full Python suite remains user-reported at **212 passed, 6 warnings** (2026-11-18).

**KRT-02 status remains IN_PROGRESS.** The current verified slice covers syntax-symbol extraction/persistence/navigation and snapshot/tenant validation. The milestone exit condition also calls for source-backed reference evidence; SCIP definitions/references, semantic navigation, and broader representative-source coverage remain outstanding. Do not mark KRT-02 VERIFIED or ACCEPTED yet.



### Repository-backed parser verification — 2026-11-20

The user ran the following checks after the parser coverage changes:

- `uv run pytest tests/test_symbols.py -q`: **15 passed**.
- `uv run pytest -q`: **217 passed, 6 warnings, 4 subtests passed** (18.95s).
- The warnings are deprecations from `python-json-logger` and PyGithub's `login_or_token` argument; no test failures were reported.

Coverage fixtures now exercise checked-in Go and Python source shapes plus representative TSX component syntax. Additional focused fixtures cover TypeScript interface method signatures, top-level arrow functions, class arrow-function fields, and Python async functions.

This is regression evidence for representative syntax shapes, not a measured declaration-recall percentage across every file in each repository. The TSX test uses a compact representative source fixture based on the frontend's `UserList.tsx` structure, not the complete file contents. KRT-02 remains IN_PROGRESS.

### SCIP adapter contract — design checkpoint, 2026-11-20

SCIP is the semantic-index interchange format; Tree-sitter remains the bounded syntax fallback. SCIP documents contain source-relative paths, symbol definitions, and source occurrences. Occurrences with symbol roles provide the evidence needed for definitions and references. The protocol is language-agnostic, but the indexers are language/toolchain-specific. See the [SCIP protocol](https://scip-code.org/), [SCIP schema](https://github.com/scip-code/scip/blob/main/scip.proto), and [Sourcegraph indexer support matrix](https://sourcegraph.com/docs/code-navigation/writing-an-indexer).

The initial adapter must be a job orchestrator and normalizer, not a new language indexer. It must not assume that installing a Python package installs the Go, TypeScript, or Python compiler/indexer toolchains.

**Job input (immutable):**
- Company ID and physical repository ID from the trusted ingestion context (never caller-supplied query text).
- Canonical source snapshot ID and exact source revision/commit SHA.
- A read-only checkout/worktree of that exact revision.
- Explicit repository root and detected language/project manifests.
- Configured per-language indexer executable, pinned version, and argument template.
- Hard limits: wall-clock timeout, CPU/memory where the execution environment supports them, maximum output bytes, maximum indexed files, and maximum diagnostics captured.

**Execution and isolation:**
- Run each language indexer as a separate bounded job against the immutable checkout.
- Invoke an argument vector directly (no shell interpolation); use a controlled working directory and environment.
- Do not execute repository-provided build scripts or arbitrary project hooks as a privileged service. Any indexer requiring package installation/build execution must run in a restricted worker with no application secrets and constrained network access.
- Record the executable identity/version and exact arguments. Do not silently fall back to a different indexer version.
- Treat timeout, nonzero exit, missing output, oversized output, malformed SCIP, unsupported language, missing toolchain, and partial indexing as explicit outcomes, not as empty successful indexes.

**Output normalization:**
- Parse SCIP using the official schema/bindings; validate metadata, canonical relative paths, source ranges, document paths, and symbol identifiers before persistence.
- Normalize each definition and reference occurrence into KMS records carrying company, repository, snapshot, source revision, file path, byte/line range, SCIP symbol string, occurrence role, indexer name/version, and protocol version.
- Persist only records whose document path resolves inside the indexed snapshot and whose file revision matches that snapshot. Reject absolute paths, traversal components, symlink escapes, unknown files, and out-of-range source spans.
- Keep definitions and references distinct. A reference is not a definition; neither Tree-sitter name matching nor an unverified textual match may be promoted to semantic evidence.
- Preserve indexer diagnostics and coverage metadata. Partial output may be retained only with an explicit partial status and measured coverage; never mark it complete.

**Idempotency and publication:**
- Uniqueness is scoped by company + repository + snapshot + SCIP symbol + occurrence identity (file/range/role); retries for the same pinned job must be idempotent.
- Index rows are writable only while the owning snapshot is building. Publication validates expected persisted counts and coverage metadata, using the same serialization boundary as code-symbol publication.
- Active-snapshot retrieval must filter by company, repository, and snapshot. No cross-tenant or cross-revision joins are permitted.
- Failed or partial SCIP jobs must not block the syntax-symbol fallback or cause a snapshot to claim semantic coverage it does not have.

**Initial language rollout:**
- Go, TypeScript/JavaScript, and Python are candidates because maintained SCIP indexers are listed for all three languages. This is a capability shortlist, not proof that each indexer can run against arbitrary repositories without setup.
- Start with one representative repository and one language at a time. Verify toolchain prerequisites, deterministic output, source-range correctness, definitions, and cross-file references before enabling a language in production ingestion.
- Do not implement call-graph inference or relationship synthesis in this adapter.

**Acceptance tests before integration:**
1. A pinned, minimal Go fixture yields at least one definition and one cross-file reference with exact source ranges.
2. A pinned TypeScript fixture yields a definition and cross-file reference, including a TSX source file.
3. A pinned Python fixture yields a definition and cross-file reference.
4. Re-running the same job produces identical normalized records and stable content hashes.
5. Changing the source revision prevents stale SCIP records from being attached to the new snapshot.
6. Malformed, traversal, absolute-path, symlink-escape, timeout, nonzero-exit, and oversized-output cases fail closed with explicit statuses.
7. Tenant and active-snapshot isolation are verified in disposable PostgreSQL integration tests.

**Implementation is not started by this design checkpoint.** No SCIP executable has been run, no semantic occurrence has been persisted, and no semantic navigation capability is claimed.



### SCIP adapter implementation — first bounded slice

Implemented on `feat/krt-02-code-intelligence`:

- `nlp/codebase/scip_indexer.py` adds immutable normalized occurrence records and a parser for SCIP JSON emitted by the upstream `scip print --json` command.
- Definition and reference roles remain distinct; zero-role occurrences are retained as `occurrence`, not mislabeled as references.
- Source positions are converted from SCIP UTF-8/UTF-16/UTF-32 line offsets into UTF-8 byte offsets. UTF-8 source documents are required for this first slice; unsupported document encodings fail closed.
- Every occurrence carries the pinned source revision supplied by the job, source-file SHA-256, indexer identity/version, protocol version, exact path/range, SCIP symbol, and a deterministic occurrence identity.
- Document paths are checked for canonical relative form, Windows/Unix absolute paths, traversal, symlink components, and containment inside the supplied checkout.
- The subprocess runner accepts an explicit argv template with `{index_path}` and optional `{repository_root}` placeholders; it uses no shell, a temporary output directory, a reduced environment (does not inherit application credentials), wall-clock timeout, index/JSON byte limits, and bounded diagnostics.
- The caller remains responsible for supplying an immutable, isolated checkout and OS-level CPU/memory/network sandboxing. This Python runner is not itself a security sandbox.
- The current adapter normalizes output in memory. It does **not** persist occurrences, publish semantic coverage, or expose semantic retrieval yet.

Tests added in `nlp/tests/test_scip_indexer.py` cover deterministic normalization, definition/reference distinction, revision/hash provenance, path traversal and symlink rejection, invalid ranges and encodings, occurrence limits, empty half-open ranges, and a fake subprocess indexer/decoder round trip.

**Not yet verified locally.** The next required check is the focused SCIP test file, followed by the complete NLP suite. After test fixes, run an actual pinned language indexer against a tiny cross-file fixture; do not treat the fake runner test as evidence that a real indexer works.


### SCIP adapter verification update

- Local verification reported by the developer on 2026-11-20: focused SCIP tests **18 passed**; complete NLP suite **235 passed**, with 6 existing dependency deprecation warnings and 4 subtests passed.
- The subprocess runner was adjusted to support indexers that emit the conventional `index.scip` in their working directory. It now runs in the isolated temporary output directory; indexers can still use explicit `{index_path}` and `{repository_root}` argument placeholders.
- The fake runner fixture now exercises the conventional default output behavior rather than requiring every indexer to accept a custom output argument.
- This runner adjustment is committed but has **not yet been verified locally**.
- Real indexer execution remains outstanding. The fake indexer/decoder round trip validates runner plumbing only; it is not evidence of semantic indexing compatibility.


### Real SCIP integration gate

- Added an opt-in integration test for upstream `@sourcegraph/scip-python` plus the SCIP CLI. It creates a two-file Python fixture and verifies that a cross-file call and its definition share one SCIP symbol.
- The integration is intentionally excluded from the normal test suite; enable it with `KMS_SCIP_PYTHON_INTEGRATION=1`.
- Installation and invocation instructions are documented in `nlp/README.md`.
- The integration has **not yet been executed** in the developer's environment. Until it passes, the adapter has only fake-runner coverage.


---

## 2026-11-22 — KRT-02 close-out

**Status: VERIFIED.** The implementation and local verification for KRT-02 are complete. The earlier dated KRT-02 notes below record the state at those checkpoints; statements that SCIP persistence, language integrations, or SQL verification were still outstanding are superseded by this close-out.

- Tree-sitter declarations are extracted for Python, Go, JavaScript, TypeScript, and TSX and persisted with source-snapshot provenance.
- SCIP definitions and occurrences are normalized, persisted separately, and retrievable within company, repository, and active-snapshot scope.
- Database constraints and SQL integration tests cover ownership, revision matching, publication counts, idempotency, and published-row protection.
- Real Python, Go, and TypeScript SCIP integrations were each exercised in opt-in runs.
- User-reported full NLP suite: **245 passed, 3 skipped, 6 warnings, 4 subtests passed**. The three skips are opt-in SCIP integrations, which were run separately.
- Local PostgreSQL 16 migration and occurrence persistence integration checks passed.

The verification is local and does not claim a live Supabase deployment or production-data validation. The SCIP subprocess runner is bounded but is not an OS-level sandbox; untrusted repositories still require isolated workers with resource and network restrictions. SCIP indexing is not automatically enabled for every repository.

**Next:** KRT-03 Hybrid Retrieval is underway on `feat/krt-03-hybrid-retrieval`. The first evidence/lexical slice is locally verified: 29 focused tests passed; full NLP suite: 274 passed, 3 skipped, 6 warnings, 4 subtests passed. Build a benchmark runner for exact-path and symbol retrieval before adding full-text chunks or code embeddings. Existing raw-event embeddings must not be mistaken for a source-code semantic index.


### KRT-03 update — 2026-11-24

**Verified implementation state**

- The original symbol-based lexical baseline remains verified: eight supported synthetic queries scored Recall@1/5/10 = 1.0 and MRR = 1.0. This is a curated fixture result using an in-memory PostgREST double, not a production retrieval-quality claim.
- Durable source chunks are implemented and wired into baseline snapshot ingestion using source text fetched at the immutable snapshot revision. Per-file coverage metrics are recorded, and snapshot validation is refreshed before publication.
- The `source_code_chunks` migration is applied to the configured development/test Supabase project. The migration and `schema/tests/source_code_chunks.sql` were also exercised against disposable local PostgreSQL.
- The opt-in `tests/test_source_chunk_supabase_integration.py` run passed against the configured Supabase project. It verifies persistence, idempotency, provenance, tenant/repository isolation, active-snapshot switching, and exclusion of historical chunks after the active pointer changes. Fixtures are cleaned up by the test.
- Latest developer-reported full NLP suite: **292 passed, 4 skipped, 6 warnings, 4 subtests passed**.
- Latest developer-reported `tests/test_source_chunk_benchmark_integration.py`: **1 passed**.

**Benchmark limitation — do not overstate results**

The current source-chunk benchmark passes its integration test, but it is not yet a meaningful ranking evaluation. The fixture currently produces only four chunks (one per source file), grades relevance by file path rather than exact chunk/range, and asserts broad metric thresholds rather than preserving a reviewed benchmark report. Recall@5/10 is therefore weak evidence. The test demonstrates pipeline behavior, not retrieval quality.

**Next bounded task**

Strengthen the source-chunk benchmark before embeddings:

1. Configure the fixture to produce multiple chunks per file and include non-relevant distractor chunks.
2. Define relevance at the chunk/range level, with explicit ground truth in the versioned fixture.
3. Record deterministic per-query rankings and exact Recall@1/5/10 and MRR.
4. Compare source-chunk and symbol lexical retrievers only on queries for which their evidence units and relevance labels are genuinely comparable; report non-comparable/unsupported queries separately.
5. Update this roadmap and the KRT-03 design note with measured results and limitations.

Do not add code embeddings, RRF, or a reranker until this benchmark is credible. KRT-03 remains **IN_PROGRESS**.


### KRT-03 task-separated evaluation runner — 2026-11-24

- Added `nlp/tests/test_retrieval_task_benchmark_integration.py` to execute the real symbol and source-chunk indexing/retrieval implementations against the nine-file synthetic fixture.
- Declaration discovery is scored by expected symbol identity; call-site/context and passage retrieval are scored independently by source-range overlap. Three no-evidence queries assert empty results from both retrievers.
- The runner prints deterministic per-query rankings and Recall@1/5/10, MRR, indexing counts, and no-evidence outcomes; returned evidence is checked for company/repository/active-snapshot/revision provenance.
- The fixture validator was developer-reported passing: `tests/test_retrieval_task_benchmark_fixture.py` — 4 passed in 0.02s.
- The new retrieval integration runner is **IMPLEMENTED, NOT VERIFIED** until it is run locally. Its in-memory PostgREST double does not test PostgreSQL query planning or RLS, and the synthetic explicit-term benchmark does not measure general natural-language understanding.
- Next: run the focused runner, inspect per-query rankings and label validity, then run the full NLP suite. No embeddings or RRF until this evaluation is understood. KRT-03 remains **IN_PROGRESS**.


### KRT-03 real-repository retrieval baseline — 2026-11-25

Developer-reported opt-in run of `nlp/tests/test_kms_nlp_repository_retrieval_benchmark.py` against the actual KMS Python `codebase/` and `query_engine/` source:

- Corpus: 29 files, 232 source chunks, 169 declarations; zero symbol syntax-error files.
- Passage retrieval (10 questions, 11 expected ranges): MRR 0.803; query-level Recall@1/5/10 = 0.70/1.00/1.00; complete-query Recall@1/5/10 = 0.70/0.90/1.00; range-level Recall@1/5/10 = 0.636/0.909/1.00.
- One explicit no-evidence query returned zero candidates.
- Exact declaration lookup (7 identifier queries): MRR 1.00 and Recall@1/5 = 1.00.
- Verification: `KMS_NLP_REPOSITORY_BENCHMARK=1 uv run pytest -q tests/test_kms_nlp_repository_retrieval_benchmark.py -s` — **1 passed**.

The initial run failed only because an assertion expected five declaration queries; the dataset contains seven. The assertion was corrected, and the rerun passed. No retrieval-ranking change was made.

The benchmark uses real indexers/retrievers but an in-memory PostgREST double and explicit lexical terms for manually authored questions. It does not measure free-form semantic understanding, PostgreSQL/RLS behavior, latency/cost, or generalization beyond this KMS Python corpus. Declaration evaluation is still small (seven queries).

The main observed weakness is passage query `repo-04-symbol-lookup`: both expected ranges in `codebase/symbol_retriever.py` are retrieved, but at ranks 5 and 9. Exact declaration lookup is a separate evaluation and ranked all seven expected declarations first. Inspect the passage query's terms and evidence before changing ranking; do not add query-specific boosts.

**Next:** expand independently reviewed real-repository questions, especially multi-file and call-site cases, and inspect passage-ranking failures. Keep passage retrieval, exact declaration lookup, and SCIP exact-symbol navigation distinct. Do not add embeddings/RRF until the expanded evaluation demonstrates a need and supports a fair comparison. KRT-03 remains **IN_PROGRESS**.


### KRT-03 routing and integration verification — 2026-11-25

The earlier router checkpoint is superseded by this verified result.

- Focused router contract tests: **9 passed**.
- Supabase router integration: **1 passed, 2 warnings in 24.74s**. The opt-in test exercised persisted SCIP references, active-snapshot passage retrieval, tenant/repository mismatch isolation, active-snapshot switching, historical evidence exclusion, and lexical fallback.
- Latest full NLP suite, developer-reported: **310 passed, 8 skipped, 6 warnings, 4 subtests passed in 24.13s**.
- Warnings are non-failing deprecations: `pythonjsonlogger.jsonlogger` import path and PyGithub `login_or_token`; the Supabase integration additionally reports deprecated `timeout` and `verify` client arguments.

**Current technical boundary:** routing is explicit and deterministic. Declaration discovery uses symbol lexical retrieval; passage retrieval uses source-chunk lexical retrieval; call-site navigation uses SCIP references only when an exact symbol is supplied, otherwise it falls back to lexical chunks with a recorded reason. The router does not classify natural-language intent, resolve symbols from natural language, blend scores, or claim semantic coverage when SCIP returns no references.

**Decision:** do not add embeddings, RRF, or reranking as a completion ritual. The measured lexical baselines and SCIP coverage justify retaining these complementary evidence sources, but evaluation remains narrow: small hand-labeled query sets, explicit lexical terms, one KMS Python subsystem, and in-memory PostgREST doubles for benchmarks. SCIP coverage is not a ranked relevance metric. The Supabase integration verifies real persistence and tenant/snapshot behavior, not broad retrieval quality.

**Acceptance review completed:** the deterministic retrieval foundation is accepted within the amended scope. Semantic source-code embeddings and RRF are explicitly deferred; the design note records the unmet original criteria and the rationale. KRT-04 owns typed query interpretation, conservative symbol resolution, bounded evidence planning, and grounded synthesis. No KRT-04 implementation belongs on this branch.


### KRT-04 specification checkpoint — 2026-11-25

**Status: SPECIFIED; implementation not started.** KRT-04 consumes the bounded deterministic retrieval interfaces accepted in KRT-03. It must not silently reintroduce semantic indexing or rank fusion.

#### Responsibility boundary

- Interpret the user's current turn and bounded conversation context into a typed intent.
- Preserve trusted company scope from the authenticated job context; repository/revision/time constraints must be validated against available company-scoped inventory and must never be trusted from query text alone.
- Route supported structured questions to existing deterministic SQL handlers; declaration, call-site, and passage tasks to the KRT-03 router; ownership/dependency questions to existing scoped graph/history paths only where evidence is available.
- Resolve a SCIP symbol only from unambiguous repository-scoped evidence. Ambiguous or missing resolution remains explicit and must not be guessed from natural-language terms.
- Bound evidence gathering and preserve candidate IDs, provenance, strategy, and fallback reasons.
- Synthesize only from retrieved evidence, validate citations against the exact retrieved records/ranges, and abstain on unsupported or conflicting claims.
- Treat courtesy turns and ambiguous follow-ups as conversation-control cases; do not run unrelated retrieval. Resolve pronouns/references only from explicit, recent conversation state.

#### First implementation slice — KRT-04.1 query-plan contract

Create a pure, dependency-light typed contract (dataclasses/enums or equivalent) for intent, trusted tenant/repository scope, optional revision/time constraints, extracted paths/identifiers/qualified names, optional resolved SCIP symbol with resolution provenance, bounded conversation references, and explicit abstention/ambiguity state. Validate required scope, enum values, field bounds, and consistency. This slice must not call an LLM, Supabase, Redis, or any retriever; it must not change `QueryEngine.handle_query` behavior.

**Acceptance tests:** valid plans for each supported intent; reject missing/placeholder company scope; reject malformed repository/revision/time constraints; enforce bounded term/path/reference counts and string lengths; preserve ambiguity instead of inventing a symbol; distinguish courtesy/ambiguous follow-up from answerable intents; deterministic serialization/round-trip if serialization is part of the contract.

**Out of scope for this slice:** intent classifier, query-to-symbol resolver, retrieval execution, prompt changes, citation generation/validation, schema migrations, embedding/vector work, RRF, and UI changes.

#### Branch and execution gate

Do not implement KRT-04 on the current KRT-03 branch. Merge and review the KRT-03 documentation/implementation branch first, then create a fresh KRT-04 branch from the accepted integration base. Before broad customer exposure, the separate RLS/security reconciliation remains a release gate; KRT-04 must not weaken or bypass it.


### KRT-03 acceptance decision — 2026-11-25

**Accepted with an explicit scope amendment.** The delivered KRT-03 scope is the deterministic retrieval foundation: evidence provenance, snapshot-scoped lexical source chunks, exact symbol discovery, SCIP occurrence navigation, task-aware routing, and tested tenant/active-snapshot behavior. The original semantic source-code embedding and RRF requirements were not implemented; they are explicitly deferred and must not be represented as completed hybrid retrieval.

The benchmarks establish a useful baseline, not broad natural-language relevance, production performance, or generalization across repositories. A future semantic retrieval proposal must include a reviewed natural-language benchmark, multiple repositories/languages, no-evidence cases, independent lexical/semantic baselines, fusion comparison, and latency/cost measurement before implementation.

KRT-04 consumed the existing retrievers and delivered typed intent planning, conservative query-to-symbol resolution, bounded evidence gathering, provenance-preserving plans, claim-level citations, and abstention. It did not add embeddings or rank fusion. KRT-04 is now merged; see the dated acceptance record below.


### KRT-04.1 implementation checkpoint — 2026-11-26

**Status:** ACCEPTED — merged in PR #26  
**Branch:** `feat/krt-04-query-planning`  
**Base:** merged KRT-03 commit `1872ef7c92fbf5cbbe6862801220abd65e25c1a4`  
**PR:** [#26](https://github.com/nahom-zewdu/KMS/pull/26), merged at `54a0acaf7c69fecc6fc610dbc25effb750501ae3`

Added `nlp/query_engine/query_plan.py` with immutable typed intents, trusted scope, optional revision/time constraints, bounded extracted terms/paths/identifiers/qualified names/conversation references, explicit SCIP symbol-resolution provenance, and consistent clarification/abstention states. Added focused contract tests in `nlp/tests/test_query_plan.py`.

This slice is contract-only. It does not classify queries, resolve symbols, execute retrieval, call external services, alter QueryEngine behavior, synthesize answers, or implement citations. User-reported verification: focused contract tests **26 passed**; full NLP suite **336 passed, 8 skipped, 6 warnings, 4 subtests passed in 17.83s**. Warnings are existing python-json-logger and PyGithub deprecations. Detailed scope: `docs/development/milestones/2026-11-26-krt-04-typed-query-plan.md`.


### KRT-04.2 deterministic query classification — 2026-11-26

**Status: ACCEPTED — merged in PR #27**  
**Branch:** `feat/krt-04-query-classification`  
**Base:** KRT-04.1 merge commit `54a0acaf7c69fecc6fc610dbc25effb750501ae3`

Added `nlp/query_engine/query_planner.py` and focused tests in `nlp/tests/test_query_planner.py`. The classifier uses ordered lexical rules to produce the existing typed query-plan contract, extracts bounded paths/identifiers/terms, preserves caller-supplied trusted scope, and requires explicit conversation references before accepting a follow-up. It never resolves SCIP symbols or executes retrieval.

This is a deliberately small deterministic baseline, not broad natural-language understanding. It does not change QueryEngine behavior or call external services. Developer-reported verification: focused contract + planner tests **49 passed in 1.23s**; full NLP suite **359 passed, 8 skipped, 6 warnings, 4 subtests passed in 18.70s**. The six warnings are existing python-json-logger and PyGithub deprecations. A duplicate parameterized test fixture was removed after the full-suite run; no implementation code changed. These tests verify the deterministic baseline, not broad natural-language quality. PR [#27](https://github.com/nahom-zewdu/KMS/pull/27) merged at `0334cff51a72d788137b1346827df60eaab7dc92`. See `docs/development/milestones/2026-11-26-krt-04-query-classification.md`.


### KRT-04.3 conservative SCIP symbol resolution — 2026-11-26

**Status: SPECIFIED — implementation in progress**  
**Branch:** `feat/krt-04-symbol-resolution`  
**Base:** KRT-04.2 merge commit `0334cff51a72d788137b1346827df60eaab7dc92`

Resolve only one explicitly named declaration to one exact SCIP symbol. Use the existing company/repository/active-snapshot-scoped `CodeSymbolRetriever` and `ScipOccurrenceRetriever`; verify the declaration and SCIP definition share the same source file and range. Reject substring-only matches, multiple candidates, duplicate declarations, missing definitions, and range mismatches. No SCIP identifier is synthesized from source text.

This slice is a pure resolver over injected retriever dependencies. It does not change QueryEngine, retrieval routing, synthesis, citations, or persistence. See `docs/development/milestones/2026-11-26-krt-04-symbol-resolution.md`.


### KRT-04.3 conservative SCIP symbol resolution — 2026-11-26

**Status: ACCEPTED — merged in PR #28**  
**Branch:** `feat/krt-04-symbol-resolution`  
**Merge commit:** `2303cbd81f4db7315d77687cb86f18f978e217b0`

The resolver accepts only a ready call-site plan with repository scope, resolves one explicit qualified name or identifier through the active-snapshot declaration index, and verifies an exact matching SCIP definition occurrence by file, source range, and snapshot. It preserves the exact SCIP symbol and resolution basis; ambiguity and missing evidence remain explicit abstentions. User-reported verification: focused tests **15 passed**; full NLP suite **373 passed, 8 skipped, 6 warnings, 4 subtests passed**. No QueryEngine integration or persistence changes.

### KRT-04.4 bounded evidence gathering — 2026-11-26

**Status: VERIFIED — user-reported local tests**  
**Branch:** `feat/krt-04-evidence-gathering`

Added `nlp/query_engine/evidence_gatherer.py` and focused tests in `nlp/tests/test_evidence_gatherer.py`.

The gatherer routes ready passage, declaration-discovery, and resolved call-site plans to one existing KRT-03 retriever each. It forwards trusted company/repository scope, checks optional source-revision constraints, validates returned code-evidence provenance, preserves the shared `EvidenceCandidate` contract, and caps result count/content size. It fails closed for non-ready plans, courtesy/follow-up/clarification/unsupported intents, structured facts (not yet connected), missing repository scope, unsupported time constraints, ambiguous declaration targets, and unresolved call-site symbols.

No QueryEngine behavior, synthesis, citation validation, schema, migration, embeddings, or RRF changes are included. User-reported full-suite verification is recorded under KRT-04.6 below.


### KRT-04.5 claim-level grounded synthesis and citation validation — 2026-11-26

**Status: VERIFIED — user-reported local tests**  
**Branch:** `feat/krt-04-evidence-gathering`

Added a bounded grounded-synthesis prompt and a strict validator. Model claims must cite exact `EvidenceCandidate.evidence_id` values from the supplied evidence set; source references are reconstructed from those candidates. Malformed output, empty claims, and unknown citation IDs fail closed. The validator returns claim-level citations while preserving the existing answer contract fields.

**Known limitation:** this validates citation membership, not semantic entailment. A real evidence ID can still be irrelevant to a claim. Semantic claim-evidence quality remains an explicit evaluation requirement; this milestone does not claim hallucination-free or entailment-proven answers.

User-reported verification on 2026-11-26: `tests/test_planned_query.py` **7 passed**; full NLP suite **400 passed, 8 skipped, 6 warnings, 4 subtests passed in 15.63s**. Warnings are existing python-json-logger and PyGithub deprecations. Production QueryEngine behavior remains unchanged.


### KRT-04.6 planned-query orchestration boundary — 2026-11-26

**Status: VERIFIED — user-reported local tests**  
**Branch:** `feat/krt-04-evidence-gathering`

Added `PlannedQueryExecutor` to compose classification, exact SCIP symbol resolution, bounded evidence gathering, grounded synthesis, and citation validation. It explicitly defers structured facts and conversation follow-ups to existing handlers and abstains on unsupported queries, ambiguous symbols, missing evidence, or invalid citations. Tests cover the full orchestration seam.

Production `QueryEngine.handle_query` remains unchanged. The public job currently establishes company scope but not a trusted repository ID; arbitrary payload repository IDs must not be trusted, and implicitly selecting among multiple company repositories would be ambiguous. Trusted repository selection and legacy-route compatibility are required before production cutover.


### KRT-04.7 trusted repository scope resolution — 2026-11-26

**Status: VERIFIED — user-reported full suite (408 passed); extended in KRT-04.8**  
**Branch:** `feat/krt-04-evidence-gathering`

Added `nlp/query_engine/repository_scope.py` and `nlp/tests/test_repository_scope.py`.

The resolver treats the company ID as trusted input from the authenticated job boundary. A caller-supplied repository ID is only a selector: it is queried together with the company ID and accepted only when the returned row matches both and has an active snapshot. The resolver also accepts a canonical full name returned by the authenticated API and converts it to the internal repository ID. When no repository selector is supplied, the resolver checks for exactly one active repository, bounding the lookup to two rows; zero or multiple active repositories return explicit non-resolved outcomes rather than silently selecting one.

Focused test verification: **8 passed**; full NLP suite before KRT-04.8: **408 passed, 8 skipped, 6 warnings, 4 subtests passed**. The resolver itself remains fail-closed for zero or multiple active repositories.



### KRT-04.8 authenticated repository propagation and production routing — 2026-11-26

**Status: VERIFIED — user-reported tests (413 passed, 8 skipped)**  
**Branch:** `feat/krt-04-evidence-gathering`

The authenticated `POST /query` endpoint now accepts an optional `repository` selector. When supplied, the API resolves it using the authenticated company scope through the existing `ResolveRepositoryForCompany` storage boundary. The canonical verified repository full name is carried in a dedicated top-level Redis job field; it is not copied from arbitrary nested payload data. Worker normalization preserves only that top-level field. The Python repository resolver accepts the canonical full name and resolves it to the internal repository ID using a company predicate and active-snapshot check.

`QueryEngine` now routes supported passage, declaration, and call-site questions through the KRT-04 planned executor before the legacy source-code retrieval route. It resolves either the explicitly verified repository or the sole active repository for the company. If the repository is missing or ambiguous, the query abstains rather than falling back to company-wide legacy retrieval. Structured-fact, courtesy, and conversation-control handling remain on their existing paths. Claim-level citations are now passed through the Go query response.

Added/extended tests for API repository ownership enforcement, top-level-only worker propagation, full-name-to-ID resolution, planned query integration, and ambiguous-repository abstention. User-reported verification: focused repository/worker/QueryEngine tests **20 passed in 0.97s**; full NLP suite **413 passed, 8 skipped, 6 warnings, 4 subtests passed in 12.32s**; Go API `go test ./...` passed across all packages. The legacy adaptive retrieval route remains available for query types not routed by KRT-04; this is not a full replacement of all legacy query behavior.



### KRT-04 acceptance — 2026-11-26

**Status: MERGED — PR #29**  
**Base:** `feat/ramp`  
**Head:** `feat/krt-04-evidence-gathering`  
**Merge commit:** `bf9ff2823ed316e4c17cf8fdb5815ccdba48ee4a`

The consolidated KRT-04 implementation is merged. It includes the typed query-plan contract, deterministic classification, conservative SCIP symbol resolution, bounded evidence gathering, claim-level grounded synthesis with citation-membership validation, planned-query orchestration, trusted repository-scope resolution, authenticated repository propagation through the Go API/Redis worker boundary, and production routing for supported query classes.

Developer-reported verification before merge: focused repository/worker/QueryEngine tests **20 passed**; full NLP suite **413 passed, 8 skipped, 6 warnings, 4 subtests passed**; Go API `go test ./...` passed across all packages.

Acceptance is limited to the delivered implementation and its tests. Citation validation checks evidence-ID membership, not semantic entailment. Intent classification remains a deterministic lexical baseline. Unsupported query classes continue through legacy adaptive retrieval. Supabase RLS/security reconciliation remains a separate release gate.

### KRT-05 — Evaluation and observability — PLANNED

**Objective:** Establish whether KRT-04 improves answer quality safely and consistently before adding semantic embeddings, rank fusion, rerankers, or more classifier complexity.

**Initial scope to specify:**

1. Build a versioned, representative query/evidence benchmark covering passage retrieval, declaration discovery, call-site navigation, structured facts, follow-ups, ambiguous scope, no-evidence cases, and unsupported questions.
2. Record expected evidence and answer properties, not only exact answer strings. Include tenant/repository/snapshot scope assertions.
3. Measure retrieval recall/precision at bounded cutoffs, evidence provenance validity, citation membership, claim-evidence relevance, abstention correctness, and answer usefulness judged against a rubric.
4. Capture latency and token/cost measurements by pipeline stage without logging secrets or unrestricted source content.
5. Establish deterministic baseline reports and regression thresholds before considering retrieval or ranking changes.

**Out of scope initially:** adding embeddings, RRF, cross-encoder reranking, or broad query-engine rewrites. Those require benchmark evidence that the current deterministic retrieval path is insufficient.

**First deliverable:** a benchmark design and evaluation harness proposal, with a small manually reviewed seed set and explicit limitations. Do not claim broad relevance from synthetic fixtures alone.


### KRT-05 design — 2026-11-26

**Status: SPECIFIED**  
**Branch:** `feat/krt-05-evaluation`  
**Design:** `docs/development/milestones/2026-11-26-krt-05-evaluation-design.md`

The evaluation design separates retrieval relevance, hard scope/provenance gates, claim-level semantic support, abstention/routing quality, and operational measurements. It reuses the existing 33-case retrieval fixture rather than duplicating it. KRT-05.1 is limited to a versioned benchmark contract, a compact manually reviewed end-to-end seed set, and fixture-integrity validation. Live LLM calls and production telemetry are deferred.


### KRT-05.1 implementation — 2026-11-26

**Status: VERIFIED**  
**Branch:** `feat/krt-05-evaluation`

Added `nlp/evaluation/benchmark.py` with strict Pydantic contracts, dataset loading, review-state gating, unique case validation, and referential integrity checks against the existing KRT-03 retrieval fixture. Added `nlp/tests/fixtures/evaluation/krt05_seed_v1.json` with 24 draft cases: 15 linked retrieval cases, 3 no-evidence cases, 2 ambiguity cases, 2 unsupported cases, 1 structured-fact routing case, and 1 conversation-control case. Retrieval ground truth is referenced by ID rather than copied. All cases remain `draft` and are excluded from scored aggregates until a human reviewer approves them. Added focused contract and fixture-integrity tests in `nlp/tests/test_krt05_benchmark_contract.py`.

User-reported verification: `uv run pytest -q tests/test_krt05_benchmark_contract.py` — **9 passed**; full NLP suite — **422 passed, 8 skipped, 6 warnings, 4 subtests passed**.


### KRT-05.4 opt-in LLM run capture — 2026-11-26

**Status: IMPLEMENTED — pending local verification**  
**Branch:** `feat/krt-05-evaluation`

Added opt-in local JSONL capture of model ID, prompt-version label, temperature, token limit, latency, outcome, prompt/output hashes, and provider token usage when available. Capture is disabled unless `KMS_LLM_RUN_CAPTURE_PATH` is set. Raw prompts, responses, source content, and credentials are never persisted. File permissions are enforced as owner-only (0600). Capture errors are best-effort and do not break inference. Unit coverage includes provider success and Groq JSON-mode fallback metadata paths.

### KRT-05.3 human claim-support review contract — 2026-11-26

**Status: IMPLEMENTED — pending local verification**  
**Branch:** `feat/krt-05-evaluation`

Added a strict immutable annotation contract for human claim-to-evidence judgments, with independent 0/1/2 grades per cited evidence item, an overall claim grade, rationale, reviewer identity, and review date. Draft/rejected annotations are excluded from aggregate summaries. The committed annotation artifact is intentionally empty: no generated labels are represented as human-reviewed ground truth. This slice does not perform LLM evaluation or assert semantic quality.

### KRT-05.2 implementation — 2026-11-26

**Status: IMPLEMENTED — pending local verification**  
**Branch:** `feat/krt-05-evaluation`

Added `nlp/evaluation/planned_query_evaluator.py`, a deterministic offline evaluator for the KRT-04 planned-query executor. It scores only reviewed cases; reports draft/rejected cases as excluded; checks expected intent and route, evidence provenance against company/repository/snapshot/revision, citation-ID membership, and abstention category; and emits sanitized JSON without source text. It records zero LLM calls and database writes and explicitly marks semantic claim support as not evaluated. Conversation-control cases now carry bounded explicit prior-turn context and references; the ambiguous-repository case carries no selected repository and verifies fail-closed behavior at the gatherer boundary. Added deterministic evaluator tests for reviewed-case gating, provenance/citation failures, report writing, and conversation context.

The evaluator is an orchestration-component harness, not a full production API/worker integration test. The existing retrieval benchmark remains the authority for retrieval ranking metrics. Semantic claim entailment remains human-reviewed work in KRT-05.3.

Pending user-reported verification: `uv run pytest -q tests/test_krt05_planned_query_evaluator.py tests/test_krt05_benchmark_contract.py` and the full NLP suite.


### KRT-05 progress — 2026-11-26

- **KRT-05.1 benchmark contract + seed:** VERIFIED. 24 cases, explicit scope, draft labels excluded from scoring.
- **KRT-05.2 offline planned-query evaluator:** VERIFIED. Deterministic test doubles; synthetic fixture only.
- **KRT-05.3 claim-support review + LLM run capture:** VERIFIED at contract/unit-test level. Review fixture currently contains zero reviewed annotations. LLM run capture is opt-in, content-free, local JSONL; live provider evaluation not yet run.
- **KRT-05.4 query-stage observability:** VERIFIED. Correlated stage timing logs span API, worker, repository resolution, and planned-query stages. NLP full suite: 442 passed, 8 skipped, 6 warnings, 4 subtests passed; API `go test ./...` passed. These are logs, not distributed tracing or a metrics backend. Legacy route stage coverage remains incomplete.

**Latest user-reported full NLP suite before KRT-05.4 stage instrumentation:** 438 passed, 8 skipped, 6 warnings, 4 subtests passed. Re-run required after current changes. No consolidated KRT-05 PR has been opened.


### KRT-05.4 verification — 2026-11-26

Latest user-reported validation after the observability integration:

- NLP full suite: **442 passed, 8 skipped, 6 warnings, 4 subtests passed**.
- API Go suite: **all packages passed**.
- Existing deprecation warnings remain non-blocking.

KRT-05 implementation is complete for the scoped harness and instrumentation. Acceptance is still gated on the quality evidence described in the milestone: the seed dataset's 24 cases are still draft unless independently reviewed, the claim-support annotation fixture is empty, and no live LLM evaluation or production telemetry run has been performed. Do not describe KRT-05 as proving answer quality or production readiness.


### KRT-05 human review preparation — 2026-11-26

**Status: PROTOCOL ADDED — labels remain draft**

Added [the seed human-review protocol](milestones/2026-11-26-krt-05-human-review-protocol.md), including the actual 24-case distribution, independent evidence/scope verification steps, approval metadata requirements, claim-support grading rules, and reporting constraints. Corrected the evaluation design's seed-set category breakdown to match the checked-in fixture: 2 unsupported, 1 structured-fact, and 1 conversation-control case. No labels were changed or invented; all 24 cases remain draft and the claim-review fixture remains empty.


### KRT-05 seed source audit — 2026-11-26

**Status: FIXTURES CORRECTED — pending local verification; labels remain draft**

Audited the 24-case seed against the synthetic source corpus and upstream retrieval labels. Corrected the payment/refund answer-bearing ranges, added two evaluation-only duplicate `process_task` declarations for the ambiguous-symbol case, added an explicit two-repository structured-data fixture for the structured-count case, and represented the ambiguous-repository case without repository/snapshot/revision metadata. Contract tests cover the new control fixtures and unresolved-scope invariant.

The initial audit's claim that `call-03` missed the alternative lookup call was retracted: its existing lines 14–15 correctly cover both normalization and the lookup call. The detailed correction trail is in `docs/development/milestones/2026-11-26-krt-05-seed-source-audit.md`.

These are fixture-integrity corrections, not human approval. All 24 seed cases remain draft; the claim-review fixture still has no reviewed annotations. The new ambiguity and structured fixtures establish expected test data but do not yet prove the production resolver/structured handler behavior.


### KRT-05 evaluator hardening — 2026-11-26

A code review found a false-pass condition for no-evidence cases: abstention alone was insufficient if the executor still returned candidates. The evaluator now records `unexpected_evidence_for_no_evidence_case` as a hard failure, with a regression test. Local verification is pending. The latest user-reported full NLP suite before this guard was **447 passed, 8 skipped, 6 warnings, 4 subtests passed**. KRT-05 remains in acceptance review; all 24 seed cases are draft and the claim-review fixture is empty.


### Evaluation report reproducibility — 2026-11-26

The offline planned-query report now includes a SHA-256 fingerprint of the exact retrieval-label fixture bytes, alongside the benchmark dataset fingerprint. This makes a report identify both the reviewed case set and the retrieval ground-truth artifact used to score evidence recall. Regression coverage asserts that the fingerprint is emitted. Pending local verification.


## KRT-05 production-path acceptance checkpoint — 2026-11-28

**Branch:** `feat/krt-05-hybrid-answerability`  
**Status:** IMPLEMENTED — acceptance review in progress; not ACCEPTED (23/24 production-path seed cases pass; remaining case is a route-contract mismatch)  
**Latest evaluated implementation commit:** `15cc69857e0cfb088151ace57a0f24195d7efc09` (call-site target fix; report metadata records evaluator execution commit `d06f5db0a2b4ce5534cdf2413e7a9a58061dfb48`)  
**Latest report:** `nlp/artifacts/evaluation/krt05-production-path-with-scip-v2.json`  
**Current branch head at checkpoint update:** `8baf32e3da0b343b0b1dcd3a4504c904e33b8870`

### Verified evidence

- Production-path offline evaluation executed all **24/24 reviewed seed cases** with **23 passed / 1 failed (95.8%)** and zero execution errors. This is above the numeric 90% threshold, but the overall acceptance flag remains false because the follow-up route contract is not yet represented accurately by the evaluator.
- **Zero evidence-provenance violations** and **zero citation-membership violations** were reported.
- The report is synthetic/offline evidence only. It does not establish production generalization, semantic claim support, live database/RLS behavior, or production telemetry quality.
- User-reported local verification after the call-site target fix: focused target-discovery/symbol-resolution/production-path integration suite **30 passed**; full NLP suite **525 passed, 8 skipped, 6 warnings, 4 subtests passed**. These are user-run local results, not CI results.
- Two standalone SCIP diagnostics over `mini_repo_v2` emitted the expected `calculate_subtotal()` reference from `billing/invoice.py` line 14. The second used the benchmark's exact project name (`kms-krt05-fixture`), project version (`1.0.0`), and source revision (`benchmark-revision-v1`); its printed symbol identity matches the benchmark configuration. This confirms source-level SCIP occurrence generation under the benchmark identity. A follow-up diagnostic used the benchmark's in-memory PostgREST double, `ScipOccurrenceIndexer`, and `ScipOccurrenceRetriever`. It persisted all 251 occurrences (99 definitions, 152 references, 9 files), confirmed both the `calculate_subtotal()` definition and line-14 reference have the expected tenant/repository/snapshot/revision metadata, and retrieved exactly one reference by exact SCIP symbol. This rules out occurrence persistence and the standalone active-snapshot retriever for that exact symbol. The full planned-query trace now identifies the root cause. For `Where does invoice construction call the subtotal calculator?`, the plan's target discovery selects `build_invoice`; symbol resolution correctly resolves that declaration to `.../build_invoice()`, and evidence gathering correctly asks SCIP for references to that symbol, finding none. The question instead asks for call sites of the callee `calculate_subtotal()`. The caller is useful context, but the call-site target is the described object of `call`. This is a target-discovery ranking/semantics defect, not an indexing, persistence, retriever, or evidence-provenance defect. The fix is committed in `15cc69857e0cfb088151ace57a0f24195d7efc09`: call-site ranking now uses the described callee phrase after explicit `call`/`invoke` verbs, while preserving the prior target-phrase behavior for other navigation wording. A separate regression test is committed in `58017f6d351e8300dce8b04846aa4058f82a3b0b`, asserting that the subtotal callee wins over the invoice-construction caller. These changes are committed separately by file; local focused/full test results are pending user verification.

### Remaining acceptance blockers

1. **`seed-call-04` — RESOLVED in the call-site target-discovery fix.** The query had selected caller `build_invoice()` rather than described callee `calculate_subtotal()`. Commit `15cc698` changes call-site target phrase extraction; regression test `58017f6` covers the caller/callee distinction. The 23/24 report no longer lists this case as failed. Exact SCIP symbol and provenance checks remain unchanged.
2. **`seed-followup-context` — clarification behavior is correct; route taxonomy is unresolved.** The reviewed case's required fact says: resolve only against an explicit prior conversation reference or ask for clarification. The engine currently takes the safe second option and returns a user-facing clarification request, while emitting `route=conversation_guard`, `outcome=abstained`, `reason=conversation_context_unresolved`. The evaluator expects `conversation_handler`, so it fails route equality even though the required clarification behavior is present. Do not relabel the guard as a handler. Obtain an explicit reviewer decision on whether to introduce a distinct `clarification` route/disposition (preferred), or to retain the strict failure until a real reference-resolving handler exists. Do not silently change the reviewed fixture.
3. **Semantic claim support remains unreviewed.** The claim-review annotation fixture is empty. Citation membership is not entailment.
4. **Human usefulness and production behavior remain unverified.** The 24-case synthetic seed is a regression smoke set, not a representative quality benchmark.

### Next execution sequence

1. Reconcile the local checkout with the current GitHub branch before further debugging.
2. Resolve the remaining `seed-followup-context` contract explicitly; do not weaken fail-closed behavior or silently relabel a guard as a conversation handler.
4. Resolve the follow-up contract through an explicit product decision and reviewed/versioned fixture change or a real supported handler.
5. Re-run focused tests, the full NLP suite, and the versioned production-path report. Preserve prior report artifacts and their source commit identifiers.
6. Complete independent generated-claim/evidence review before making a semantic-quality acceptance claim.

**Merge gate:** no consolidated KRT-05 PR or merge until the two observed failures have explicit, tested resolutions and the remaining acceptance limits are accurately documented.


### KRT-05 follow-up clarification contract — 2026-11-28

**Status:** CONTRACT UPDATED — local verification pending; production-path acceptance not yet re-run.

The reviewed `seed-followup-context` case now expects a distinct `clarification` route. The engine still emits the actual `conversation_guard` handler route and raw `abstained` outcome when an explicit conversation reference cannot be resolved. The evaluator normalizes this specific `conversation_context_unresolved` guard outcome to `observed_route=clarification` and `observed_disposition=clarification_requested`, while preserving `raw_observed_disposition=abstained` and `observed_handler_route=conversation_guard`.

This is not a successful conversation-reference resolution and must not be described as `conversation_handler`. The guard remains fail-closed, returns no evidence, and must not fall through to unrelated retrieval. The benchmark dataset version is bumped to 1.1.0 to record the route-contract change; its reviewed case rationale records the decision. Implementation, evaluator, fixture, and tests are committed separately by file.

**Remaining KRT-05 work:** run the focused evaluator/production integration tests and full NLP suite; regenerate the production-path report against the current commit; independently review semantic claim support; then assess the full acceptance gates. This contract change alone does not accept KRT-05.


### KRT-05 semantic review preparation — 2026-11-28

The v3 production-path report passes all 24 reviewed cases with zero execution errors, evidence-provenance violations, or citation-membership violations. This establishes deterministic routing and evidence-reference integrity only; it does not establish semantic claim support.

The production-path evaluator now preserves generated claim text, claim IDs, and cited evidence IDs in each outcome so independent reviewers can inspect the actual claim-to-evidence mapping. A focused regression test covers this capture. The claim-review fixture remains intentionally empty until real report claims and their corresponding evidence content are inspected and human judgments are recorded. No semantic-support score may be inferred from citation membership or generated automatically.

**Next:** pull the claim-capture change, rerun focused/full tests and regenerate v4 report; inspect actual claim/evidence pairs; annotate reviewed judgments with reviewer/date/rationale; summarize semantic support separately. Do not mark KRT-05 fully accepted until this review is complete.


### KRT-05 live grounded-synthesis evaluation path — 2026-11-28

**Status:** IMPLEMENTED — local verification and live run pending.

The deterministic production-path integration test remains the reproducible routing/provenance regression gate and continues to use its deterministic synthesizer by default. It now supports an explicit opt-in live synthesis mode via `KRT05_LIVE_SYNTHESIS=1`, which invokes the actual `reasoning_synthesize_grounded` implementation for the same reviewed 24-case fixture. In this mode, QueryEngine's outcome observer includes exact evidence content only when constructed with `capture_evidence_content=True`; this option defaults to false and normal telemetry remains content-free.

The opt-in report is a local sensitive artifact: it contains generated claims and source evidence text. Do not commit it or upload it to shared storage without an explicit data-handling review. The existing LLM run-capture mechanism remains separately opt-in via `KMS_LLM_RUN_CAPTURE_PATH`; it records hashes and metadata, not raw prompts/responses. Set a meaningful `KMS_LLM_PROMPT_VERSION` for reproducibility.

Implementation commits are separated by file:
- `7881898` — opt-in evidence content in QueryEngine outcome observation.
- `c69c4fa` — tests proving evidence content is absent by default and present only with opt-in.
- `db9339d` — opt-in live grounded-synthesis integration path.

Local verification must first run the focused test suite with the default environment (no live provider calls). Then run the same integration test with `KRT05_LIVE_SYNTHESIS=1`, a configured Groq API key, and an explicit local report path. The live report still sets semantic claim support to `not_evaluated`: a human must inspect every generated claim alongside its exact cited evidence and complete the annotation artifact. A model-generated answer is not a human quality label.


## Integration and release-readiness update — 2026-11-29

**KRT-05: NOT ACCEPTED — DEFERRED.** The final evaluation is recorded in `docs/development/milestones/2026-11-29-krt-05-final-evaluation.md`. The v5 report's 24/24 automated pass result covers routing, provenance, and citation membership only. Semantic claim-to-evidence support remains `not_evaluated`; known unsupported claims remain documented. Do not reopen KRT-05 prompt/retrieval tuning as part of this integration.

### Live Supabase schema reconciliation

The active project is `iqafzuthrjfykfxndres` (KMS DB). On 2026-11-29, the additive code-symbol migrations were applied and verified:

- Source migration `20261117110000_add_code_symbol_persistence.sql` recorded by Supabase as `20261128230040_add_code_symbol_persistence`.
- Source migration `20261128161000_add_code_symbol_name_spans.sql` recorded by Supabase as `20261128230046_add_code_symbol_name_spans`.
- Verified `public.code_symbols` and its four nullable exact-name-span columns exist.
- Verified RLS is enabled on `public.code_symbols`; browser roles `anon` and `authenticated` have no table grants. The migration grants worker access to `service_role`.

The KRT-00 tenant-isolation migration remains **NOT APPLIED**. Its expanded disposable PostgreSQL/pgvector harness was not available in the local environment. The active project still reports 11 public tables with RLS disabled, permissive policies, broad browser grants, and exposed RPC contracts. This remains a P0 production-data release blocker. Do not bypass the disposable-database verification gate.

### Verification status and known blockers

- Backend Go tests passed on the local approved run.
- Full NLP pytest collection was blocked by DNS resolution failure for the configured Upstash Redis host; no passing full-suite claim is made.
- Frontend lint passed. Production build failed after Next.js 16.4.3's security check. The November 2026 Next.js security release requires at least 16.4.5 for the 16.x line; update the framework and matching lockfile, then rerun build before frontend integration.
- Frontend has no configured test script/test runner.
- The disposable PostgreSQL tenant harness remains unexecuted.

### Next execution sequence

1. Integrate `feat/krt-05-hybrid-answerability` into `feat/krt-05-evaluation` through the reviewable PR; preserve the KRT-05 deferred status.
2. Complete KRT-00 against a disposable PostgreSQL/pgvector database, then coordinate backend PR #22 and frontend PR #3 and deploy the tenant-isolation migration only after verified negative tests.
3. Update Next.js to a patched 16.x release with a consistent lockfile and verify lint/build.
4. Merge the updated evaluation branch into `feat/ramp` after integration checks.
5. Move to the Ramp engineer pilot: validate whether an engineer unfamiliar with a repository can understand its architecture, inspect the right files, and identify a safe first contribution.

Do not describe the current live database as tenant-safe or the product as production-ready until KRT-00 is deployed and verified.


### Integration PR opened — 2026-11-29

**Backend integration:** [PR #30 — integrate KRT-05 evaluation and code intelligence](https://github.com/nahom-zewdu/KMS/pull/30), from `feat/krt-05-hybrid-answerability` into `feat/krt-05-evaluation`. The source branch is 108 commits ahead and 0 behind its target. The PR is open and non-draft. GitHub initially reported `mergeable=false` and no commit status checks were present at verification time; do not merge until GitHub recalculates mergeability and the required review/checks are satisfied.

The active Supabase migration history now matches repository filenames:
- `20261128230040_add_code_symbol_persistence.sql`
- `20261128230046_add_code_symbol_name_spans.sql`

Frontend documentation on `feat/ramp` was refreshed to use the Next.js 16 `proxy.ts` convention and a 2026-11-29 reconciliation snapshot. The Next.js dependency/lockfile upgrade is still outstanding; no incomplete lockfile edit was made.
