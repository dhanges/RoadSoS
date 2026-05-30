# tracer/api.py
"""
RoadSOS Tracer Dashboard API
Real-time analytics and incident monitoring
"""
from dotenv import load_dotenv
import os
load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "../.env"))

from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional
from datetime import datetime, timedelta, timezone
import sys
import asyncio
import base64

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from db.mongo import reports, db
from db.postgres import get_conn
from bson import ObjectId
from agents.mcp import MCPServerStdio

# Import auth routes
from api.auth_routes import router as auth_router
from api.responder_routes import router as responder_router

app = FastAPI(title="RoadSOS Tracer API")

# CORS for React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[os.getenv("FRONTEND_URL", "http://localhost:3000")],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(responder_router)
from api.sms_inbound import router as sms_router
app.include_router(sms_router)

class ReportRequest(BaseModel):
    bystander: dict
    location: dict
    answers: dict
class ChatRequest(BaseModel):
    report_id: str
    message: str
@app.get("/")
async def root():
    return {"status": "online", "service": "RoadSOS Tracer API"}

@app.get("/api/stats/overview")
async def get_overview_stats():
    total = await reports.count_documents({})
    active = await reports.count_documents({"status": "ACTIVE"})
    dispatched = await reports.count_documents({"status": "DISPATCHED"})
    resolved = await reports.count_documents({"status": "RESOLVED"})
    pipeline = [{"$group": {"_id": "$assessment.category", "count": {"$sum": 1}}}]
    by_category = {doc["_id"]: doc["count"] for doc in await reports.aggregate(pipeline).to_list(100)}
    avg_severity_result = await reports.aggregate([
        {"$group": {"_id": None, "avg": {"$avg": "$assessment.severity_score"}}}
    ]).to_list(1)
    avg_severity = round(avg_severity_result[0]["avg"], 1) if avg_severity_result else 0
    return {
        "total_incidents": total,
        "active": active,
        "dispatched": dispatched,
        "resolved": resolved,
        "by_category": by_category,
        "avg_severity": avg_severity,
        "last_updated": datetime.utcnow().isoformat()
    }

@app.get("/api/stats/timeline")
async def get_timeline_stats(days: int = 7):
    start_date = datetime.now(timezone.utc) - timedelta(days=days)
    pipeline = [
        {"$match": {"timestamp": {"$gte": start_date}}},
        {"$group": {
            "_id": {"$dateToString": {"format": "%Y-%m-%d", "date": "$timestamp"}},
            "count": {"$sum": 1}
        }},
        {"$sort": {"_id": 1}}
    ]
    timeline = await reports.aggregate(pipeline).to_list(100)
    return {
        "timeline": [{"date": t["_id"], "count": t["count"]} for t in timeline],
        "days": days
    }


@app.get("/api/stats/response_times")
async def get_response_times():
    try:
        conn = await get_conn()
        rows = await conn.fetch("""
            SELECT
                s.category,
                COUNT(dl.id) as total_dispatches,
                AVG(dl.response_time_seconds) as avg_response_seconds,
                MIN(dl.response_time_seconds) as min_response_seconds,
                MAX(dl.response_time_seconds) as max_response_seconds
            FROM services s
            LEFT JOIN dispatch_log dl ON s.id = dl.service_id
            WHERE dl.response = 'accepted' OR dl.response IS NULL
            GROUP BY s.category
        """)
        await conn.close()
        return {"response_times": [dict(r) for r in rows]}
    except Exception as e:
        return {"response_times": [], "error": str(e)}


@app.get("/api/incidents/recent")
async def get_recent_incidents(limit: int = 20, status: str = None):
    query = {}
    if status:
        query["status"] = status.upper()
    cursor = reports.find(query).sort("timestamp", -1).limit(limit)
    incidents = await cursor.to_list(length=limit)
    for inc in incidents:
        inc["_id"] = str(inc["_id"])
    return {"incidents": incidents, "count": len(incidents)}


@app.get("/api/incidents/{report_id}")
async def get_incident_detail(report_id: str):
    try:
        doc = await reports.find_one({"_id": ObjectId(report_id)})
    except:
        raise HTTPException(status_code=400, detail="Invalid report ID format")
    if not doc:
        raise HTTPException(status_code=404, detail="Incident not found")
    doc["_id"] = str(doc["_id"])
    return doc


@app.get("/api/map/active")
async def get_active_incidents_map():
    cursor = reports.find(
        {"status": {"$in": ["ACTIVE", "DISPATCHED"]}},
        {"location": 1, "assessment.category": 1, "assessment.severity_score": 1, "timestamp": 1}
    )
    incidents = await cursor.to_list(length=100)
    for inc in incidents:
        inc["_id"] = str(inc["_id"])
    return {"incidents": incidents}

@app.get("/api/services/performance")
async def get_service_performance():
    try:
        conn = await get_conn()
        rows = await conn.fetch("SELECT * FROM service_performance ORDER BY success_rate DESC NULLS LAST")
        await conn.close()
        services = [
            {k: float(v) if isinstance(v, __import__('decimal').Decimal) else v
             for k, v in dict(r).items()}
            for r in rows
        ]
        return {"services": services, "count": len(services)}
    except Exception as e:
        return {"services": [], "count": 0, "error": str(e)}
class ServiceIdsRequest(BaseModel):
    ids: list

@app.post("/api/services/by-ids")
async def get_services_by_ids(req: ServiceIdsRequest):
    if not req.ids:
        return {"services": {}}
    conn = await get_conn()
    rows = await conn.fetch("""
        SELECT id, name, category
        FROM services
        WHERE id = ANY($1::uuid[])
    """, req.ids)
    await conn.close()
    return {"services": {str(r["id"]): {"name": r["name"], "category": r["category"]} for r in rows}}

@app.get("/api/services/availability")
async def get_service_availability():
    conn = await get_conn()
    rows = await conn.fetch("""
        SELECT
            category,
            COUNT(*) as total,
            SUM(CASE WHEN is_available THEN 1 ELSE 0 END) as available,
            SUM(current_load) as total_load,
            SUM(capacity) as total_capacity
        FROM services
        GROUP BY category
    """)
    await conn.close()
    return {"availability": [dict(r) for r in rows]}
async def run_orchestrator(report_id: str, bystander: dict, location: dict, answers: dict):
    try:
        from orchestrator import run as orchestrator_run
        await orchestrator_run(answers, bystander, location, report_id=report_id)
    except Exception as e:
        print(f"[Orchestrator] Error: {e}")
@app.post("/api/report")
async def submit_report(req: ReportRequest):
    from db.mongo import create_report
    from utils.country import detect_country, get_emergency_numbers
    lat = req.location.get("lat", 0)
    lng = req.location.get("lng", 0)
    country = detect_country(lat, lng)
    emergency_numbers = get_emergency_numbers(country) if country else {}
    report_data = {
        "status": "ACTIVE",
        "bystander": req.bystander,
        "location": {**req.location, "country": country},
        "assessment": {
            "category": req.answers.get("category", "TRAUMA"),
            "severity_score": 5,
            "victim_count": 1 if req.answers.get("victims") == "1" else 3 if req.answers.get("victims") == "2-3" else 5,
            "conscious": req.answers.get("conscious") == "yes",
            "bleeding": req.answers.get("bleeding") == "yes",
            "breathing": req.answers.get("breathing") == "yes",
            "escalation_police": False,
            "needs_towing": req.answers.get("needs_towing") == "yes",
            "answers": req.answers,
            "image_url": None,
            "cv_notes": None,
        },
        "report_summary": f"Emergency reported at {req.location.get('address')}. Category: {req.answers.get('category', 'TRAUMA')}.",
        "emergency_numbers": emergency_numbers,
        "dispatch": {
            "locked": False,
            "services_notified": [],
            "services_accepted": [],
            "services_declined": [],
            "services_timed_out": [],
        },
        "memory": {
            "bystander_stress_level": None,
            "last_instruction_given": None,
            "victim_condition_update": None,
            "language_preference": None,
        },
        "chat_history": []
    }
    report_id = await create_report(report_data)
    asyncio.create_task(run_orchestrator(report_id, req.bystander, req.location, req.answers))
    return {"report_id": report_id}


@app.post("/api/report/image")
async def analyze_image(report_id: str = Form(...), file: UploadFile = File(...)):
    image_bytes = await file.read()
    image_b64 = base64.b64encode(image_bytes).decode("utf-8")

    report = await reports.find_one({"_id": ObjectId(report_id)})
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")

    from roadsos_agents.ea_agent import run as ea_run
    await ea_run(
        answers=report.get("assessment", {}).get("answers", {}),
        bystander=report.get("bystander", {}),
        location=report.get("location", {}),
        report_id=report_id,
        image_base64=image_b64
    )
    return {"status": "image processed"}


@app.post("/api/chat")
async def chat(req: ChatRequest):
    from roadsos_agents.firstaid_agent import init, chat_turn

    BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    async with MCPServerStdio(params={"command": "python3", "args": [os.path.join(BASE_DIR, "mcp_servers/emergency_db/server.py")]}) as db_server, \
               MCPServerStdio(params={"command": "python3", "args": [os.path.join(BASE_DIR, "mcp_servers/firstaid/server.py")]}) as firstaid_server:
        _, _, system_prompt = await init(req.report_id, db_server, firstaid_server)

        response = await chat_turn(
            report_id=req.report_id,
            user_message=req.message,
            system_prompt=system_prompt,
            db_server=db_server,
            firstaid_server=firstaid_server
        )

    return {"response": response}

@app.get("/api/config/sms-number")
async def get_sms_number():
    number = os.getenv("TWILIO_FROM_NUMBER", "")
    return {"number": number}

@app.get("/api/services/all")
async def get_all_services():
    conn = await get_conn()
    rows = await conn.fetch("""
        SELECT name, category, country, is_available, response_time
        FROM services
        ORDER BY country, category, response_time ASC
    """)
    await conn.close()
    return {"services": [dict(r) for r in rows]}
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)