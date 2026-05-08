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

    async with MCPServerStdio(params={"command": "python3", "args": ["mcp_servers/emergency_db/server.py"]}) as db_server, \
               MCPServerStdio(params={"command": "python3", "args": ["mcp_servers/dispatch/server.py"]}) as dispatch_server:

        # load report
        result = await db_server.call_tool("tool_get_report", {"report_id": report_id})
        report = json.loads(result.content[0].text)

        # duplicate dispatch guard
        if report.get("dispatch", {}).get("locked"):
            print("[Dispatch] Category already locked — aborting duplicate dispatch")
            return

        category       = report["assessment"]["category"]
        severity       = report["assessment"]["severity_score"]
        location       = report["location"]
        bystander      = report["bystander"]
        report_summary = report["report_summary"]

        # build service list
        service_categories = CATEGORY_TO_SERVICES.get(category, ["AMBULANCE"])
        if report["assessment"].get("escalation_police") and "POLICE" not in service_categories:
            print("[Dispatch] Police escalation flag set — adding POLICE to dispatch list")
            service_categories.append("POLICE")

        print(f"[Dispatch] Report loaded — category: {category}, severity: {severity}")
        print(f"[Dispatch] Querying service categories: {service_categories}")

        # query ranked services for all relevant categories
        all_services = []
        for svc_cat in service_categories:
            result = await db_server.call_tool("tool_query_services", {
                "category": svc_cat,
                "lat": location["lat"],
                "lng": location["lng"]
            })
            if result.content:
                services = [json.loads(item.text) for item in result.content]
                all_services.extend(services)

        if not all_services:
            print("[Dispatch] No services available. Aborting.")
            return

        print(f"[Dispatch] {len(all_services)} services found")

        # generate base SMS
        prompt = DISPATCH_SMS_PROMPT.format(
            service_category=category,
            report_summary=report_summary,
            address=location["address"],
            severity_score=severity,
            bystander_name=bystander["name"],
            bystander_phone=bystander["phone"]
        )

        response = await client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=200
        )
        base_sms = response.choices[0].message.content.strip()
        print(f"[Dispatch] Base SMS drafted: {base_sms}")

        # dispatch loop, send SMS and poll for acceptance, retry on timeout
        for service in all_services:
            service_id   = str(service["id"])
            service_name = service["name"]
            phone        = service["phone"]
            svc_type     = service.get("category", category)

            sms_message = base_sms.replace(category, svc_type) if svc_type != category else base_sms

            print(f"\n[Dispatch] Contacting: {service_name} ({phone})")

            await dispatch_server.call_tool("send_sms", {
                "phone": phone,
                "message": sms_message
            })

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

            print(f"[Dispatch] Polling for acceptance (max {ACCEPTANCE_TIMEOUT_MINUTES} min)...")
            deadline      = ACCEPTANCE_TIMEOUT_MINUTES * 60
            elapsed       = 0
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
                print(f"[Dispatch] ✓ {service_name} accepted — locking category")
                await dispatch_server.call_tool("cancel_timer", {"report_id": report_id})
                await dispatch_server.call_tool("lock_category", {"report_id": report_id})
                return

            print(f"[Dispatch] ✗ {service_name} timed out — trying next service")

        print("[Dispatch] All services exhausted — no acceptance received")



