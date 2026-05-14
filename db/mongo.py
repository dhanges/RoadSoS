from motor.motor_asyncio import AsyncIOMotorClient
from bson import ObjectId
import os
from dotenv import load_dotenv
load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "../.env"))
MONGO_URL = os.getenv("MONGO_URL", "mongodb://localhost:27017")
client = AsyncIOMotorClient(MONGO_URL)
db = client["roadsos"]
reports = db["reports"]


async def create_report(report_data: dict) -> str:
    result = await reports.insert_one(report_data)
    return str(result.inserted_id)


async def get_report(report_id: str) -> dict:
    doc = await reports.find_one({"_id": ObjectId(report_id)})
    if doc:
        doc["_id"] = str(doc["_id"])
    return doc


async def update_report(report_id: str, patch: dict) -> bool:
    result = await reports.update_one(
        {"_id": ObjectId(report_id)},
        {"$set": patch}
    )
    return result.modified_count > 0


async def mongo_push(report_id: str, field: str, value: str) -> bool:
    result = await reports.update_one(      # ← was "collection", fixed to "reports"
        {"_id": ObjectId(report_id)},
        {"$push": {field: value}}
    )
    return result.modified_count > 0


async def log_chat_turn(report_id: str, role: str, message: str) -> bool:
    result = await reports.update_one(
        {"_id": ObjectId(report_id)},
        {"$push": {"chat_history": {"role": role, "message": message}}}
    )
    return result.modified_count > 0


async def get_chat_history(report_id: str) -> list:
    doc = await reports.find_one({"_id": ObjectId(report_id)}, {"chat_history": 1})
    if not doc:
        return []
    return doc.get("chat_history", [])


async def store_memory(report_id: str, key: str, value: str) -> bool:
    result = await reports.update_one(
        {"_id": ObjectId(report_id)},
        {"$set": {f"memory.{key}": value}}
    )
    return result.modified_count > 0


async def get_memory(report_id: str, key: str) -> str | None:
    doc = await reports.find_one({"_id": ObjectId(report_id)}, {"memory": 1})
    if not doc:
        return None
    return doc.get("memory", {}).get(key)


async def get_protocol_telemetry(category: str) -> dict:
    """Aggregate stress and confusion signals across all incidents for a category."""
    pipeline = [
        {"$match": {"assessment.category": category, "status": "RESOLVED"}},
        {"$project": {
            "stress":   "$memory.bystander_stress_level",
            "confused": "$memory.bystander_confused",
            "turns":    {"$size": {"$ifNull": ["$chat_history", []]}}
        }},
        {"$group": {
            "_id":         None,
            "avg_turns":   {"$avg": "$turns"},
            "high_stress": {"$sum": {"$cond": [{"$eq": ["$stress", "high"]}, 1, 0]}},
            "confused":    {"$sum": {"$cond": [{"$eq": ["$confused", "true"]}, 1, 0]}},  # ← lowercase
            "total":       {"$sum": 1}
        }}
    ]
    result = await reports.aggregate(pipeline).to_list(1)
    return result[0] if result else {}