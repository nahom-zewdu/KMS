# Ramp work-session contract

**Status:** Pivot implementation contract
**Branch:** `feat/ramp-workflow-pivot`
**Supersedes:** The generated onboarding plan as Ramp's primary product object

## Product outcome

Ramp helps an engineer understand and safely approach a real engineering task in the company's codebase. The task is the organizing object; repository evidence is used to explain its context, boundaries, behavior, and verification.

Ramp is not an autonomous coding agent. It does not implement, merge, or approve changes on the engineer's behalf.

## Core object: Work session

A work session is a company-scoped, repository-scoped investigation of one concrete engineering task.

It contains:

- **Task** — the issue or task being approached, with its external identity and source URL when available.
- **Intent** — the expected outcome, preserving the task's original wording and distinguishing extracted interpretation from source text.
- **System context** — relevant implementation surfaces and relationships, each linked to inspectable evidence.
- **Behavior to trace** — the current behavior the engineer needs to understand before changing it.
- **Verification** — existing tests, checks, and observable outcomes relevant to the task.
- **Unknowns** — unanswered questions and unsupported assumptions, never silently filled with generated claims.
- **Readiness** — an explicit, explainable assessment of whether the engineer has enough context to attempt the work.

A session must not be created from a vague prompt alone. It requires a concrete task reference or a task description with an expected outcome. If the expected outcome is unclear, that ambiguity is recorded as an unknown rather than invented.

## Evidence contract

Every company-specific assertion shown as a fact must link to one or more evidence references.

Evidence is classified as:

- `observed`: directly present in source material, repository metadata, tests, or recorded engineering activity.
- `derived`: follows from explicit observed evidence through a deterministic relationship.
- `hypothesis`: a plausible interpretation that still requires engineer confirmation.
- `unknown`: information not established by available evidence.

Generated explanations may summarize evidence but cannot upgrade a hypothesis or unknown into an observed fact. Evidence references must retain enough source identity to inspect the original material.

## Session progression

A work session moves through these user-controlled states:

1. `understand_task` — establish the problem and expected outcome.
2. `map_system` — identify relevant components and boundaries.
3. `trace_behavior` — follow the existing behavior and dependencies.
4. `inspect_verification` — identify tests and observable correctness conditions.
5. `resolve_unknowns` — record questions, assumptions, and maintainer input.
6. `ready_to_attempt` — the engineer confirms readiness to make a change.

These are investigation stages, not a mandatory linear checklist. Engineers can revisit stages. A stage is not complete merely because an LLM generated text for it.

## Readiness contract

Readiness is not a model confidence score. Ramp may report:

- `blocked`: a critical task ambiguity, missing access, or unresolved safety boundary prevents a responsible attempt.
- `needs_context`: important system behavior or verification remains unknown.
- `ready_for_review`: the engineer has inspected the task context and verification path, and remaining uncertainty is explicit.
- `engineer_confirmed`: the engineer explicitly confirms they are ready to attempt the change.

Ramp must show the reasons and unresolved unknowns behind its status. It must not claim that a change is safe merely because relevant files were found.

## Explicit non-goals

- Automatically writing or submitting the task implementation.
- Treating file importance or path proximity as proof of task relevance.
- Treating latest file contributors as authoritative owners.
- Generating a generic seven-day course when no meaningful task context exists.
- Presenting model-generated architecture, behavior, ownership, or acceptance criteria as company facts.
- Replacing maintainer review or engineering judgment.

## First vertical slice

The first slice should support one concrete GitHub issue from source to an inspectable work session:

1. Preserve the issue title, body, URL, repository, and issue identity.
2. Extract a proposed expected outcome while retaining the original issue text.
3. Attach relevant code and test evidence only when the relationship is supported.
4. Surface unknowns explicitly.
5. Let the engineer record investigation progress and confirm readiness.

The first slice is successful when an engineer can explain what the task changes, where the behavior lives, and how they would verify the change—with evidence they can inspect. A generated plan by itself does not satisfy this contract.
