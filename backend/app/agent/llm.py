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
        project = settings.GOOGLE_CLOUD_PROJECT.strip()
        if not project:
            raise ValueError("GOOGLE_CLOUD_PROJECT is required when LLM_PROVIDER=vertex")
        return ChatGoogleGenerativeAI(
            model=settings.GEMINI_MODEL,
            project=project,
            location=settings.GOOGLE_CLOUD_LOCATION,
            vertexai=True,
        )

    raise ValueError(f"Unknown LLM_PROVIDER: {provider}")
