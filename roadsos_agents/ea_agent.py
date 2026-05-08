import sys
import os
import json
import asyncio
from dotenv import load_dotenv
load_dotenv()
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from agents.mcp import MCPServerStdio
from openai import AsyncOpenAI

client = AsyncOpenAI()

EA_PROMPT = """You are a knowledgeable emergency analyst. Given the bystander's responses:
{answers}

Assess the situation and respond ONLY in JSON, no preamble:
{{
  "category":       "TRAUMA | FIRE | THREAT | MULTI",
  "severity_score": 1-10,
  "victim_count":   int,
  "conscious":      boolean,
  "cv_notes":       "string | null",
  "report_summary": "2-3 sentence plain english summary"
}}

Severity guide: 1-3 minor, 4-6 moderate, 7-8 serious, 9-10 critical"""


def _parse_json_response(raw: str) -> dict:
    """Strip markdown fences and parse JSON robustly."""
    raw = raw.strip()
    if "```" in raw:
        parts = raw.split("```")
        raw = parts[1]
        if raw.startswith("json"):
            raw = raw[4:]
    return json.loads(raw.strip())


async def run(answers: dict, bystander: dict, location: dict) -> str:
    """
    Run the EA Agent.
    answers:   bystander's form responses
    bystander: {"name": str, "phone": str}
    location:  {"lat": float, "lng": float, "address": str}
    Returns report_id string.
    """

    prompt = EA_PROMPT.format(answers=json.dumps(answers, indent=2))

    response = await client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt}],
        max_tokens=1000
    )

    raw = response.choices[0].message.content
    assessment = _parse_json_response(raw)
    print(f"[EA] Assessment: {json.dumps(assessment, indent=2)}")

    # apply escalation rules
    escalation_police = False  
    # severity >= 8 adds police regardless of category
    if assessment["severity_score"] >= 8:
        print("[EA] Severity >= 8 — flagging police escalation")
        escalation_police = True

    # victim count >= 4 overrides category to MULTI regardless of what was selected
    if assessment["victim_count"] >= 4:
        print("[EA] Victim count >= 4 — escalating to MULTI")
        assessment["category"] = "MULTI"

    # build a full report document
    report_data = {
        "status": "ACTIVE",
        "bystander": bystander,
        "location": location,
        "assessment": {
            "category":          assessment["category"],
            "severity_score":    assessment["severity_score"],
            "victim_count":      assessment["victim_count"],
            "conscious":         assessment["conscious"],
            "escalation_police": escalation_police,   
            "answers":           answers,
            "image_url":         None,
            "cv_notes":          assessment.get("cv_notes"),
        },
        "report_summary": assessment["report_summary"],
        "dispatch": {
            "locked":             False,
            "services_notified":  [],
            "services_accepted":  [],
            "services_declined":  [],
            "services_timed_out": []            
        },
        "memory": {
            "bystander_stress_level":  None,
            "last_instruction_given":  None,
            "victim_condition_update": None,
            "language_preference":     None
        },
        "chat_history": []
    }

    # call create_report on emergency-db MCP server
    async with MCPServerStdio(
        params={
            "command": "python3",
            "args": ["mcp_servers/emergency_db/server.py"]
        }
    ) as server:
        result = await server.call_tool("tool_create_report", {"report_data": report_data})
        report_id = result.content[0].text.strip()

    print(f"[EA] Report created: {report_id}")
    return report_id


