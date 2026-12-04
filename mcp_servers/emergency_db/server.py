import sys
import os
import json

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

from mcp.server.fastmcp import FastMCP
from db.mongo import create_report, get_report, update_report, mongo_push
from db.postgres import query_services, get_conn

mcp = FastMCP("emergency-db")


@mcp.tool()
async def tool_create_report(report_data: dict) -> str:
    """Write a new emergency report to MongoDB. Returns report_id."""
    return await create_report(report_data)


@mcp.tool()
async def tool_get_report(report_id: str) -> dict:
    """Fetch a full report document by ID."""
    return await get_report(report_id)


@mcp.tool()
async def tool_update_report(report_id: str, patch: dict) -> bool:
    """Patch any fields on an existing report using $set."""
    return await update_report(report_id, patch)


@mcp.tool()
async def push_to_report(report_id: str, field: str, value: str) -> bool:
    """Atomically push a value to an array field in MongoDB.
    e.g. field='dispatch.services_notified', value='some-service-id'
    """
    return await mongo_push(report_id, field, value)


@mcp.tool()
async def tool_query_services(category: str, lat: float, lng: float, country: str | None = None) -> list:
    """Run the ranked Postgres services query. Returns top 3 services.
    If country is given (e.g. 'IN'), only services in that country are returned."""
    results = await query_services(category, lat, lng, country=country)
    return [
        {k: str(v) if not isinstance(v, (int, float, bool, str, type(None))) else v
         for k, v in row.items()}
        for row in results
    ]


@mcp.tool()
async def tool_update_service_status(service_id: str, status: str) -> bool:
    """Mark a service as accepted, declined, or en_route."""
    conn = await get_conn()
    result = await conn.execute(
        "UPDATE services SET is_available = $1 WHERE id = $2::uuid",
        status != "declined",
        service_id
    )
    await conn.close()
    return result == "UPDATE 1"


@mcp.resource("report://{report_id}")
async def resource_get_report(report_id: str) -> str:
    """Live snapshot of a report — read-only."""
    doc = await get_report(report_id)
    return json.dumps(doc)


@mcp.resource("services://available")
async def resource_get_available_services() -> str:
    """Full list of currently available services — read-only."""
    conn = await get_conn()
    rows = await conn.fetch("SELECT * FROM services WHERE is_available = TRUE")
    await conn.close()
    return json.dumps([
        {k: str(v) if not isinstance(v, (int, float, bool, str, type(None))) else v
         for k, v in dict(r).items()}
        for r in rows
    ])


if __name__ == "__main__":
    mcp.run()