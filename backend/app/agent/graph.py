"""LangGraph StateGraph for the booking agent."""

from __future__ import annotations

import logging
import json
from typing import Annotated, Literal, TypedDict

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode
from langgraph.types import interrupt

from app.agent.llm import get_llm
from app.agent.prompts import (
    CANCELLED_TEXT,
    HOLD_EXPIRED_TEXT,
    build_cancellation_confirmation_text,
    build_confirmation_text,
    build_success_text,
    build_system_prompt,
    now_karachi,
)
from app.agent.tools import (
    ALL_TOOLS,
    INFO_TOOLS,
    cancel_booking as cancel_booking_tool,
    get_company_info,
    propose_booking,
)
from app.config import settings
from app.errors import HoldExpiredError, SeatUnavailableError
from app.services import booking, catalog

logger = logging.getLogger(__name__)

YES_WORDS = {
    "yes", "y", "ok", "okay", "confirm", "haan", "han", "ji", "ji haan",
    "theek hai", "done", "kar do", "book kar do",
}
NO_WORDS = {
    "no", "n", "cancel", "nahi", "nahin", "na", "mat karo", "rehne do",
}
PAYMENT_QUESTION_MARKERS = (
    "pay", "payment", "online", "cash", "card", "paisa", "paise", "paisy",
    "stripe", "safepay", "ادائیگی", "پیسے", "کارڈ", "آن لائن",
)


class BookingState(TypedDict):
    messages: Annotated[list, add_messages]
    session_id: str
    pending: dict | None
    receipt_url: str | None


def extract_text(content) -> str:
    """Gemini content can be a string or a list of blocks."""
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and block.get("type") == "text":
                parts.append(block.get("text", ""))
            elif hasattr(block, "text"):
                parts.append(getattr(block, "text") or "")
        return "".join(parts)
    return str(content)


def classify_confirmation(text: str) -> Literal["yes", "no", "unclear"]:
    cleaned = (text or "").strip().lower()
    if cleaned in YES_WORDS:
        return "yes"
    if cleaned in NO_WORDS:
        return "no"
    # LLM fallback for ambiguous answers
    try:
        llm = get_llm()
        resp = llm.invoke(
            [
                SystemMessage(
                    content="Classify the user reply about booking confirmation. "
                    "Answer with exactly one word: YES, NO, or UNCLEAR."
                ),
                HumanMessage(content=text),
            ]
        )
        answer = extract_text(resp.content).strip().upper()
        if answer.startswith("YES"):
            return "yes"
        if answer.startswith("NO"):
            return "no"
    except Exception:
        logger.exception("Confirmation classification LLM failed")
    return "unclear"


def is_payment_question(text: str) -> bool:
    normalized = (text or "").strip().lower()
    return any(marker in normalized for marker in PAYMENT_QUESTION_MARKERS)


def build_graph(checkpointer=None):
    """Compile the booking agent graph."""
    llm = get_llm()
    llm_with_tools = llm.bind_tools(ALL_TOOLS)
    llm_with_info_tools = llm.bind_tools(INFO_TOOLS)
    info_tools_by_name = {tool.name: tool for tool in INFO_TOOLS}

    def answer_confirmation_question(state: BookingState, question: str) -> str:
        prompt = build_system_prompt(now=now_karachi(), company=settings.COMPANY_NAME)
        prompt += (
            "\nThe user has an active booking confirmation pending. They asked a question instead of "
            "confirming or cancelling. Answer only that question using information tools, do not "
            "confirm/cancel or modify the booking, and do not ask them to re-enter booking details."
        )
        if is_payment_question(question):
            payment_policy = get_company_info.invoke({"topic": "payment"})
            prompt += (
                "\nAuthoritative result from get_company_info('payment'): "
                + json.dumps(payment_policy, ensure_ascii=False, default=str)
            )
        messages = [SystemMessage(content=prompt), *state["messages"], HumanMessage(content=question)]

        for _ in range(3):
            response = llm_with_info_tools.invoke(messages)
            tool_calls = getattr(response, "tool_calls", None) or []
            if not tool_calls:
                answer = extract_text(response.content).strip()
                if answer:
                    return answer
                break

            messages.append(response)
            for call in tool_calls:
                tool = info_tools_by_name.get(call.get("name"))
                if tool is None:
                    result = "ERROR: This information is not available."
                else:
                    try:
                        result = tool.invoke(call.get("args") or {})
                    except Exception as exc:
                        result = f"ERROR: {exc}"
                messages.append(
                    ToolMessage(
                        content=json.dumps(result, ensure_ascii=False, default=str),
                        tool_call_id=call["id"],
                    )
                )

        return "I can help answer that. Your booking is still waiting for confirmation."

    def agent_node(state: BookingState):
        prompt = build_system_prompt(now=now_karachi(), company=settings.COMPANY_NAME)
        sys = SystemMessage(content=prompt)
        # Retry transient failures lightly
        last_err = None
        for attempt in range(3):
            try:
                ai = llm_with_tools.invoke([sys] + list(state["messages"]))
                return {"messages": [ai]}
            except Exception as e:
                last_err = e
                logger.warning("LLM invoke failed (attempt %s): %s", attempt + 1, e)
        return {
            "messages": [
                AIMessage(
                    content="Sorry, I am having trouble reaching the booking assistant right now. Please try again in a moment."
                )
            ]
        }

    def route_after_agent(state: BookingState):
        last = state["messages"][-1]
        calls = getattr(last, "tool_calls", None) or []
        if any(c.get("name") == "cancel_booking" for c in calls):
            return "prepare_cancel"
        if not calls:
            return END
        if any(c.get("name") == "propose_booking" for c in calls):
            return "prepare_booking"
        return "info_tools"

    def prepare_cancel_node(state: BookingState):
        last = state["messages"][-1]
        call = next(c for c in last.tool_calls if c["name"] == "cancel_booking")
        code = str(call.get("args", {}).get("booking_code") or "").strip()

        try:
            existing = booking.get_booking(code)
            policy = get_company_info.invoke({"topic": "refund"})
            if not isinstance(policy, dict) or not policy.get("content"):
                detail = policy if isinstance(policy, str) else "Refund policy is unavailable."
                raise ValueError(f"Cannot start cancellation without the refund policy: {detail}")
        except Exception as exc:
            return {
                "messages": [
                    ToolMessage(content=f"ERROR: {exc}", tool_call_id=call["id"])
                ]
            }

        if existing["status"] == "cancelled":
            result = {"booking_code": existing["booking_code"], "status": "cancelled", "already_cancelled": True}
            return {"messages": [ToolMessage(content=json.dumps(result), tool_call_id=call["id"])]}

        latest_user_message = next(
            (message for message in reversed(state["messages"]) if isinstance(message, HumanMessage)),
            HumanMessage(content=""),
        )
        summary = build_cancellation_confirmation_text(
            existing, str(policy["content"]), extract_text(latest_user_message.content)
        )
        # Keep interrupt outside exception handlers; LangGraph uses an internal exception to pause execution.
        answer = interrupt({"type": "confirm_cancellation", "summary": summary})
        decision = classify_confirmation(str(answer))
        while decision == "unclear":
            answer = interrupt(
                {
                    "type": "confirm_cancellation",
                    "summary": f"{summary}\nPlease reply yes or no.",
                }
            )
            decision = classify_confirmation(str(answer))

        if decision == "no":
            result = {
                "booking_code": existing["booking_code"],
                "status": existing["status"],
                "cancelled": False,
                "message": "The user declined cancellation; the booking and seats are unchanged.",
            }
        else:
            # The model cannot bypass the interrupt above; only this confirmed branch sets confirmed=True.
            result = cancel_booking_tool.invoke({"booking_code": code, "confirmed": True})
        content = json.dumps(result, ensure_ascii=False, default=str)

        return {"messages": [ToolMessage(content=content, tool_call_id=call["id"])]}

    def prepare_booking_node(state: BookingState):
        last = state["messages"][-1]
        call = next(c for c in last.tool_calls if c["name"] == "propose_booking")
        a = call["args"]
        try:
            seat_numbers = a.get("seat_numbers") or []
            if isinstance(seat_numbers, str):
                seat_numbers = [int(x) for x in seat_numbers.replace("[", "").replace("]", "").split(",") if x.strip()]
            held = booking.hold_seats(
                int(a["trip_id"]),
                [int(s) for s in seat_numbers],
                held_by=state["session_id"],
            )
        except SeatUnavailableError as e:
            return {
                "pending": None,
                "messages": [
                    ToolMessage(content="ERROR: " + str(e), tool_call_id=call["id"])
                ],
            }
        except Exception as e:
            return {
                "pending": None,
                "messages": [
                    ToolMessage(content="ERROR: " + str(e), tool_call_id=call["id"])
                ],
            }

        trip = catalog.get_trip(int(a["trip_id"]))
        summary = build_confirmation_text(trip, held, a)
        pending = {
            "trip_id": int(a["trip_id"]),
            "seat_numbers": [int(s) for s in held["seats"]],
            "passenger_name": a.get("passenger_name") or "",
            "passenger_phone": a.get("passenger_phone") or "",
            "summary": summary,
        }
        return {
            "pending": pending,
            "messages": [
                ToolMessage(
                    content="Seats held. Waiting for user confirmation.",
                    tool_call_id=call["id"],
                )
            ],
        }

    def after_prepare(state: BookingState):
        return "confirm" if state.get("pending") else "agent"

    def confirm_node(state: BookingState):
        # Side-effect-free before interrupt so resume re-runs cleanly
        answer = interrupt(
            {"type": "confirm_booking", "summary": state["pending"]["summary"]}
        )
        decision = classify_confirmation(str(answer))
        # Answer questions without releasing the hold or changing the pending booking.
        while decision == "unclear":
            response = answer_confirmation_question(state, str(answer))
            answer = interrupt(
                {
                    "type": "confirm_booking",
                    "summary": f"{response}\n\n{state['pending']['summary']}\nPlease reply yes or no.",
                }
            )
            decision = classify_confirmation(str(answer))

        p = state["pending"]
        if decision == "yes":
            try:
                phone = p.get("passenger_phone") or state["session_id"]
                # Session ids are UUIDs — if not a phone, use a demo phone
                if not str(phone).startswith("+92") and not str(phone).startswith("03"):
                    phone = "03001234567"
                b = booking.confirm_booking(
                    p["trip_id"],
                    p["seat_numbers"],
                    state["session_id"],
                    p["passenger_name"],
                    phone,
                )
                text = build_success_text(b)
                return {
                    "pending": None,
                    "receipt_url": b.get("receipt_url"),
                    "messages": [AIMessage(content=text)],
                }
            except (HoldExpiredError, SeatUnavailableError):
                return {
                    "pending": None,
                    "messages": [AIMessage(content=HOLD_EXPIRED_TEXT)],
                }

        booking.release_seats(p["trip_id"], p["seat_numbers"], state["session_id"])
        return {
            "pending": None,
            "messages": [AIMessage(content=CANCELLED_TEXT)],
        }

    g = StateGraph(BookingState)
    g.add_node("agent", agent_node)
    g.add_node("info_tools", ToolNode(INFO_TOOLS))
    g.add_node("prepare_booking", prepare_booking_node)
    g.add_node("prepare_cancel", prepare_cancel_node)
    g.add_node("confirm", confirm_node)
    g.add_edge(START, "agent")
    g.add_conditional_edges(
        "agent",
        route_after_agent,
        {
            "info_tools": "info_tools",
            "prepare_booking": "prepare_booking",
            "prepare_cancel": "prepare_cancel",
            END: END,
        },
    )
    g.add_edge("info_tools", "agent")
    g.add_edge("prepare_cancel", "agent")
    g.add_conditional_edges(
        "prepare_booking",
        after_prepare,
        {"confirm": "confirm", "agent": "agent"},
    )
    g.add_edge("confirm", END)

    return g.compile(checkpointer=checkpointer)
