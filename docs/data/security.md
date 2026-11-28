# Data Security

**Last audited:** 2026-11-29  
**Active Supabase project:** `iqafzuthrjfykfxndres`  
**Audit mode:** read-only catalog, grants, function, data-integrity, and Security Advisor inspection

## Current security status

**CRITICAL — remediation required**

The active project is not currently safe for multi-tenant customer data. Security Advisor reports 11 public tables with RLS disabled. Direct catalog inspection confirms broad `anon` and `authenticated` table privileges on these objects:

- `events`
- `raw_data`
- `edges`
- `contributions`
- `pull_requests`
- `issues`
- `query_logs`
- `repositories`
- `codebase_files`
- `file_entity_links`
- `codebase_modules`

Additional confirmed policy issues:
- `company_members`: public self-insert policy (`auth.uid() = user_id`) and self-update policy with no restrictive `WITH CHECK`. This can allow self-enrollment or self-role escalation.
- `entities`: two permissive `FOR ALL USING (true)` policies.
- `playbooks`: permissive public `FOR ALL USING (true)` policy.
- `companies`: public `SELECT USING (true)`.
- `company_integrations`: broad browser-role grants despite storing provider credentials and secrets.

Sensitive RPCs:
- `match_documents(vector,double precision,integer,text)`: browser roles can execute; company filter is optional; search_path is mutable.
- `search_edges_by_entity(text,text[])`: browser roles can execute; no company filter; search_path is mutable; live signature differs from current Python caller.
- `reconcile_repository_files(uuid,text,text[])`: browser roles can execute and repository/company ownership is not verified before deleting rows.
- `replace_implementation_edges(text,uuid[],jsonb)`: browser roles can execute; intended for trusted indexer only.

These are potential unauthorized access/privilege-escalation paths, not evidence that an attack or data exfiltration occurred.

## Data-integrity audit snapshot

| Data | Rows | Finding |
|---|---:|---|
| Companies | 2 | — |
| Company memberships | 2 | Both admin |
| Entities | 422 | No null/default company IDs |
| Edges | 611 | No null company IDs or cross-company endpoints |
| Raw data | 153 | No null/default company IDs |
| Events | 149 | No null/default company IDs |
| Codebase files | 237 | All reference existing repositories |
| Codebase modules | 96 | All reference existing repositories |
| File/entity links | 0 | — |
| Contributions | 0 | Live table lacks `company_id`, while current application expects it |

This snapshot is dated and must not be used as a live metric.

## Required access model

- Browser `anon`: no access to tenant-owned tables, credentials, graph/event data, or sensitive RPCs.
- Browser `authenticated`: only company membership-scoped reads and explicitly authorized membership/admin writes.
- Trusted Go/Python workers: service-role access, always with company predicates in application queries and RPC contracts.
- Next.js server admin client: only after verified user identity, explicit company membership, and role checks; never expose its key to the browser.
- Webhooks: enter through signature-validated backend endpoints, never through direct browser table access.

RLS is defense in depth, not a replacement for tenant predicates in privileged service-role queries. Every `SECURITY DEFINER` function must have a fixed safe search_path, minimal body, and explicit execute grants.

## Remediation status

- [x] Live audit and Security Advisor inspection completed.
- [x] Frontend codebase route now requires authentication and active-company repository scope on the KRT branch.
- [x] Frontend integrations route uses server-only admin access after membership/role checks.
- [x] Legacy role-slug onboarding page now requires authentication and active-company scope.
- [x] Authored `supabase/migrations/20261114150000_enforce_company_tenant_isolation.sql` to replace permissive policies, enforce tenant FKs/composite references, restrict browser grants, and harden RPCs. **Not applied or runtime-verified yet.**
- [x] Expanded `schema/tests/tenant_rls.sql` to include the KRT migration and anon/authenticated/service-role assertions. **Not executed yet.**
- [x] Frontend KRT branch now also signs/binds Slack OAuth state and verifies the initiating user/admin membership on callback; company switching verifies membership.
- [ ] Run the expanded SQL harness on disposable PostgreSQL with pgvector available (or verify the pgvector RPC path separately) and resolve any failures.
- [ ] Run frontend lint/build and backend test suites; perform full diff review.
- [ ] Apply reviewed migration to live Supabase only after disposable verification and explicit deployment approval; re-run Advisors and role-based live checks.

No live database DDL or data changes have been applied as part of this audit.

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
