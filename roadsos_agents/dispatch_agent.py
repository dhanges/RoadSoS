import sys
import os
import json
import asyncio

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from dotenv import load_dotenv
load_dotenv()
from agents.mcp import MCPServerStdio
from openai import AsyncOpenAI
from auth.utils import create_responder_token

client = AsyncOpenAI()

DISPATCH_SMS_PROMPT = """You are drafting an emergency dispatch message.
Service type:      {service_category}
Emergency report:  {report_summary}
Location:          {address}
Severity:          {severity_score}
Bystander contact: {bystander_name}, {bystander_phone}

Write a concise SMS for a {service_category} unit.
Communicate: situation, severity, location, what to expect, bystander contact.
Max 160 characters if possible. No preamble."""

ACCEPTANCE_TIMEOUT_MINUTES = 1

CATEGORY_TO_SERVICES = {
    "TRAUMA": ["AMBULANCE"],
    "FIRE":   ["FIRE", "AMBULANCE"],
    "THREAT": ["POLICE"],
    "MULTI":  ["AMBULANCE", "FIRE", "POLICE"]
}


async def run(report_id: str) -> None:

    BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    async with MCPServerStdio(params={"command": "python3", "args": [os.path.join(BASE_DIR, "mcp_servers/emergency_db/server.py")]}) as db_server, \
               MCPServerStdio(params={"command": "python3", "args": [os.path.join(BASE_DIR, "mcp_servers/dispatch/server.py")]}) as dispatch_server:
        # load report
        result = await db_server.call_tool("tool_get_report", {"report_id": report_id})
        report = json.loads(result.content[0].text)

        category = report["assessment"]["category"]

        # duplicate dispatch guard — check if all required categories already locked
        locked_categories = set(report.get("dispatch", {}).get("locked_categories", []))
        required_categories = set(CATEGORY_TO_SERVICES.get(category, ["AMBULANCE"]))
        if required_categories and required_categories.issubset(locked_categories):
            print("[Dispatch] All required categories already locked — aborting duplicate dispatch")
            return

        severity       = report["assessment"]["severity_score"]
        location       = report["location"]
        bystander      = report["bystander"]
        report_summary = report["report_summary"]

        # build service category list
        service_categories = list(CATEGORY_TO_SERVICES.get(category, ["AMBULANCE"]))
        if report["assessment"].get("escalation_police") and "POLICE" not in service_categories:
            print("[Dispatch] Police escalation flag set — adding POLICE")
            service_categories.append("POLICE")
        if report["assessment"].get("needs_towing"):
            print("[Dispatch] Towing flagged — adding TOWING")
            service_categories.append("TOWING")

        # skip already locked categories
        service_categories = [c for c in service_categories if c not in locked_categories]

        print(f"[Dispatch] Report loaded — category: {category}, severity: {severity}")
        print(f"[Dispatch] Querying service categories: {service_categories}")

        # query ranked services per category filtered by country
        country = location.get("country")
        services_by_category = {}
        for svc_cat in service_categories:
            result = await db_server.call_tool("tool_query_services", {
                "category": svc_cat,
                "lat": location["lat"],
                "lng": location["lng"],
                "country": country
            })
            if result.content:
                services = [json.loads(item.text) for item in result.content]
                services_by_category[svc_cat] = services

        if not services_by_category:
            print("[Dispatch] No services available. Aborting.")
            return

        print(f"[Dispatch] {sum(len(v) for v in services_by_category.values())} services found across {len(services_by_category)} categories")

        # generate base SMS
        prompt = DISPATCH_SMS_PROMPT.format(
            service_category=category,
            report_summary=report_summary,
            address=location["address"],
            severity_score=severity,
            bystander_name=bystander["name"],
            bystander_phone=bystander["phone"]
        )
        try:
            response = await client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=200,
                timeout=15,
            )
            base_sms = response.choices[0].message.content.strip()
        except Exception as e:
            # never block dispatch on the LLM — fall back to a plain template
            print(f"[Dispatch] SMS draft failed ({type(e).__name__}: {e}) — using template")
            base_sms = (f"ROADSOS {category} emergency, severity {severity}/10 at {location['address']}. "
                        f"Contact: {bystander['name']} {bystander['phone']}")
        print(f"[Dispatch] Base SMS drafted: {base_sms}")

        frontend_url = os.getenv("FRONTEND_URL", "http://localhost:3000")

        # dispatch each category independently and in parallel
        async def dispatch_category(svc_list, svc_cat):
            for service in svc_list:
                service_id   = str(service["id"])
                service_name = service["name"]
                phone        = service["phone"]

                sms_message = base_sms.replace(category, svc_cat) if svc_cat != category else base_sms
                token = create_responder_token(service_id, report_id)
                respond_url = f"{frontend_url}/respond/{token}"
                sms_with_link = f"{sms_message}\nRespond: {respond_url}"

                print(f"\n[Dispatch] [{svc_cat}] Contacting: {service_name} ({phone})")
                print(f"[Dispatch] [{svc_cat}] Respond URL: {respond_url}")

                await dispatch_server.call_tool("send_sms", {"phone": phone, "message": sms_with_link})
                await db_server.call_tool("push_to_report", {
                    "report_id": report_id,
                    "field": "dispatch.services_notified",
                    "value": service_id
                })
                await dispatch_server.call_tool("start_acceptance_timer", {
                    "report_id": report_id,
                    "service_id": service_id,
                    "timeout_minutes": ACCEPTANCE_TIMEOUT_MINUTES
                })

                print(f"[Dispatch] [{svc_cat}] Polling for acceptance (max {ACCEPTANCE_TIMEOUT_MINUTES} min)...")
                deadline = ACCEPTANCE_TIMEOUT_MINUTES * 60
                elapsed = 0
                accepted_flag = False

                while elapsed < deadline:
                    await asyncio.sleep(10)
                    elapsed += 10
                    status_result = await dispatch_server.call_tool("get_dispatch_status", {"report_id": report_id})
                    status = json.loads(status_result.content[0].text)
                    if service_id in status.get("services_accepted", []):
                        accepted_flag = True
                        break
                    if service_id in status.get("services_timed_out", []):
                        break

                if accepted_flag:
                    print(f"[Dispatch] [{svc_cat}] ✓ {service_name} accepted — locking {svc_cat}")
                    await dispatch_server.call_tool("cancel_timer", {"report_id": report_id})
                    await db_server.call_tool("push_to_report", {
                        "report_id": report_id,
                        "field": "dispatch.locked_categories",
                        "value": svc_cat
                    })
                    return True

                print(f"[Dispatch] [{svc_cat}] ✗ {service_name} timed out — trying next")

            print(f"[Dispatch] [{svc_cat}] All services exhausted")
            return False

        # run all categories in parallel
        tasks = [
            dispatch_category(svc_list, svc_cat)
            for svc_cat, svc_list in services_by_category.items()
        ]
        results = await asyncio.gather(*tasks)

        accepted_count = sum(1 for r in results if r)
        if accepted_count > 0:
            print(f"[Dispatch] ✓ {accepted_count}/{len(results)} categories accepted — dispatch complete")
        else:
            print("[Dispatch] All categories exhausted — no acceptance received")