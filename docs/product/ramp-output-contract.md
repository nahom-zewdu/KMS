# Ramp Output Contract

**Status:** Proposed product contract for the current Ramp planner  
**Scope:** User-visible Ramp plans and steps; this does not authorize a new knowledge-graph schema or replacement of the evidence pipeline.  
**Product outcome:** Reduce the time from joining an unfamiliar codebase to making a safe, meaningful contribution.

## 1. Product definition

A Ramp is a short, evidence-backed progression of engineering outcomes for one engineer in one company.

A Ramp is not a directory tour, technology curriculum, generated documentation dump, or arbitrary checklist. The number of steps is an output of the available evidence and the engineer's needs; it is never a target.

A step is a bounded outcome that improves the engineer's ability to understand, investigate, verify, or safely change a specific part of the system. A file, module, route, issue, or workflow may support a step, but none of those entities is itself the outcome.

## 2. User-facing step contract

Every generated step must make the following information understandable without requiring the engineer to infer the task from a title or file list.

| Field | Required meaning | Quality bar |
|---|---|---|
| Outcome | What the engineer should understand or become able to do | Describes a capability, not an instruction to open a directory |
| Why now | Why this outcome belongs at this point in the sequence | Connects role relevance, prerequisite value, or an important system boundary to this step |
| Context | What system behavior, capability, or boundary is being investigated | Names only facts supported by company evidence; labels hypotheses |
| Evidence | Which company-specific records support the recommendation | Traceable to source records and repository/revision where available |
| Action | What the engineer should actually inspect, trace, run, explain, or change | Concrete, bounded, and possible with the linked resources |
| Verification | What observable result demonstrates the outcome | An explanation, source trace, test, or approved change; not merely opening a file |
| Help | Where to get help when reliable ownership evidence exists | Named people/teams only when supported; otherwise explicitly unavailable |
| Next transition | What this step unlocks or why the next step follows | Expresses a prerequisite/capability transition, not a generic "continue" |

The generator may combine fields in the UI, but it must preserve their semantics in the persisted step contract.

The current serialized representation preserves these semantics as follows:

| Contract meaning | Serialized representation |
|---|---|
| Outcome | `learning.outcome` (also mirrored in legacy `why` / `understand` fields) |
| Why now | `learning.why_now` |
| Context | `learning.context` |
| Evidence | `evidence[]` with source, record identity, detail, and repository/file references where available |
| Action | `do` |
| Verification | `done_when` |
| Help | `learning.help`, including an explicit unknown state when no current maintainer is confirmed |
| Next transition | `learning.next_transition`, pointing to the next selected outcome or explicitly ending the evidence-backed plan |

The `learning` object is additive to the existing step representation so older clients can continue to consume the legacy fields. It must not convert missing evidence into inferred facts.

## 3. Required progression

The planner should select only stages that materially help this engineer:

1. **Orient:** establish the minimum map of repositories, services, and boundaries.
2. **Build a mental model:** understand a relevant capability and its implementation boundaries.
3. **Understand the role surface:** identify responsibilities and likely change surfaces using more than path vocabulary.
4. **Trace behavior:** follow a bounded, evidence-supported behavior across components.
5. **Understand change practice:** learn from relevant tests, pull requests, commit history, ownership, and established patterns.
6. **Contribute safely:** take a bounded, low-risk task only when scope, evidence, help, and verification are strong enough.

These are progression concepts, not mandatory slots. A Ramp can omit a stage when evidence does not support it. It must not fabricate a workflow or contribution to make the plan look complete.

## 4. Evidence and claim rules

- Every material company-specific claim must point to one or more evidence records.
- Structural facts (for example, imports, containment, or file co-location) may support orientation and navigation. They do not prove runtime behavior, ownership, or a workflow.
- Behavioral paths require qualified behavioral evidence with repository-matched provenance. A path assembled from incomplete observations must be described as a bounded investigation hypothesis, not a verified end-to-end workflow.
- Evidence strength and business relevance are separate dimensions. A highly relevant but inferred path remains inferred.
- Missing evidence is an explicit product state. Say what KMS cannot establish and give the engineer a useful next investigation, rather than silently filling the gap.
- Generated explanations may clarify evidence but may not add company facts, files, owners, workflows, or verification claims that the deterministic evidence layer did not establish.

## 5. Role relevance rules

Role relevance must be based on system responsibility, not only substring matches against paths.

Use available signals in this order where they exist:
1. explicit role-to-capability or role-to-component context;
2. ownership and team responsibility evidence;
3. relevant changes, pull requests, and commit history;
4. verified routes, handlers, UI surfaces, jobs, tests, and dependencies;
5. path/module vocabulary as a weak discovery signal only.

If these signals are missing, state that the role mapping is provisional. Do not silently treat every non-frontend role as backend.

At minimum, backend, frontend, full-stack, data/ML, and generic software-engineering roles must have distinct, explainable relevance behavior. Full-stack should consider both client and server responsibilities; generic software engineering should not inherit backend-only assumptions.

## 6. Sequencing rules

- Select a small, non-redundant sequence; do not take the top N candidates or maximize coverage.
- The current deterministic selector caps a plan at eight steps, with at most three workflow paths, two change-practice steps, and one each for orientation, role surface, and contribution. Treat these as conservative output bounds, not targets.
- Respect explicit prerequisites. A later step must not appear before the capabilities it depends on unless the prerequisite is already supported by evidence.
- Prefer a connected progression over several unrelated paths with similar scores.
- Explain why a step follows the previous one.
- Stop when no useful eligible candidate remains. A short, honest Ramp is better than filler.
- A contribution candidate must pass hard eligibility gates independently of its learning score. A score cannot override missing scope, verification, or risk evidence.

## 7. Contribution readiness

A contribution recommendation is not a promise that an issue is safe to implement. It is a lead for engineer/maintainer review.

Before presenting it as a viable first contribution, KMS must establish:
- a current, company-scoped issue or explicitly approved task;
- an unambiguous repository and bounded implementation surface;
- actionable acceptance criteria;
- a credible verification path;
- low or controlled risk;
- a reliable maintainer/help path, or an explicit statement that help is unknown.

The engineer must re-check live issue status and assignment and agree on scope with the maintainer before editing. If these conditions are not met, Ramp should stop at investigation/readiness.

## 8. Progress is not proof of learning

Keep workflow progress separate from demonstrated learning.

- not_started, in_progress, and completed describe the engineer's self-reported workflow state.
- Marking a step completed does not prove that the verification outcome was achieved.
- The UI must show the step's verification criterion and let the engineer record or explain the result.
- Do not label a step "verified" unless the relevant evidence (such as a passing test or an explicitly reviewed outcome) was actually observed.

## 9. UI requirements

The plan overview should let an engineer quickly understand:
- the intended outcome and sequence;
- why each step matters;
- its current state and risk;
- the evidence-backed implementation surface;
- the next useful action.

The step workspace must make the outcome, context, concrete action, verification criterion, evidence, and help signal first-class content. Generic checklist items may support the task but must not replace the actual action or verification criterion.

Every evidence item should be inspectable. Distinguish direct, derived, inferred, stale, and unavailable evidence where the source model supports those states. Do not display empty ownership as though it were a missing user action.

## 10. Acceptance rubric

Evaluate generated plans using real, versioned repository fixtures and human review. Do not use step count as a quality metric.

A plan is acceptable only when:

- **Specificity:** a reviewer can tell what capability or behavior each step targets without guessing from a generic title.
- **Actionability:** the engineer knows exactly what to inspect/do and where to start.
- **Verification:** each step has an observable outcome beyond opening files or checking a generic box.
- **Evidence fidelity:** every material claim is traceable and evidence strength is not overstated.
- **Role fit:** the plan prioritizes responsibilities appropriate to the requested role and explains uncertainty.
- **Progression:** prerequisites and transitions form a coherent path with little redundant work.
- **Safety:** no unsupported contribution is presented as ready to implement.
- **Honesty:** when evidence is insufficient, the plan says so and still provides a useful investigation path.

Track at least:
- human-rated usefulness by step and by role;
- percentage of material claims with traceable evidence;
- percentage of steps with concrete, outcome-specific verification;
- role relevance review score;
- redundant-step rate;
- unsupported workflow/contribution rate;
- time to first maintainer-approved contribution when measurable.

A generation passing unit tests is not, by itself, evidence that the product is useful. Product acceptance requires representative fixture evaluation and human review.

## 11. Current evidence boundaries

The current implementation can safely use:
- role-surface path/module vocabulary as a **weak discovery signal only**; the current planner does not yet have explicit role-to-capability evidence, so role matches must remain provisional and generic roles must not inherit backend assumptions;
- active-snapshot `OWNS` edges as **historical contributor signals**, not current team ownership;
- tenant-scoped GitHub push events, normalized to commits whose changed paths still exist in the active indexed repository snapshot;
- indexed implementation relationships only when their behavioral provenance passes the existing qualification rules;
- explicit issue events for contribution leads under the existing live-status and scope gates.

The current webhook's pull-request payload is intentionally reduced before persistence and does not retain enough structured PR/review detail to support reliable review-practice recommendations. The legacy `pull_requests` table has no tenant key and is not eligible for company-scoped Ramp retrieval. Do not query it or infer review policy from its contents. A future PR-learning stage requires a separately reviewed, tenant-scoped ingestion/read model with bounded fields and repository identity.

Push commit messages and changed paths are navigation evidence. They do not establish runtime behavior, code quality, test coverage, approval policy, or why a change was made. The engineer must inspect the actual diff and current source.
