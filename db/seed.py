# db/seed.py (MODIFIED - adds test user)
import asyncio
from dotenv import load_dotenv
load_dotenv(dotenv_path="../.env")  # .env is one level up from db/

from mongo import create_report
from postgres import get_conn, create_services_table, create_dispatch_log_table, create_users_table



SERVICES = [
    # AMBULANCE
    {"name": "Nagpur Ambulance Central",   "category": "AMBULANCE", "lat": 21.1458, "lng": 79.0882, "phone": "+911234560001", "response_time": 8,  "is_available": True},
    {"name": "Mayo Hospital Ambulance",    "category": "AMBULANCE", "lat": 21.1332, "lng": 79.0797, "phone": "+911234560002", "response_time": 10, "is_available": True},
    {"name": "AIIMS Nagpur Ambulance",     "category": "AMBULANCE", "lat": 21.1665, "lng": 79.1239, "phone": "+911234560003", "response_time": 12, "is_available": False},
    {"name": "Orange City Ambulance",      "category": "AMBULANCE", "lat": 21.1205, "lng": 79.0614, "phone": "+911234560004", "response_time": 7,  "is_available": True},

    # FIRE
    {"name": "Nagpur Fire Station Central","category": "FIRE",      "lat": 21.1471, "lng": 79.0849, "phone": "+911234560005", "response_time": 9,  "is_available": True},
    {"name": "Dharampeth Fire Station",    "category": "FIRE",      "lat": 21.1362, "lng": 79.0701, "phone": "+911234560006", "response_time": 11, "is_available": True},
    {"name": "Hingna Fire Station",        "category": "FIRE",      "lat": 21.1089, "lng": 78.9823, "phone": "+911234560007", "response_time": 18, "is_available": True},

    # POLICE
    {"name": "Sitabuldi Police Station",   "category": "POLICE",    "lat": 21.1458, "lng": 79.0882, "phone": "+911234560008", "response_time": 6,  "is_available": True},
    {"name": "Dhantoli Police Station",    "category": "POLICE",    "lat": 21.1312, "lng": 79.0788, "phone": "+911234560009", "response_time": 8,  "is_available": True},
    {"name": "Pratap Nagar Police",        "category": "POLICE",    "lat": 21.1198, "lng": 79.0521, "phone": "+911234560010", "response_time": 14, "is_available": False},
]

FAKE_REPORT = {
    "status": "ACTIVE",
    "bystander": {"name": "Priya Sharma", "phone": "+919876543210"},
    "location": {"lat": 21.1458, "lng": 79.0882, "address": "Sitabuldi, Nagpur"},
    "assessment": {
        "category": "TRAUMA",
        "severity_score": 7,
        "victim_count": 2,
        "conscious": True,
        "answers": {},
        "image_url": None,
        "cv_notes": None
    },
    "report_summary": "Two-vehicle collision near Sitabuldi. Two victims, one unconscious. Moderate severity.",
    "dispatch": {
        "locked": False,
        "services_notified": [],
        "services_accepted": [],
        "services_declined": []
    },
    "memory": {
        "bystander_stress_level": None,
        "last_instruction_given": None,
        "victim_condition_update": None,
        "language_preference": None
    },
    "chat_history": []
}

# ═══════════════════════════════════════════════════════════════════
# NEW: TEST USER FOR AUTH
# ═══════════════════════════════════════════════════════════════════

TEST_USER = {
    "full_name": "Test Bystander",
    "phone": "+917823953966",  # Use your actual phone for testing OTP
    "is_verified": False
}


async def seed():
    # --- Postgres ---
    await create_users_table()  # NEW: Create users table
    await create_services_table()
    await create_dispatch_log_table()
    conn = await get_conn()

    # NEW: Seed test user
    await conn.execute("DELETE FROM users")
    await conn.execute("""
        INSERT INTO users (full_name, phone, is_verified)
        VALUES ($1, $2, $3)
    """, TEST_USER["full_name"], TEST_USER["phone"], TEST_USER["is_verified"])
    print(f"✅ Seeded test user: {TEST_USER['full_name']} ({TEST_USER['phone']})")

    # clear existing services
    await conn.execute("DELETE FROM services")

    # insert all services
    await conn.executemany("""
        INSERT INTO services (name, category, lat, lng, phone, is_available, response_time)
        VALUES ($1, $2, $3, $4, $5, $6, $7)
    """, [(s["name"], s["category"], s["lat"], s["lng"], s["phone"], s["is_available"], s["response_time"]) for s in SERVICES])

    print(f"✅ Seeded {len(SERVICES)} services into Postgres")
    await conn.close()

    # --- MongoDB ---
    report_id = await create_report(FAKE_REPORT)
    print(f"✅ Seeded fake report into MongoDB: {report_id}")

    # --- Verify query_services ---
    from postgres import query_services
    results = await query_services("AMBULANCE", 21.1458, 79.0882)
    print("\nTop 3 AMBULANCE services ranked:")
    for i, r in enumerate(results, 1):
        print(f"  {i}. {r['name']} — {r['distance_km']:.2f}km — {r['response_time']}min — available: {r['is_available']}")

asyncio.run(seed())