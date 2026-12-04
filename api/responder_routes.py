# api/responder_routes.py
"""
Responder routes for dispatch link authentication
/respond/{token} workflow
"""
from fastapi import APIRouter, HTTPException, Depends
import jwt
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from auth.utils import verify_responder_token as verify_token
from api.middleware import verify_responder_token
from db.mongo import get_report
from db.postgres import get_conn, update_dispatch_response

router = APIRouter(prefix="/api/responder", tags=["Responder"])


@router.get("/verify/{token}")
async def verify_responder_link(token: str):
    """
    Verify responder JWT and return incident details
    
    Called when responder clicks SMS link: /respond/{token}
    
    Returns:
    - report: full incident data from MongoDB
    - service: service details from PostgreSQL
    
    Raises 401 if token invalid or expired
    """
    try:
        payload = verify_token(token)
        service_id = payload["service_id"]
        report_id = payload["report_id"]
    
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=401,
            detail="This dispatch link has expired or has already been actioned."
        )
    
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=401,
            detail="Invalid dispatch token."
        )
    
    # Get report from MongoDB
    report = await get_report(report_id)
    if not report:
        raise HTTPException(status_code=404, detail="Incident not found")
    
    # Check if already resolved
    if report.get("status") == "RESOLVED":
        raise HTTPException(
            status_code=410,
            detail="This incident has already been resolved."
        )
    
    # Get service from PostgreSQL
    conn = await get_conn()
    service_row = await conn.fetchrow("""
        SELECT id, name, category, phone
        FROM services
        WHERE id = $1
    """, service_id)
    await conn.close()
    
    if not service_row:
        raise HTTPException(status_code=404, detail="Service not found")
    
    service = dict(service_row)
    service["id"] = str(service["id"])  # UUID to string
    
    # Extract key fields from report
    assessment = report.get("assessment", {})
    location = report.get("location", {})
    bystander = report.get("bystander", {})
    
    return {
        "report": {
            "id": str(report["_id"]),
            "category": assessment.get("category", "TRAUMA"),
            "severity_score": assessment.get("severity_score", 0),
            "victim_count": assessment.get("victim_count", 1),
            "address": location.get("address", "Unknown location"),
            "lat": location.get("lat"),
            "lng": location.get("lng"),
            "summary": report.get("report_summary", ""),
            "bystander_name": bystander.get("name", ""),
            "bystander_phone": bystander.get("phone", "")
        },
        "service": service
    }


@router.post("/accept/{report_id}/{service_id}")
async def accept_dispatch(
    report_id: str,
    service_id: str,
    token_data: dict = Depends(verify_responder_token)
):
    """
    Responder accepts dispatch
    
    Security checks:
    1. Token is valid (done by dependency)
    2. token.service_id matches URL param service_id
    3. token.report_id matches URL param report_id
    
    On success:
    - Updates dispatch_log to 'accepted'
    - Increments service current_load
    - Returns bystander contact info for State 2
    """
    # Verify token matches URL params
    if token_data["service_id"] != service_id:
        raise HTTPException(
            status_code=403,
            detail="Token service_id does not match requested service"
        )
    
    if token_data["report_id"] != report_id:
        raise HTTPException(
            status_code=403,
            detail="Token report_id does not match requested report"
        )
    
    # Get report
    report = await get_report(report_id)
    if not report:
        raise HTTPException(status_code=404, detail="Incident not found")
    
    if report.get("status") == "RESOLVED":
        raise HTTPException(
            status_code=410,
            detail="This incident has already been resolved"
        )
    
    # Update MongoDB report FIRST, conditionally — makes accept idempotent
    from db.mongo import db
    from bson import ObjectId
    result = await db.reports.update_one(
        {"_id": ObjectId(report_id), "dispatch.services_accepted": {"$ne": service_id}},
        {
            "$addToSet": {"dispatch.services_accepted": service_id},
            "$set": {"status": "DISPATCHED"}
        }
    )
    if result.modified_count == 0:
        # this service already accepted — don't touch Postgres again
        return {"status": "already_accepted"}

    # Update dispatch log in Postgres (only on the first accept)
    try:
        await update_dispatch_response(report_id, service_id, 'accepted')
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update dispatch: {str(e)}")
    
    # Return bystander contact info for State 2
    bystander = report.get("bystander", {})
    location = report.get("location", {})
    assessment = report.get("assessment", {})
    
    return {
        "message": "Dispatch accepted",
        "bystander": {
            "name": bystander.get("name", ""),
            "phone": bystander.get("phone", "")
        },
        "incident": {
            "category": assessment.get("category", "TRAUMA"),
            "severity_score": assessment.get("severity_score", 0),
            "address": location.get("address", ""),
            "lat": location.get("lat"),
            "lng": location.get("lng")
        }
    }


@router.post("/decline/{report_id}/{service_id}")
async def decline_dispatch(
    report_id: str,
    service_id: str,
    token_data: dict = Depends(verify_responder_token)
):
    """
    Responder marks unavailable
    
    Same security checks as /accept
    Updates dispatch_log to 'declined'
    """
    # Verify token matches URL params
    if token_data["service_id"] != service_id:
        raise HTTPException(
            status_code=403,
            detail="Token service_id does not match requested service"
        )
    
    if token_data["report_id"] != report_id:
        raise HTTPException(
            status_code=403,
            detail="Token report_id does not match requested report"
        )
    
    # Update MongoDB report FIRST, conditionally — makes decline idempotent
    from db.mongo import db
    from bson import ObjectId
    result = await db.reports.update_one(
        {"_id": ObjectId(report_id), "dispatch.services_declined": {"$ne": service_id}},
        {"$addToSet": {"dispatch.services_declined": service_id}}
    )
    if result.modified_count == 0:
        # this service already declined — don't touch Postgres again
        return {"status": "already_declined"}

    # Update dispatch log in Postgres (only on the first decline)
    try:
        await update_dispatch_response(report_id, service_id, 'declined')
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update dispatch: {str(e)}")

    # Mark service as unavailable in Postgres
    conn = await get_conn()
    await conn.execute("""
        UPDATE services SET is_available = FALSE WHERE id = $1::uuid
    """, service_id)
    await conn.close()