"""Task-separated retrieval evaluation over the versioned mini repository fixture.

Uses the real symbol/chunk indexers and retrievers with an in-memory
PostgREST double. This measures deterministic retrieval behavior, not database
query planning, RLS, or production repository quality.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess

import pytest
from statistics import mean
from types import SimpleNamespace

from codebase.source_chunk_indexer import SourceChunkIndexer
from codebase.source_chunk_retriever import SourceChunkRetriever
from codebase.scip_indexer import ScipIndexRunner
from codebase.scip_occurrence_indexer import ScipOccurrenceIndexer
from codebase.source_chunker import SourceChunker
from codebase.symbol_indexer import CodeSymbolIndexer
from query_engine.code_lexical import CodeLexicalRetriever
from query_engine.core import QueryEngine
from evaluation.benchmark import load_benchmark
from evaluation.production_path_evaluator import evaluate_production_path, write_report

_FIXTURE_ROOT = Path(__file__).parent / "fixtures" / "retrieval"
_REPOSITORY_ROOT = _FIXTURE_ROOT / "mini_repo_v2"
_BENCHMARK_PATH = _FIXTURE_ROOT / "retrieval_tasks_v1.json"
_COMPANY_ID = "benchmark-company"
_REPOSITORY_ID = "benchmark-repository"
_SNAPSHOT_ID = "benchmark-snapshot-v1"
_SOURCE_REVISION = "benchmark-revision-v1"


class MemoryQuery:
    """Small PostgREST subset required by the production indexers/retrievers."""

    def __init__(self, database, table):
        self.database = database
        self.table_name = table
        self.filters = []
        self.orders = []
        self.not_ = _MemoryNotFilter(self)
        self.maximum = None
        self.upsert_rows = None
        self.insert_rows = None

    def select(self, _columns):
        return self

    def eq(self, column, value):
        self.filters.append(("eq", column, value))
        return self

    def ilike(self, column, pattern):
        self.filters.append(("ilike", column, pattern))
        return self

    def order(self, column, desc=False):
        self.orders.append((column, bool(desc)))
        return self

    def in_(self, column, values):
        self.filters.append(("in", column, set(values)))
        return self

    def insert(self, rows):
        self.insert_rows = rows if isinstance(rows, list) else [rows]
        self.database.write_attempts += 1
        return self

    def limit(self, maximum):
        self.maximum = maximum
        return self

    def upsert(self, rows, **_kwargs):
        self.upsert_rows = rows
        self.database.write_attempts += 1
        return self

    def execute(self):
        rows = self.database.rows.setdefault(self.table_name, [])
        if self.insert_rows is not None:
            rows.extend(dict(row) for row in self.insert_rows)
            return SimpleNamespace(data=self.insert_rows)
        if self.upsert_rows is not None:
            key_fields = (
                ("snapshot_id", "symbol_id")
                if self.table_name == "code_symbols"
                else (
                    ("snapshot_id", "occurrence_id")
                    if self.table_name == "code_symbol_occurrences"
                    else ("snapshot_id", "chunk_id")
                )
            )
            positions = {
                tuple(row.get(key) for key in key_fields): index
                for index, row in enumerate(rows)
            }
            for row in self.upsert_rows:
                key = tuple(row.get(field) for field in key_fields)
                if key in positions:
                    rows[positions[key]] = dict(row)
                else:
                    positions[key] = len(rows)
                    rows.append(dict(row))
            return SimpleNamespace(data=[])

        selected = list(rows)
        for operator, column, value in self.filters:
            if operator == "eq":
                selected = [row for row in selected if row.get(column) == value]
            elif operator == "not_is":
                selected = [row for row in selected if row.get(column) is not None]
            elif operator == "in":
                selected = [row for row in selected if row.get(column) in value]
            else:
                # Fixture terms are literal strings; this is not a SQL LIKE emulator.
                needle = value[1:-1].replace("\\\\", "\\")
                needle = needle.replace("\\%", "%").replace("\\_", "_")
                selected = [
                    row for row in selected
                    if needle.casefold() in str(row.get(column) or "").casefold()
                ]
        for column, descending in reversed(self.orders):
            # Preserve native column types (e.g. integer line/byte offsets).
            # Keep NULL values last.
            selected.sort(
                key=lambda row: (
                    row.get(column) is None,
                    row.get(column) if row.get(column) is not None else 0,
                ),
                reverse=descending,
            )
        if self.maximum is not None:
            selected = selected[:self.maximum]
        return SimpleNamespace(data=selected)


class _MemoryNotFilter:
    def __init__(self, query):
        self.query = query

    def is_(self, column, value):
        self.query.filters.append(("not_is", column, value))
        return self.query


class MemorySupabase:
    """One tenant and one active snapshot for the synthetic repository."""

    def __init__(self, repositories=None):
        self.rows = {
            "repositories": list(repositories) if repositories is not None else [{
                "id": _REPOSITORY_ID,
                "company_id": _COMPANY_ID,
                "full_name": "benchmark/catalog",
                "active_snapshot_id": _SNAPSHOT_ID,
            }],
            "code_symbols": [],
            "source_code_chunks": [],
            "code_symbol_occurrences": [],
            "codebase_files": [],
        }
        self.write_attempts = 0
        self.rpc_calls = 0

    def table(self, name):
        return MemoryQuery(self, name)

    def rpc(self, function_name, arguments):
        self.rpc_calls += 1

        class _RpcCall:
            def execute(_self):
                if function_name != "refresh_snapshot_occurrence_validation":
                    raise AssertionError(f"unexpected RPC: {function_name}")
                rows = [
                    row for row in self.rows["code_symbol_occurrences"]
                    if row.get("snapshot_id") == arguments["p_snapshot_id"]
                    and row.get("company_id") == arguments["p_company_id"]
                ]
                return SimpleNamespace(data=len(rows))

        return _RpcCall()


def _scope(candidate):
    assert candidate.company_id == _COMPANY_ID
    assert candidate.repository_id == _REPOSITORY_ID
    assert candidate.snapshot_id == _SNAPSHOT_ID
    assert candidate.source_revision == _SOURCE_REVISION


def _metrics(query_results, expected_key, cutoffs=(1, 5, 10)):
    evaluated = [item for item in query_results if item["relevant_count"] > 0]
    result = {
        "evaluated_queries": len(evaluated),
        "no_evidence_queries": len(query_results) - len(evaluated),
    }
    for cutoff in cutoffs:
        result[f"recall_at_{cutoff}"] = mean(
            item[f"recall_at_{cutoff}"] for item in evaluated
        ) if evaluated else 0.0
    result["mrr"] = mean(
        item["reciprocal_rank"] for item in evaluated
    ) if evaluated else 0.0
    return result


def _score_ranges(retriever, queries):
    results = []
    for query in queries:
        candidates = retriever.retrieve(
            company_id=_COMPANY_ID,
            repository_id=_REPOSITORY_ID,
            terms=query["terms"],
        )
        for candidate in candidates:
            _scope(candidate)
        expected = query["expected_ranges"]
        hit_ranks = []
        for label in expected:
            matching = [
                candidate.rank for candidate in candidates
                if candidate.file_path == label["file_path"]
                and candidate.start_line <= label["end_line"]
                and candidate.end_line >= label["start_line"]
            ]
            if matching:
                hit_ranks.append(min(matching))
        result = {
            "query_id": query["id"],
            "relevant_count": len(expected),
            "retrieved_relevant_ranks": sorted(hit_ranks),
            "ranking": [{
                "rank": candidate.rank,
                "file_path": candidate.file_path,
                "start_line": candidate.start_line,
                "end_line": candidate.end_line,
                "matched_terms": candidate.metadata["match_terms"],
            } for candidate in candidates],
            "reciprocal_rank": 1.0 / min(hit_ranks) if hit_ranks else 0.0,
        }
        for cutoff in (1, 5, 10):
            result[f"recall_at_{cutoff}"] = (
                sum(rank <= cutoff for rank in hit_ranks) / len(expected)
                if expected else 0.0
            )
        results.append(result)
    return {
        "metrics": _metrics(results, "expected_ranges"),
        "query_results": results,
    }


def _score_declarations(retriever, queries):
    results = []
    for query in queries:
        candidates = retriever.retrieve(
            company_id=_COMPANY_ID,
            repository_id=_REPOSITORY_ID,
            identifiers=query["terms"],
        )
        for candidate in candidates:
            _scope(candidate)
        expected_symbols = query["expected_symbols"]
        hit_ranks = []
        for symbol in expected_symbols:
            matching = [
                candidate.rank for candidate in candidates
                if candidate.metadata.get("name") == symbol
            ]
            if matching:
                hit_ranks.append(min(matching))
        result = {
            "query_id": query["id"],
            "expected_symbols": expected_symbols,
            "relevant_count": len(expected_symbols),
            "retrieved_relevant_ranks": sorted(hit_ranks),
            "ranking": [{
                "rank": candidate.rank,
                "name": candidate.metadata.get("name"),
                "qualified_name": candidate.metadata.get("qualified_name"),
                "file_path": candidate.file_path,
            } for candidate in candidates],
            "reciprocal_rank": 1.0 / min(hit_ranks) if hit_ranks else 0.0,
        }
        for cutoff in (1, 5, 10):
            result[f"recall_at_{cutoff}"] = (
                sum(rank <= cutoff for rank in hit_ranks) / len(expected_symbols)
                if expected_symbols else 0.0
            )
        results.append(result)
    return {
        "metrics": _metrics(results, "expected_symbols"),
        "query_results": results,
    }


def test_task_separated_retrieval_benchmark_reports_per_query_results():
    benchmark = json.loads(_BENCHMARK_PATH.read_text(encoding="utf-8"))
    database = MemorySupabase()
    source_files = [{
        "path": path.relative_to(_REPOSITORY_ROOT).as_posix(),
        "content": path.read_text(encoding="utf-8"),
    } for path in sorted(_REPOSITORY_ROOT.rglob("*.py"))]

    symbol_indexing = CodeSymbolIndexer(database).index_files(
        source_files,
        repository_id=_REPOSITORY_ID,
        snapshot_id=_SNAPSHOT_ID,
        company_id=_COMPANY_ID,
        source_revision=_SOURCE_REVISION,
    )
    chunk_indexing = SourceChunkIndexer(
        database,
        chunker=SourceChunker(
            max_source_bytes=1_000_000,
            max_chunk_bytes=1_200,
            max_lines=5,
            overlap_lines=1,
            chunker_version="task-benchmark-line-window-v1",
        ),
    ).index_files(
        source_files,
        repository_id=_REPOSITORY_ID,
        snapshot_id=_SNAPSHOT_ID,
        company_id=_COMPANY_ID,
        source_revision=_SOURCE_REVISION,
    )
    assert len(source_files) == benchmark["corpus"]["file_count"] == 9
    assert symbol_indexing["files_indexed"] == 9
    assert chunk_indexing["files_indexed"] == 9
    assert chunk_indexing["chunks_persisted"] > 9

    symbol_retriever = CodeLexicalRetriever(database, top_k=100)
    chunk_retriever = SourceChunkRetriever(database, max_results=100)
    queries = benchmark["queries"]
    declarations = [q for q in queries if q["task_type"] == "declaration_discovery"]
    call_sites = [q for q in queries if q["task_type"] == "call_site_context"]
    passages = [q for q in queries if q["task_type"] == "passage_retrieval"]
    no_evidence = [q for q in queries if q["task_type"] == "no_evidence"]

    declaration_result = _score_declarations(symbol_retriever, declarations)
    call_result = _score_ranges(chunk_retriever, call_sites)
    passage_result = _score_ranges(chunk_retriever, passages)

    empty_results = []
    for query in no_evidence:
        symbol_hits = symbol_retriever.retrieve(
            company_id=_COMPANY_ID,
            repository_id=_REPOSITORY_ID,
            identifiers=query["terms"],
        )
        chunk_hits = chunk_retriever.retrieve(
            company_id=_COMPANY_ID,
            repository_id=_REPOSITORY_ID,
            terms=query["terms"],
        )
        empty_results.append({
            "query_id": query["id"],
            "symbol_candidates": len(symbol_hits),
            "chunk_candidates": len(chunk_hits),
        })
    assert all(
        item["symbol_candidates"] == item["chunk_candidates"] == 0
        for item in empty_results
    ), empty_results

    report = {
        "corpus_files": len(source_files),
        "indexed_symbols": symbol_indexing["symbols_persisted"],
        "indexed_chunks": chunk_indexing["chunks_persisted"],
        "declaration_discovery": declaration_result,
        "call_site_context": call_result,
        "passage_retrieval": passage_result,
        "no_evidence": empty_results,
    }
    print(json.dumps(report, indent=2, sort_keys=True))

    assert declaration_result["metrics"]["evaluated_queries"] == 10
    assert call_result["metrics"]["evaluated_queries"] == 10
    assert passage_result["metrics"]["evaluated_queries"] == 10
    assert len(empty_results) == 3



def test_reviewed_krt05_cases_produce_offline_production_path_report(tmp_path):
    """Capture a baseline report; a passing test does not imply benchmark acceptance."""
    evaluation_root = Path(__file__).parent / "fixtures" / "evaluation"
    dataset = load_benchmark(evaluation_root / "krt05_seed_v1.json")
    repositories = [
        {
            "id": _REPOSITORY_ID,
            "company_id": _COMPANY_ID,
            "full_name": "benchmark/catalog",
            "active_snapshot_id": _SNAPSHOT_ID,
        },
        {
            "id": "repo-billing",
            "company_id": _COMPANY_ID,
            "full_name": "benchmark/billing",
            "active_snapshot_id": "benchmark-billing-snapshot-v1",
        },
    ]
    database = MemorySupabase(repositories=repositories)
    source_files = [{
        "path": path.relative_to(_REPOSITORY_ROOT).as_posix(),
        "content": path.read_text(encoding="utf-8"),
    } for path in sorted(_REPOSITORY_ROOT.rglob("*.py"))]

    CodeSymbolIndexer(database).index_files(
        source_files,
        repository_id=_REPOSITORY_ID,
        snapshot_id=_SNAPSHOT_ID,
        company_id=_COMPANY_ID,
        source_revision=_SOURCE_REVISION,
    )
    SourceChunkIndexer(
        database,
        chunker=SourceChunker(
            max_source_bytes=1_000_000,
            max_chunk_bytes=1_200,
            max_lines=5,
            overlap_lines=1,
            chunker_version="krt05-production-line-window-v1",
        ),
    ).index_files(
        source_files,
        repository_id=_REPOSITORY_ID,
        snapshot_id=_SNAPSHOT_ID,
        company_id=_COMPANY_ID,
        source_revision=_SOURCE_REVISION,
    )

    # Call-site evaluation requires actual SCIP definitions and references.
    # Build the index from the exact fixture source revision; never synthesize
    # semantic occurrence rows from Tree-sitter declarations.
    scip_python = shutil.which("scip-python")
    scip_cli = shutil.which("scip")
    if not scip_python or not scip_cli:
        pytest.skip("SCIP Python and scip CLI are required for call-site evaluation")
    scip_root = tmp_path / "krt05-scip-fixture"
    for item in source_files:
        target = scip_root / item["path"]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(item["content"], encoding="utf-8")
    scip_index = ScipIndexRunner(
        indexer_argv=(
            scip_python,
            "index",
            "{repository_root}",
            "--project-name=kms-krt05-fixture",
            "--project-version=1.0.0",
        ),
        indexer_name="scip-python",
        scip_cli_argv=(scip_cli,),
        timeout_seconds=180,
        max_index_bytes=32 * 1024 * 1024,
        max_json_bytes=64 * 1024 * 1024,
        position_encoding_override=3,
    ).run(
        repository_root=scip_root,
        source_revision=_SOURCE_REVISION,
    )
    ScipOccurrenceIndexer(database).persist(
        scip_index,
        repository_id=_REPOSITORY_ID,
        snapshot_id=_SNAPSHOT_ID,
        company_id=_COMPANY_ID,
        source_revision=_SOURCE_REVISION,
    )

    # Indexing writes are fixture setup, not query-time writes.
    database.write_attempts = 0
    database.rpc_calls = 0

    class OfflineRedis:
        def publish(self, _channel, _message):
            return None

        def get(self, _key):
            return None

        def setex(self, *_args):
            return None

    live_synthesis = os.getenv("KRT05_LIVE_SYNTHESIS") == "1"

    def deterministic_synthesizer(_question, evidence):
        first = evidence[0]
        return {
            "answer": f"Fixture evidence found in {first.file_path}.",
            "confidence": "high",
            "claims": [{
                "text": f"Fixture evidence is present in {first.file_path}.",
                "evidence_ids": [first.evidence_id],
            }],
        }

    if live_synthesis:
        from query_engine.synthesizer import reasoning_synthesize_grounded
        planned_synthesizer = reasoning_synthesize_grounded
    else:
        planned_synthesizer = deterministic_synthesizer

    forbidden_calls = {"adaptive_retrieval": 0, "legacy_synthesis": 0}

    def forbidden_fallback(*_args, **_kwargs):
        forbidden_calls["legacy_synthesis"] += 1
        raise AssertionError("offline KRT-05 attempted legacy synthesis/retrieval")

    def engine_factory(observer):
        engine = QueryEngine(
            supabase=database,
            redis=OfflineRedis(),
            outcome_observer=observer,
            planned_synthesizer=planned_synthesizer,
            legacy_synthesizer=forbidden_fallback,
            offline_evaluation=True,
            capture_evidence_content=live_synthesis,
        )

        def forbidden_adaptive_retrieval(*_args, **_kwargs):
            forbidden_calls["adaptive_retrieval"] += 1
            raise AssertionError("offline KRT-05 attempted adaptive retrieval")

        engine.retriever.retrieve = forbidden_adaptive_retrieval
        return engine

    commit = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    report = evaluate_production_path(
        dataset,
        engine_factory,
        commit=commit,
        environment=(
            "live-grounded-synthesis-multi-repository-fixture"
            if live_synthesis else "offline-multi-repository-fixture"
        ),
    )
    report_path = os.getenv("KRT05_REPORT_PATH")
    if report_path:
        write_report(report, report_path)
    print(json.dumps(report["summary"], indent=2, sort_keys=True))
    by_id = {item["case_id"]: item for item in report["outcomes"]}

    assert report["summary"]["reviewed_cases"] == 24
    assert report["summary"]["executed_cases"] == 24
    assert report["summary"]["passed_cases"] + report["summary"]["failed_cases"] == 24
    assert report["summary"]["execution_errors"] == 0
    assert report["execution"]["commit"] == commit
    assert len(by_id) == 24
    assert by_id["seed-structured-count"]["observed_route"] == "structured_handler"
    assert by_id["seed-structured-count"]["evidence_provenance"] == "valid_structured_records"
    assert by_id["seed-ambiguous-repository"]["observed_handler_route"] == "planned_query"
    assert by_id["seed-ambiguous-repository"]["observed_disposition"] == "abstained"
    assert by_id["seed-ambiguous-repository"]["observed_route"] == "abstain"
    assert by_id["seed-ambiguous-repository"]["abstain_reason"] == (
        "repository_scope_multiple_active_repositories"
    )
    assert by_id["seed-followup-context"]["observed_route"] == "clarification"
    assert by_id["seed-followup-context"]["observed_handler_route"] == "conversation_guard"
    assert by_id["seed-followup-context"]["observed_disposition"] == "clarification_requested"
    assert by_id["seed-followup-context"]["raw_observed_disposition"] == "abstained"
    assert "route_mismatch" not in by_id["seed-followup-context"]["failures"]
    assert database.rpc_calls == 0
    assert database.write_attempts == 0
    assert forbidden_calls == {"adaptive_retrieval": 0, "legacy_synthesis": 0}
    assert report["summary"]["acceptance_passed"] is (
        report["summary"]["failed_cases"] == 0
    )
    assert report["semantic_claim_support"]["status"] == "not_evaluated"
    if live_synthesis:
        assert all(
            "content" in evidence
            for outcome in report["outcomes"]
            for evidence in outcome["evidence_items"]
        )
