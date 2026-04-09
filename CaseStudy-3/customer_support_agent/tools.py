from __future__ import annotations

from typing import Any

from google.adk.tools import ToolContext

from .retrieval import get_knowledge_base
from .storage import append_escalation_record, search_incidents, utc_timestamp


def _state_snapshot(tool_context: ToolContext | None) -> dict[str, Any]:
    if tool_context is None:
        return {}
    return {
        "customer_name": tool_context.state.get("user:name"),
        "customer_email": tool_context.state.get("user:email"),
        "account_tier": tool_context.state.get("user:account_tier"),
        "preferred_contact_method": tool_context.state.get(
            "user:preferred_contact_method"
        ),
        "issue_summary": tool_context.state.get("current_issue_summary"),
        "product_area": tool_context.state.get("current_product_area"),
        "severity": tool_context.state.get("current_severity"),
        "status": tool_context.state.get("current_status"),
        "unresolved_attempt_count": tool_context.state.get(
            "unresolved_attempt_count",
            0,
        ),
        "last_article_ids": tool_context.state.get("last_article_ids", []),
        "last_incident_ids": tool_context.state.get("last_incident_ids", []),
    }


def capture_customer_profile(
    name: str | None = None,
    email: str | None = None,
    account_tier: str | None = None,
    preferred_contact_method: str | None = None,
    tool_context: ToolContext | None = None,
) -> dict[str, Any]:
    """Capture or update customer profile fields that should persist across sessions."""
    if tool_context is None:
        return {"status": "error", "message": "Tool context is required."}

    if name:
        tool_context.state["user:name"] = name
    if email:
        tool_context.state["user:email"] = email
    if account_tier:
        tool_context.state["user:account_tier"] = account_tier
    if preferred_contact_method:
        tool_context.state["user:preferred_contact_method"] = preferred_contact_method

    return {
        "status": "updated",
        "profile": {
            "name": tool_context.state.get("user:name"),
            "email": tool_context.state.get("user:email"),
            "account_tier": tool_context.state.get("user:account_tier"),
            "preferred_contact_method": tool_context.state.get(
                "user:preferred_contact_method"
            ),
        },
    }


def update_case_context(
    issue_summary: str | None = None,
    product_area: str | None = None,
    severity: str | None = None,
    status: str | None = None,
    note: str | None = None,
    tool_context: ToolContext | None = None,
) -> dict[str, Any]:
    """Store or revise the active case summary, severity, status, and investigation notes."""
    if tool_context is None:
        return {"status": "error", "message": "Tool context is required."}

    if issue_summary:
        tool_context.state["current_issue_summary"] = issue_summary
    if product_area:
        tool_context.state["current_product_area"] = product_area
    if severity:
        tool_context.state["current_severity"] = severity
    if status:
        tool_context.state["current_status"] = status
        if status.lower() == "unresolved":
            attempts = int(tool_context.state.get("unresolved_attempt_count", 0))
            tool_context.state["unresolved_attempt_count"] = attempts + 1

    if note:
        notes = list(tool_context.state.get("case_notes", []))
        notes.append(note)
        tool_context.state["case_notes"] = notes[-10:]

    return {"status": "updated", "case_context": _state_snapshot(tool_context)}


def search_support_knowledge(
    query: str,
    max_results: int = 3,
    tool_context: ToolContext | None = None,
) -> dict[str, Any]:
    """Search the support knowledge base for troubleshooting guidance and known fixes."""
    knowledge_base = get_knowledge_base()
    limit = max(1, min(max_results, 5))
    results = knowledge_base.search(query=query, limit=limit)

    if tool_context is not None:
        tool_context.state["last_support_query"] = query
        tool_context.state["last_article_ids"] = [item["article_id"] for item in results]

    return {
        "query": query,
        "result_count": len(results),
        "results": results,
    }


def check_recent_incidents(
    service: str | None = None,
    symptoms: str | None = None,
    max_results: int = 3,
    tool_context: ToolContext | None = None,
) -> dict[str, Any]:
    """Look up recent support incidents that may explain the customer's issue."""
    query_parts = [part for part in [service, symptoms] if part]
    if not query_parts and tool_context is not None:
        query_parts.append(tool_context.state.get("current_product_area", "support"))
    query = " ".join(query_parts).strip() or "support"

    limit = max(1, min(max_results, 5))
    incidents = search_incidents(query=query, limit=limit)

    if tool_context is not None:
        tool_context.state["last_incident_ids"] = [item["id"] for item in incidents]

    return {
        "query": query,
        "result_count": len(incidents),
        "incidents": incidents,
    }


def create_escalation_ticket(
    reason: str,
    business_impact: str,
    urgency: str,
    conversation_summary: str,
    diagnostics: str,
    tool_context: ToolContext | None = None,
) -> dict[str, Any]:
    """Create a structured escalation ticket for unresolved or high-priority support cases."""
    if tool_context is None:
        return {"status": "error", "message": "Tool context is required."}

    timestamp = utc_timestamp()
    ticket_id = f"ESC-{timestamp[0:10].replace('-', '')}-{timestamp[11:19].replace(':', '')}"

    record = {
        "ticket_id": ticket_id,
        "created_at": timestamp,
        "reason": reason,
        "urgency": urgency,
        "business_impact": business_impact,
        "conversation_summary": conversation_summary,
        "diagnostics": diagnostics,
        "case_notes": tool_context.state.get("case_notes", []),
        "context": _state_snapshot(tool_context),
    }
    append_escalation_record(record)

    tool_context.state["current_status"] = "escalated"
    tool_context.state["last_escalation_id"] = ticket_id
    tool_context.state["last_escalation_reason"] = reason

    notes = list(tool_context.state.get("case_notes", []))
    notes.append(f"Escalation ticket {ticket_id} created for reason: {reason}")
    tool_context.state["case_notes"] = notes[-10:]

    return {
        "status": "escalated",
        "ticket_id": ticket_id,
        "summary": conversation_summary,
        "next_action": "A support specialist can continue from this ticket with the recorded diagnostics and prior context.",
    }
