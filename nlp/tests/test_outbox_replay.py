from types import SimpleNamespace

import pytest

from ops.requeue_outbox import OutboxReplayError, requeue_outbox


OUTBOX_ID = "123e4567-e89b-12d3-a456-426614174000"


class FakeQuery:
    def __init__(self, row):
        self.row = row
        self.filters = {}

    def select(self, fields):
        self.fields = fields
        return self

    def eq(self, key, value):
        self.filters[key] = value
        return self

    def limit(self, count):
        self.count = count
        return self

    def execute(self):
        rows = [self.row] if self.row and self.filters.get("id") == self.row["id"] else []
        return SimpleNamespace(data=rows)


class FakeRPC:
    def __init__(self, result):
        self.result = result
        self.name = None
        self.params = None

    def execute(self):
        return SimpleNamespace(data=self.result)


class FakeSupabase:
    def __init__(self, row, rpc_result=True):
        self.row = row
        self.rpc_result = rpc_result
        self.rpc_calls = []

    def table(self, name):
        assert name == "ingestion_outbox"
        return FakeQuery(self.row)

    def rpc(self, name, params):
        self.rpc_calls.append((name, params))
        return FakeRPC(self.rpc_result)


def dead_letter_row():
    return {
        "id": OUTBOX_ID,
        "company_id": "company-a",
        "delivery_id": "delivery-1",
        "status": "dead_letter",
        "attempt_count": 12,
        "last_error": "Redis unavailable",
    }


def test_outbox_replay_defaults_to_dry_run():
    client = FakeSupabase(dead_letter_row())

    row, requeued = requeue_outbox(client, OUTBOX_ID)

    assert row["status"] == "dead_letter"
    assert requeued is False
    assert client.rpc_calls == []


def test_outbox_replay_uses_privileged_rpc_when_explicitly_requested():
    client = FakeSupabase(dead_letter_row())

    row, requeued = requeue_outbox(client, OUTBOX_ID, execute=True)

    assert row["company_id"] == "company-a"
    assert requeued is True
    assert client.rpc_calls == [
        ("requeue_ingestion_outbox", {"p_outbox_id": OUTBOX_ID})
    ]


def test_outbox_replay_rejects_rows_that_are_not_dead_letter():
    row = dead_letter_row()
    row["status"] = "pending"
    client = FakeSupabase(row)

    with pytest.raises(OutboxReplayError, match="only dead-letter"):
        requeue_outbox(client, OUTBOX_ID, execute=True)

    assert client.rpc_calls == []


def test_outbox_replay_rejects_replay_race_or_repeat():
    client = FakeSupabase(dead_letter_row(), rpc_result=False)

    with pytest.raises(OutboxReplayError, match="changed state"):
        requeue_outbox(client, OUTBOX_ID, execute=True)


def test_outbox_replay_requires_uuid():
    client = FakeSupabase(dead_letter_row())

    with pytest.raises(OutboxReplayError, match="UUID"):
        requeue_outbox(client, "not-a-uuid", execute=True)

    assert client.rpc_calls == []
