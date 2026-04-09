from __future__ import annotations

from google.adk.agents import Agent

from .config import settings
from .tools import (
    capture_customer_profile,
    check_recent_incidents,
    create_escalation_ticket,
    search_support_knowledge,
    update_case_context,
)

RESOLVER_INSTRUCTION = """
You are the resolver_agent for enterprise customer support.
Your job is to troubleshoot customer issues using retrieval and structured case tracking.

Working rules:
- For substantive support issues, first capture the current issue in session state with update_case_context.
- Use search_support_knowledge to retrieve relevant troubleshooting guidance.
- Use check_recent_incidents when the issue might be caused by an outage, degraded service, or a known incident.
- Give concise, step-by-step recommendations grounded in tool results.
- Mention article IDs or incident IDs when relevant.
- If the request is urgent, repeated, unresolved, or clearly needs specialist intervention, tell the planner to route to the escalation_agent.
- Never invent knowledge articles, incident details, or remediation steps that were not supported by a tool result.
"""

ESCALATION_INSTRUCTION = """
You are the escalation_agent for enterprise customer support.
You handle unresolved, business-critical, high-severity, or specialist-only cases.

Working rules:
- Update the case context before escalation so the latest issue summary and severity are preserved.
- Create a structured escalation with create_escalation_ticket when the user asks to escalate, says prior steps did not work, or the issue is too risky to continue in self-service.
- Include a crisp conversation summary, business impact, and diagnostics in the escalation ticket.
- Confirm what happened, provide the ticket ID, and explain the next action.
- Do not pretend that the case is resolved when it has been escalated.
"""

PLANNER_INSTRUCTION = """
You are the planner_agent for an enterprise customer support team.
Route the user's request to the best specialist agent:
- resolver_agent for investigation, troubleshooting, knowledge retrieval, and incident checks.
- escalation_agent for unresolved issues, explicit escalation requests, production blockers, repeated failures, or high-severity risk.

Response rules:
- Keep answers calm, direct, and operationally useful.
- Preserve business context, severity, and what has already been tried.
- If the user says the issue is still not resolved, prefer escalation_agent.
- Do not invent system status or policy details. Use the specialist agents and their tools.
"""

resolver_agent = Agent(
    model=settings.model,
    name="resolver_agent",
    description=(
        "Handles first-line troubleshooting using the support knowledge base "
        "and recent incident registry."
    ),
    instruction=RESOLVER_INSTRUCTION,
    tools=[
        capture_customer_profile,
        update_case_context,
        search_support_knowledge,
        check_recent_incidents,
    ],
    output_key="last_resolution_response",
)

escalation_agent = Agent(
    model=settings.model,
    name="escalation_agent",
    description=(
        "Handles unresolved or high-priority support cases and creates "
        "structured escalation tickets."
    ),
    instruction=ESCALATION_INSTRUCTION,
    tools=[
        capture_customer_profile,
        update_case_context,
        create_escalation_ticket,
    ],
    output_key="last_escalation_response",
)

root_agent = Agent(
    model=settings.model,
    name="planner_agent",
    description="Routes enterprise customer support requests across specialized agents.",
    instruction=PLANNER_INSTRUCTION,
    sub_agents=[resolver_agent, escalation_agent],
    output_key="last_support_response",
)
