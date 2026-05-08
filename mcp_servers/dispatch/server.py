import sys
import os
import asyncio
import uuid

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

from mcp.server.fastmcp import FastMCP
from db.mongo import get_report, update_report, mongo_push

mcp = FastMCP("dispatch")

_timers: dict[str, asyncio.Task] = {}

CATEGORY_TO_SERVICES = {
    "TRAUMA": ["AMBULANCE"],
    "FIRE":   ["FIRE", "AMBULANCE"],
    "THREAT": ["POLICE"],
    "MULTI":  ["AMBULANCE", "FIRE", "POLICE"]
}


@mcp.tool()
async def send_sms(phone: str, message: str) -> bool:
    """Send an SMS to a responder. *stub — prints to console*"""
    print(f"\n[SMS STUB] To: {phone}\n{message}\n")
    return True


@mcp.tool()
async def start_acceptance_timer(report_id: str, service_id: str, timeout_minutes: int) -> str:
    """Start acceptance countdown for a dispatched service."""
    async def _timer():
        await asyncio.sleep(timeout_minutes * 60)
        report = await get_report(report_id)
        if not report:
            return
        # skip timed_out write if service already accepted
        accepted = report.get("dispatch", {}).get("services_accepted", [])
        if service_id in accepted:
            return
        # atomically push to timed_out 
        await mongo_push(report_id, "dispatch.services_timed_out", service_id)
        print(f"[TIMER] Timed out: service {service_id} for report {report_id}")

    # cancel any existing timer for this report before starting a new one
    if report_id in _timers:
        _timers[report_id].cancel()

    task = asyncio.create_task(_timer())
    _timers[report_id] = task
    return f"Timer started: {timeout_minutes} min for service {service_id}"


@mcp.tool()
async def cancel_timer(report_id: str) -> bool:
    """Cancel the acceptance timer when a service accepts."""
    if report_id in _timers:
        _timers[report_id].cancel()
        del _timers[report_id]
        return True
    return False


@mcp.tool()
async def get_dispatch_status(report_id: str) -> dict:
    """Returns notified / accepted / declined / timed_out lists for a report."""
    report = await get_report(report_id)
    if not report:
        return {}
    return report.get("dispatch", {})


@mcp.tool()
async def lock_category(report_id: str) -> bool:
    """Prevent duplicate dispatch. Sets dispatch.locked = true in MongoDB."""
    return await update_report(report_id, {"dispatch.locked": True})


@mcp.tool()
async def push_to_report(report_id: str, field: str, value: str) -> bool:
    """Atomically push a value to an array field in MongoDB.
    e.g. field='dispatch.services_notified', value='some-service-id'
    """
    return await mongo_push(report_id, field, value)


@mcp.tool()
async def get_next_service(report_id: str) -> dict:
    """Returns next uncontacted ranked service. Returns empty dict if list exhausted."""
    report = await get_report(report_id)
    if not report:
        return {}

    dispatch  = report.get("dispatch", {})
    contacted = set(
        dispatch.get("services_notified", []) +
        dispatch.get("services_accepted",  []) +
        dispatch.get("services_declined",  []) +
        dispatch.get("services_timed_out", [])
    )

    from db.postgres import query_services
    location  = report.get("location", {})
    category  = report.get("assessment", {}).get("category", "TRAUMA")
    svc_types = CATEGORY_TO_SERVICES.get(category, ["AMBULANCE"])

    for svc_type in svc_types:
        services = await query_services(svc_type, location["lat"], location["lng"])
        for s in services:
            sid = str(s["id"])
            if sid not in contacted:
                return {k: str(v) if isinstance(v, uuid.UUID) else v for k, v in s.items()}

    return {}  # all services exhausted


# ── ENTRY POINT ────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    mcp.run()