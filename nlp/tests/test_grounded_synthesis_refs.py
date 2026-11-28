"""Tests for compact citation references in grounded synthesis."""

import json

from query_engine.evidence import EvidenceCandidate
from query_engine import synthesizer


def _evidence():
    return EvidenceCandidate(
        company_id="company-a",
        evidence_type="code_chunk",
        source="source-code-chunks",
        record_id="chunk-17",
        content="def calculate_total():\n    return 42",
        retriever="source-chunk-lexical",
        rank=1,
        repository_id="repo-a",
        snapshot_id="snapshot-a",
        source_revision="revision-a",
        file_path="billing/totals.py",
        content_hash="a" * 64,
        start_line=1,
        end_line=2,
        start_byte=0,
        end_byte=37,
    )


def test_grounded_synthesizer_maps_short_refs_to_canonical_evidence_ids(monkeypatch):
    candidate = _evidence()
    captured = {}

    def fake_llm(prompt, **kwargs):
        captured["prompt"] = prompt
        captured["kwargs"] = kwargs
        return json.dumps({
            "confidence": "high",
            "claims": [{
                "text": "calculate_total returns 42.",
                "evidence_refs": ["E1"],
            }],
        })

    monkeypatch.setattr(synthesizer, "llm_infer", fake_llm)

    result = json.loads(
        synthesizer.reasoning_synthesize_grounded("What does calculate_total return?", [candidate])
    )

    assert '"ref": "E1"' in captured["prompt"]
    assert candidate.evidence_id not in captured["prompt"]
    assert result["claims"] == [{
        "text": "calculate_total returns 42.",
        "evidence_ids": [candidate.evidence_id],
    }]
    assert captured["kwargs"] == {"temperature": 0.0, "max_tokens": 700}


def test_grounded_synthesizer_preserves_unknown_refs_for_validator_rejection(monkeypatch):
    monkeypatch.setattr(
        synthesizer,
        "llm_infer",
        lambda *_args, **_kwargs: json.dumps({
            "confidence": "medium",
            "claims": [{
                "text": "Unsupported claim.",
                "evidence_refs": ["E999"],
            }],
        }),
    )

    result = json.loads(
        synthesizer.reasoning_synthesize_grounded("Question?", [_evidence()])
    )

    assert result["claims"][0]["evidence_ids"] == ["E999"]


def test_grounded_synthesizer_leaves_malformed_model_json_unchanged(monkeypatch):
    raw = "not-json"
    monkeypatch.setattr(synthesizer, "llm_infer", lambda *_args, **_kwargs: raw)

    assert synthesizer.reasoning_synthesize_grounded("Question?", [_evidence()]) == raw



def test_grounded_synthesizer_prompt_limits_narrow_answers_to_few_claims(monkeypatch):
    captured = {}

    def fake_llm(prompt, **kwargs):
        captured["prompt"] = prompt
        return json.dumps({"confidence": "low", "claims": []})

    monkeypatch.setattr(synthesizer, "llm_infer", fake_llm)

    synthesizer.reasoning_synthesize_grounded("What happens when this fails?", [_evidence()])

    assert "usually 1-3 concise claims" in captured["prompt"]
    assert "never more than" in captured["prompt"]
    assert "5." in captured["prompt"]
    assert "Do not produce exhaustive inventories" in captured["prompt"]
    assert "Do not" in captured["prompt"]


def test_grounded_synthesizer_prompt_requires_exact_identifiers_and_explicit_calls(monkeypatch):
    captured = {}

    def fake_llm(prompt, **kwargs):
        captured["prompt"] = prompt
        return json.dumps({"confidence": "low", "claims": []})

    monkeypatch.setattr(synthesizer, "llm_infer", fake_llm)

    synthesizer.reasoning_synthesize_grounded("Who calls this function?", [_evidence()])

    prompt = captured["prompt"]
    assert "Preserve identifiers exactly as written" in prompt
    assert "does not by itself prove which function calls it" in prompt
    assert "Assert a caller-to-callee relationship only when cited evidence explicitly shows" in prompt
    assert "Claims about execution order or arguments require evidence" in prompt


def test_grounded_synthesizer_prompt_restricts_control_flow_and_negative_claims(monkeypatch):
    captured = {}

    def fake_llm(prompt, **kwargs):
        captured["prompt"] = prompt
        return json.dumps({"confidence": "low", "claims": []})

    monkeypatch.setattr(synthesizer, "llm_infer", fake_llm)

    synthesizer.reasoning_synthesize_grounded("What happens when this fails?", [_evidence()])

    prompt = captured["prompt"]
    assert "distinguish what a specific branch or function does" in prompt
    assert "Helper existence is not call evidence" in prompt
    assert 'For negative claims ("never", "does not call", "is not used")' in prompt
    assert "answer only that part" in prompt
