import sys
import os
import json
import asyncio

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from dotenv import load_dotenv
load_dotenv()

from agents.mcp import MCPServerStdio
from openai import AsyncOpenAI

client = AsyncOpenAI()

CONDITION_SIGNALS = [
    "worse", "better", "stopped breathing", "unconscious", "woke up",
    "bleeding more", "bleeding stopped", "not responding", "responsive",
    "breathing again", "pulse", "collapsed", "seizure", "vomiting"
]

STRESS_SIGNALS    = ["scared", "panic", "help", "dying", "blood", "bad", "please"]
CONFUSION_SIGNALS = ["what", "how", "don't understand", "again", "what do i do", "unclear", "repeat"]


async def init(report_id: str, db_server, firstaid_server) -> tuple[str, str, str]:
    """Load report context and fetch the system prompt from firstaid server."""

    result = await db_server.call_tool("tool_get_report", {"report_id": report_id})
    report = json.loads(result.content[0].text)

    bystander_name = report["bystander"]["name"]
    category       = report["assessment"]["category"]

    print(f"[FirstAid] Report loaded. Category: {category}, Bystander: {bystander_name}")

    prompt_result = await firstaid_server.get_prompt("first_aid_system_prompt", {
        "report_id":      report_id,
        "bystander_name": bystander_name,
        "category":       category
    })

    system_prompt = prompt_result.messages[0].content.text
    print(f"[FirstAid] System prompt loaded ({len(system_prompt)} chars)")

    return bystander_name, category, system_prompt


async def chat_turn(
    report_id: str,
    user_message: str,
    system_prompt: str,
    db_server,
    firstaid_server
) -> str:
    """Process one chat turn."""

    # fetch history before logging this turn
    history_result = await firstaid_server.call_tool("tool_get_chat_history", {"report_id": report_id})
    history = []
    for item in history_result.content:
        try:
            history.append(json.loads(item.text))
        except (json.JSONDecodeError, AttributeError):
            continue

    # message is the histoy plus current message
    messages = [{"role": "system", "content": system_prompt}]
    for turn in history:
        messages.append({"role": turn["role"], "content": turn["message"]})
    messages.append({"role": "user", "content": user_message})

    # call OpenAI
    response = await client.chat.completions.create(
        model="gpt-4o-mini",
        messages=messages,
        max_tokens=500
    )
    assistant_message = response.choices[0].message.content.strip()

    # log both turns now that we have the response
    await firstaid_server.call_tool("tool_log_chat_turn", {
        "report_id": report_id,
        "role":      "user",
        "message":   user_message
    })
    await firstaid_server.call_tool("tool_log_chat_turn", {
        "report_id": report_id,
        "role":      "assistant",
        "message":   assistant_message
    })

    # update memory
    msg_lower = user_message.lower()

    stress = "high" if any(w in msg_lower for w in STRESS_SIGNALS) else "moderate"
    await firstaid_server.call_tool("tool_store_memory", {
        "report_id": report_id,
        "key":       "bystander_stress_level",
        "value":     stress
    })
    #writing in every turn to bring this feature to tracer
    confused = any(w in msg_lower for w in CONFUSION_SIGNALS)
    await firstaid_server.call_tool("tool_store_memory", {
        "report_id": report_id,
        "key":       "bystander_confused",
        "value":     "true" if confused else "false"
    })

    # last instruction, store only 100 characters
    await firstaid_server.call_tool("tool_store_memory", {
        "report_id": report_id,
        "key":       "last_instruction_given",
        "value":     assistant_message[:100]
    })

    # victim condition is only updated when bystander signals a change
    if any(signal in msg_lower for signal in CONDITION_SIGNALS):
        await firstaid_server.call_tool("tool_store_memory", {
            "report_id": report_id,
            "key":       "victim_condition_update",
            "value":     user_message[:200]
        })

    return assistant_message


async def run(report_id: str) -> None:
    """Run the FirstAid Agent chat loop."""

    BBASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    async with MCPServerStdio(params={"command": "python3", "args": [os.path.join(BASE_DIR, "mcp_servers/emergency_db/server.py")]}) as db_server, \
               MCPServerStdio(params={"command": "python3", "args": [os.path.join(BASE_DIR, "mcp_servers/firstaid/server.py")]}) as firstaid_server:
        bystander_name, category, system_prompt = await init(report_id, db_server, firstaid_server)
        print(f"\n[FirstAid] Starting chat session for {bystander_name} — {category} incident")
        print("[FirstAid] Type 'quit' to end session\n")

        while True:
            user_input = input(f"{bystander_name.split()[0]}: ").strip()

            if not user_input:
                continue

            if user_input.lower() == "quit":
                print("[FirstAid] Session ended.")
                break

            response = await chat_turn(
                report_id=report_id,
                user_message=user_input,
                system_prompt=system_prompt,
                db_server=db_server,
                firstaid_server=firstaid_server
            )

            print(f"\nFirstAid Agent: {response}\n")


