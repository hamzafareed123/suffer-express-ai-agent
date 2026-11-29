"""Run a single chat turn against the compiled LangGraph agent."""

from __future__ import annotations

import logging
import json
import re
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.types import Command
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app.agent.graph import build_graph, extract_text
from app.agent.prompts import detect_latest_language
from app.config import settings

logger = logging.getLogger(__name__)

_checkpointer = None
_checkpoint_pool: ConnectionPool | None = None
_graph = None


def init_agent() -> None:
    """Create Postgres checkpointer and compile the graph once at startup."""
    global _checkpointer, _checkpoint_pool, _graph

    if _graph is not None:
        return

    from langgraph.checkpoint.postgres import PostgresSaver

    # Separate pool with autocommit=True required by PostgresSaver
    _checkpoint_pool = ConnectionPool(
        conninfo=settings.DATABASE_URL,
        kwargs={"autocommit": True, "row_factory": dict_row},
        min_size=1,
        max_size=5,
        open=True,
    )
    _checkpointer = PostgresSaver(_checkpoint_pool)
    _checkpointer.setup()
    _graph = build_graph(checkpointer=_checkpointer)
    logger.info("LangGraph agent compiled with Postgres checkpointer")


def get_graph():
    if _graph is None:
        init_agent()
    return _graph


def close_agent() -> None:
    """Close the checkpointer pool during API or CLI shutdown."""
    global _checkpointer, _checkpoint_pool, _graph
    if _checkpoint_pool is not None:
        _checkpoint_pool.close()
    _checkpointer = None
    _checkpoint_pool = None
    _graph = None


def _collect_tool_calls(messages: list) -> list[dict[str, Any]]:
    """Collect tool calls from the latest turn for the demo activity panel."""
    tool_results: dict[str, str] = {}
    for m in messages:
        if isinstance(m, ToolMessage):
            tool_results[m.tool_call_id] = extract_text(m.content)[:300]

    collected = []
    for m in messages:
        calls = getattr(m, "tool_calls", None) or []
        for c in calls:
            collected.append(
                {
                    "name": c.get("name"),
                    "args": c.get("args"),
                    "result": tool_results.get(c.get("id"), "")[:200],
                }
            )
    return collected[-8:]


def _collect_actions(messages: list) -> list[dict[str, str]]:
    """Return action buttons included in booking lookup tool results."""
    call_names = {
        call.get("id"): call.get("name")
        for message in messages
        for call in (getattr(message, "tool_calls", None) or [])
    }
    for message in reversed(messages):
        if not isinstance(message, ToolMessage) or call_names.get(message.tool_call_id) not in {
            "get_booking", "get_booking_status"
        }:
            continue
        try:
            payload = json.loads(extract_text(message.content))
        except (TypeError, ValueError):
            continue
        actions = payload.get("actions") if isinstance(payload, dict) else None
        if isinstance(actions, list):
            return [
                {"label": str(action["label"]), "url": str(action["url"])}
                for action in actions
                if isinstance(action, dict) and action.get("label") and action.get("url")
            ]
    return []


def run_turn(session_id: str, text: str) -> dict:
    """
    Process one user message for a session.

    Returns {reply, awaiting_confirmation, actions, tool_calls}.
    """
    graph = get_graph()
    config = {"configurable": {"thread_id": session_id}}

    state = graph.get_state(config)
    is_interrupted = bool(getattr(state, "next", None))
    previous_messages = (getattr(state, "values", None) or {}).get("messages", [])
    previous_message_count = len(previous_messages)

    if is_interrupted:
        result = graph.invoke(Command(resume=text), config)
    else:
        result = graph.invoke(
            {
                "messages": [HumanMessage(content=text)],
                "session_id": session_id,
                "pending": None,
                "receipt_url": None,
                "actions": None,
                "reply_language": detect_latest_language([*previous_messages, HumanMessage(content=text)]),
            },
            config,
        )

    # Interrupt payload
    interrupts = result.get("__interrupt__") if isinstance(result, dict) else None
    if interrupts:
        payload = interrupts[0].value if hasattr(interrupts[0], "value") else interrupts[0]
        summary = payload.get("summary") if isinstance(payload, dict) else str(payload)
        return {
            "reply": _hide_urls(summary),
            "awaiting_confirmation": True,
            "actions": [],
            "tool_calls": [],
        }

    messages = result.get("messages") or []
    turn_messages = messages[previous_message_count:]
    reply = ""
    for m in reversed(messages):
        if isinstance(m, AIMessage) and not getattr(m, "tool_calls", None):
            reply = extract_text(m.content)
            break
        if isinstance(m, AIMessage):
            # AI message that also had tools — prefer final text if any
            t = extract_text(m.content)
            if t:
                reply = t
                break

    if not reply:
        reply = "How can I help you with your bus booking?"
    reply = _hide_urls(reply)

    return {
        "reply": reply,
        "awaiting_confirmation": False,
        "actions": result.get("actions") or _collect_actions(turn_messages),
        "tool_calls": _collect_tool_calls(turn_messages),
    }


def _hide_urls(text: str) -> str:
    """Keep link URLs in action data only, never in assistant message text."""
    return re.sub(r"https?://\S+", "", text).replace("\n\n\n", "\n\n").strip()
