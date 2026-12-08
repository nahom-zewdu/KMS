import copy

import pytest

from ramp.work_sessions import WorkSessionStore


class Query:
    def __init__(self, database):
        self.database = database
        self.filters = {}
        self.record = None

    def insert(self, record):
        self.record = copy.deepcopy(record)
        return self

    def select(self, *_args, **_kwargs):
        return self

    def eq(self, field, value):
        self.filters[field] = value
        return self

    def limit(self, *_args, **_kwargs):
        return self

    def execute(self):
        if self.record is not None:
            self.database.rows.append(self.record)
            return type("Response", (), {"data": [self.record]})()
        rows = [
            row for row in self.database.rows
            if all(row.get(key) == value for key, value in self.filters.items())
        ]
        return type("Response", (), {"data": rows})()


class Database:
    def __init__(self):
        self.rows = []

    def table(self, _name):
        assert _name == "ramp_work_sessions"
        return Query(self)


def valid_task():
    return {
        "title": "Fix retry handling",
        "description": "Retries currently duplicate a payment attempt.",
        "repository": "acme/payments",
        "issue_number": 42,
        "source_url": "https://github.com/acme/payments/issues/42",
    }


def test_create_persists_company_owned_session_without_model_generated_content():
    database = Database()
    store = WorkSessionStore(database)

    session = store.create(
        company_id="company-a",
        user_id="engineer-a",
        task=valid_task(),
    )

    assert len(database.rows) == 1
    assert session["company_id"] == "company-a"
    assert session["created_by"] == "engineer-a"
    assert session["task"]["issue_number"] == 42
    assert session["state"] == "understand_task"
    assert session["readiness"] == "needs_context"
    assert session["investigation"] == {
        "system_context": [],
        "behavior_to_trace": [],
        "verification": [],
        "unknowns": [],
    }


@pytest.mark.parametrize(
    ("company_id", "user_id", "task", "message"),
    [
        ("default", "engineer-a", valid_task(), "real company_id"),
        ("company-a", "", valid_task(), "user_id"),
        ("company-a", "engineer-a", {}, "task.title"),
        (
            "company-a",
            "engineer-a",
            {**valid_task(), "repository": "payments"},
            "full owner/repository",
        ),
        (
            "company-a",
            "engineer-a",
            {**valid_task(), "issue_number": True},
            "positive integer",
        ),
        (
            "company-a",
            "engineer-a",
            {**valid_task(), "source_url": "javascript:alert(1)"},
            "HTTPS",
        ),
    ],
)
def test_create_rejects_invalid_scope_or_task(company_id, user_id, task, message):
    store = WorkSessionStore(Database())

    with pytest.raises(ValueError, match=message):
        store.create(company_id=company_id, user_id=user_id, task=task)


def test_get_scopes_by_session_company_and_creator():
    database = Database()
    store = WorkSessionStore(database)
    created = store.create(
        company_id="company-a",
        user_id="engineer-a",
        task=valid_task(),
    )

    assert store.get(
        session_id=created["id"],
        company_id="company-a",
        user_id="engineer-a",
    )["id"] == created["id"]
    assert store.get(
        session_id=created["id"],
        company_id="company-b",
        user_id="engineer-a",
    ) is None
    assert store.get(
        session_id=created["id"],
        company_id="company-a",
        user_id="engineer-b",
    ) is None


def test_create_marks_unverified_user_supplied_task_explicitly():
    database = Database()
    session = WorkSessionStore(database).create(
        company_id="company-a",
        user_id="engineer-a",
        task=valid_task(),
    )

    assert session["task"]["source_verification"] == {"status": "user_supplied"}


def test_create_records_server_verified_issue_metadata():
    database = Database()
    session = WorkSessionStore(database).create(
        company_id="company-a",
        user_id="engineer-a",
        task=valid_task(),
        verified_issue={
            "verified_at": "2026-12-08T00:00:00Z",
            "state": "open",
            "labels": ["bug", "help wanted"],
            "assignee": "maintainer",
        },
    )

    assert session["task"]["source_verification"] == {
        "status": "verified",
        "verified_at": "2026-12-08T00:00:00Z",
        "issue_state": "open",
        "labels": ["bug", "help wanted"],
        "assignee": "maintainer",
    }
