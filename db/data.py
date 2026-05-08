# db/data.py
# All seed data lives here. Edit this file to add/change services.
# Run db/seed.py anytime to reset both DBs to this state.

from datetime import datetime, timezone

SERVICES = [
    # AMBULANCE
    {
        "name": "Nagpur Ambulance Central",
        "category": "AMBULANCE",
        "lat": 21.1458, "lng": 79.0882,
        "phone": "+911234560001",
        "whatsapp": "+911234560001",
        "response_time": 8,
        "is_available": True
    },
    {
        "name": "Mayo Hospital Ambulance",
        "category": "AMBULANCE",
        "lat": 21.1332, "lng": 79.0797,
        "phone": "+911234560002",
        "whatsapp": None,
        "response_time": 10,
        "is_available": True
    },
    {
        "name": "AIIMS Nagpur Ambulance",
        "category": "AMBULANCE",
        "lat": 21.1665, "lng": 79.1239,
        "phone": "+911234560003",
        "whatsapp": None,
        "response_time": 12,
        "is_available": False
    },
    {
        "name": "Orange City Ambulance",
        "category": "AMBULANCE",
        "lat": 21.1205, "lng": 79.0614,
        "phone": "+911234560004",
        "whatsapp": "+911234560004",
        "response_time": 7,
        "is_available": True
    },

    # FIRE
    {
        "name": "Nagpur Fire Station Central",
        "category": "FIRE",
        "lat": 21.1471, "lng": 79.0849,
        "phone": "+911234560005",
        "whatsapp": None,
        "response_time": 9,
        "is_available": True
    },
    {
        "name": "Dharampeth Fire Station",
        "category": "FIRE",
        "lat": 21.1362, "lng": 79.0701,
        "phone": "+911234560006",
        "whatsapp": None,
        "response_time": 11,
        "is_available": True
    },
    {
        "name": "Hingna Fire Station",
        "category": "FIRE",
        "lat": 21.1089, "lng": 78.9823,
        "phone": "+911234560007",
        "whatsapp": None,
        "response_time": 18,
        "is_available": True
    },

    # POLICE
    {
        "name": "Sitabuldi Police Station",
        "category": "POLICE",
        "lat": 21.1458, "lng": 79.0882,
        "phone": "+911234560008",
        "whatsapp": None,
        "response_time": 6,
        "is_available": True
    },
    {
        "name": "Dhantoli Police Station",
        "category": "POLICE",
        "lat": 21.1312, "lng": 79.0788,
        "phone": "+911234560009",
        "whatsapp": None,
        "response_time": 8,
        "is_available": True
    },
    {
        "name": "Pratap Nagar Police",
        "category": "POLICE",
        "lat": 21.1198, "lng": 79.0521,
        "phone": "+911234560010",
        "whatsapp": None,
        "response_time": 14,
        "is_available": False
    },
]

FAKE_REPORT = {
    "timestamp": datetime.now(timezone.utc).isoformat(),
    "status": "ACTIVE",
    "bystander": {
        "name": "Priya Sharma",
        "phone": "+919876543210"
    },
    "location": {
        "lat": 21.1458,
        "lng": 79.0882,
        "address": "Sitabuldi, Nagpur"
    },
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