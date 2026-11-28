"""One Gemini call to verify the API key and model name."""

from __future__ import annotations

from langchain_core.messages import HumanMessage

from app.agent.llm import get_llm
from app.agent.tools import search_routes


def main():
    llm = get_llm()
    print("1) Hello test...")
    resp = llm.invoke([HumanMessage(content="Say hello in one short sentence.")])
    print("   ", resp.content)

    print("2) Tool-calling test...")
    llm_tools = llm.bind_tools([search_routes])
    resp2 = llm_tools.invoke(
        [HumanMessage(content="Is there a bus from Islamabad to Lahore? Use the tool.")]
    )
    print("   content:", resp2.content)
    print("   tool_calls:", getattr(resp2, "tool_calls", None))
    print("OK")


if __name__ == "__main__":
    main()
