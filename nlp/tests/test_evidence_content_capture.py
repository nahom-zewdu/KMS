from unittest.mock import Mock

from query_engine.core import QueryEngine
from query_engine.evidence import EvidenceCandidate


def _candidate():
    return EvidenceCandidate(
        company_id="company-1",
        evidence_type="code_chunk",
        source="source-code-chunks",
        record_id="chunk-1",
        content="def calculate_total(items):\n    return sum(items)\n",
        retriever="source_chunk_lexical",
        rank=1,
        repository_id="repo-1",
        snapshot_id="snapshot-1",
        source_revision="revision-1",
        file_path="billing/totals.py",
        content_hash="a" * 64,
        start_line=1,
        end_line=2,
        start_byte=0,
        end_byte=49,
    )


def test_evidence_content_is_excluded_from_default_outcome_observation():
    observed = []
    engine = QueryEngine(
        supabase=Mock(),
        redis=Mock(),
        outcome_observer=observed.append,
    )

    engine._observe_outcome(
        query_id="q-default",
        route="planned_query",
        outcome="answered",
        evidence_items=[_candidate()],
    )

    assert len(observed) == 1
    evidence = observed[0]["evidence"][0]
    assert evidence["file_path"] == "billing/totals.py"
    assert "content" not in evidence


def test_evidence_content_capture_requires_explicit_opt_in():
    observed = []
    engine = QueryEngine(
        supabase=Mock(),
        redis=Mock(),
        outcome_observer=observed.append,
        capture_evidence_content=True,
    )

    engine._observe_outcome(
        query_id="q-evaluation",
        route="planned_query",
        outcome="answered",
        evidence_items=[_candidate()],
    )

    assert observed[0]["evidence"][0]["content"] == (
        "def calculate_total(items):\n    return sum(items)\n"
    )
