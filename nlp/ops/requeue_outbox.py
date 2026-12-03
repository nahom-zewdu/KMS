"""Privileged, explicit replay for one PostgreSQL ingestion outbox dead letter."""

import argparse
import json
import sys
import uuid

from dotenv import load_dotenv

from utils import init_supabase

load_dotenv()


class OutboxReplayError(ValueError):
    """Raised when an outbox row is not eligible for operator replay."""


def requeue_outbox(client, outbox_id: str, *, execute: bool = False):
    try:
        canonical_id = str(uuid.UUID(outbox_id))
    except (ValueError, AttributeError) as exc:
        raise OutboxReplayError("outbox ID must be a UUID") from exc

    response = (
        client.table("ingestion_outbox")
        .select("id,company_id,delivery_id,status,attempt_count,last_error")
        .eq("id", canonical_id)
        .limit(1)
        .execute()
    )
    rows = response.data or []
    if not rows:
        raise OutboxReplayError("outbox row was not found")
    row = rows[0]
    if row.get("status") != "dead_letter":
        raise OutboxReplayError("only dead-letter outbox rows can be requeued")

    if not execute:
        return row, False

    replay_response = client.rpc(
        "requeue_ingestion_outbox",
        {"p_outbox_id": canonical_id},
    ).execute()
    if replay_response.data is not True:
        raise OutboxReplayError("outbox row changed state or was already requeued")
    return row, True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Safely requeue one PostgreSQL ingestion outbox dead letter.")
    parser.add_argument("--outbox-id", required=True)
    parser.add_argument(
        "--execute",
        action="store_true",
        help="invoke the service-role-only replay RPC; without this flag the command only performs a dry-run",
    )
    args = parser.parse_args(argv)

    try:
        client = init_supabase()
        row, requeued = requeue_outbox(client, args.outbox_id, execute=args.execute)
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}), file=sys.stderr)
        return 1

    print(
        json.dumps(
            {
                "ok": True,
                "mode": "requeued" if requeued else "dry_run",
                "outbox_id": row["id"],
                "company_id": row["company_id"],
                "delivery_id": row["delivery_id"],
                "status_before": row["status"],
                "attempt_count_before": row["attempt_count"],
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
