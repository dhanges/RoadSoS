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
  "category": "one of: TRAUMA, FIRE, THREAT, or MULTI",
  "severity_score": 1-10,
  "victim_count":   int,
  "conscious":      boolean,
  "cv_notes":       "string | null — describe what you see in the image if provided",
  "vehicle_disabled": true/false — is the vehicle visibly wrecked or undriveable,
  "report_summary": "2-3 sentence plain english summary"
}}

Severity guide: 1-3 minor, 4-6 moderate, 7-8 serious, 9-10 critical
If an image is provided, use it to assess injury severity and vehicle condition.
vehicle_disabled should be true if the vehicle appears wrecked, deployed airbags, or undriveable."""

def _parse_json_response(raw: str) -> dict:
    """Strip markdown fences and parse JSON robustly."""
    raw = raw.strip()
    if "```" in raw:
        parts = raw.split("```")
        raw = parts[1]
        if raw.startswith("json"):
            raw = raw[4:]
    return json.loads(raw.strip())


EA_TIMEOUT_SECONDS = 15
VALID_CATEGORIES = {"TRAUMA", "FIRE", "THREAT", "MULTI"}


def _victims_from_answer(value) -> int:
    """Map the tapped victims option ('1', '2-3', '4+') or a number to an int."""
    v = str(value or "1").strip()
    if v == "2-3":
        return 3
    if v.endswith("+"):
        v = v[:-1]
    try:
        return max(1, int(v))
    except ValueError:
        return 1


def _fallback_assessment(answers: dict) -> dict:
    """Deterministic assessment built only from the bystander's tapped answers."""
    category = str(answers.get("category") or "TRAUMA").upper()
    if category not in VALID_CATEGORIES:
        category = "TRAUMA"
    unconscious = answers.get("conscious") == "no"
    bleeding = answers.get("bleeding") == "yes"
    victims = _victims_from_answer(answers.get("victims"))
    return {
        "category": category,
        "severity_score": 8 if (unconscious or bleeding) else 5,
        "victim_count": victims,
        "conscious": answers.get("conscious") == "yes",
        "cv_notes": None,
        "vehicle_disabled": False,
        "report_summary": (
            f"Automated fallback assessment (AI unavailable). Category: {category}, "
            f"victims: {answers.get('victims', 'unknown')}, conscious: {answers.get('conscious', 'unknown')}, "
            f"bleeding: {answers.get('bleeding', 'unknown')}."
        ),
        "source": "fallback",
    }


async def run(answers: dict, bystander: dict, location: dict, report_id: str = None, image_base64: str = None) -> str:
    prompt = EA_PROMPT.format(answers=json.dumps(answers, indent=2))

    if image_base64:
        messages = [{
            "role": "user",
            "content": [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{image_base64}"}}
            ]
        }]
    else:
        messages = [{"role": "user", "content": prompt}]

    try:
        response = await client.chat.completions.create(
            model="gpt-4o",  # vision requires gpt-4o, not mini
            messages=messages,
            max_tokens=1000,
            timeout=EA_TIMEOUT_SECONDS,
        )
        raw = response.choices[0].message.content
        assessment = _parse_json_response(raw)
        # fail over if required fields are missing/invalid, rather than crash later
        assessment["severity_score"] = int(assessment["severity_score"])
        assessment["victim_count"] = int(assessment["victim_count"])
        assessment["category"] = str(assessment["category"]).upper()
        _ = assessment["conscious"], assessment["report_summary"]  # KeyError -> fallback
        assessment["source"] = "llm"
    except Exception as e:
        print(f"[EA] OpenAI assessment failed ({type(e).__name__}: {e}) — using deterministic fallback")
        assessment = _fallback_assessment(answers)
    print(f"[EA] Assessment: {json.dumps(assessment, indent=2)}")

    escalation_police = False
    if assessment["severity_score"] >= 8:
        print("[EA] Severity >= 8 — flagging police escalation")
        escalation_police = True

    if assessment["victim_count"] >= 4:
        print("[EA] Victim count >= 4 — escalating to MULTI")
        assessment["category"] = "MULTI"

    if answers.get("needs_towing") == "yes":
        needs_towing = True
    elif answers.get("needs_towing") == "no":
        needs_towing = False
    elif assessment.get("vehicle_disabled") and assessment["category"] == "TRAUMA":
        needs_towing = True
    else:
        needs_towing = False

    if needs_towing:
        print("[EA] Towing flagged")

    BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

    async with MCPServerStdio(
        params={
            "command": "python3",
            "args": [os.path.join(BASE_DIR, "mcp_servers/emergency_db/server.py")]
        }
    ) as server:
        if report_id:
            # update only the assessment fields — don't overwrite the whole doc
            await server.call_tool("tool_update_report", {
                "report_id": report_id,
                "patch": {
                    "assessment": {
                        "category":          assessment["category"],
                        "severity_score":    assessment["severity_score"],
                        "victim_count":      assessment["victim_count"],
                        "conscious":         assessment["conscious"],
                        "escalation_police": escalation_police,
                        "answers":           answers,
                        "image_url":         None,
                        "cv_notes":          assessment.get("cv_notes"),
                        "needs_towing": needs_towing,
                        "source":       assessment["source"],
                    },
                    "report_summary": assessment["report_summary"],
                }
            })
            print(f"[EA] Report updated: {report_id}")
        else:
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
                    "needs_towing": needs_towing,
                    "source":       assessment["source"],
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
            result = await server.call_tool("tool_create_report", {"report_data": report_data})
            report_id = result.content[0].text.strip()
            print(f"[EA] Report created: {report_id}")

    return report_id