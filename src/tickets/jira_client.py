"""Jira REST API v3 client (contracts/jira-ticketing.md, research.md §3).

Authenticates with a scoped service-account API token, limited to
Create/Browse/Edit on JIRA_PROJECT_KEY only (constitution Principle II —
Least-Privilege Access). The employee's OTP-verified email is stored in a
Jira custom field (JIRA_REQUESTER_EMAIL_FIELD), not Jira's built-in reporter,
since the employee doesn't have a real Jira account.
"""

from __future__ import annotations

from atlassian import Jira

from src.config import get_settings

_ISSUE_TYPE_BY_CATEGORY = {"IT": "IT Request", "HR": "HR Request"}


def _get_client() -> Jira:
    settings = get_settings()
    return Jira(
        url=settings.jira_base_url,
        username=settings.jira_email,
        password=settings.jira_api_token,
        cloud=True,
    )


def create_ticket(
    requester_email: str,
    category: str,
    summary: str,
    description: str,
    priority: str,
) -> dict:
    """contracts/jira-ticketing.md § Create Ticket. Returns {"key": ..., "id": ...}."""
    settings = get_settings()
    fields = {
        "project": {"key": settings.jira_project_key},
        "issuetype": {"name": _ISSUE_TYPE_BY_CATEGORY.get(category, "IT Request")},
        "summary": summary,
        "description": description,
        "priority": {"name": priority},
        settings.jira_requester_email_field: requester_email,
    }
    client = _get_client()
    result = client.issue_create(fields=fields)
    return {"key": result["key"], "id": result["id"]}


def get_ticket(jira_key: str) -> dict | None:
    """contracts/jira-ticketing.md § Get Ticket Status. Returns None on 404."""
    settings = get_settings()
    client = _get_client()
    try:
        issue = client.issue(
            jira_key, fields=f"status,summary,updated,created,{settings.jira_requester_email_field}"
        )
    except Exception as exc:  # atlassian-python-api raises HTTPError-derived exceptions
        if "404" in str(exc):
            return None
        raise
    return _to_ticket_dict(issue)


def list_tickets_for_requester(requester_email: str) -> list[dict]:
    """contracts/jira-ticketing.md § List My Tickets, filtered server-side by JQL so no
    client-side filtering of other employees' tickets is ever needed (FR-015)."""
    settings = get_settings()
    client = _get_client()
    jql = (
        f'project = "{settings.jira_project_key}" AND '
        f'cf[{_field_id_number(settings.jira_requester_email_field)}] = "{requester_email}" '
        "ORDER BY updated DESC"
    )
    results = client.jql(jql, fields=f"status,summary,updated,created,{settings.jira_requester_email_field}")
    return [_to_ticket_dict(issue) for issue in results.get("issues", [])]


def _field_id_number(field_id: str) -> str:
    """Jira JQL's cf[...] syntax wants the numeric id, e.g. customfield_10050 -> 10050."""
    return field_id.removeprefix("customfield_")


def _to_ticket_dict(issue: dict) -> dict:
    settings = get_settings()
    fields = issue["fields"]
    return {
        "jira_key": issue["key"],
        "requester_email": fields.get(settings.jira_requester_email_field),
        "summary": fields.get("summary"),
        "status": fields.get("status", {}).get("name"),
        "created_at": fields.get("created"),
        "updated_at": fields.get("updated"),
    }
