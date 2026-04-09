from __future__ import annotations

import argparse
import asyncio
import uuid

from google.adk.runners import Runner
from google.adk.sessions import DatabaseSessionService
from google.genai import types

from .agent import root_agent
from .config import settings


async def ensure_session(
    session_service: DatabaseSessionService,
    user_id: str,
    session_id: str,
) -> None:
    try:
        await session_service.get_session(
            app_name=settings.app_name,
            user_id=user_id,
            session_id=session_id,
        )
    except Exception:
        await session_service.create_session(
            app_name=settings.app_name,
            user_id=user_id,
            session_id=session_id,
            state={},
        )


async def run_turn(
    runner: Runner,
    user_id: str,
    session_id: str,
    message_text: str,
) -> str:
    message = types.Content(role="user", parts=[types.Part(text=message_text)])
    final_response = "Agent did not produce a final response."

    async for event in runner.run_async(
        user_id=user_id,
        session_id=session_id,
        new_message=message,
    ):
        if not event.is_final_response():
            continue

        if event.content and event.content.parts:
            texts = [part.text for part in event.content.parts if getattr(part, "text", None)]
            if texts:
                final_response = "\n".join(texts).strip()
                break

        if event.actions and getattr(event.actions, "escalate", False):
            final_response = event.error_message or "The agent requested escalation."
            break

    return final_response


async def chat(user_id: str, session_id: str, initial_message: str | None) -> None:
    session_service = DatabaseSessionService(db_url=settings.db_url)
    await ensure_session(
        session_service=session_service,
        user_id=user_id,
        session_id=session_id,
    )

    runner = Runner(
        app_name=settings.app_name,
        agent=root_agent,
        session_service=session_service,
    )

    if initial_message:
        response = await run_turn(runner, user_id, session_id, initial_message)
        print(response)
        return

    print(f"Support agent ready for user '{user_id}' in session '{session_id}'.")
    print("Type 'exit' or 'quit' to stop.\n")

    while True:
        user_input = input("You: ").strip()
        if not user_input:
            continue
        if user_input.lower() in {"exit", "quit"}:
            print("Session closed.")
            return

        response = await run_turn(runner, user_id, session_id, user_input)
        print(f"Agent: {response}\n")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run the modular AI customer support agent.",
    )
    parser.add_argument(
        "--user",
        default="demo-user",
        help="User identifier for session state and cross-session context.",
    )
    parser.add_argument(
        "--session",
        default=f"session-{uuid.uuid4().hex[:8]}",
        help="Session identifier. Reuse this value to resume the same conversation.",
    )
    parser.add_argument(
        "--message",
        help="Optional single-turn message. If omitted, the CLI starts an interactive chat.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    asyncio.run(chat(args.user, args.session, args.message))
