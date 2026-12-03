import json

import pytest

from ops.replay_dead_letter import (
    DeadLetterReplayError,
    replay_dead_letter,
)


class FakeRedis:
    def __init__(self, fields):
        self.fields = fields
        self.published = []
        self.markers = {}

    def xrange(self, stream, min, max, count):
        if stream != "slack_jobs_dead_letter" or min != max or count != 1:
            return []
        return [(min, self.fields)]

    def eval(self, script, numkeys, *args):
        marker_key, target_stream = args[:2]
        if marker_key in self.markers:
            return self.markers[marker_key]
        data, source_stream, source_id, ttl = args[2:]
        replayed_id = "1720000000000-0"
        self.published.append((target_stream, data, source_stream, source_id, ttl))
        self.markers[marker_key] = replayed_id
        return replayed_id


def entry(job=None, **overrides):
    payload = {
        "record_id": "delivery-1",
        "source": "slack",
        "event_type": "message",
        "company_id": "company-a",
        "payload": {"company_id": "company-a"},
    }
    if job is not None:
        payload = job
    fields = {
        "data": json.dumps(payload),
        "source_stream": "slack_jobs",
        "source_message_id": "1-0",
    }
    fields.update(overrides)
    return {key.encode(): value.encode() for key, value in fields.items()}


def test_dry_run_validates_without_publishing():
    redis = FakeRedis(entry())

    plan, replayed_id = replay_dead_letter(
        redis, "slack_jobs_dead_letter", "2-0"
    )

    assert plan.target_stream == "slack_jobs"
    assert plan.company_id == "company-a"
    assert plan.record_id == "delivery-1"
    assert replayed_id is None
    assert redis.published == []


def test_execute_replays_once_and_keeps_dead_letter_record():
    redis = FakeRedis(entry())

    first_plan, first_id = replay_dead_letter(
        redis, "slack_jobs_dead_letter", "2-0", execute=True
    )
    second_plan, second_id = replay_dead_letter(
        redis, "slack_jobs_dead_letter", "2-0", execute=True
    )

    assert first_plan == second_plan
    assert first_id == second_id == "1720000000000-0"
    assert len(redis.published) == 1
    assert redis.published[0][0] == "slack_jobs"
    assert redis.published[0][2:4] == ("slack_jobs_dead_letter", "2-0")


@pytest.mark.parametrize(
    "job",
    [
        {"record_id": "r1", "company_id": ""},
        {"record_id": "r1", "company_id": "default"},
        {"record_id": "", "company_id": "company-a"},
        {"record_id": "r1", "company_id": "company-a", "payload": []},
        {
            "record_id": "r1",
            "company_id": "company-a",
            "payload": {"company_id": "company-b"},
        },
        {
            "record_id": "r1",
            "company_id": "company-a",
            "payload": {"record_id": "another-delivery"},
        },
    ],
)
def test_rejects_invalid_tenant_or_job_shape(job):
    redis = FakeRedis(entry(job=job))
    with pytest.raises(DeadLetterReplayError):
        replay_dead_letter(redis, "slack_jobs_dead_letter", "2-0", execute=True)
    assert redis.published == []


def test_rejects_stream_mismatch():
    redis = FakeRedis(entry(source_stream="github_jobs"))
    with pytest.raises(DeadLetterReplayError, match="does not match"):
        replay_dead_letter(redis, "slack_jobs_dead_letter", "2-0")


def test_rejects_dead_letter_metadata_tenant_mismatch():
    redis = FakeRedis(entry(company_id="company-b"))
    with pytest.raises(DeadLetterReplayError, match="metadata and job"):
        replay_dead_letter(redis, "slack_jobs_dead_letter", "2-0")
