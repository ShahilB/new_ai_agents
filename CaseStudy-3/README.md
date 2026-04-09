# Customer Support Agent

This repository contains a modular AI customer support agent built with Google ADK and LangChain. It is designed for enterprise-style support flows where the system needs to triage complex requests, retrieve relevant knowledge, and escalate unresolved cases while preserving session context.

## What it includes

- A `planner_agent` that routes work across specialized support agents
- A `resolver_agent` for retrieval-backed troubleshooting
- An `escalation_agent` for unresolved or high-priority issues
- LangChain retrieval over a local support knowledge base
- Persistent conversation state with ADK `DatabaseSessionService`
- A small CLI so the same session can be resumed across runs

## Architecture

1. The customer submits a support request.
2. The ADK planner routes the request to the resolver or escalation specialist.
3. LangChain searches the support knowledge base and incident catalog.
4. The agent responds with next steps or creates a structured escalation ticket.
5. Session state is stored in SQLite so prior context survives restarts.

## Project layout

```text
customer_support_agent/
  agent.py
  app.py
  config.py
  retrieval.py
  storage.py
  tools.py
  knowledge_base/
    articles.json
    incidents.json
  data/
```

## Setup

1. Create and activate a virtual environment.
2. Install the project:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e .
```

3. Copy `.env.example` to `.env` and add your Google API key.

## Run the agent

### ADK development UI

From the parent directory that contains the `customer_support_agent/` folder:

```powershell
adk web --port 8000
```

You can also use:

```powershell
adk run customer_support_agent
```

### Persistent CLI

The CLI uses `DatabaseSessionService` so you can resume the same conversation later by reusing the same `--user` and `--session` values.

```powershell
support-agent-cli --user acme-admin --session login-incident
```

Single-turn usage:

```powershell
support-agent-cli --user acme-admin --session login-incident --message "My application fails every time I try to log in."
```

## Example flow

```text
User: My application fails every time I try to log in.
Agent: I checked recent incidents and knowledge articles related to authentication. Here are the most likely causes and the next diagnostic steps...

User: This issue is still not resolved.
Agent: I created an escalation ticket with the current diagnostics and conversation summary so a support specialist can continue from the same context.
```

## Notes

- The sample incident and knowledge-base content in `knowledge_base/` is local demo data.
- The system uses LangChain retrieval for article search and an incident registry lookup for status-aware troubleshooting.
- Session state is stored in `customer_support_agent/data/support_sessions.db`.
- Escalations are appended to `customer_support_agent/data/escalations.jsonl`.
