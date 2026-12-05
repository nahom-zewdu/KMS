"""Evidence-first Ramp planner.

This is the new Ramp intelligence boundary. It does not inherit from or call the
legacy module-first generator. Persistence remains a separate adapter so the
planner can evolve independently of the API and frontend.
"""

from __future__ import annotations

import logging
import re
import uuid
from datetime import datetime, timezone
from urllib.parse import quote
from typing import Any, Callable, Dict, List, Optional

from supabase import Client

from .candidates import RampCandidateEngine
from .evidence import RampEvidenceRetrievalError, RampEvidenceStore
from .models import Evidence, ImplementationSurface, RampCandidate
from .store import RampStore
from .workflows import WorkflowDiscoverer


logger = logging.getLogger(__name__)


class RampPlanner:
    """Generate deterministic, evidence-backed onboarding outcomes for a company role."""

    def __init__(self, supabase: Client):
        self.evidence = RampEvidenceStore(supabase)
        self.workflows = WorkflowDiscoverer()
        self.engine = RampCandidateEngine()
        self.store = RampStore(supabase)

    def generate(
        self,
        role: str,
        company_id: str,
        employee_name: Optional[str] = None,
        polish_why: bool = True,
    ) -> Dict[str, Any]:
        """Generate and persist a fresh Ramp plan from current company evidence."""
        company_id = (company_id or "").strip()
        if not company_id or company_id.lower() == "default":
            raise ValueError("A real company_id is required for Ramp generation")
        role_key = self._normalize_role(role)
        surfaces = self.evidence.implementation_surfaces(company_id)
        indexed_surface_count = len(surfaces)
        path_counts: Dict[str, int] = {}
        for surface in surfaces:
            path_counts[surface.path] = path_counts.get(surface.path, 0) + 1
        ambiguous_paths = {
            path for path, count in path_counts.items() if count > 1
        }
        if ambiguous_paths:
            logger.warning(
                "Ambiguous repository-relative paths excluded from Ramp generation",
                extra={"ramp_ambiguous_surface_path_count": len(ambiguous_paths)},
            )
            # Candidate/evidence serialization currently addresses files by path.
            # Until references are repository-qualified end to end, exclude paths
            # shared by multiple repositories rather than attribute evidence to
            # whichever repository happened to be processed last.
            surfaces = [
                surface for surface in surfaces if surface.path not in ambiguous_paths
            ]
        modules = self._optional_evidence(
            "module_records", lambda: self.evidence.module_records(company_id)
        )
        ownership = self._optional_evidence(
            "ownership", lambda: self.evidence.ownership(company_id)
        )
        history = self._optional_evidence(
            "github_history", lambda: self.evidence.github_history(company_id)
        )
        contribution_issues = self._optional_evidence(
            "github_contribution_issues", lambda: self.evidence.contribution_issues(company_id)
        )
        evidence = [self.evidence.evidence_for_surface(surface) for surface in surfaces]
        evidence.extend(
            Evidence(
                ref=issue["ref"],
                source="github_issue",
                kind="contribution_issue",
                strength="direct",
                detail=issue["title"],
                repository_id=issue["repository_id"],
                metadata=issue,
            )
            for issue in contribution_issues
        )
        evidence.extend(
            Evidence(
                ref=str(item["ref"]),
                source="edges",
                kind="ownership_signal",
                strength="direct",
                detail=(
                    f"Latest indexed contributor for {item['file_path']}: "
                    f"{item['person_name']}. This is historical contribution evidence, "
                    "not proof of current ownership or maintainer availability."
                ),
                repository_id=str(item["repository_id"]),
                metadata=item,
            )
            for item in ownership
            if item.get("ref") and item.get("file_path") and item.get("person_name")
        )
        evidence.extend(
            Evidence(
                ref=str(item["ref"]),
                source="github_events",
                kind="github_commit",
                strength="direct",
                detail=str(item["message"]),
                repository_id=str(item["repository_id"]),
                metadata=item,
            )
            for item in history
            if item.get("ref") and item.get("repository_id") and item.get("file_paths")
        )
        evidence.extend(
            self._optional_evidence(
                "implementation_relationships",
                lambda: self.evidence.implementation_relationships(company_id),
            )
        )
        surfaces_by_path = {surface.path: surface for surface in surfaces}
        evidence_by_ref = {item.ref: item for item in evidence}

        candidates = self._build_candidates(
            role_key, company_id, surfaces, modules, evidence, ownership, history, contribution_issues
        )
        selected = self.engine.select(candidates)
        if not selected:
            raise ValueError(
                "Ramp generation produced no eligible candidates; the existing plan was left unchanged"
            )
        steps = [
            self._serialize(
                candidate, role_key, company_id, index + 1, surfaces_by_path, evidence_by_ref
            )
            for index, candidate in enumerate(selected)
        ]
        for index, step in enumerate(steps):
            if index + 1 < len(steps):
                current_candidate = selected[index]
                next_candidate = selected[index + 1]
                next_step = steps[index + 1]
                is_prerequisite = current_candidate.candidate_id in next_candidate.prerequisites
                step["learning"]["next_transition"] = {
                    "kind": "next_outcome",
                    "title": next_step["title"],
                    "outcome": next_step["learning"]["outcome"],
                    "relationship": "unlocks" if is_prerequisite else "evidence_based_sequence",
                    "reason": self._transition_reason(
                        current_candidate, next_candidate, is_prerequisite
                    ),
                }
            else:
                step["learning"]["next_transition"] = {
                    "kind": "plan_end",
                    "message": (
                        "No further evidence-backed step was selected. Use this outcome and "
                        "the remaining unknowns to agree on the next task with a maintainer."
                    ),
                }

        plan = {
            "company_id": company_id,
            "role": role_key,
            "employee_name": employee_name,
            "title": f"Ramp — {role_key}",
            "steps": steps,
            "meta": {
                "source": "ramp_v2",
                "version": 2,
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "evidence": {
                    "implementation_surfaces": indexed_surface_count,
                    "ambiguous_surface_paths_excluded": len(ambiguous_paths),
                    "modules": len(modules),
                    "ownership_signals": len(ownership),
                    "github_history_records": len(history),
                    "implementation_relationships": sum(
                        1 for item in evidence if item.kind == "implementation_relation"
                    ),
                    "contribution_issue_leads": len(contribution_issues),
                },
                "candidate_count": len(candidates),
                "selected_count": len(selected),
                "candidate_ids": [candidate.candidate_id for candidate in selected],
            },
            "is_active": True,
        }
        self.store.save_plan(plan)
        return plan

    @staticmethod
    def _transition_reason(
        current: RampCandidate,
        following: RampCandidate,
        is_prerequisite: bool,
    ) -> str:
        """Explain whether the current outcome is an explicit prerequisite for the next."""
        if is_prerequisite:
            reasons = {
                ("orientation", "role-surface"): (
                    "The system map provides repository and boundary context needed to investigate "
                    "candidate role-relevant surfaces."
                ),
                ("role-surface", "workflow-learning"): (
                    "Validating the candidate role surface gives a focused starting point for tracing "
                    "the behaviorally observed implementation path."
                ),
                ("workflow-learning", "change-history"): (
                    "Tracing the observed path identifies the implementation area whose recent changes "
                    "can now be examined."
                ),
                ("role-surface", "change-practice"): (
                    "Identifying candidate role-relevant files bounds the historical contributor signals "
                    "that need current team confirmation."
                ),
                ("change-practice", "change-history"): (
                    "The contributor investigation narrows which recent changes are useful to inspect."
                ),
                ("change-history", "contribution-lead"): (
                    "Understanding recent changes in this area provides context for evaluating the "
                    "bounded issue before requesting maintainer approval."
                ),
                ("role-surface", "contribution-lead"): (
                    "The role-surface investigation provides an initial boundary for evaluating the "
                    "issue; maintainer agreement is still required before editing."
                ),
                ("orientation", "contribution-lead"): (
                    "The system map provides initial repository context for evaluating the issue; "
                    "maintainer agreement is still required before editing."
                ),
            }
            return reasons.get(
                (current.candidate_type, following.candidate_type),
                "The next outcome explicitly lists this step as a prerequisite in the selected candidate graph.",
            )
        return (
            "This outcome does not declare the previous step as a prerequisite. It follows because "
            "its own company-scoped evidence passed selection; treat the two investigations as "
            "adjacent learning priorities, not a demonstrated capability dependency."
        )

    @staticmethod
    def _optional_evidence(source: str, retrieve: Callable[[], List[Any]]) -> List[Any]:
        try:
            return retrieve()
        except RampEvidenceRetrievalError as exc:
            logger.warning(
                "Optional Ramp evidence unavailable; continuing without it",
                extra={
                    "ramp_evidence_source": source,
                    "ramp_evidence_operation": exc.operation,
                    "ramp_evidence_error_type": exc.error_type,
                },
            )
            return []

    def get_active(self, company_id: str, role: str, user_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Return the active plan through the persistence boundary."""
        return self.store.get_active(company_id, self._normalize_role(role), user_id)

    def update_step_progress(
        self, plan_id: str, step_id: str, company_id: str, user_id: str, status: str
    ) -> Dict[str, Any]:
        """Update one user's progress without coupling progress logic to generation."""
        return self.store.update_progress(plan_id, step_id, company_id, user_id, status)

    def get_step_progress(
        self, plan_id: str, step_id: str, company_id: str, user_id: str
    ) -> Optional[Dict[str, Any]]:
        """Return one user's progress for one stable step."""
        return self.store.progress_for_plan(plan_id, company_id, user_id).get(str(step_id))

    def submit_step_feedback(
        self, plan_id: str, step_id: str, company_id: str, user_id: str,
        rating: str, reason: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Persist one authenticated engineer's usefulness rating for a Ramp step."""
        return self.store.submit_step_feedback(
            plan_id, step_id, company_id, user_id, rating, reason
        )

    def get_step_feedback(
        self, plan_id: str, step_id: str, company_id: str, user_id: str
    ) -> Optional[Dict[str, Any]]:
        """Read the requesting engineer's saved feedback for one step."""
        return self.store.get_step_feedback(plan_id, step_id, company_id, user_id)

    def feedback_summary(self, plan_id: str, company_id: str) -> Dict[str, Any]:
        """Return aggregate feedback for a company manager."""
        return self.store.feedback_summary(plan_id, company_id)

    def _build_candidates(
        self,
        role: str,
        company_id: str,
        surfaces: List[ImplementationSurface],
        modules: List[Dict[str, Any]],
        evidence: List[Evidence],
        ownership: List[Dict[str, Any]],
        history: List[Dict[str, Any]],
        contribution_issues: List[Dict[str, Any]],
    ) -> List[RampCandidate]:
        """Build the smallest useful candidate graph from currently available evidence."""
        candidates: List[RampCandidate] = []
        orientation = self._orientation_candidate(company_id, role, surfaces, modules, evidence)
        if orientation:
            candidates.append(orientation)

        role_surface = self._role_surface_candidate(company_id, role, surfaces, evidence, orientation)
        if role_surface:
            candidates.append(role_surface)

        workflows = self.workflows.discover(surfaces, evidence, role)
        for workflow in workflows:
            candidate = self.engine.from_workflow(workflow)
            candidate = self._with_prerequisite(candidate, role_surface.candidate_id if role_surface else "")
            candidates.append(candidate)

        ownership_candidate = self._ownership_candidate(
            role, company_id, ownership, surfaces, role_surface
        )
        if ownership_candidate:
            candidates.append(ownership_candidate)

        history_candidate = self._change_history_candidate(
            role, company_id, history, surfaces, role_surface, ownership_candidate
        )
        if history_candidate:
            candidates.append(history_candidate)

        contribution_prerequisite = (
            history_candidate.candidate_id if history_candidate
            else ownership_candidate.candidate_id if ownership_candidate
            else role_surface.candidate_id if role_surface
            else orientation.candidate_id if orientation
            else ""
        )
        candidates.extend(
            self._contribution_candidates(
                role, company_id, contribution_issues, surfaces, contribution_prerequisite,
            )
        )
        return candidates

    def _orientation_candidate(
        self,
        company_id: str,
        role: str,
        surfaces: List[ImplementationSurface],
        modules: List[Dict[str, Any]],
        evidence: List[Evidence],
    ) -> Optional[RampCandidate]:
        """Create an orientation outcome only when the company has structural evidence."""
        if not surfaces and not modules:
            return None
        refs = [surface.path for surface in surfaces[:6]]
        return RampCandidate(
            candidate_id=f"orient:codebase:{company_id}:{role}",
            candidate_type="orientation",
            stage="orient",
            objective="Understand the shape of the indexed engineering system before diving into a specific workflow.",
            implementation_refs=refs,
            evidence_refs=refs,
            prerequisites=[],
            role_relevance=0.75,
            prerequisite_value=1.0,
            # Indexed files establish a structural starting point, not behavior.
            evidence_strength=0.55 if refs else 0.0,
            workflow_value=0.45,
            actionability=0.8,
            verification_strength=0.8,
            # Historical file authors are not confirmed onboarding contacts.
            help_available=0.0,
            risk="low",
            company_scoped=True,
            concrete_action="Review the highest-ranked indexed modules and files, identify the major repository boundaries, and write a short map of what each area appears to own. Mark any responsibility not supported by evidence as unknown.",
            verification_method="Verify the map against the indexed module/file records and source code; remove or mark unknown any responsibility that cannot be supported.",
            metadata={"module_count": len(modules)},
        )

    def _role_surface_candidate(
        self,
        company_id: str,
        role: str,
        surfaces: List[ImplementationSurface],
        evidence: List[Evidence],
        orientation: Optional[RampCandidate],
    ) -> Optional[RampCandidate]:
        """Identify the role's implementation surface without treating path names as ownership facts."""
        if not surfaces:
            return None
        role_tokens = self._role_tokens(role)
        relevant = [
            surface for surface in surfaces
            if self._contains_role_token(surface.path, role_tokens)
            or self._contains_role_token(surface.module_path or "", role_tokens)
        ]
        relevant = sorted(relevant, key=lambda item: (-item.importance, item.path))
        if not relevant:
            return None
        refs = [surface.path for surface in relevant[:8]]
        relevant_paths = set(refs)
        corroborating = [
            item for item in evidence
            if (
                item.kind == "github_commit"
                and relevant_paths.intersection(
                    path for path in item.metadata.get("file_paths", [])
                    if isinstance(path, str)
                )
            ) or (
                item.kind == "ownership_signal"
                and item.metadata.get("file_path") in relevant_paths
            )
        ]
        evidence_refs = list(refs)
        evidence_refs.extend(
            item.ref for item in corroborating if item.ref not in evidence_refs
        )
        corroboration_note = (
            "Relevant commit or historical-contributor records are linked for review. "
            if corroborating else
            "No matching change-history or contributor records are available. "
        )
        return RampCandidate(
            candidate_id=f"role-surface:{company_id}:{role}",
            candidate_type="role-surface",
            stage="role_surface",
            objective=f"Investigate candidate implementation surfaces for the {role} role and validate whether they match the team's actual responsibilities.",
            implementation_refs=refs,
            evidence_refs=evidence_refs,
            prerequisites=[orientation.candidate_id] if orientation else [],
            # Path vocabulary is only a weak discovery signal; corroborating history
            # improves the investigation context but still cannot prove role ownership.
            role_relevance=0.7,
            prerequisite_value=0.85,
            evidence_strength=0.7 if corroborating else 0.55,
            workflow_value=0.65,
            actionability=0.9,
            verification_strength=0.9,
            help_available=0.0,
            risk="low",
            company_scoped=True,
            concrete_action=(
                "Choose one candidate boundary from the linked files. Read its entry points "
                "and neighboring implementation, then compare the responsibility you observe "
                "with the linked commit diffs or historical-contributor signals when present. "
                "Ask the team to confirm whether this boundary belongs to the role; do not infer "
                "ownership from names or paths."
            ),
            verification_method=(
                "Write a short responsibility statement backed by specific source behavior, "
                "cite any relevant change or contributor records you inspected, and record the "
                "team's confirmation or leave the role mapping explicitly provisional."
            ),
            metadata={
                "selection_reason": (
                    "Selected from role-token matches as weak discovery signals. "
                    + corroboration_note
                    + "The role mapping remains provisional: neither paths nor historical activity establish current role ownership."
                ),
            },
        )

    def _change_history_candidate(
        self,
        role: str,
        company_id: str,
        history: List[Dict[str, Any]],
        surfaces: List[ImplementationSurface],
        role_surface: Optional[RampCandidate],
        ownership_candidate: Optional[RampCandidate],
    ) -> Optional[RampCandidate]:
        """Create a change-practice outcome from recent commits touching the role surface."""
        if not role_surface:
            return None
        role_paths = set(role_surface.implementation_refs)
        relevant = [
            item for item in history
            if item.get("ref")
            and item.get("commit_sha")
            and role_paths.intersection(
                path for path in item.get("file_paths", []) if isinstance(path, str)
            )
        ]
        # One commit is an example, not a reliable pattern. Require at least two
        # distinct commits before presenting a change-practice learning outcome.
        unique = {str(item["commit_sha"]): item for item in relevant}
        if len(unique) < 2:
            return None
        examples = sorted(
            unique.values(),
            key=lambda item: (str(item.get("created_at") or ""), str(item["commit_sha"])),
            reverse=True,
        )[:5]
        refs = sorted({
            path for item in examples
            for path in item.get("file_paths", [])
            if isinstance(path, str) and path in role_paths
        })
        evidence_refs = sorted({str(item["ref"]) for item in examples})
        if not refs:
            return None
        return RampCandidate(
            candidate_id=f"change-model:history:{company_id}:{role}",
            candidate_type="change-history",
            stage="change_model",
            objective=(
                "Understand how recent changes have modified the implementation surfaces "
                "most relevant to your role."
            ),
            implementation_refs=refs[:8],
            evidence_refs=evidence_refs,
            prerequisites=[
                ownership_candidate.candidate_id if ownership_candidate
                else role_surface.candidate_id
            ],
            role_relevance=0.95,
            prerequisite_value=0.9,
            evidence_strength=0.9,
            workflow_value=0.8,
            actionability=0.9,
            verification_strength=0.85,
            help_available=0.3,
            risk="low",
            company_scoped=True,
            concrete_action=(
                "Open at least two referenced commits and inspect their actual diffs. "
                "Trace the changed code in the current source, identify any tests or verification "
                "changes visible in those diffs, and note when the event evidence does not expose "
                "enough detail to determine test impact."
            ),
            verification_method=(
                "Explain the intent of two changes, map each change to the current implementation "
                "surface, and identify the verification evidence visible in each diff. Mark test "
                "impact unknown when the commit diff does not establish it."
            ),
            history_strength=0.8,
            metadata={
                "commit_examples": [
                    {
                        "sha": item["commit_sha"],
                        "message": item["message"],
                        "author_name": item.get("author_name"),
                        "created_at": item.get("created_at"),
                        "file_paths": item.get("file_paths", []),
                    }
                    for item in examples
                ],
                "selection_reason": (
                    "At least two tenant-scoped GitHub push commits touch the active indexed "
                    "role surface; commit messages and paths are used as navigation evidence, "
                    "not as proof of runtime behavior or test coverage."
                ),
            },
        )

    def _ownership_candidate(
        self,
        role: str,
        company_id: str,
        ownership: List[Dict[str, Any]],
        surfaces: List[ImplementationSurface],
        role_surface: Optional[RampCandidate],
    ) -> Optional[RampCandidate]:
        """Create a maintainer-discovery outcome from active-snapshot contributor signals."""
        by_path = {surface.path: surface for surface in surfaces}
        role_paths = set(role_surface.implementation_refs) if role_surface else set()
        relevant = [
            item for item in ownership
            if item.get("file_path") in by_path
            and item.get("ref")
            and item.get("person_name")
            and (not role_paths or item.get("file_path") in role_paths)
            and self._safe_confidence(item.get("confidence")) >= 0.5
        ]
        if not relevant:
            return None
        relevant.sort(
            key=lambda item: (
                -by_path[str(item["file_path"])].importance,
                str(item.get("file_path")),
                str(item.get("person_name")),
            )
        )
        relevant = relevant[:8]
        refs = sorted({str(item["file_path"]) for item in relevant})
        evidence_refs = sorted({str(item["ref"]) for item in relevant})
        contributors = [
            {
                "person_name": str(item["person_name"]),
                "file_path": str(item["file_path"]),
                "confidence": self._safe_confidence(item.get("confidence")),
            }
            for item in relevant
        ]
        return RampCandidate(
            candidate_id=f"change-model:contributors:{company_id}:{role}",
            candidate_type="change-practice",
            stage="change_model",
            objective=(
                "Learn how contribution is distributed across the role-relevant code, "
                "and validate who currently maintains the important boundaries."
            ),
            implementation_refs=refs[:8],
            evidence_refs=evidence_refs,
            prerequisites=[role_surface.candidate_id] if role_surface else [],
            role_relevance=0.9 if role_surface else 0.65,
            prerequisite_value=0.9,
            evidence_strength=0.85,
            workflow_value=0.65,
            actionability=0.9,
            verification_strength=0.9,
            help_available=0.25,
            risk="low",
            company_scoped=True,
            concrete_action=(
                "Review the indexed contributor signals beside the referenced files and recent Git history. "
                "Treat each person as a historical contributor, not an assigned owner. Ask the team or "
                "maintainer to confirm the current owner and the expected review path for this area."
            ),
            verification_method=(
                "Produce a short map from each referenced boundary to its latest indexed contributor, "
                "then record which current maintainer/reviewer confirmed the ownership and review path. "
                "If nobody confirms it, leave current ownership unknown."
            ),
            metadata={
                "contributors": contributors,
                "selection_reason": (
                    "Uses active-repository-snapshot OWNS edges as historical contributor signals; "
                    "does not claim current ownership."
                ),
            },
        )

    def _contribution_candidates(
        self,
        role: str,
        company_id: str,
        issues: List[Dict[str, Any]],
        surfaces: List[ImplementationSurface],
        prerequisite: str = "",
    ) -> List[RampCandidate]:
        """Create narrowly gated contribution leads from explicit issue evidence."""
        by_path = {surface.path: surface for surface in surfaces}
        path_counts: Dict[str, int] = {}
        for surface in surfaces:
            path_counts[surface.path] = path_counts.get(surface.path, 0) + 1
        result: List[RampCandidate] = []
        role_tokens = self._role_tokens(role)
        for issue in issues:
            repository_id = str(issue.get("repository_id") or "")
            paths = [
                path for path in issue.get("file_paths", [])
                if path in by_path
                and by_path[path].repository_id == repository_id
                and path_counts.get(path) == 1
            ]
            if not paths:
                continue
            refs = [str(issue["ref"]), *paths]
            role_relevant = any(
                self._contains_role_token(path, role_tokens) for path in paths
            )
            candidate = RampCandidate(
                candidate_id=f"contribution:{issue['repository_id']}:{issue['number']}",
                candidate_type="contribution-lead",
                stage="contribution",
                objective=f"Evaluate GitHub issue #{issue['number']}: {issue['title']}",
                implementation_refs=paths,
                evidence_refs=refs,
                prerequisites=[prerequisite] if prerequisite else [],
                role_relevance=1.0 if role_relevant else 0.65,
                prerequisite_value=0.7,
                # A webhook snapshot is a useful lead, but only a successful
                # live GitHub check establishes current open/unassigned status.
                evidence_strength=1.0 if issue.get("live_status") == "verified" else 0.8,
                workflow_value=0.75,
                actionability=0.9,
                verification_strength=0.85,
                help_available=0.9,
                risk="low",
                company_scoped=True,
                concrete_action=(
                    f"Review the issue and its acceptance checks, then inspect {', '.join(paths)}. "
                    "Confirm the issue is still open and unassigned on GitHub before proposing a change. "
                    "Agree on scope with the maintainer before editing code."
                ),
                verification_method=(
                    "For each issue acceptance check, identify the relevant test or observable behavior. "
                    "Do not mark the issue complete until the maintainer-approved checks pass."
                ),
                contribution_candidate=True,
                history_strength=0.0,
                metadata={
                    "issue": issue,
                    "selection_reason": (
                        (
                            "Live-verified as an open, unassigned GitHub issue "
                            if issue.get("live_status") == "verified"
                            else "Grounded in an unverified tenant-scoped GitHub issue snapshot; "
                            "current status and assignment must be rechecked. "
                        )
                        + "The issue is labeled good-first-issue/help-wanted, has multiple acceptance "
                        "checks, and references paths matching indexed files."
                    ),
                },
            )
            if self.engine.contribution_eligible(candidate):
                result.append(candidate)
        return result

    @staticmethod
    def _safe_confidence(value: Any) -> float:
        """Normalize untrusted persisted confidence values to a bounded score."""
        try:
            return max(0.0, min(1.0, float(value)))
        except (TypeError, ValueError):
            return 0.0

    @staticmethod
    def _with_prerequisite(candidate: RampCandidate, prerequisite: str) -> RampCandidate:
        """Return a candidate with one explicit prerequisite when available."""
        if not prerequisite:
            return candidate
        return RampCandidate(**{**candidate.__dict__, "prerequisites": [prerequisite]})

    def _serialize(
        self,
        candidate: RampCandidate,
        role: str,
        company_id: str,
        order: int,
        surfaces_by_path: Dict[str, ImplementationSurface],
        evidence_by_ref: Dict[str, Evidence],
    ) -> Dict[str, Any]:
        """Serialize candidates with source paths and repository identity intact."""
        step_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"ramp-v2:{company_id}:{role}:{candidate.candidate_id}"))
        def source_url(
            file_path: str,
            revision: Optional[str] = None,
            line: Optional[int] = None,
        ) -> Optional[str]:
            surface = surfaces_by_path.get(file_path)
            if not surface:
                return None
            repository = surface.metadata.get("repository_full_name")
            ref = revision or surface.metadata.get("repository_default_branch") or "HEAD"
            if not repository:
                return None
            encoded_path = "/".join(quote(part, safe="") for part in file_path.split("/"))
            url = f"https://github.com/{repository}/blob/{quote(str(ref), safe='/')}/{encoded_path}"
            return f"{url}#L{line}" if isinstance(line, int) and line > 0 else url

        evidence = []
        for ref in candidate.evidence_refs:
            item = evidence_by_ref.get(ref)
            if item and item.kind == "contribution_issue":
                issue = item.metadata
                evidence.append({
                    "kind": "direct",
                    "source": "github_issue",
                    "label": issue.get("title"),
                    "detail": (
                        "Live-checked against GitHub. Recheck before starting."
                        if issue.get("live_status") == "verified"
                        else "GitHub could not be reached. This is an older snapshot; verify status and assignment manually."
                    ),
                    "live_status": issue.get("live_status", "unverified"),
                    "live_verified_at": issue.get("live_verified_at"),
                    "record_id": str(issue.get("number") or ""),
                    "issue_url": issue.get("url"),
                    "issue_number": issue.get("number"),
                    "repository_full_name": issue.get("repository_full_name"),
                    "repository_default_branch": issue.get("default_branch"),
                    "acceptance_checks": issue.get("acceptance_checks", []),
                })
                continue
            if item and item.kind == "github_commit":
                commit = item.metadata
                repository = str(commit.get("repository_full_name") or "")
                sha = str(commit.get("commit_sha") or "")
                evidence.append({
                    "kind": "direct",
                    "source": "github_commit",
                    "label": str(commit.get("message") or "GitHub commit"),
                    "detail": (
                        "Tenant-scoped push event linked to files in the active indexed snapshot. "
                        "Inspect the commit diff before drawing conclusions about behavior or tests."
                    ),
                    "record_id": sha,
                    "file_path": ", ".join(commit.get("file_paths", [])),
                    "contributor_name": commit.get("author_name"),
                    "commit_url": (
                        f"https://github.com/{repository}/commit/{sha}"
                        if repository and sha else None
                    ),
                })
                continue
            if item and item.kind == "ownership_signal":
                signal = item.metadata
                evidence.append({
                    "kind": "direct",
                    "source": "code_ownership",
                    "label": f"Latest indexed contributor: {signal.get('person_name')}",
                    "detail": (
                        f"Historical contribution signal for {signal.get('file_path')}. "
                        "This does not establish current ownership or maintainer availability."
                    ),
                    "record_id": str(signal.get("edge_id") or ""),
                    "file_path": signal.get("file_path"),
                    "contributor_name": signal.get("person_name"),
                })
                continue
            if item and item.kind == "implementation_relation":
                source_path = str(item.metadata.get("source_ref") or "")
                target_path = str(item.metadata.get("target_ref") or "")
                source_surface = surfaces_by_path.get(source_path)
                target_surface = surfaces_by_path.get(target_path)
                evidence.append({
                    "kind": item.strength,
                    "source": item.source,
                    "label": item.detail,
                    "detail": item.detail,
                    "record_id": ref.removeprefix("edge:"),
                    "relation_type": item.metadata.get("relation_type"),
                    "confidence": item.metadata.get("confidence"),
                    "file_path": source_path or None,
                    "related_file_path": target_path or None,
                    "provenance": item.metadata.get("provenance"),
                    "source_url": (
                        source_url(
                            source_path,
                            item.metadata.get("provenance", {}).get("source_revision"),
                            item.metadata.get("provenance", {}).get("line"),
                        )
                        if source_path else None
                    ),
                    "related_source_url": (
                        source_url(
                            target_path,
                            item.metadata.get("provenance", {}).get("source_revision"),
                            item.metadata.get("provenance", {}).get("call_line"),
                        )
                        if target_path else None
                    ),
                    "repository_full_name": (source_surface.metadata.get("repository_full_name") if source_surface else None),
                    "repository_default_branch": (source_surface.metadata.get("repository_default_branch") if source_surface else None),
                })
                continue
            surface = surfaces_by_path.get(ref)
            if surface:
                evidence.append({
                    "kind": "direct",
                    "source": "codebase_files",
                    "label": ref,
                    "detail": "Company-scoped indexed implementation surface.",
                    "file_path": ref,
                    "module_path": surface.module_path,
                    "record_id": surface.ref,
                    "repository_full_name": surface.metadata.get("repository_full_name"),
                    "repository_default_branch": surface.metadata.get("repository_default_branch"),
                })
        implementation_surfaces = [
            surfaces_by_path[path] for path in candidate.implementation_refs if path in surfaces_by_path
        ]
        repository_names = {
            str(surface.metadata.get("repository_full_name"))
            for surface in implementation_surfaces
            if surface.metadata.get("repository_full_name")
        }
        repository_name = next(iter(repository_names)) if len(repository_names) == 1 else None
        repository_branches = {
            str(surface.metadata.get("repository_default_branch"))
            for surface in implementation_surfaces
            if surface.metadata.get("repository_default_branch")
        }
        repository_branch = next(iter(repository_branches)) if len(repository_branches) == 1 else "HEAD"

        return {
            "id": step_id,
            "order": order,
            "title": self._title(candidate),
            "why": candidate.objective,
            "understand": candidate.objective,
            "do": candidate.concrete_action,
            "done_when": candidate.verification_method,
            "risk_tier": candidate.risk,
            "owners": [],
            "target": {
                "type": candidate.candidate_type,
                "path": candidate.candidate_id,
                "repo": repository_name,
                "default_branch": repository_branch,
                "files": [
                    {
                        "path": ref,
                        "type": "file",
                        "repository_id": surfaces_by_path[ref].repository_id,
                        "github_url": source_url(ref),
                    }
                    for ref in candidate.implementation_refs
                ],
            },
            "summary": {"what": candidate.objective, "how": candidate.concrete_action, "where": ", ".join(candidate.implementation_refs)},
            "resources": [
                {
                    "type": "file",
                    "path": ref,
                    "url": source_url(ref),
                }
                for ref in candidate.implementation_refs
            ],
            "checklist": [
                {"id": "inspect", "label": "Inspect the referenced implementation surfaces", "done": False},
                {"id": "trace", "label": "Verify the relevant boundary or workflow in source", "done": False},
                {"id": "unknowns", "label": "Record unsupported assumptions as unknown", "done": False},
                {"id": "explain", "label": "Explain the outcome without relying on path names alone", "done": False},
            ],
            "evidence": evidence,
            "learning": self._learning_contract(candidate),
            "machine": {
                "candidate_id": candidate.candidate_id,
                "candidate_type": candidate.candidate_type,
                "stage": candidate.stage,
                "score": candidate.score,
                "score_breakdown": candidate.score_breakdown,
                "prerequisites": candidate.prerequisites,
                "eligible": self.engine.eligible(candidate),
                "contribution_candidate": candidate.contribution_candidate,
                "selection_reason": candidate.metadata.get("selection_reason", "Selected from the evidence-backed Ramp candidate graph."),
                "evidence_refs": candidate.evidence_refs,
                "contribution_issue": candidate.metadata.get("issue") if candidate.contribution_candidate else None,
                "commit_examples": candidate.metadata.get("commit_examples", []),
            },
            "overrides": {"title": False, "why": False, "owners": False, "risk_tier": False, "order": False},
        }

    @staticmethod
    def _learning_contract(candidate: RampCandidate) -> Dict[str, Any]:
        """Preserve the user-facing learning semantics independently of presentation fields."""
        why_now = {
            "orient": (
                "Start here: a minimal system map gives the engineer context before narrowing "
                "the investigation to role-specific code."
            ),
            "role_surface": (
                "With the system map established, narrow the investigation to candidate role-relevant "
                "surfaces and verify their responsibilities in source."
            ),
            "workflow": (
                "Qualified behavioral relationship evidence identifies this bounded path; trace it "
                "before making assumptions about role responsibility."
            ),
            "change_model": (
                "After identifying relevant code, inspect its actual change history or contributor "
                "signals to understand what still needs team confirmation."
            ),
            "contribution": (
                "Use the preceding codebase investigation to evaluate this bounded issue before "
                "agreeing on implementation scope with a maintainer."
            ),
        }.get(candidate.stage, "This outcome was selected from the available company-scoped evidence.")

        context = {
            "orientation": (
                "Map the indexed repositories, modules, and implementation files. Directory names "
                "and structural relationships are navigation clues, not proof of runtime responsibility."
            ),
            "role-surface": (
                "Role relevance is provisional when based on path or module vocabulary. Confirm the "
                "actual responsibility by reading current source and checking available history."
            ),
            "workflow-learning": (
                "The path is based on qualified behavioral relationship evidence. Verify each boundary "
                "in current source; do not treat imports or file proximity as runtime behavior."
            ),
            "change-history": (
                "Commit messages and changed paths identify diffs to inspect. They do not establish "
                "runtime behavior, test coverage, review policy, or why a change was made."
            ),
            "change-practice": (
                "Contributor records are historical signals only. They do not establish current "
                "ownership, maintainer availability, or the review path."
            ),
            "contribution-lead": (
                "This is an issue lead grounded in company-scoped GitHub issue evidence and indexed "
                "implementation paths. Re-check live status and agree on scope before editing."
            ),
        }.get(candidate.candidate_type, (
            "Validate the candidate outcome against the linked company evidence and current source. "
            "Keep unsupported responsibilities and assumptions explicitly unknown."
        ))

        if candidate.candidate_type == "workflow-learning":
            confidence_label = (
                "direct"
                if candidate.evidence_strength >= 1.0
                else "derived"
                if candidate.evidence_strength >= 0.8
                else "lower-confidence"
            )
            context = (
                f"{context} Relationship evidence confidence: {confidence_label}. "
                "This confidence describes the evidence record, not runtime execution "
                "or end-to-end behavior; verify each boundary in current source."
            )
            route_signal = next(
                (
                    signal for signal in candidate.metadata.get("signals", [])
                    if signal.get("label") == "ROUTE_HANDLER_OPERATION"
                ),
                None,
            )
            provenance = route_signal.get("provenance", {}) if route_signal else {}
            limitations = provenance.get("limitations", [])
            if isinstance(limitations, list) and limitations:
                context = (
                    f"{context} Extractor limitations: "
                    + "; ".join(str(item) for item in limitations if item)
                    + "."
                )

        return {
            "outcome": candidate.objective,
            "why_now": why_now,
            "context": context,
            "help": {
                "status": "unknown",
                "message": (
                    "No current maintainer or review contact is confirmed by this evidence. "
                    "Ask the team to identify the appropriate person before making changes."
                ),
            },
            "next_transition": None,
        }

    @staticmethod
    def _title(candidate: RampCandidate) -> str:
        """Generate a user-facing title from the candidate outcome, not a directory name."""
        if candidate.candidate_type == "contribution-lead":
            issue = candidate.metadata.get("issue") or {}
            number = issue.get("number", "")
            title = str(issue.get("title") or "Review a newcomer-friendly issue")
            return f"Review issue #{number}: {title}".strip(": ")
        if candidate.candidate_type == "workflow-learning":
            learning_title = next(
                (
                    str(signal.get("learning_title") or "").strip()
                    for signal in candidate.metadata.get("signals", [])
                    if signal.get("learning_title")
                ),
                "",
            )
            if learning_title:
                return learning_title
            workflow_name = str(candidate.metadata.get("workflow_name") or "").strip()
            if workflow_name:
                return f"Trace the observed {workflow_name}"
        if candidate.candidate_type == "change-practice":
            return "Identify contributors and confirm maintainers"
        if candidate.candidate_type == "change-history":
            return "Study recent changes in your role's code"
        return {
            "orientation": "Map the engineering system",
            "role-surface": "Find your role's implementation surface",
            "workflow-learning": "Trace the observed implementation path",
        }.get(candidate.candidate_type, "Understand a key engineering outcome")

    @staticmethod
    def _normalize_role(role: str) -> str:
        """Normalize role labels for stable candidate IDs and persistence."""
        return (role or "software-engineer").strip().lower().replace(" ", "-")

    @staticmethod
    def _contains_role_token(value: str, role_tokens: List[str]) -> bool:
        """Match role vocabulary as path/name tokens, never arbitrary substrings."""
        parts = set(re.findall(r"[a-z0-9]+", (value or "").lower()))
        return any(
            token in parts
            or token + "s" in parts
            or (token.endswith("y") and token[:-1] + "ies" in parts)
            for token in role_tokens
        )

    @staticmethod
    def _role_tokens(role: str) -> List[str]:
        """Return role discovery tokens without assigning generic roles a backend bias."""
        normalized = (role or "").lower().replace("_", "-")
        frontend = ["frontend", "components", "app", "ui"]
        backend = ["api", "handler", "service", "repository", "worker", "ingest", "engine"]
        if "fullstack" in normalized or "full-stack" in normalized:
            return frontend + backend
        if "frontend" in normalized:
            return frontend
        if any(token in normalized for token in ("data", "machine-learning", "ml-engineer", "ai-engineer")):
            return ["data", "pipeline", "worker", "nlp", "analytics", "model", "inference", "training"]
        if "backend" in normalized:
            return backend
        return []
