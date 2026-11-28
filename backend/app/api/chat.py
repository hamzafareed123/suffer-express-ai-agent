"""Chat endpoint — wired to the LangGraph agent."""

from __future__ import annotations

from fastapi import APIRouter

from app.schemas import ChatRequest, ChatResponse

router = APIRouter(prefix="/api", tags=["chat"])


@router.post("/chat", response_model=ChatResponse)
def chat(body: ChatRequest):
    # Imported lazily so the API can boot without an LLM key during early setup.
    from app.agent.runner import run_turn

    result = run_turn(body.session_id, body.message)
    return ChatResponse(
        reply=result.get("reply", ""),
        awaiting_confirmation=bool(result.get("awaiting_confirmation")),
        receipt_url=result.get("receipt_url"),
        tool_calls=result.get("tool_calls") or [],
    )
