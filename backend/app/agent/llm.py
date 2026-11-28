"""LLM factory — AI Studio now, Vertex AI branch for Phase 2."""

from __future__ import annotations

from langchain_google_genai import ChatGoogleGenerativeAI

from app.config import settings


def get_llm():
    """
    Return a chat model based on LLM_PROVIDER.

    Only this module may import model classes directly.
    """
    provider = (settings.LLM_PROVIDER or "ai_studio").lower()

    if provider == "ai_studio":
        return ChatGoogleGenerativeAI(
            model=settings.GEMINI_MODEL,
            google_api_key=settings.GOOGLE_API_KEY,
            temperature=0.2,
        )

    if provider == "vertex":
        # Phase 2: switch to Vertex AI / ChatGoogleGenerativeAI with vertexai=True
        raise NotImplementedError(
            "Vertex AI provider is Phase 2. Set LLM_PROVIDER=ai_studio for Phase 1."
        )

    raise ValueError(f"Unknown LLM_PROVIDER: {provider}")
