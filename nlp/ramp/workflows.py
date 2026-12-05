"""Evidence-derived workflow candidate discovery for Ramp."""

from __future__ import annotations

import re
from collections import defaultdict
from typing import Dict, List, Sequence, Tuple

from .models import Evidence, ImplementationSurface, WorkflowCandidate


class WorkflowDiscoverer:
    """Discover behavioral candidates from observed implementation relationships.

    Workflow names are labels assigned after a connected evidence cluster is found;
    they are never used as a lookup taxonomy. Path vocabulary is only a weak tie-breaker.
    """

    _RELATION_STRENGTH = {"direct": 1.0, "derived": 0.8, "inferred": 0.4, "missing": 0.0}
    _MAX_PATH_FILES = 8
    _MAX_CANDIDATES_PER_COMPONENT = 8
    # Bound intermediate exploration as well as final output. A dense component
    # can have exponentially many simple paths even when only a few are returned.
    _MAX_PATH_EXPLORATIONS = 2048
    _MAX_PATHS_PER_COMPONENT = 64

    def discover(
        self,
        surfaces: Sequence[ImplementationSurface],
        evidence: Sequence[Evidence],
        role: str,
    ) -> List[WorkflowCandidate]:
        """Return only workflow candidates supported by connected implementation evidence."""
        by_path = {surface.path: surface for surface in surfaces}
        relations = [
            item for item in evidence
            if item.kind == "implementation_relation"
            and self._is_qualified_behavioral_relation(item)
            and item.metadata.get("source_ref") in by_path
            and item.metadata.get("target_ref") in by_path
        ]
        if not relations:
            return []

        directed_adjacency: Dict[str, List[Tuple[str, Evidence]]] = defaultdict(list)
        adjacency: Dict[str, List[Tuple[str, Evidence]]] = defaultdict(list)
        for relation in relations:
            source = str(relation.metadata["source_ref"])
            target = str(relation.metadata["target_ref"])
            directed_adjacency[source].append((target, relation))
            adjacency[source].append((target, relation))
            adjacency[target].append((source, relation))

        components = self._components(adjacency)
        role_tokens = self._role_tokens(role)
        result: List[WorkflowCandidate] = []

        for component in components:
            result.extend(
                self._discover_component_paths(
                    component, directed_adjacency, by_path, role_tokens, relations
                )
            )

        return self._deduplicate(result)

    def _discover_component_paths(
        self,
        component: Sequence[str],
        adjacency: Dict[str, List[Tuple[str, Evidence]]],
        by_path: Dict[str, ImplementationSurface],
        role_tokens: Sequence[str],
        relations: Sequence[Evidence],
    ) -> List[WorkflowCandidate]:
        """Return bounded directed paths from one weakly connected component."""
        component_set = set(component)
        incoming = {path: 0 for path in component}
        for source in component:
            for target, _ in adjacency.get(source, []):
                if target in component_set:
                    incoming[target] += 1

        starts = sorted(
            (path for path in component if adjacency.get(path) and incoming[path] == 0),
            key=lambda path: (-by_path[path].importance, path),
        )
        if not starts:
            starts = sorted(
                (path for path in component if adjacency.get(path)),
                key=lambda path: (-by_path[path].importance, path),
            )

        paths: List[Tuple[List[str], List[Evidence]]] = []
        expansion_budget = [self._MAX_PATH_EXPLORATIONS]
        for start in starts:
            remaining_paths = self._MAX_PATHS_PER_COMPONENT - len(paths)
            if expansion_budget[0] <= 0 or remaining_paths <= 0:
                break
            paths.extend(
                self._bounded_paths(
                    start, adjacency, component_set, by_path,
                    expansion_budget=expansion_budget,
                    max_paths=remaining_paths,
                )
            )

        candidates = [
            self._path_candidate(path, path_relations, by_path, role_tokens)
            for path, path_relations in paths
            if len(path) >= 2 and self._behaviorally_connected(path_relations)
        ]
        candidates.sort(
            key=lambda candidate: (
                -candidate.role_relevance,
                -max(by_path[path].importance for path in candidate.implementation_refs),
                -len(candidate.implementation_refs),
                tuple(candidate.implementation_refs),
            )
        )
        unique_candidates: List[WorkflowCandidate] = []
        seen_signatures = set()
        for candidate in candidates:
            signature = tuple(candidate.implementation_refs)
            if signature in seen_signatures:
                continue
            seen_signatures.add(signature)
            unique_candidates.append(candidate)
        return unique_candidates[: self._MAX_CANDIDATES_PER_COMPONENT]

    def _bounded_paths(
        self,
        start: str,
        adjacency: Dict[str, List[Tuple[str, Evidence]]],
        component: set[str],
        by_path: Dict[str, ImplementationSurface],
        *,
        expansion_budget: List[int] | None = None,
        max_paths: int | None = None,
    ) -> List[Tuple[List[str], List[Evidence]]]:
        """Enumerate deterministic simple paths within shared work and output budgets."""
        paths: List[Tuple[List[str], List[Evidence]]] = []
        budget = expansion_budget if expansion_budget is not None else [self._MAX_PATH_EXPLORATIONS]
        path_limit = max_paths if max_paths is not None else self._MAX_PATHS_PER_COMPONENT

        def visit(current_path: List[str], current_relations: List[Evidence]) -> None:
            if len(paths) >= path_limit:
                return
            if budget[0] <= 0:
                if len(current_path) >= 2:
                    paths.append((current_path, current_relations))
                return
            neighbor_map = {
                (target, relation.ref): (target, relation)
                for target, relation in adjacency.get(current_path[-1], [])
                if target in component and target not in current_path
            }
            neighbors = list(neighbor_map.values())
            neighbors.sort(key=lambda item: (-by_path[item[0]].importance, item[0], item[1].ref))
            if len(current_path) >= self._MAX_PATH_FILES or not neighbors:
                if len(current_path) >= 2:
                    paths.append((current_path, current_relations))
                return
            for target, relation in neighbors:
                if budget[0] <= 0 or len(paths) >= path_limit:
                    if len(current_path) >= 2:
                        paths.append((current_path, current_relations))
                    return
                budget[0] -= 1
                visit(current_path + [target], current_relations + [relation])

        visit([start], [])
        return paths

    def _path_candidate(
        self,
        path: List[str],
        path_relations: List[Evidence],
        by_path: Dict[str, ImplementationSurface],
        role_tokens: Sequence[str],
    ) -> WorkflowCandidate:
        """Build a candidate whose evidence is exactly the selected path."""
        path_surfaces = [by_path[item] for item in path]
        # A path is only as strong as its weakest required relationship.
        # A direct edge must not upgrade a path containing derived evidence.
        relation_strength = min(
            (self._RELATION_STRENGTH.get(item.strength, 0.0) for item in path_relations),
            default=0.0,
        )
        role_relevant = any(
            self._contains_any(surface.path, role_tokens)
            or self._contains_any(surface.module_path or "", role_tokens)
            for surface in path_surfaces
        )
        relation_count = len(path_relations)
        confidence = "direct" if relation_strength >= 1.0 else "derived" if relation_strength >= 0.8 else "inferred"
        label = self._label(path_surfaces, path_relations)
        route_operation = next(
            (item for item in path_relations
             if str(item.metadata.get("relation_type") or "").upper() == "ROUTE_HANDLER_OPERATION"),
            None,
        )
        learning = self._route_operation_learning(route_operation) if route_operation else None
        candidate_id = self._candidate_id(path_surfaces, path_relations)
        return WorkflowCandidate(
            candidate_id=f"workflow:{candidate_id}",
            name=label,
            stage="workflow",
            implementation_refs=path,
            evidence_refs=[item.ref for item in path_relations] + path,
            signals=[
                {
                    "label": item.metadata.get("relation_type", "implementation relation"),
                    "kind": item.strength,
                    "source": item.source,
                    "from": item.metadata.get("source_ref"),
                    "to": item.metadata.get("target_ref"),
                    "detail": item.detail,
                    "provenance": dict(item.metadata.get("provenance") or {}),
                    "learning_title": learning["title"] if learning and item is route_operation else None,
                }
                for item in path_relations
            ],
            confidence=confidence,
            role_relevance=1.0 if role_relevant else 0.65,
            prerequisite_value=min(1.0, 0.65 + min(relation_count, 5) * 0.07),
            workflow_value=min(1.0, 0.65 + min(relation_count, 7) * 0.05),
            actionability=0.9,
            verification_strength=min(1.0, 0.55 + relation_strength * 0.35),
            # A file's last author is not a confirmed onboarding contact.
            help_available=0.0,
            history_strength=0.0,
            risk="review",
            objective=learning["objective"] if learning else (
                f"Trace the observed {label} across the referenced implementation surfaces, "
                "separating verified relationships from unknown control or data flow."
            ),
            action=learning["action"] if learning else (
                "Start from the first referenced surface and follow only the observed implementation "
                "relationships. Verify each boundary in source and mark any missing link as unknown."
            ),
            verification=learning["verification"] if learning else (
                "The workflow is complete when the engineer can explain this bounded path using the referenced "
                "source and identify exactly where KMS evidence ends."
            ),
            prerequisites=[],
            contribution_candidate=False,
            selection_reason=(
                "Selected as a bounded directed implementation path; every referenced relationship is preserved "
                "as company-scoped evidence."
            ),
        )

    @staticmethod
    def _route_operation_learning(relation: Evidence) -> Dict[str, str]:
        """Turn a bounded route/handler/call observation into a concrete lesson."""
        detail = str(relation.detail or "").strip()
        provenance = relation.metadata.get("provenance")
        if not isinstance(provenance, dict):
            return {}
        source_file = str(provenance.get("source_file") or "").strip()
        call_file = str(provenance.get("call_source_file") or "").strip()
        source_line = provenance.get("line")
        call_line = provenance.get("call_line")
        if (
            not source_file or not call_file
            or not isinstance(source_line, int) or source_line < 1
            or not isinstance(call_line, int) or call_line < 1
            or source_file != str(relation.metadata.get("source_ref") or "")
            or call_file != str(relation.metadata.get("target_ref") or "")
            or not detail
        ):
            return {}
        match = re.match(
            r"^(?P<method>GET|POST|PUT|PATCH|DELETE|OPTIONS|HEAD) "
            r"(?P<route>\S+) is registered to (?P<handler>[^,]+), "
            r"which directly calls (?P<operation>.+)$",
            detail,
        )
        title = (
            f"Trace {match.group('method')} {match.group('route')} to {match.group('operation')}"
            if match else "Trace the observed route-to-operation boundary"
        )
        return {
            "title": title,
            "objective": (
                f"Explain the source-observed boundary: {detail}. "
                "Distinguish the extracted route registration and direct call site from behavior "
                "that has not been established."
            ),
            "action": (
                f"Inspect {source_file}:{source_line} to verify the route registration, then "
                f"{call_file}:{call_line} to verify the handler's direct call site. "
                "Compare both locations at the indexed revision and record any mismatch; do not "
                "infer that the call executes for every request or that downstream work completes."
            ),
            "verification": (
                f"Explain the observed route-to-handler-to-call chain from {source_file}:{source_line} "
                f"and {call_file}:{call_line}. Identify the exact direct call, then explicitly state "
                "that runtime dispatch, conditional execution, and downstream behavior remain unverified."
            ),
        }

    @staticmethod
    def _components(adjacency: Dict[str, List[Tuple[str, Evidence]]]) -> List[List[str]]:
        """Return deterministic connected components of the observed relation graph."""
        components: List[List[str]] = []
        seen = set()
        for start in sorted(adjacency):
            if start in seen:
                continue
            stack = [start]
            component = []
            while stack:
                current = stack.pop()
                if current in seen:
                    continue
                seen.add(current)
                component.append(current)
                stack.extend(neighbor for neighbor, _ in adjacency.get(current, []))
            components.append(sorted(component))
        return components

    _BEHAVIORAL_RELATION_TYPES = {
        "CALLS", "INVOKES", "ROUTE_HANDLES", "HANDLER_INVOKES",
        "ROUTE_HANDLER_OPERATION",
    }

    @staticmethod
    def _has_call_site_provenance(item: Evidence) -> bool:
        metadata = item.metadata if isinstance(item.metadata, dict) else {}
        provenance = metadata.get("provenance")
        if not isinstance(provenance, dict):
            return False
        call_line = provenance.get("call_line")
        return (
            provenance.get("call_source_file") == metadata.get("target_ref")
            and isinstance(call_line, int)
            and call_line >= 1
            and provenance.get("call_observation") == "direct"
        )

    @classmethod
    def _is_qualified_behavioral_relation(cls, item: Evidence) -> bool:
        """Accept explicitly typed behavioral observations with source provenance.

        Structural edges such as IMPORTS, OWNS, and PART_OF are excluded before
        graph traversal. Confidence or a relation label alone is not proof.
        """
        metadata = item.metadata if isinstance(item.metadata, dict) else {}
        relation_type = str(metadata.get("relation_type") or "").upper()
        provenance = metadata.get("provenance")
        if relation_type not in cls._BEHAVIORAL_RELATION_TYPES:
            return False
        if item.strength not in {"direct", "derived"} or not isinstance(provenance, dict):
            return False
        if not item.repository_id or provenance.get("repository_id") != item.repository_id:
            return False
        source_ref = metadata.get("source_ref")
        target_ref = metadata.get("target_ref")
        required = (
            "repository_id", "source_revision", "extractor_id", "extractor_version",
            "source_file", "line", "observation",
        )
        if any(provenance.get(key) in (None, "") for key in required):
            return False
        if provenance.get("source_file") != source_ref:
            return False
        if not isinstance(source_ref, str) or not source_ref or not isinstance(target_ref, str) or not target_ref:
            return False
        if not re.fullmatch(r"[0-9a-f]{40}", str(provenance.get("source_revision") or "").lower()):
            return False
        try:
            if int(provenance["line"]) < 1:
                return False
        except (TypeError, ValueError):
            return False
        if provenance.get("observation") not in {"direct", "derived"}:
            return False
        return True

    @classmethod
    def _behaviorally_connected(cls, relations: Sequence[Evidence]) -> bool:
        """Require a qualified behavioral edge; structural links never qualify."""
        return any(cls._is_qualified_behavioral_relation(item) for item in relations)

    @staticmethod
    def _label(
        surfaces: Sequence[ImplementationSurface],
        relations: Sequence[Evidence],
    ) -> str:
        """Name only the implementation boundary explicitly represented by evidence."""
        relation_types = {
            str(item.metadata.get("relation_type") or "").upper()
            for item in relations
        }
        route_operation = next(
            (
                item for item in relations
                if str(item.metadata.get("relation_type") or "").upper()
                == "ROUTE_HANDLER_OPERATION"
            ),
            None,
        )
        if route_operation and WorkflowDiscoverer._has_call_site_provenance(route_operation):
            return "route-to-handler operation path"
        if "ROUTE_HANDLER_OPERATION" in relation_types:
            return "route-to-handler path"
        if "HANDLER_INVOKES" in relation_types:
            return "handler-to-operation path"
        if "ROUTE_HANDLES" in relation_types:
            return "route-to-handler path"
        if "INVOKES" in relation_types:
            return "invocation path"
        if "CALLS" in relation_types:
            return "call path"

        modules = [surface.module_path for surface in surfaces if surface.module_path]
        if modules:
            common = modules[0].split("/")[0]
            if common:
                return f"{common} implementation flow"
        return "connected implementation flow"

    @staticmethod
    def _candidate_id(
        surfaces: Sequence[ImplementationSurface], relations: Sequence[Evidence]
    ) -> str:
        """Create a stable content-derived identity for a workflow component."""
        relation_ids = sorted(str(item.ref) for item in relations)
        surface_ids = sorted(surface.path for surface in surfaces)
        import hashlib
        payload = "|".join(surface_ids + relation_ids)
        return hashlib.sha1(payload.encode("utf-8")).hexdigest()[:16]

    @staticmethod
    def _deduplicate(candidates: Sequence[WorkflowCandidate]) -> List[WorkflowCandidate]:
        """Remove exact and near-identical candidates deterministically."""
        result: List[WorkflowCandidate] = []
        seen = set()
        for candidate in sorted(candidates, key=lambda item: item.candidate_id):
            signature = tuple(sorted(candidate.implementation_refs))
            if signature in seen:
                continue
            seen.add(signature)
            result.append(candidate)
        return result

    @staticmethod
    def _contains_any(value: str, tokens: Sequence[str]) -> bool:
        parts = set(re.findall(r"[a-z0-9]+", (value or "").lower()))
        return any(
            token in parts
            or token + "s" in parts
            or (token.endswith("y") and token[:-1] + "ies" in parts)
            for token in tokens
        )

    @staticmethod
    def _role_tokens(role: str) -> Sequence[str]:
        normalized = (role or "").lower().replace("_", "-")
        frontend = ("frontend", "components", "app", "ui")
        backend = ("api", "handler", "service", "repository", "worker", "ingest", "engine")
        if "fullstack" in normalized or "full-stack" in normalized:
            return frontend + backend
        if "frontend" in normalized:
            return frontend
        if any(token in normalized for token in ("data", "machine-learning", "ml-engineer", "ai-engineer")):
            return ("data", "pipeline", "worker", "nlp", "analytics", "model", "inference", "training")
        if "backend" in normalized:
            return backend
        return ()
