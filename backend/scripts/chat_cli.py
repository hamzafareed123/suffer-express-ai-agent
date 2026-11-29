"""Interactive terminal chat with the agent. Usage: python -m scripts.chat_cli [session_id]"""

from __future__ import annotations

import sys

from app.agent.runner import close_agent, init_agent, run_turn
from app.db import close_pool, open_pool


def main():
    session_id = sys.argv[1] if len(sys.argv) > 1 else "cli-chat-1"
    open_pool()
    try:
        print("Initialising agent...")
        init_agent()
        print(f"Safar Express chat (session={session_id}). Type quit to exit.\n")

        while True:
            try:
                text = input("You: ").strip()
            except (EOFError, KeyboardInterrupt):
                break
            if not text or text.lower() in {"quit", "exit", "q"}:
                break
            result = run_turn(session_id, text)
            print(f"Agent: {result['reply']}")
            if result.get("awaiting_confirmation"):
                print("  [awaiting confirmation — reply yes/no]")
            if result.get("receipt_url"):
                print(f"  Receipt: {result['receipt_url']}")
            if result.get("tool_calls"):
                print("  Tools:", [t.get("name") for t in result["tool_calls"]])
            print()
    finally:
        close_agent()
        close_pool()


if __name__ == "__main__":
    main()
