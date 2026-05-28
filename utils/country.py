"""
Detect country from GPS coordinates using bounding boxes.
No API calls — works offline.
"""

COUNTRY_BOUNDS = {
    "IN": {"lat_min": 8.0,  "lat_max": 37.0, "lng_min": 68.0,  "lng_max": 97.0},
    "GB": {"lat_min": 49.0, "lat_max": 61.0, "lng_min": -8.0,  "lng_max": 2.0},
    "US": {"lat_min": 24.0, "lat_max": 49.0, "lng_min": -125.0,"lng_max": -66.0},
    "AE": {"lat_min": 22.0, "lat_max": 26.5, "lng_min": 51.0,  "lng_max": 56.5},
}

COUNTRY_EMERGENCY_NUMBERS = {
    "IN": {"police": "100", "ambulance": "108", "fire": "101", "towing": "1800-200-1234", "universal": "112"},
    "GB": {"police": "999", "ambulance": "999", "fire": "999", "towing": "0800-887-766",  "universal": "999"},
    "US": {"police": "911", "ambulance": "911", "fire": "911", "towing": "1-800-222-4357","universal": "911"},
    "AE": {"police": "999", "ambulance": "998", "fire": "997", "towing": "800-4357",      "universal": "999"},
}

def detect_country(lat: float, lng: float) -> str | None:
    for country, bounds in COUNTRY_BOUNDS.items():
        if (bounds["lat_min"] <= lat <= bounds["lat_max"] and
                bounds["lng_min"] <= lng <= bounds["lng_max"]):
            return country
    return None

def get_emergency_numbers(country: str) -> dict:
    return COUNTRY_EMERGENCY_NUMBERS.get(country, {})