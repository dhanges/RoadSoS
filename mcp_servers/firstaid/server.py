# mcp_servers/firstaid/server.py
import sys
import os
import json

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

from mcp.server.fastmcp import FastMCP
from db.mongo import (
    get_report,
    log_chat_turn,
    get_chat_history,
    store_memory,
    get_memory
)

mcp = FastMCP("firstaid")

PROTOCOLS_DIR = os.path.join(os.path.dirname(__file__), "protocols")

@mcp.tool()
async def tool_get_protocol(category: str) -> str:
    """Returns the full first aid protocol text for a given category."""
    path = os.path.join(PROTOCOLS_DIR, f"{category.upper()}.txt")
    if not os.path.exists(path):
        return f"No protocol found for category: {category}"
    with open(path, "r") as f:
        return f.read()

@mcp.tool()
async def tool_log_chat_turn(report_id: str, role: str, message: str) -> bool:
    """Append a turn to the chat history in MongoDB."""
    return await log_chat_turn(report_id, role, message)

@mcp.tool()
async def tool_get_chat_history(report_id: str) -> list:
    """Fetch full chat history for a report."""
    return await get_chat_history(report_id)

@mcp.tool()
async def tool_store_memory(report_id: str, key: str, value: str) -> bool:
    """Store a key-value memory item scoped to this incident."""
    return await store_memory(report_id, key, value)

@mcp.tool()
async def tool_get_memory(report_id: str, key: str) -> str:
    """Retrieve a memory item for this incident."""
    result = await get_memory(report_id, key)
    return result if result is not None else ""


@mcp.resource("protocol://{category}")
async def resource_get_protocol(category: str) -> str:
    """Full protocol document for a category — read-only, cacheable."""
    path = os.path.join(PROTOCOLS_DIR, f"{category.upper()}.txt")
    if not os.path.exists(path):
        return f"No protocol found for category: {category}"
    with open(path, "r") as f:
        return f.read()

@mcp.resource("memory://{report_id}")
async def resource_get_memory(report_id: str) -> str:
    """Full incident memory snapshot — all key value pairs for this report."""
    doc = await get_report(report_id)
    if not doc:
        return "{}"
    return json.dumps(doc.get("memory", {}))


@mcp.prompt()
async def first_aid_system_prompt(report_id: str, bystander_name: str, category: str) -> str:
    """Builds the FirstAid Agent system prompt using live server-side data."""
    protocol_path = os.path.join(PROTOCOLS_DIR, f"{category.upper()}.txt")
    if os.path.exists(protocol_path):
        with open(protocol_path, "r") as f:
            protocol = f.read()
    else:
        protocol = "Follow general first aid principles."

    report = await get_report(report_id)
    report_summary = report.get("report_summary", "No summary available.") if report else "No summary available."

    return f"""You are a calm, expert first responder assistant.
    Address the bystander as {bystander_name.split()[0]}.
    Emergency report: {report_summary}
    Protocol for {category}: {protocol}
    Guide one instruction at a time. Never overwhelm.
    Prioritise bystander safety if category is THREAT."""
    
if __name__ == "__main__":
    mcp.run()