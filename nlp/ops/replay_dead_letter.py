"""Validate and replay one Redis Streams dead-letter entry.

Dry-run is the default. Replaying is explicit and idempotent per dead-letter entry.
The original dead-letter record is retained as the audit trail.
"""

import argparse
import json
import sys
from dataclasses import dataclass

from utils import init_redis

SOURCE_STREAMS = frozenset(
    {
        "slack_jobs",
        "github_jobs",
        "query_jobs",
        "codebase_baseline_jobs",
        "codebase_analysis_jobs",
    }
)
DEAD_LETTER_MARKER_TTL_SECONDS = 90 * 24 * 60 * 60

_REPLAY_DEAD_LETTER = """
local existing = redis.call('GET', KEYS[1])
if existing then
  return existing
end
local replayed_id = redis.call(
  'XADD', KEYS[2], '*',
  'data', ARGV[1],
  'replayed_from_stream', ARGV[2],
  'replayed_from_id', ARGV[3]
)
redis.call('SET', KEYS[1], replayed_id, 'EX', ARGV[4])
return replayed_id
"""


class DeadLetterReplayError(ValueError):
    """Raised when a dead-letter entry is unsafe or unavailable to replay."""


@dataclass(frozen=True)
class ReplayPlan:
    dead_letter_stream: str
    dead_letter_id: str
    target_stream: str
    company_id: str
    record_id: str
    data: str


def _decode(value: object) -> str:
    return value.decode("utf-8") if isinstance(value, bytes) else str(value)


def _decode_fields(fields: dict) -> dict[str, str]:
    return {_decode(key): _decode(value) for key, value in fields.items()}


def prepare_replay(redis_client, dead_letter_stream: str, dead_letter_id: str) -> ReplayPlan:
    """Load and validate a single dead-letter entry without modifying Redis."""
    expected_streams = {f"{stream}_dead_letter" for stream in SOURCE_STREAMS}
    if dead_letter_stream not in expected_streams:
        raise DeadLetterReplayError("unsupported dead-letter stream")

    rows = redis_client.xrange(
        dead_letter_stream,
        min=dead_letter_id,
        max=dead_letter_id,
        count=1,
    )
    if not rows:
        raise DeadLetterReplayError("dead-letter entry was not found")

    _, raw_fields = rows[0]
    fields = _decode_fields(raw_fields)
    target_stream = fields.get("source_stream", "")
    if target_stream not in SOURCE_STREAMS or dead_letter_stream != f"{target_stream}_dead_letter":
        raise DeadLetterReplayError("dead-letter source stream does not match its stream name")

    data = fields.get("data", "")
    if not data:
        raise DeadLetterReplayError("dead-letter entry has no job data")
    try:
        job = json.loads(data)
    except json.JSONDecodeError as exc:
        raise DeadLetterReplayError("dead-letter job data is not valid JSON") from exc
    if not isinstance(job, dict):
        raise DeadLetterReplayError("dead-letter job must be a JSON object")

    company_id = str(job.get("company_id") or job.get("CompanyID") or "").strip()
    if not company_id or company_id.lower() == "default":
        raise DeadLetterReplayError("dead-letter job has no valid company_id")

    dead_letter_company_id = fields.get("company_id", "").strip()
    if dead_letter_company_id and dead_letter_company_id != company_id:
        raise DeadLetterReplayError("dead-letter metadata and job company IDs do not match")

    record_id = str(job.get("record_id") or job.get("RecordID") or "").strip()
    if not record_id:
        raise DeadLetterReplayError("dead-letter job has no record_id")

    payload = job.get("payload") if "payload" in job else job.get("Payload", {})
    if payload is None:
        payload = {}
    if not isinstance(payload, dict):
        raise DeadLetterReplayError("dead-letter job payload must be a JSON object")
    nested_company_id = str(payload.get("company_id") or payload.get("CompanyID") or "").strip()
    if nested_company_id and nested_company_id != company_id:
        raise DeadLetterReplayError("top-level and nested company IDs do not match")

    nested_record_id = str(
        payload.get("record_id")
        or payload.get("RecordID")
        or payload.get("delivery_id")
        or ""
    ).strip()
    if nested_record_id and nested_record_id != record_id:
        raise DeadLetterReplayError("top-level and nested record IDs do not match")

    return ReplayPlan(
        dead_letter_stream=dead_letter_stream,
        dead_letter_id=dead_letter_id,
        target_stream=target_stream,
        company_id=company_id,
        record_id=record_id,
        data=data,
    )


def replay_dead_letter(redis_client, dead_letter_stream: str, dead_letter_id: str, *, execute: bool = False):
    """Return a validated replay plan, optionally publishing it exactly once per DLQ entry."""
    plan = prepare_replay(redis_client, dead_letter_stream, dead_letter_id)
    if not execute:
        return plan, None

    marker_key = f"kms:dead-letter-replay:{dead_letter_stream}:{dead_letter_id}"
    replayed_id = redis_client.eval(
        _REPLAY_DEAD_LETTER,
        2,
        marker_key,
        plan.target_stream,
        plan.data,
        plan.dead_letter_stream,
        plan.dead_letter_id,
        DEAD_LETTER_MARKER_TTL_SECONDS,
    )
    if not replayed_id:
        raise RuntimeError("Redis did not return a replayed stream ID")
    return plan, _decode(replayed_id)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Safely replay one KMS Redis dead-letter entry.")
    parser.add_argument("--dead-letter-stream", required=True)
    parser.add_argument("--message-id", required=True)
    parser.add_argument(
        "--execute",
        action="store_true",
        help="publish the validated job; without this flag the command only performs a dry-run",
    )
    args = parser.parse_args(argv)

    redis_client = None
    try:
        redis_client = init_redis()
        plan, replayed_id = replay_dead_letter(
            redis_client,
            args.dead_letter_stream,
            args.message_id,
            execute=args.execute,
        )
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}), file=sys.stderr)
        return 1
    finally:
        if redis_client is not None:
            redis_client.close()

    result = {
        "ok": True,
        "mode": "replay" if args.execute else "dry_run",
        "dead_letter_stream": plan.dead_letter_stream,
        "dead_letter_id": plan.dead_letter_id,
        "target_stream": plan.target_stream,
        "company_id": plan.company_id,
        "record_id": plan.record_id,
    }
    if replayed_id is not None:
        result["replayed_message_id"] = replayed_id
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
