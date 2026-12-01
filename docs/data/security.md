# Data Security

**Last audited:** 2026-11-29  
**Active Supabase project:** `iqafzuthrjfykfxndres`  
**Audit mode:** read-only catalog, grants, function, data-integrity, and Security Advisor inspection

## Current security status

<badge>Verified database migration applied — 2026-12-01</badge>

The active Supabase project now has the KRT-00 tenant-isolation migration recorded as `20261201151512_enforce_company_tenant_isolation`. The migration ran successfully after a compatibility fix to replace the existing `match_documents(vector,double precision,integer,text)` RPC so the tenant filter is mandatory.

A follow-up integrity migration, `20261201160000_unique_github_installation_tenant`, was applied successfully. It adds a partial unique index ensuring one company mapping per non-null GitHub App installation ID. The live data contained one GitHub installation mapping and no duplicate installation IDs.

### Verified live state

- RLS is enabled on every current public table (25 tables inspected).
- `anon` has no table-level SELECT/INSERT/UPDATE/DELETE privileges on the inspected public tables.
- `authenticated` has only the intended membership-scoped read grants, plus the company-membership UPDATE grant constrained by RLS policies.
- Browser roles have no direct access to integration credentials, raw events, contributions, worker queues, analytics, PR/issue legacy tables, code symbols, or source chunks.
- The historical unscoped `search_edges_by_entity(text,text[])` function is gone. The current three-argument function requires `filter_company_id` and is executable only by `service_role`.
- `match_documents` requires `filter_company_id`, has a fixed search path, and is executable only by `service_role`.
- `reconcile_repository_files` and `replace_implementation_edges` are executable only by `service_role` and have fixed search paths.
- The membership predicate and company-creation RPC use fixed search paths and explicit grants.
- The migration's tenant ownership preflight checks returned zero violations for null/blank/default IDs, orphaned company references, cross-company edge endpoints, event/raw-data mismatches, and Ramp plan/progress/feedback mismatches. `contributions` was empty and was safely assigned the new company column by the migration.
- Migration history records both KRT-00 and the GitHub installation uniqueness migration.

### Remaining Security Advisor findings

The latest advisor run no longer reports public tables with RLS disabled or mutable search paths for the hardened RPCs. Remaining findings are:

- 13 RLS-enabled tables without policies. This is intentional for service-only data paths; their browser table grants are absent. Confirmed examples include code-symbol tables, source chunks, integration credentials, raw events, outbox, contributions, and feedback.
- Two authenticated-executable `SECURITY DEFINER` helpers: `is_company_member` and `create_company_with_owner`. Both have fixed search paths and narrow intended purposes; keep them under review.
- Leaked-password protection is disabled in Supabase Auth; enable it in Auth security settings.
- The RLS audit does not establish that every application service-role query is correctly tenant-filtered. Service-role access bypasses RLS by design.

These are remaining configuration/application verification items, not evidence of exploitation.

### Application/runtime release verification still required

Database isolation is deployed, but do not call the complete KRT-00 product release accepted until the following pass:

1. Run Go API tests and NLP tests against the post-migration database; the previous full NLP suite was blocked by Upstash DNS.
2. Run authenticated cross-company API smoke tests through the real Next.js and Go routes, including repository listing, graph search, vector search, Ramp reads/writes, membership management, and Slack/GitHub integration flows.
3. Confirm the deployed frontend branch contains the KRT-00 route/OAuth changes and has a successful production build. The earlier build on Next.js 16.4.3 failed its security check; upgrade to a patched version and rerun.
4. Verify worker/indexer service-role paths after RPC signature changes and ensure every query includes company scope.
5. Enable Supabase leaked-password protection.
6. Re-run Security Advisor and retain the output with the release evidence.

### Migration and branch tracking

- KRT-00 migration source is on `feat/ramp`; its live deployment required a small compatibility fix on `fix/krt00-live-migration-compat` to drop and recreate the existing vector RPC signature inside the migration transaction.
- The GitHub installation uniqueness migration is also on `fix/krt00-live-migration-compat`.
- The fix branch must be merged back to `feat/ramp` through the PR opened for this work. Do not rewrite the original merged Ramp history.

## Related documents

- `docs/development/roadmap.md` — canonical progress ledger.
- `docs/development/milestones/2026-11-14-knowledge-reliability.md` — KRT workstream plan and audit log.
- `docs/architecture/knowledge-reliability.md` — knowledge pipeline architecture.
- `schema/migrations/20261031_tenant_access_policies.sql` — historical intended policy migration; do not assume it is deployed or fully correct for the current live schema.
- `schema/tests/tenant_rls.sql` — expanded disposable PostgreSQL tenant policy harness; execution is still pending.
- `supabase/migrations/20261114150000_enforce_company_tenant_isolation.sql` — tenant RLS/grant/RPC/constraint remediation; authored but not applied.
- `supabase/migrations/20261114150000_enforce_company_tenant_isolation.sql` — authored remediation migration; not yet applied to live Supabase.


## Verification update — 2026-11-29

**Live database:** additive code-symbol schema is now synchronized with the current backend branch. Supabase records these applied migrations:

- `20261128230040_add_code_symbol_persistence` — creates `public.code_symbols`, adds `repository_snapshots.symbol_count` and `symbol_validation`, validates snapshot ownership/revision, and restricts table access to `service_role`.
- `20261128230046_add_code_symbol_name_spans` — adds nullable declaration-name span columns and their consistency constraint/index.

The live catalog confirms `code_symbols` and all four nullable name-span columns exist. RLS is enabled. Only `postgres` and `service_role` have table grants; `anon` and `authenticated` have none. The two migrations are additive and do not constitute tenant-isolation remediation.

**KRT-00 remains NOT DEPLOYED.** The live security advisor still reports 11 public tables with RLS disabled, including `repositories`, `codebase_files`, `codebase_modules`, `events`, `raw_data`, and `edges`. It also reports mutable search paths on `match_documents` and `search_edges_by_entity`, plus RLS-enabled tables without policies. Live catalog inspection confirms permissive `companies` and `entities` policies and an open `playbooks` policy. The current deployed `search_edges_by_entity(text,text[])` signature still lacks the company filter expected by the current caller.

**Harness evidence is deliberately distinguished:**
- The draft description for backend PR #22 reports a successful disposable PostgreSQL/pgvector harness run on its coordinated branch.
- The 2026-11-29 local verification could not independently reproduce that run: no local PostgreSQL listener, Docker, or `TEST_DATABASE_URL` was available. The harness was not run in this verification.
- The live tenant migration remains unapplied. Do not infer that PR #22's reported harness validates the exact current head or active production schema.

**Current integration verification:**
- Go API suite: passed on the approved local run.
- NLP suite: blocked during collection by DNS failure resolving the configured Upstash Redis host; full suite status is unknown.
- Frontend lint: passed.
- Frontend build: failed at Next.js 16.4.3 security check. Next.js 16.4.5 is the November 2026 patched release for the 16.x line; upgrade and rerun the build before frontend release. No dependency upgrade has yet been committed.
- Frontend test runner: none is configured.

**Release gate:** no real multi-tenant customer data until KRT-00 has passed the disposable harness against the exact migration set, both coordinated PRs are reviewed together, the tenant migration is deliberately deployed, and post-deployment role/RPC checks pass. This audit is not evidence of exploitation.

## Pull request tracking

- Backend database remediation: [KMS PR #22](https://github.com/nahom-zewdu/KMS/pull/22) — draft, verification pending.
- Frontend route/OAuth hardening: [kms-frontend PR #3](https://github.com/nahom-zewdu/kms-frontend/pull/3) — draft, verification pending.

These are coordinated. Do not merge one without the other and the database verification gate.


### Verification update — 2026-11-15 (user-reported local runs)

- Backend Python suite: **184 passed, 5 warnings, 16.40s**. Warnings are deprecations in `pythonjsonlogger` and PyGithub's `login_or_token` argument; no test failures.
- Frontend: `npm run lint` passed.
- Frontend: `npm run build` passed on Next.js 16.4.3; TypeScript and all 35 static-generation pages completed.
- The user-provided terminal excerpt does not show `git branch --show-current` or the backend/frontend commit SHAs. These results are recorded as local verification evidence, but exact branch/commit association still needs confirmation.
- Still outstanding: execute `schema/tests/tenant_rls.sql` on disposable PostgreSQL; run the dedicated Slack OAuth state tests; review the migration; obtain approval before any live Supabase deployment.
- No live Supabase migration or policy change is recorded.
