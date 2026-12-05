import uuid
from unittest.mock import Mock

import pytest

from ramp.candidates import RampCandidateEngine
from ramp.evidence import RampEvidenceRetrievalError
from ramp.generator_v2 import RampPlanner
from ramp.models import Evidence, ImplementationSurface, RampCandidate
from ramp.workflows import WorkflowDiscoverer


class Query:
    """Minimal Supabase query double for Ramp planner tests."""

    def __init__(self, data):
        self.data = list(data)
        self.filters = []

    def select(self, *_args, **_kwargs):
        return self

    def eq(self, *_args, **_kwargs):
        self.filters.append(("eq", _args[0], _args[1]))
        return self

    def in_(self, field, values):
        self.filters.append(("in", field, values))
        return self

    def limit(self, *_args, **_kwargs):
        return self

    def order(self, *_args, **_kwargs):
        return self

    def range(self, start, end):
        self.range_bounds = (start, end)
        return self

    def execute(self):
        data = self.data
        for operation, field, expected in self.filters:
            if operation == "eq":
                data = [row for row in data if row.get(field) == expected]
            else:
                data = [row for row in data if row.get(field) in expected]
        if hasattr(self, "range_bounds"):
            start, end = self.range_bounds
            data = data[start:end + 1]
        return type("Response", (), {"data": data})()


def surface(path, importance=0.5, author="alice"):
    return ImplementationSurface(
        ref=path,
        path=path,
        repository_id="repo-1",
        module_path="/".join(path.split("/")[:-1]),
        language="Go",
        importance=importance,
        last_author=author,
    )


def assert_whole_plan_contract(plan):
    """Check persisted steps form a complete, traceable user-facing progression."""
    steps = plan["steps"]
    assert steps
    for index, step in enumerate(steps):
        learning = step["learning"]
        assert learning["outcome"].strip()
        assert learning["why_now"].strip()
        assert learning["context"].strip()
        assert learning["help"]["status"] in {"known", "unknown"}
        assert step["do"].strip()
        assert step["done_when"].strip()
        assert step["evidence"]
        assert step["target"]["files"]
        transition = learning["next_transition"]
        if index + 1 < len(steps):
            following = steps[index + 1]
            assert transition["kind"] == "next_outcome"
            assert transition["title"] == following["title"]
            assert transition["outcome"] == following["learning"]["outcome"]
            assert transition["relationship"] in {"unlocks", "evidence_based_sequence"}
            assert transition["reason"].strip()
        else:
            assert transition["kind"] == "plan_end"
            assert transition["message"].strip()


def relation(source, target, relation_type="CALLS", strength="derived"):
    """Build explicit implementation evidence for workflow discovery tests."""
    return Evidence(
        ref=f"edge:{source}:{target}",
        source="edges",
        repository_id="repo-1",
        kind="implementation_relation",
        strength=strength,
        detail=f"{source} --{relation_type}--> {target}",
        metadata={
            "source_ref": source,
            "target_ref": target,
            "relation_type": relation_type,
            "confidence": 0.8 if strength == "derived" else 1.0,
            "provenance": {
                "repository_id": "repo-1",
                "source_revision": "a" * 40,
                "extractor_id": "kms.go.gin.behavioral",
                "extractor_version": "1",
                "source_file": source,
                "line": 1,
                "observation": strength,
            },
        },
    )


def test_workflow_discovery_requires_explicit_relationship_evidence():
    discoverer = WorkflowDiscoverer()
    surfaces = [surface("api/github/webhook.go"), surface("repository/redis_stream.go")]
    assert discoverer.discover(surfaces, [], "backend-engineer") == []


def test_workflow_is_derived_from_connected_implementation_evidence():
    discoverer = WorkflowDiscoverer()
    surfaces = [
        surface("api/github/webhook.go", 0.9),
        surface("api/github/service.go", 0.8),
        surface("repository/redis_stream.go", 0.7),
    ]
    evidence = [
        relation("api/github/webhook.go", "api/github/service.go"),
        relation("api/github/service.go", "repository/redis_stream.go"),
    ]
    workflows = discoverer.discover(surfaces, evidence, "backend-engineer")
    assert len(workflows) == 1
    workflow = workflows[0]
    assert workflow.confidence == "derived"
    assert all(signal["kind"] == "derived" for signal in workflow.signals)
    assert "api/github/webhook.go" in workflow.implementation_refs
    assert workflow.name == "call path"
    assert workflow.implementation_refs == [
            "api/github/webhook.go",
            "api/github/service.go",
            "repository/redis_stream.go",
        ]

def test_workflow_confidence_uses_weakest_relationship_in_path():
    discoverer = WorkflowDiscoverer()
    surfaces = [
        surface("api/entry.go"),
        surface("api/service.go"),
        surface("api/store.go"),
    ]
    evidence = [
        relation("api/entry.go", "api/service.go", strength="direct"),
        relation("api/service.go", "api/store.go", strength="derived"),
    ]

    workflows = discoverer.discover(surfaces, evidence, "backend-engineer")

    assert len(workflows) == 1
    assert workflows[0].implementation_refs == [
        "api/entry.go",
        "api/service.go",
        "api/store.go",
    ]
    assert workflows[0].confidence == "derived"
    assert workflows[0].verification_strength == pytest.approx(0.83)


def test_weak_relationships_do_not_create_workflow_candidates():
    discoverer = WorkflowDiscoverer()
    surfaces = [surface("api/a.go"), surface("api/b.go")]
    evidence = [relation("api/a.go", "api/b.go", strength="inferred")]
    assert discoverer.discover(surfaces, evidence, "backend-engineer") == []


def test_structural_import_edges_never_create_workflow_candidates():
    discoverer = WorkflowDiscoverer()
    surfaces = [surface("api/a.go"), surface("api/b.go")]
    evidence = [relation("api/a.go", "api/b.go", relation_type="IMPORTS", strength="direct")]
    assert discoverer.discover(surfaces, evidence, "backend-engineer") == []


def test_composed_route_operation_requires_matching_call_provenance():
    discoverer = WorkflowDiscoverer()
    surfaces = [surface("api/routes.go"), surface("api/handler.go")]
    malformed = relation(
        "api/routes.go",
        "api/handler.go",
        relation_type="ROUTE_HANDLER_OPERATION",
        strength="derived",
    )

    workflows = discoverer.discover(surfaces, [malformed], "backend-engineer")

    assert len(workflows) == 1
    assert workflows[0].name == "route-to-handler path"
    assert "api/handler.go" in workflows[0].implementation_refs
    assert "route-to-operation" not in workflows[0].objective


def test_behavioral_relation_without_provenance_is_rejected():
    discoverer = WorkflowDiscoverer()
    surfaces = [surface("api/a.go"), surface("api/b.go")]
    item = relation("api/a.go", "api/b.go", relation_type="CALLS", strength="direct")
    item.metadata.pop("provenance")
    assert discoverer.discover(surfaces, [item], "backend-engineer") == []


def test_structural_edges_are_removed_before_path_construction():
    discoverer = WorkflowDiscoverer()
    surfaces = [surface("api/a.go"), surface("api/b.go"), surface("api/c.go")]
    evidence = [
        relation("api/a.go", "api/b.go", relation_type="CALLS", strength="direct"),
        relation("api/b.go", "api/c.go", relation_type="IMPORTS", strength="direct"),
    ]
    workflows = discoverer.discover(surfaces, evidence, "backend-engineer")
    assert workflows
    assert all("edge:api/b.go:api/c.go" not in item.evidence_refs for item in workflows)
    assert all("api/c.go" not in item.implementation_refs for item in workflows)


def test_candidate_engine_respects_stage_prerequisites():
    planner = RampPlanner(Mock())
    surfaces = [
        surface("api/github/webhook.go", 0.9),
        surface("api/github/service.go", 0.8),
        surface("repository/redis_stream.go", 0.7),
    ]
    evidence = [
        relation("api/github/webhook.go", "api/github/service.go"),
        relation("api/github/service.go", "repository/redis_stream.go"),
    ]
    workflows = planner.workflows.discover(surfaces, evidence, "backend-engineer")
    candidates = [planner.engine.from_workflow(item) for item in workflows]
    assert candidates
    assert all(planner.engine.eligible(item) for item in candidates)


def test_planner_does_not_fabricate_workflow_without_relationship_evidence():
    files = [
        {
            "id": "f1", "repository_id": "r1", "file_path": "api/github/webhook.go",
            "module_path": "api/github", "language": "Go", "last_author": "alice",
            "last_commit_sha": "a1", "importance_score": 0.9, "metadata": {},
        },
        {
            "id": "f2", "repository_id": "r1", "file_path": "api/github/service.go",
            "module_path": "api/github", "language": "Go", "last_author": "bob",
            "last_commit_sha": "a2", "importance_score": 0.8, "metadata": {},
        },
    ]
    supabase = Mock()
    supabase.table.side_effect = lambda name: {
        "codebase_files": Query(files),
        "codebase_modules": Query([]),
        "repositories": Query([{"id": "r1", "company_id": "company-1"}]),
        "entities": Query([]),
        "edges": Query([]),
        "raw_data": Query([]),
        "events": Query([]),
        "ramp_plans": Query([]),
        "ramp_step_progress": Query([]),
    }[name]
    planner = RampPlanner(supabase)
    planner.store.save_plan = Mock()

    plan = planner.generate("backend-engineer", "company-1", "Test Engineer")

    assert plan["meta"]["source"] == "ramp_v2"
    stages = [step["machine"]["stage"] for step in plan["steps"]]
    assert stages == ["orient", "role_surface"]
    assert all(step["machine"]["candidate_type"] != "module" for step in plan["steps"])
    assert all(step["evidence"] for step in plan["steps"])
    assert all(step["machine"]["eligible"] for step in plan["steps"])
    transition = plan["steps"][0]["learning"]["next_transition"]
    assert transition["relationship"] == "unlocks"
    assert "system map" in transition["reason"].lower()
    assert_whole_plan_contract(plan)
    planner.store.save_plan.assert_called_once()


class ExistingPlanStore:
    def __init__(self, plan):
        self.active_plan = plan
        self.saved_plans = []

    def save_plan(self, plan):
        self.saved_plans.append(plan)
        self.active_plan = plan

    def get_active(self, *_args, **_kwargs):
        return self.active_plan


def planner_with_evidence(surfaces):
    planner = RampPlanner(Mock())
    planner.evidence.implementation_surfaces = Mock(return_value=surfaces)
    planner.evidence.module_records = Mock(return_value=[])
    planner.evidence.ownership = Mock(return_value=[])
    planner.evidence.github_history = Mock(return_value=[])
    planner.evidence.implementation_relationships = Mock(return_value=[])
    planner.evidence.contribution_issues = Mock(return_value=[])
    return planner


def existing_plan():
    return {
        "company_id": "company-1",
        "role": "backend-engineer",
        "steps": [{"id": "previous-valid-step"}],
        "is_active": True,
    }


def test_structural_only_relationships_keep_plan_orientational_and_provisional():
    planner = planner_with_evidence([
        surface("api/github/webhook.go", 0.9),
        surface("api/github/service.go", 0.8),
    ])
    planner.evidence.implementation_relationships = Mock(return_value=[
        relation(
            "api/github/webhook.go",
            "api/github/service.go",
            relation_type="IMPORTS",
            strength="direct",
        )
    ])
    planner.store.save_plan = Mock()

    plan = planner.generate("backend-engineer", "company-1")

    assert [step["machine"]["candidate_type"] for step in plan["steps"]] == [
        "orientation",
        "role-surface",
    ]
    assert all(
        step["machine"]["candidate_type"] != "workflow-learning"
        for step in plan["steps"]
    )
    role_step = plan["steps"][1]
    assert "provisional when based on path or module vocabulary" in role_step["learning"]["context"].lower()
    assert "confirm the actual responsibility" in role_step["learning"]["context"].lower()
    assert "provisional" in role_step["machine"]["selection_reason"].lower()
    assert all(
        item["source"] != "edges"
        for step in plan["steps"]
        for item in step["evidence"]
    )
    planner.store.save_plan.assert_called_once_with(plan)


def test_empty_required_evidence_aborts_and_preserves_existing_plan():
    previous = existing_plan()
    planner = planner_with_evidence([])
    planner.store = ExistingPlanStore(previous)

    with pytest.raises(ValueError, match="no eligible candidates"):
        planner.generate("backend-engineer", "company-1")

    assert planner.store.get_active("company-1", "backend-engineer") == previous
    assert planner.store.saved_plans == []


def test_required_evidence_failure_aborts_and_preserves_existing_plan():
    previous = existing_plan()
    planner = planner_with_evidence([])
    planner.evidence.implementation_surfaces.side_effect = RampEvidenceRetrievalError(
        "codebase_files", "list implementation surfaces", "RuntimeError"
    )
    planner.store = ExistingPlanStore(previous)

    with pytest.raises(RampEvidenceRetrievalError) as exc_info:
        planner.generate("backend-engineer", "company-1")
    assert exc_info.value.source == "codebase_files"

    assert planner.store.get_active("company-1", "backend-engineer") == previous
    assert planner.store.saved_plans == []


def test_optional_evidence_failures_are_logged_and_generation_continues(caplog):
    planner = planner_with_evidence([surface("api/server.go")])
    optional_sources = {
        "module_records": ("module_records", "codebase_modules", "list module records"),
        "ownership": ("ownership", "edges", "list ownership relationships"),
        "github_history": ("github_history", "events", "list tenant-scoped GitHub push history"),
        "implementation_relationships": ("implementation_relationships", "entities", "list file entities"),
        "contribution_issues": ("github_contribution_issues", "events", "list company GitHub issue events"),
    }
    for method, (source, table, operation) in optional_sources.items():
        getattr(planner.evidence, method).side_effect = RampEvidenceRetrievalError(
            table, operation, "RuntimeError"
        )
    planner.store.save_plan = Mock()

    with caplog.at_level("WARNING"):
        plan = planner.generate("backend-engineer", "company-1")

    assert plan["steps"]
    planner.store.save_plan.assert_called_once_with(plan)
    assert {record.ramp_evidence_source for record in caplog.records} == {
        source for source, _table, _operation in optional_sources.values()
    }


def test_no_eligible_candidates_never_replaces_existing_plan():
    previous = existing_plan()
    planner = planner_with_evidence([surface("api/server.go")])
    planner.engine.select = Mock(return_value=[])
    planner.store = ExistingPlanStore(previous)

    with pytest.raises(ValueError, match="no eligible candidates"):
        planner.generate("backend-engineer", "company-1")

    assert planner.store.get_active("company-1", "backend-engineer") == previous
    assert planner.store.saved_plans == []


def test_large_component_is_decomposed_into_bounded_paths():
    discoverer = WorkflowDiscoverer()
    paths = [
        ["api/entry.go", "api/validate.go", "api/service.go", "api/store.go", "api/queue.go", "api/worker.go", "api/result.go", "api/audit.go", "api/extra.go"],
        ["api/entry.go", "api/validate.go", "api/service.go", "api/store.go", "api/queue.go", "api/notify.go"],
    ]
    surfaces = [surface(path, importance=1.0 - index * 0.02) for index, path in enumerate(sorted({item for path in paths for item in path}))]
    evidence = [relation(source, target) for path in paths for source, target in zip(path, path[1:])]

    workflows = discoverer.discover(surfaces, evidence, "backend-engineer")

    assert len(workflows) == 2
    assert all(2 <= len(item.implementation_refs) <= discoverer._MAX_PATH_FILES for item in workflows)
    assert all("api/extra.go" not in item.implementation_refs for item in workflows)
    assert any("api/audit.go" in item.implementation_refs for item in workflows)
    assert any("api/notify.go" in item.implementation_refs for item in workflows)


def test_workflow_decomposition_is_deterministic_and_evidence_bounded():
    discoverer = WorkflowDiscoverer()
    surfaces = [surface("api/a.go"), surface("api/b.go"), surface("api/c.go")]
    evidence = [relation("api/a.go", "api/b.go"), relation("api/b.go", "api/c.go")]

    first = discoverer.discover(surfaces, evidence, "backend-engineer")
    second = discoverer.discover(list(reversed(surfaces)), list(reversed(evidence)), "backend-engineer")

    assert first == second
    known_paths = {item.path for item in surfaces}
    known_evidence = {item.ref for item in evidence}
    for workflow in first:
        assert set(workflow.implementation_refs) <= known_paths
        assert set(workflow.evidence_refs) <= known_paths | known_evidence
        assert all(signal["from"] in known_paths and signal["to"] in known_paths for signal in workflow.signals)


def test_cycles_hubs_and_isolated_files_remain_bounded():
    discoverer = WorkflowDiscoverer()
    surfaces = [
        surface("pkg/cycle_a.go"),
        surface("pkg/cycle_b.go"),
        surface("pkg/hub.go"),
        surface("pkg/leaf_a.go"),
        surface("pkg/leaf_b.go"),
        surface("pkg/isolated.go"),
    ]
    evidence = [
        relation("pkg/cycle_a.go", "pkg/cycle_b.go"),
        relation("pkg/cycle_b.go", "pkg/cycle_a.go"),
        relation("pkg/hub.go", "pkg/leaf_a.go"),
        relation("pkg/hub.go", "pkg/leaf_b.go"),
    ]

    workflows = discoverer.discover(surfaces, evidence, "backend-engineer")

    assert workflows
    assert all(len(item.implementation_refs) <= discoverer._MAX_PATH_FILES for item in workflows)
    assert all("pkg/isolated.go" not in item.implementation_refs for item in workflows)
    assert any(set(item.implementation_refs) == {"pkg/cycle_a.go", "pkg/cycle_b.go"} for item in workflows)
    assert len(workflows) <= discoverer._MAX_CANDIDATES_PER_COMPONENT * 2


def test_dense_cyclic_graph_path_exploration_is_bounded_and_deterministic():
    discoverer = WorkflowDiscoverer()
    surfaces = [
        surface(f"pkg/node_{index}.go", importance=1.0 - index * 0.01)
        for index in range(7)
    ]
    evidence = [
        relation(source.path, target.path)
        for source in surfaces
        for target in surfaces
        if source.path != target.path
    ]

    first = discoverer.discover(surfaces, evidence, "backend-engineer")
    second = discoverer.discover(list(reversed(surfaces)), list(reversed(evidence)), "backend-engineer")

    assert first == second
    assert len(first) <= discoverer._MAX_CANDIDATES_PER_COMPONENT
    assert all(len(item.implementation_refs) <= discoverer._MAX_PATH_FILES for item in first)


def test_workflow_help_score_does_not_treat_last_author_as_a_contact():
    discoverer = WorkflowDiscoverer()
    surfaces = [
        surface("api/entry.go", author="alice"),
        surface("api/service.go", author="bob"),
    ]
    workflows = discoverer.discover(
        surfaces,
        [relation("api/entry.go", "api/service.go")],
        "backend-engineer",
    )

    assert workflows
    assert workflows[0].help_available == 0.0


def test_decomposition_abstains_when_no_meaningful_path_exists():
    discoverer = WorkflowDiscoverer()
    surfaces = [surface("pkg/a.go"), surface("pkg/b.go")]
    evidence = [relation("pkg/a.go", "pkg/b.go", strength="inferred")]

    assert discoverer.discover(surfaces, evidence, "backend-engineer") == []

def test_serialization_preserves_repository_and_relationship_source_paths():
    planner = RampPlanner(Mock())
    source = ImplementationSurface(
        ref="source-id",
        path="api/handlers/github.go",
        repository_id="repo-1",
        module_path="api/handlers",
        language="Go",
        metadata={
            "repository_full_name": "acme/service",
            "repository_default_branch": "main",
        },
    )
    target = ImplementationSurface(
        ref="target-id",
        path="api/services/github.go",
        repository_id="repo-1",
        module_path="api/services",
        language="Go",
        metadata={
            "repository_full_name": "acme/service",
            "repository_default_branch": "main",
        },
    )
    edge = Evidence(
        ref="edge:relation-123",
        source="edges",
        kind="implementation_relation",
        strength="derived",
        repository_id="repo-1",
        detail="handler invokes service",
        metadata={
            "source_ref": source.path,
            "target_ref": target.path,
            "relation_type": "ROUTE_HANDLER_OPERATION",
        },
    )
    candidate = RampCandidate(
        candidate_id="workflow:test",
        candidate_type="workflow-learning",
        stage="workflow",
        objective="Trace the handler to service boundary.",
        implementation_refs=[source.path, target.path],
        evidence_refs=[edge.ref, source.path, target.path],
        prerequisites=[],
        role_relevance=1.0,
        prerequisite_value=0.8,
        evidence_strength=0.8,
        workflow_value=0.8,
        actionability=0.9,
        verification_strength=0.8,
        help_available=0.5,
        risk="review",
        company_scoped=True,
        concrete_action="Read the handler and service.",
        verification_method="Explain the observed call.",
    )

    step = planner._serialize(
        candidate,
        "backend-engineer",
        "company-1",
        1,
        {source.path: source, target.path: target},
        {edge.ref: edge},
    )

    assert step["target"]["repo"] == "acme/service"
    assert step["target"]["default_branch"] == "main"
    assert step["target"]["files"][0]["github_url"] == (
        "https://github.com/acme/service/blob/main/api/handlers/github.go"
    )
    relation_evidence = step["evidence"][0]
    assert relation_evidence["record_id"] == "relation-123"
    assert relation_evidence["file_path"] == source.path
    assert relation_evidence["related_file_path"] == target.path
    assert relation_evidence["repository_full_name"] == "acme/service"
    assert all(not item["record_id"].startswith("edge:") for item in step["evidence"])
    assert step["learning"]["outcome"] == candidate.objective
    assert step["learning"]["why_now"]
    assert "behavioral relationship" in step["learning"]["context"]
    assert step["learning"]["help"]["status"] == "unknown"
    assert step["learning"]["next_transition"] is None


def test_contribution_candidate_requires_bounded_issue_evidence_and_passes_hard_gates():
    planner = RampPlanner(Mock())
    indexed = surface("api/handlers/webhook.go", 0.9)
    issue = {
        "ref": "github-issue:delivery-42:42",
        "repository_id": "repo-1",
        "repository_full_name": "acme/service",
        "default_branch": "main",
        "number": 42,
        "title": "Add retry visibility",
        "url": "https://github.com/acme/service/issues/42",
        "acceptance_checks": ["Show retry state", "Add a regression test"],
        "file_paths": ["api/handlers/webhook.go"],
        "labels": ["good first issue"],
    }

    candidates = planner._contribution_candidates(
        "backend-engineer", "company-1", [issue], [indexed]
    )

    assert len(candidates) == 1
    candidate = candidates[0]
    assert candidate.contribution_candidate is True
    assert candidate.history_strength == 0.0  # No commit-history precedent is claimed.
    assert planner.engine.contribution_eligible(candidate)
    assert planner.engine.eligible(candidate)
    assert candidate.implementation_refs == ["api/handlers/webhook.go"]
    assert candidate.evidence_refs[0] == issue["ref"]


def test_contribution_candidate_rejects_ambiguous_or_foreign_repository_paths():
    planner = RampPlanner(Mock())
    issue = {
        "ref": "github-issue:delivery-42:42",
        "repository_id": "repo-1",
        "number": 42,
        "title": "Add retry visibility",
        "file_paths": ["api/handlers/webhook.go"],
    }
    own_surface = surface("api/handlers/webhook.go")
    foreign_surface = ImplementationSurface(
        ref="other-file",
        path="api/handlers/webhook.go",
        repository_id="repo-2",
        module_path="api/handlers",
        language="Go",
    )

    assert planner._contribution_candidates(
        "backend-engineer", "company-1", [issue], [own_surface, foreign_surface]
    ) == []


def test_contribution_candidate_rejects_paths_missing_from_index():
    planner = RampPlanner(Mock())
    issue = {
        "ref": "github-issue:delivery-42:42",
        "repository_id": "repo-1",
        "number": 42,
        "title": "Add retry visibility",
        "file_paths": ["api/handlers/not-indexed.go"],
    }

    assert planner._contribution_candidates(
        "backend-engineer", "company-1", [issue], [surface("api/handlers/webhook.go")]
    ) == []

def test_generated_plan_includes_issue_backed_contribution_after_orientation():
    planner = planner_with_evidence([
        ImplementationSurface(
            ref="file-1",
            path="api/handlers/webhook.go",
            repository_id="repo-1",
            module_path="api/handlers",
            language="Go",
            importance=0.9,
            metadata={
                "repository_full_name": "acme/service",
                "repository_default_branch": "main",
            },
        )
    ])
    issue = {
        "ref": "github-issue:delivery-42:42",
        "repository_id": "repo-1",
        "repository_full_name": "acme/service",
        "default_branch": "main",
        "number": 42,
        "title": "Add retry visibility",
        "url": "https://github.com/acme/service/issues/42",
        "labels": ["good first issue"],
        "acceptance_checks": ["Show retry state", "Add a regression test"],
        "file_paths": ["api/handlers/webhook.go"],
    }
    planner.evidence.contribution_issues = Mock(return_value=[issue])
    planner.store.save_plan = Mock()

    plan = planner.generate("backend-engineer", "company-1")

    types = [step["machine"]["candidate_type"] for step in plan["steps"]]
    assert types[:2] == ["orientation", "role-surface"]
    assert "contribution-lead" in types
    assert all(step["learning"]["outcome"] for step in plan["steps"])
    assert all(step["learning"]["why_now"] for step in plan["steps"])
    assert all(step["learning"]["context"] for step in plan["steps"])
    assert all(step["learning"]["help"]["status"] == "unknown" for step in plan["steps"])
    assert plan["steps"][0]["learning"]["next_transition"]["title"] == plan["steps"][1]["title"]
    assert plan["steps"][-1]["learning"]["next_transition"]["kind"] == "plan_end"
    contribution = next(
        step for step in plan["steps"]
        if step["machine"]["candidate_type"] == "contribution-lead"
    )
    issue_evidence = next(item for item in contribution["evidence"] if item["source"] == "github_issue")
    assert issue_evidence["issue_url"] == "https://github.com/acme/service/issues/42"
    assert issue_evidence["acceptance_checks"] == ["Show retry state", "Add a regression test"]
    assert contribution["target"]["repo"] == "acme/service"
    assert contribution["target"]["files"][0]["github_url"] == (
        "https://github.com/acme/service/blob/main/api/handlers/webhook.go"
    )
    assert_whole_plan_contract(plan)

def test_implementation_relationships_resolves_active_snapshot_before_inventory_query():
    source_id = "11111111-1111-4111-8111-111111111111"
    target_id = "22222222-2222-4222-8222-222222222222"
    snapshot_id = "33333333-3333-4333-8333-333333333333"
    revision = "a" * 40
    provenance = [
        {
            "repository_id": "repo-1",
            "source_revision": revision,
            "extractor_id": "kms.go.gin.behavioral",
            "extractor_version": "1",
            "source_file": "api/route.go",
            "line": 10,
            "observation": "derived",
            "limitations": [],
        },
        {
            "repository_id": "repo-1",
            "source_revision": revision,
            "extractor_id": "kms.go.gin.behavioral",
            "extractor_version": "1",
            "source_file": "internal/service.go",
            "line": 24,
            "observation": "direct",
            "limitations": [],
        },
    ]
    rows = {
        "repositories": [{
            "id": "repo-1",
            "full_name": "org/repo",
            "company_id": "company-1",
            "active_snapshot_id": snapshot_id,
            "baseline_status": "ready",
        }],
        "entities": [
            {"id": source_id, "company_id": "company-1", "type": "FILE", "metadata": {"file_path": "api/route.go"}},
            {"id": target_id, "company_id": "company-1", "type": "FILE", "metadata": {"file_path": "internal/service.go"}},
        ],
        "edges": [{
            "id": "edge-1",
            "source_id": source_id,
            "target_id": target_id,
            "type": "ROUTE_HANDLER_OPERATION",
            "confidence": 0.8,
            "company_id": "company-1",
            "snapshot_id": snapshot_id,
            "metadata": {
                "repository_id": "repo-1",
                "source_revision": revision,
                "extractor_id": "kms.go.gin.behavioral",
                "extractor_version": "1",
                "detail": "route invokes service",
                "provenance": provenance,
            },
        }],
        "codebase_files": [
            {"repository_id": "repo-1", "file_path": "api/route.go", "snapshot_id": snapshot_id},
            {"repository_id": "repo-1", "file_path": "internal/service.go", "snapshot_id": snapshot_id},
        ],
    }
    supabase = Mock()
    supabase.table.side_effect = lambda name: Query(rows.get(name, []))

    evidence = __import__("ramp.evidence", fromlist=["RampEvidenceStore"]).RampEvidenceStore(
        supabase
    ).implementation_relationships("company-1")

    assert len(evidence) == 1
    # This edge composes direct observations; confidence must not upgrade it to direct.
    assert evidence[0].strength == "derived"
    assert evidence[0].metadata["confidence"] == 0.8
    assert evidence[0].metadata["source_ref"] == "api/route.go"
    assert evidence[0].metadata["target_ref"] == "internal/service.go"
    assert evidence[0].repository_id == "repo-1"

@pytest.mark.parametrize(
    ("role", "expected", "forbidden"),
    [
        ("backend-engineer", {"api", "handler", "service"}, {"components", "ui"}),
        ("frontend-engineer", {"frontend", "components", "ui"}, {"api", "handler"}),
        ("fullstack-engineer", {"frontend", "components", "api", "handler"}, set()),
        ("full-stack-engineer", {"frontend", "components", "api", "handler"}, set()),
        ("data-ml-engineer", {"data", "pipeline", "model", "inference"}, {"components"}),
        ("software-engineer", set(), {"api", "handler", "service"}),
    ],
)
def test_role_discovery_tokens_do_not_default_generic_roles_to_backend(role, expected, forbidden):
    planner_tokens = set(RampPlanner._role_tokens(role))
    workflow_tokens = set(WorkflowDiscoverer._role_tokens(role))

    assert expected <= planner_tokens
    assert expected <= workflow_tokens
    assert not (forbidden & planner_tokens)
    assert not (forbidden & workflow_tokens)


def test_workflow_step_title_uses_observed_workflow_label():
    planner = RampPlanner(Mock())
    workflow = planner.workflows.discover(
        [surface("api/github/webhook.go"), surface("api/github/service.go")],
        [relation("api/github/webhook.go", "api/github/service.go")],
        "backend-engineer",
    )[0]

    candidate = planner.engine.from_workflow(workflow)

    assert candidate.metadata["workflow_name"] == workflow.name
    assert planner._title(candidate) == "Trace the observed call path"


@pytest.mark.parametrize(
    ("relation_type", "expected_label"),
    [
        ("ROUTE_HANDLER_OPERATION", "route-to-handler operation path"),
        ("HANDLER_INVOKES", "handler-to-operation path"),
        ("ROUTE_HANDLES", "route-to-handler path"),
        ("INVOKES", "invocation path"),
    ],
)
def test_workflow_label_uses_qualified_behavioral_boundary(relation_type, expected_label):
    planner = RampPlanner(Mock())
    observed = relation(
        "api/routes/orders.go",
        "api/handlers/orders.go",
        relation_type=relation_type,
    )
    if relation_type == "ROUTE_HANDLER_OPERATION":
        observed.metadata["provenance"].update({
            "call_source_file": "api/handlers/orders.go",
            "call_line": 24,
            "call_observation": "direct",
        })
    workflow = planner.workflows.discover(
        [surface("api/routes/orders.go"), surface("api/handlers/orders.go")],
        [observed],
        "backend-engineer",
    )[0]

    assert workflow.name == expected_label
    candidate = planner.engine.from_workflow(workflow)
    if relation_type == "ROUTE_HANDLER_OPERATION":
        # Complete call-site provenance enables the specific source-grounded lesson.
        assert planner._title(candidate).startswith("Trace ")
        assert candidate.objective.startswith("Explain the source-observed boundary:")
    else:
        assert planner._title(candidate) == f"Trace the observed {expected_label}"
        assert candidate.objective == (
            f"Trace the observed {expected_label} across the referenced implementation surfaces, "
            "separating verified relationships from unknown control or data flow."
        )

def test_route_operation_workflow_uses_source_detail_and_both_provenance_locations():
    planner = RampPlanner(Mock())
    observed = relation(
        "api/handlers/routes.go",
        "api/handlers/github.go",
        relation_type="ROUTE_HANDLER_OPERATION",
    )
    observed = Evidence(
        **{
            **observed.__dict__,
            "detail": (
                "POST /github is registered to GitHubHandler.HandleGitHubWebhook, "
                "which directly calls githubIngest.IngestGitHubEvent"
            ),
            "metadata": {
                **observed.metadata,
                "provenance": {
                    **observed.metadata["provenance"],
                    "source_file": "api/handlers/routes.go",
                    "line": 42,
                    "observation": "derived",
                    "call_source_file": "api/handlers/github.go",
                    "call_line": 87,
                    "call_observation": "direct",
                    "limitations": [
                        "regex-based Go/Gin source extraction; not a Go AST or call-graph analysis",
                        "does not resolve interface implementations or runtime dispatch",
                        "does not establish that conditional calls execute for every request",
                        "does not establish downstream behavior beyond the direct call site",
                    ],
                },
            },
        }
    )

    surfaces = [
        ImplementationSurface(
            **{
                **surface("api/handlers/routes.go").__dict__,
                "metadata": {
                    "repository_full_name": "org/repo",
                    "repository_default_branch": "main",
                },
            }
        ),
        ImplementationSurface(
            **{
                **surface("api/handlers/github.go").__dict__,
                "metadata": {
                    "repository_full_name": "org/repo",
                    "repository_default_branch": "main",
                },
            }
        ),
    ]
    workflow = planner.workflows.discover(
        surfaces,
        [observed],
        "software-engineer",
    )[0]
    candidate = planner.engine.from_workflow(workflow)
    learning = planner._learning_contract(candidate)

    assert planner._title(candidate) == (
        "Trace POST /github to githubIngest.IngestGitHubEvent"
    )
    assert "GitHubHandler.HandleGitHubWebhook" in learning["outcome"]
    assert "api/handlers/routes.go:42" in candidate.concrete_action
    assert "api/handlers/github.go:87" in candidate.concrete_action
    assert "api/handlers/routes.go:42" in candidate.verification_method
    assert "api/handlers/github.go:87" in candidate.verification_method
    assert "runtime dispatch" in candidate.verification_method
    assert "conditional execution" in candidate.verification_method
    assert "downstream behavior beyond the direct call site" in learning["context"]
    assert candidate.metadata["signals"][0]["provenance"]["call_line"] == 87

    serialized = planner._serialize(
        candidate,
        "software-engineer",
        "company-1",
        3,
        {item.path: item for item in surfaces},
        {observed.ref: observed},
    )
    assert serialized["title"] == "Trace POST /github to githubIngest.IngestGitHubEvent"
    assert serialized["understand"] == learning["outcome"]
    assert "api/handlers/routes.go:42" in serialized["do"]
    assert "api/handlers/github.go:87" in serialized["done_when"]
    assert "runtime dispatch" in serialized["learning"]["context"]
    assert serialized["evidence"][0]["detail"] == observed.detail
    assert serialized["evidence"][0]["provenance"]["source_revision"] == "a" * 40
    assert serialized["evidence"][0]["source_url"] == (
        f"https://github.com/org/repo/blob/{'a' * 40}/api/handlers/routes.go#L42"
    )
    assert serialized["evidence"][0]["related_source_url"] == (
        f"https://github.com/org/repo/blob/{'a' * 40}/api/handlers/github.go#L87"
    )


def test_generate_emits_source_grounded_route_learning_in_the_persisted_plan():
    planner = RampPlanner(Mock())
    surfaces = [
        ImplementationSurface(
            **{
                **surface("api/handlers/routes.go").__dict__,
                "metadata": {
                    "repository_full_name": "org/repo",
                    "repository_default_branch": "main",
                },
            }
        ),
        ImplementationSurface(
            **{
                **surface("api/handlers/github.go").__dict__,
                "metadata": {
                    "repository_full_name": "org/repo",
                    "repository_default_branch": "main",
                },
            }
        ),
    ]
    observed = relation(
        "api/handlers/routes.go",
        "api/handlers/github.go",
        relation_type="ROUTE_HANDLER_OPERATION",
    )
    observed = Evidence(
        **{
            **observed.__dict__,
            "detail": (
                "POST /github is registered to GitHubHandler.HandleGitHubWebhook, "
                "which directly calls githubIngest.IngestGitHubEvent"
            ),
            "metadata": {
                **observed.metadata,
                "provenance": {
                    **observed.metadata["provenance"],
                    "source_file": "api/handlers/routes.go",
                    "line": 42,
                    "observation": "derived",
                    "call_source_file": "api/handlers/github.go",
                    "call_line": 87,
                    "call_observation": "direct",
                    "limitations": ["regex extraction; runtime dispatch is not resolved"],
                },
            },
        }
    )
    planner.evidence.implementation_surfaces = Mock(return_value=surfaces)
    planner.evidence.module_records = Mock(return_value=[])
    planner.evidence.ownership = Mock(return_value=[])
    planner.evidence.github_history = Mock(return_value=[])
    planner.evidence.contribution_issues = Mock(return_value=[])
    planner.evidence.implementation_relationships = Mock(return_value=[observed])
    planner.store.save_plan = Mock()

    plan = planner.generate("software-engineer", "company-1")

    step = next(
        item for item in plan["steps"]
        if item["machine"]["candidate_type"] == "workflow-learning"
    )
    assert step["title"] == "Trace POST /github to githubIngest.IngestGitHubEvent"
    assert "GitHubHandler.HandleGitHubWebhook" in step["understand"]
    assert "api/handlers/routes.go:42" in step["do"]
    assert "api/handlers/github.go:87" in step["do"]
    assert "runtime dispatch is not resolved" in step["learning"]["context"]
    assert step["evidence"][0]["source_url"] == (
        f"https://github.com/org/repo/blob/{'a' * 40}/api/handlers/routes.go#L42"
    )
    assert step["evidence"][0]["related_source_url"] == (
        f"https://github.com/org/repo/blob/{'a' * 40}/api/handlers/github.go#L87"
    )
    planner.store.save_plan.assert_called_once_with(plan)


def test_route_operation_workflow_falls_back_when_provenance_is_incomplete():
    planner = RampPlanner(Mock())
    observed = relation(
        "api/routes.go",
        "api/handlers.go",
        relation_type="ROUTE_HANDLER_OPERATION",
    )
    observed = Evidence(
        **{
            **observed.__dict__,
            "detail": "POST /github is registered to Handler.Handle, which directly calls ingest.Run",
            "metadata": {
                **observed.metadata,
                "provenance": {
                    **observed.metadata["provenance"],
                    "source_file": "api/routes.go",
                    "line": 12,
                },
            },
        }
    )

    workflow = planner.workflows.discover(
        [surface("api/routes.go"), surface("api/handlers.go")],
        [observed],
        "software-engineer",
    )[0]
    candidate = planner.engine.from_workflow(workflow)

    assert workflow.name == "route-to-handler path"
    assert planner._title(candidate) == "Trace the observed route-to-handler path"
    assert candidate.objective.startswith("Trace the observed route-to-handler path")
    assert "api/routes.go:12" not in candidate.concrete_action


def test_ownership_signals_generate_maintainer_discovery_without_claiming_owners():
    planner = planner_with_evidence([
        surface("api/server.go", importance=0.9),
        surface("api/handler.go", importance=0.8),
    ])
    planner.evidence.ownership = Mock(return_value=[
        {
            "ref": "ownership:edge-1",
            "edge_id": "edge-1",
            "person_name": "alice",
            "file_path": "api/server.go",
            "repository_id": "repo-1",
            "snapshot_id": "snapshot-1",
            "confidence": 0.8,
        },
        {
            "ref": "ownership:edge-2",
            "edge_id": "edge-2",
            "person_name": "bob",
            "file_path": "api/handler.go",
            "repository_id": "repo-1",
            "snapshot_id": "snapshot-1",
            "confidence": 0.8,
        },
    ])
    planner.store.save_plan = Mock()

    plan = planner.generate("backend-engineer", "company-1")
    change_step = next(
        step for step in plan["steps"]
        if step["machine"]["candidate_type"] == "change-practice"
    )

    assert change_step["title"] == "Identify contributors and confirm maintainers"
    assert change_step["machine"]["stage"] == "change_model"
    assert change_step["owners"] == []
    assert {item["contributor_name"] for item in change_step["evidence"]} == {"alice", "bob"}
    assert all(
        "does not establish current ownership" in item["detail"]
        for item in change_step["evidence"]
    )
    assert change_step["do"]
    assert change_step["done_when"]


def test_ownership_candidate_rejects_missing_or_invalid_confidence():
    planner = RampPlanner(Mock())
    candidates = planner._ownership_candidate(
        "backend-engineer",
        "company-1",
        [
            {
                "ref": "ownership:bad",
                "person_name": "alice",
                "file_path": "api/server.go",
                "confidence": "not-a-number",
            },
            {
                "ref": "ownership:missing",
                "person_name": "bob",
                "file_path": "api/handler.go",
                "confidence": None,
            },
        ],
        [surface("api/server.go"), surface("api/handler.go")],
        None,
    )

    assert candidates is None

def test_ownership_evidence_resolves_only_active_snapshot_person_file_edges():
    from ramp.evidence import RampEvidenceStore

    company_id = "company-1"
    repository_id = "repo-1"
    repository_name = "acme/service"
    file_path = "api/server.go"
    file_entity_id = str(uuid.uuid5(
        uuid.NAMESPACE_URL,
        f"file:{company_id}:{repository_name}:{file_path}",
    ))
    tables = {
        "repositories": Query([{
            "id": repository_id,
            "company_id": company_id,
            "full_name": repository_name,
            "active_snapshot_id": "snapshot-current",
            "baseline_status": "ready",
        }]),
        "edges": Query([
            {
                "id": "edge-current",
                "company_id": company_id,
                "type": "OWNS",
                "source_id": "person-alice",
                "target_id": file_entity_id,
                "snapshot_id": "snapshot-current",
                "confidence": 0.8,
            },
            {
                "id": "edge-stale",
                "company_id": company_id,
                "type": "OWNS",
                "source_id": "person-bob",
                "target_id": file_entity_id,
                "snapshot_id": "snapshot-old",
                "confidence": 0.9,
            },
        ]),
        "codebase_files": Query([{
            "repository_id": repository_id,
            "file_path": file_path,
            "snapshot_id": "snapshot-current",
        }]),
        "entities": Query([
            {"id": "person-alice", "company_id": company_id, "type": "PERSON", "name": "alice", "metadata": {}},
            {"id": "person-bob", "company_id": company_id, "type": "PERSON", "name": "bob", "metadata": {}},
            {"id": file_entity_id, "company_id": company_id, "type": "FILE", "name": "server.go", "metadata": {}},
        ]),
    }
    database = Mock()
    database.table.side_effect = lambda name: tables[name]

    signals = RampEvidenceStore(database).ownership(company_id)

    assert signals == [{
        "ref": "ownership:edge-current",
        "edge_id": "edge-current",
        "person_name": "alice",
        "file_path": file_path,
        "repository_id": repository_id,
        "snapshot_id": "snapshot-current",
        "confidence": 0.8,
        "source_id": "person-alice",
        "target_id": file_entity_id,
    }]

def test_github_history_uses_company_scoped_push_commits_and_active_file_paths():
    from ramp.evidence import RampEvidenceStore

    company_id = "company-1"
    tables = {
        "repositories": Query([{
            "id": "repo-1",
            "company_id": company_id,
            "full_name": "acme/service",
            "active_snapshot_id": "snapshot-current",
            "baseline_status": "ready",
            "default_branch": "main",
        }]),
        "codebase_files": Query([
            {"repository_id": "repo-1", "file_path": "api/server.go", "snapshot_id": "snapshot-current"},
            {"repository_id": "repo-1", "file_path": "api/handler.go", "snapshot_id": "snapshot-current"},
            {"repository_id": "repo-1", "file_path": "deleted/old.go", "snapshot_id": "snapshot-old"},
        ]),
        "events": Query([{
            "delivery_id": "delivery-1",
            "company_id": company_id,
            "source": "github",
            "event_type": "push",
            "created_at": "2026-12-01T10:00:00Z",
            "payload": {
                "repo": "acme/service",
                "commits": [
                    {
                        "id": "a" * 40,
                        "message": "Add request validation",
                        "timestamp": "2026-12-01T09:00:00Z",
                        "author": {"name": "Alice"},
                        "modified": ["api/server.go"],
                        "added": [],
                        "removed": [],
                    },
                    {
                        "id": "b" * 40,
                        "message": "Refactor handler response",
                        "timestamp": "2026-11-30T09:00:00Z",
                        "author": {"username": "bob"},
                        "modified": ["api/handler.go", "deleted/old.go"],
                        "added": [],
                        "removed": [],
                    },
                    {
                        "id": "c" * 40,
                        "message": "Change deleted path",
                        "timestamp": "2026-11-29T09:00:00Z",
                        "author": {"name": "Carol"},
                        "modified": ["deleted/old.go"],
                        "added": [],
                        "removed": [],
                    },
                ],
            },
        }]),
    }
    database = Mock()
    database.table.side_effect = lambda name: tables[name]

    history = RampEvidenceStore(database).github_history(company_id)

    assert [item["commit_sha"] for item in history] == ["a" * 40, "b" * 40]
    assert history[0]["file_paths"] == ["api/server.go"]
    assert history[1]["file_paths"] == ["api/handler.go"]
    assert all(item["repository_id"] == "repo-1" for item in history)


def test_recent_role_surface_commits_generate_change_history_learning_step():
    planner = planner_with_evidence([
        surface("api/server.go", importance=0.9),
        surface("api/handler.go", importance=0.8),
    ])
    planner.evidence.github_history = Mock(return_value=[
        {
            "ref": "github-commit:delivery-1:" + "a" * 40,
            "repository_id": "repo-1",
            "repository_full_name": "acme/service",
            "commit_sha": "a" * 40,
            "message": "Add request validation",
            "author_name": "alice",
            "created_at": "2026-12-01T09:00:00Z",
            "file_paths": ["api/server.go"],
        },
        {
            "ref": "github-commit:delivery-2:" + "b" * 40,
            "repository_id": "repo-1",
            "repository_full_name": "acme/service",
            "commit_sha": "b" * 40,
            "message": "Refactor handler response",
            "author_name": "bob",
            "created_at": "2026-11-30T09:00:00Z",
            "file_paths": ["api/handler.go"],
        },
    ])
    planner.store.save_plan = Mock()

    plan = planner.generate("backend-engineer", "company-1")
    step = next(
        item for item in plan["steps"]
        if item["machine"]["candidate_type"] == "change-history"
    )

    assert step["title"] == "Study recent changes in your role's code"
    assert len(step["machine"]["commit_examples"]) == 2
    assert {item["record_id"] for item in step["evidence"]} == {"a" * 40, "b" * 40}
    assert all(item["commit_url"].startswith("https://github.com/acme/service/commit/") for item in step["evidence"])
    assert "test impact unknown" in step["done_when"]

def test_candidate_selection_caps_plan_and_drops_near_duplicate_workflows():
    engine = RampCandidateEngine()

    def candidate(candidate_id, candidate_type, stage, paths, relevance):
        return RampCandidate(
            candidate_id=candidate_id,
            candidate_type=candidate_type,
            stage=stage,
            objective="Understand an evidence-backed engineering outcome.",
            implementation_refs=paths,
            evidence_refs=[f"evidence:{path}" for path in paths],
            prerequisites=[],
            role_relevance=relevance,
            prerequisite_value=0.8,
            evidence_strength=0.9,
            workflow_value=0.8,
            actionability=0.9,
            verification_strength=0.9,
            help_available=0.5,
            risk="low",
            company_scoped=True,
            concrete_action="Inspect the referenced implementation and trace the bounded outcome.",
            verification_method="Explain the observed outcome and identify the evidence boundary.",
        )

    candidates = [
        candidate("workflow-a", "workflow-learning", "workflow", ["api/a.go", "api/b.go"], 1.0),
        candidate("workflow-a-prefix", "workflow-learning", "workflow", ["api/a.go", "api/b.go", "api/c.go"], 0.95),
        candidate("workflow-b", "workflow-learning", "workflow", ["worker/a.go", "worker/b.go"], 0.9),
        candidate("workflow-c", "workflow-learning", "workflow", ["store/a.go", "store/b.go"], 0.85),
        candidate("workflow-d", "workflow-learning", "workflow", ["queue/a.go", "queue/b.go"], 0.8),
        candidate("orientation", "orientation", "orient", ["README.md"], 0.1),
    ]

    selected = engine.select(candidates)

    assert selected[0].candidate_id == "orientation"
    selected_workflows = [
        item.candidate_id for item in selected
        if item.candidate_type == "workflow-learning"
    ]
    assert selected_workflows == ["workflow-a", "workflow-b", "workflow-c"]
    assert len(selected) <= engine.MAX_PLAN_STEPS

def test_role_surface_links_matching_change_history_and_requires_team_validation():
    planner = planner_with_evidence([
        surface("api/handlers/checkout.go", 0.95),
        surface("api/services/payment.go", 0.9),
        surface("web/components/checkout.tsx", 0.8),
    ])
    planner.evidence.github_history = Mock(return_value=[
        {
            "ref": "github-commit:delivery-1:" + "a" * 40,
            "repository_id": "repo-1",
            "repository_full_name": "acme/service",
            "commit_sha": "a" * 40,
            "message": "Validate checkout request",
            "author_name": "alice",
            "created_at": "2026-12-01T09:00:00Z",
            "file_paths": ["api/handlers/checkout.go"],
        },
    ])
    planner.store.save_plan = Mock()

    plan = planner.generate("backend-engineer", "company-1")
    step = next(
        item for item in plan["steps"]
        if item["machine"]["candidate_type"] == "role-surface"
    )

    assert "github-commit:delivery-1:" + "a" * 40 in step["machine"]["evidence_refs"]
    assert any(item["source"] == "github_commit" for item in step["evidence"])
    assert "commit diffs" in step["do"]
    assert "team's confirmation" in step["done_when"]
    assert "provisional" in step["machine"]["selection_reason"]


def test_synthetic_frontend_ramp_prioritizes_frontend_surfaces_over_backend_paths():
    planner = planner_with_evidence([
        surface("web/src/components/checkout.tsx", 0.95),
        surface("api/handlers/checkout.go", 0.9),
        surface("internal/payments/service.go", 0.8),
        surface("build/server.go", 0.7),
        surface("mapping/engine.go", 0.6),
    ])
    planner.store.save_plan = Mock()

    plan = planner.generate("frontend-engineer", "company-1")
    role_step = next(
        step for step in plan["steps"]
        if step["machine"]["candidate_type"] == "role-surface"
    )

    paths = {item["path"] for item in role_step["target"]["files"]}
    assert "web/src/components/checkout.tsx" in paths
    assert "api/handlers/checkout.go" not in paths
    assert "internal/payments/service.go" not in paths
    assert "build/server.go" not in paths
    assert "mapping/engine.go" not in paths
    assert_whole_plan_contract(plan)


def test_generation_excludes_paths_ambiguous_across_repositories():
    planner = planner_with_evidence([
        surface("api/server.go", importance=0.95),
        ImplementationSurface(
            ref="repo-2:api/server.go",
            path="api/server.go",
            repository_id="repo-2",
            module_path="api",
            language="Go",
            importance=0.9,
            last_author="bob",
            metadata={"repository_full_name": "org/other"},
        ),
        surface("docs/README.md", importance=0.5),
    ])
    planner.store.save_plan = Mock()

    plan = planner.generate("backend-engineer", "company-1")

    assert plan["meta"]["evidence"]["implementation_surfaces"] == 3
    assert plan["meta"]["evidence"]["ambiguous_surface_paths_excluded"] == 1
    assert all(
        file["path"] != "api/server.go"
        for step in plan["steps"]
        for file in step["target"]["files"]
    )
    assert all(
        evidence.get("file_path") != "api/server.go"
        for step in plan["steps"]
        for evidence in step["evidence"]
    )


def test_synthetic_fullstack_ramp_covers_client_and_server_surfaces():
    planner = planner_with_evidence([
        surface("web/src/components/checkout.tsx", 0.95),
        surface("api/handlers/checkout.go", 0.9),
        surface("internal/payments/service.go", 0.85),
        surface("docs/architecture.md", 0.7),
    ])
    planner.store.save_plan = Mock()

    plan = planner.generate("full-stack-engineer", "company-1")
    role_step = next(
        step for step in plan["steps"]
        if step["machine"]["candidate_type"] == "role-surface"
    )
    paths = {item["path"] for item in role_step["target"]["files"]}

    assert "web/src/components/checkout.tsx" in paths
    assert "api/handlers/checkout.go" in paths
    assert "internal/payments/service.go" in paths
    assert "docs/architecture.md" not in paths
    assert_whole_plan_contract(plan)


def test_synthetic_data_ml_ramp_prioritizes_model_and_pipeline_surfaces():
    planner = planner_with_evidence([
        surface("ml/models/ranker.py", 0.95),
        surface("data/pipeline/events.py", 0.9),
        surface("api/handlers/checkout.go", 0.85),
        surface("web/src/components/checkout.tsx", 0.8),
    ])
    planner.store.save_plan = Mock()

    plan = planner.generate("machine-learning-engineer", "company-1")
    role_step = next(
        step for step in plan["steps"]
        if step["machine"]["candidate_type"] == "role-surface"
    )
    paths = {item["path"] for item in role_step["target"]["files"]}

    assert "ml/models/ranker.py" in paths
    assert "data/pipeline/events.py" in paths
    assert "api/handlers/checkout.go" not in paths
    assert "web/src/components/checkout.tsx" not in paths
    assert_whole_plan_contract(plan)


def test_synthetic_generic_engineer_ramp_does_not_assume_backend_responsibility():
    planner = planner_with_evidence([
        surface("api/handlers/checkout.go", 0.95),
        surface("web/src/components/checkout.tsx", 0.9),
    ])
    planner.store.save_plan = Mock()

    plan = planner.generate("software-engineer", "company-1")

    role_steps = [
        step for step in plan["steps"]
        if step["machine"]["candidate_type"] == "role-surface"
    ]
    assert all(
        "api/handlers/checkout.go" not in {item["path"] for item in step["target"]["files"]}
        or "web/src/components/checkout.tsx" in {item["path"] for item in step["target"]["files"]}
        for step in role_steps
    )
    assert "backend" not in plan["steps"][0]["learning"]["context"].lower()
    assert_whole_plan_contract(plan)




def test_generic_role_workflow_rationale_does_not_require_role_surface():
    planner = planner_with_evidence([
        surface("core/entry.go", importance=0.9),
        surface("core/service.go", importance=0.8),
    ])
    planner.evidence.evidence_for_surface = Mock(
        side_effect=lambda item: Evidence(
            ref=item.path,
            source="codebase_files",
            kind="implementation_surface",
            strength="direct",
            detail=f"Indexed surface: {item.path}",
            repository_id=item.repository_id,
        )
    )
    planner.evidence.implementation_relationships = Mock(return_value=[
        relation("core/entry.go", "core/service.go", strength="derived")
    ])
    planner.store.save_plan = Mock()

    plan = planner.generate("software-engineer", "company-1")

    workflow = next(
        step for step in plan["steps"]
        if step["machine"]["candidate_type"] == "workflow-learning"
    )
    assert "role surface" not in workflow["learning"]["why_now"].lower()
    assert "qualified behavioral relationship evidence" in (
        workflow["learning"]["why_now"].lower()
    )
    orientation = next(
        step for step in plan["steps"]
        if step["machine"]["candidate_type"] == "orientation"
    )
    transition = orientation["learning"]["next_transition"]
    assert transition["title"] == workflow["title"]
    assert transition["relationship"] == "evidence_based_sequence"
    assert "not a demonstrated capability dependency" in transition["reason"]



def test_candidate_scoring_prefers_stronger_qualified_behavioral_evidence():
    discoverer = WorkflowDiscoverer()
    engine = RampCandidateEngine()
    surfaces = [
        surface("direct/entry.go"),
        surface("direct/service.go"),
        surface("derived/entry.go"),
        surface("derived/service.go"),
    ]
    evidence = [
        relation("direct/entry.go", "direct/service.go", strength="direct"),
        relation("derived/entry.go", "derived/service.go", strength="derived"),
    ]

    workflows = discoverer.discover(surfaces, evidence, "software-engineer")
    candidates = {
        item.implementation_refs[0].split("/")[0]: engine.from_workflow(item)
        for item in workflows
    }

    direct = candidates["direct"]
    derived = candidates["derived"]
    assert direct.evidence_strength == 1.0
    assert derived.evidence_strength == 0.8
    assert direct.score_breakdown["evidence_strength"] == 20.0
    assert derived.score_breakdown["evidence_strength"] == 16.0
    assert direct.score > derived.score


@pytest.mark.parametrize(
    ("strength", "expected_label"),
    [("direct", "direct"), ("derived", "derived")],
)
def test_serialized_workflow_context_discloses_relationship_confidence(strength, expected_label):
    planner = planner_with_evidence([
        surface("core/entry.go", importance=0.9),
        surface("core/service.go", importance=0.8),
    ])
    planner.evidence.implementation_relationships = Mock(return_value=[
        relation("core/entry.go", "core/service.go", strength=strength)
    ])
    planner.store.save_plan = Mock()

    plan = planner.generate("software-engineer", "company-1")
    workflow = next(
        step for step in plan["steps"]
        if step["machine"]["candidate_type"] == "workflow-learning"
    )

    context = workflow["learning"]["context"].lower()
    assert f"relationship evidence confidence: {expected_label}" in context
    assert "not runtime execution" in context
    assert "verify each boundary in current source" in context



@pytest.mark.parametrize(
    ("provenance_change", "reason"),
    [
        ({"source_file": "api/unrelated.go"}, "source endpoint mismatch"),
        ({"source_revision": "not-a-commit-sha"}, "malformed revision"),
    ],
)
def test_workflow_discovery_rejects_mismatched_or_unpinned_provenance(
    provenance_change, reason
):
    discoverer = WorkflowDiscoverer()
    surfaces = [surface("api/entry.go"), surface("api/service.go")]
    observed = relation("api/entry.go", "api/service.go")
    observed = Evidence(
        **{
            **observed.__dict__,
            "metadata": {
                **observed.metadata,
                "provenance": {
                    **observed.metadata["provenance"],
                    **provenance_change,
                },
            },
        }
    )

    assert discoverer.discover(surfaces, [observed], "software-engineer") == [], reason


def test_orientation_score_reflects_structural_evidence_not_behavior_or_help():
    planner = planner_with_evidence([surface("api/server.go", author="alice")])

    candidate = planner._orientation_candidate(
        "company-1",
        "backend-engineer",
        [surface("api/server.go", author="alice")],
        [],
        [],
    )

    assert candidate is not None
    assert candidate.evidence_strength == 0.55
    assert candidate.help_available == 0.0
    assert candidate.score_breakdown["evidence_strength"] == 11.0
    assert candidate.score_breakdown["help_available"] == 0.0



@pytest.mark.parametrize(
    ("live_status", "expected_strength", "expected_reason"),
    [
        ("verified", 1.0, "Live-verified as an open, unassigned"),
        ("unverified", 0.8, "unverified tenant-scoped GitHub issue snapshot"),
        (None, 0.8, "unverified tenant-scoped GitHub issue snapshot"),
    ],
)
def test_contribution_lead_confidence_discloses_live_status(
    live_status, expected_strength, expected_reason
):
    planner = RampPlanner(Mock())
    issue = {
        "ref": "github-issue:delivery-42:42",
        "repository_id": "repo-1",
        "number": 42,
        "title": "Add retry visibility",
        "file_paths": ["api/handlers/webhook.go"],
        "acceptance_checks": ["Show retry state", "Add a regression test"],
        "labels": ["good first issue"],
        "live_status": live_status,
    }

    candidate = planner._contribution_candidates(
        "backend-engineer",
        "company-1",
        [issue],
        [surface("api/handlers/webhook.go")],
    )[0]

    assert candidate.evidence_strength == expected_strength
    assert expected_reason in candidate.metadata["selection_reason"]
    assert planner.engine.contribution_eligible(candidate)
