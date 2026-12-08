"""Work-session domain and persistence boundary for task-centered Ramp.

This module deliberately contains no model calls. A session starts from a concrete
engineering task supplied by an authenticated company member; investigation evidence
and generated explanations are attached in later, explicit steps.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

SESSION_STATES = {
    "understand_task",
    "map_system",
    "trace_behavior",
    "inspect_verification",
    "resolve_unknowns",
    "ready_to_attempt",
}
READINESS_STATES = {
    "blocked",
    "needs_context",
    "ready_for_review",
    "engineer_confirmed",
}
EVIDENCE_CLASSES = {"observed", "derived", "hypothesis", "unknown"}


class WorkSessionStore:
    """Company-scoped persistence for engineer-owned work sessions."""

    def __init__(self, supabase: Any):
        self.supabase = supabase

    @staticmethod
    def validate_task(task: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(task, dict):
            raise ValueError("task must be an object")
        title = str(task.get("title") or "").strip()
        description = str(task.get("description") or "").strip()
        repository = str(task.get("repository") or "").strip()
        if not title:
            raise ValueError("task.title is required")
        if not description:
            raise ValueError("task.description is required")
        if not repository or "/" not in repository:
            raise ValueError("task.repository must be a full owner/repository name")
        if len(title) > 300:
            raise ValueError("task.title must be 300 characters or fewer")
        if len(description) > 12000:
            raise ValueError("task.description must be 12000 characters or fewer")
        expected_outcome = str(task.get("expected_outcome") or "").strip()
        if len(expected_outcome) > 4000:
            raise ValueError("task.expected_outcome must be 4000 characters or fewer")
        issue_number = task.get("issue_number")
        if issue_number is not None and (
            not isinstance(issue_number, int) or isinstance(issue_number, bool) or issue_number <= 0
        ):
            raise ValueError("task.issue_number must be a positive integer")
        source_url = str(task.get("source_url") or "").strip() or None
        if source_url and not source_url.startswith(("https://github.com/", "https://")):
            raise ValueError("task.source_url must use HTTPS")
        return {
            "title": title,
            "description": description,
            "repository": repository,
            "expected_outcome": expected_outcome or None,
            "issue_number": issue_number,
            "source_url": source_url,
        }

    def create(
        self, *, company_id: str, user_id: str, task: dict[str, Any],
        verified_issue: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        company = (company_id or "").strip()
        user = (user_id or "").strip()
        if not company or company.lower() == "default":
            raise ValueError("A real company_id is required")
        if not user:
            raise ValueError("user_id is required")
        normalized_task = self.validate_task(task)
        if verified_issue:
            normalized_task["source_verification"] = {
                "status": "verified",
                "verified_at": str(verified_issue.get("verified_at") or ""),
                "issue_state": str(verified_issue.get("state") or ""),
                "labels": [str(label) for label in verified_issue.get("labels", []) if isinstance(label, str)],
                "assignee": str(verified_issue.get("assignee") or "") or None,
            }
        else:
            normalized_task["source_verification"] = {"status": "user_supplied"}
        now = datetime.now(timezone.utc).isoformat()
        record = {
            "id": str(uuid.uuid4()),
            "company_id": company,
            "created_by": user,
            "task": normalized_task,
            "state": "understand_task",
            "readiness": "needs_context",
            "investigation": {
                "system_context": [],
                "behavior_to_trace": [],
                "verification": [],
                "unknowns": [],
            },
            "created_at": now,
            "updated_at": now,
        }
        self.supabase.table("ramp_work_sessions").insert(record).execute()
        return record

    def get(self, *, session_id: str, company_id: str, user_id: str) -> dict[str, Any] | None:
        if not company_id or company_id.strip().lower() == "default":
            raise ValueError("A real company_id is required")
        response = (
            self.supabase.table("ramp_work_sessions")
            .select("*")
            .eq("id", session_id)
            .eq("company_id", company_id)
            .eq("created_by", user_id)
            .limit(1)
            .execute()
        )
        rows = getattr(response, "data", []) or []
        return dict(rows[0]) if rows else None
