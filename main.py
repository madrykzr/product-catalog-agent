"""Chat with the agent.   python main.py     (type quit to stop)"""

from __future__ import annotations

import asyncio
import json
import sys
import uuid

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from agent.agent import build_agent


def describe(messages: list) -> list[str]:
    """Turn new messages into readable lines: tool calls, results, answers."""
    lines = []
    for message in messages:
        if isinstance(message, AIMessage):
            for call in message.tool_calls:
                args = json.dumps(call["args"], ensure_ascii=False)
                lines.append(f"  [tool call]   {call['name']}({args})")
            if str(message.text).strip():
                lines.append(f"Agent: {str(message.text).strip()}")
        elif isinstance(message, ToolMessage):
            lines.append(f"  [tool result] {message.content}")
    return lines


async def turn(agent, config, text: str) -> tuple[list[str], dict]:
    old = len((await agent.aget_state(config)).values.get("messages", []))
    state = await agent.ainvoke({"messages": [HumanMessage(text)]}, config)
    return describe(state["messages"][old + 1:]), state


async def chat() -> None:
    print("Loading the search model...")
    agent = build_agent()
    config = {"configurable": {"thread_id": str(uuid.uuid4())}}
    print("Ready. Type your request, or quit.")
    while True:
        try:
            text = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if text.lower() in {"quit", "exit"}:
            break
        if not text:
            continue
        try:
            lines, _ = await turn(agent, config, text)
        except Exception as error:  # keep the chat alive if Gemini is busy
            print(f"Sorry, that failed: {type(error).__name__}. Please try again.")
            print(str(error)[:300], file=sys.stderr)
            continue
        print("\n".join(lines))


if __name__ == "__main__":
    asyncio.run(chat())
