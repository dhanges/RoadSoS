
"""
Twilio inbound SMS webhook
Parses pipe-separated message from offline form and triggers the full pipeline
"""
from fastapi import APIRouter, Request, Response
from utils.country import detect_country

router = APIRouter(prefix="/api/sms", tags=["SMS"])


def parse_sms(body: str) -> dict | None:
    """
    Parse pipe-separated SMS from offline form.
    Format: ROADSOS|CATEGORY|ADDRESS|LAT,LNG|VICTIMS|CONSCIOUS|BLEEDING|NAME|PHONE

    Returns answers dict compatible with EA agent, or None if invalid.
    """
    parts = body.strip().split("|")
    if len(parts) < 2 or parts[0].upper() != "ROADSOS":
        return None
    if len(parts) > 9:
        # extra "|" inside the address (older offline clients): rejoin the middle
        parts = parts[:2] + ["/".join(parts[2:-6])] + parts[-6:]

    try:
        category  = parts[1].upper() if len(parts) > 1 else "TRAUMA"
        address   = parts[2]         if len(parts) > 2 else "Unknown"
        coords    = parts[3]         if len(parts) > 3 else "0,0"
        victims   = parts[4]         if len(parts) > 4 else "1"
        conscious = parts[5]         if len(parts) > 5 else "unknown"
        bleeding  = parts[6]         if len(parts) > 6 else "unknown"
        name      = parts[7]         if len(parts) > 7 else "Unknown"
        phone     = parts[8]         if len(parts) > 8 else ""

        lat, lng = 0.0, 0.0
        if "," in coords:
            lat_str, lng_str = coords.split(",", 1)
            lat = float(lat_str)
            lng = float(lng_str)

        return {
            "bystander": {"name": name, "phone": phone},
            "location": {
                "lat": lat,
                "lng": lng,
                "address": address,
                "country": detect_country(lat, lng)
            },
            "answers": {
                "category":  category,
                "victims":   victims,
                "conscious": conscious,
                "bleeding":  bleeding,
                "source":    "sms_offline"
            }
        }
    except Exception as e:
        print(f"[SMS Parser] Failed to parse: {e}")
        return None


# sender's phone prefix -> universal emergency number (longest prefix first)
_PREFIX_EMERGENCY = [("+971", "999"), ("+91", "112"), ("+44", "999"), ("+1", "911")]


def _local_emergency_number(phone: str) -> str:
    for prefix, number in _PREFIX_EMERGENCY:
        if (phone or "").startswith(prefix):
            return number
    return "112"


@router.post("/inbound")
async def inbound_sms(request: Request):
    """
    Twilio webhook — called when someone texts your Twilio number.
    Parses the message and triggers the full dispatch pipeline.
    """
    form = await request.form()
    body  = form.get("Body", "").strip()
    from_number = form.get("From", "")

    print(f"[SMS Inbound] From: {from_number} | Body: {body}")

    parsed = parse_sms(body)

    if not parsed:
        if body.upper().startswith("ROADSOS"):
            # looked like a RoadSOS report but couldn't be parsed — tell the sender to call
            number = _local_emergency_number(from_number)
            print(f"[SMS Inbound] Unparseable RoadSOS message — replying with call-{number} advice")
            return Response(
                content=f'''<?xml version="1.0"?>
<Response>
  <Message>RoadSOS could not read your emergency report. Please call {number} now.</Message>
</Response>''',
                media_type="application/xml"
            )
        print("[SMS Inbound] Not a RoadSOS message — ignoring")
        # return empty TwiML so Twilio doesn't retry
        return Response(
            content='<?xml version="1.0"?><Response></Response>',
            media_type="application/xml"
        )

    if not parsed["bystander"]["phone"]:
        parsed["bystander"]["phone"] = from_number

    print(f"[SMS Inbound] Parsed: category={parsed['answers']['category']} location={parsed['location']['address']}")

    # create report and trigger pipeline
    from db.mongo import create_report
    import asyncio

    report_data = {
        "status": "ACTIVE",
        "bystander": parsed["bystander"],
        "location": parsed["location"],
        "assessment": {
            "category":       parsed["answers"]["category"],
            "severity_score": 5,  # default — EA agent will reassess
            "victim_count":   1 if parsed["answers"]["victims"] == "1" else 3 if parsed["answers"]["victims"] == "2-3" else 5,
            "conscious":      parsed["answers"]["conscious"] == "yes",
            "bleeding":       parsed["answers"]["bleeding"] == "yes",
            "escalation_police": False,
            "needs_towing":   parsed["answers"]["category"] == "TOWING",
            "answers":        parsed["answers"],
            "image_url":      None,
            "cv_notes":       None,
            "source":         "sms_offline"
        },
        "report_summary": f"SMS emergency report from {parsed['bystander']['name']} at {parsed['location']['address']}. Category: {parsed['answers']['category']}.",
        "dispatch": {
            "locked": False,
            "locked_categories": [],
            "services_notified": [],
            "services_accepted": [],
            "services_declined": [],
            "services_timed_out": []
        },
        "memory": {
            "bystander_stress_level": None,
            "last_instruction_given": None,
            "victim_condition_update": None,
            "language_preference": None
        },
        "chat_history": []
    }

    report_id = await create_report(report_data)
    print(f"[SMS Inbound] Report created: {report_id}")

    # fire orchestrator in background
    async def run_pipeline():
        try:
            from orchestrator import run as orchestrator_run
            await orchestrator_run(
                parsed["answers"],
                parsed["bystander"],
                parsed["location"],
                report_id=report_id
            )
        except Exception as e:
            print(f"[SMS Inbound] Orchestrator error: {e}")

    asyncio.create_task(run_pipeline())

    # reply to bystander confirming receipt
    twiml = f'''<?xml version="1.0"?>
<Response>
  <Message>RoadSOS received your emergency report. Help is being dispatched to {parsed["location"]["address"]}. Report ID: {report_id[:8]}</Message>
</Response>'''

    return Response(content=twiml, media_type="application/xml")