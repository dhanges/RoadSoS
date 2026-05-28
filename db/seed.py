import asyncio
from dotenv import load_dotenv
load_dotenv(dotenv_path="../.env")

from mongo import create_report
from postgres import get_conn, create_services_table, create_dispatch_log_table, create_users_table

COUNTRY_EMERGENCY_NUMBERS = {
    "IN": {"police": "100", "ambulance": "108", "fire": "101", "universal": "112"},
    "GB": {"police": "999", "ambulance": "999", "fire": "999", "universal": "999"},
    "US": {"police": "911", "ambulance": "911", "fire": "911", "universal": "911"},
    "AE": {"police": "999", "ambulance": "998", "fire": "997", "universal": "999"},
}

SERVICES = [

    # ── INDIA — PUNJAB / HARYANA (covers Ropar, Chandigarh, Ludhiana) ──
    {"name": "Chandigarh Ambulance Service",      "category": "AMBULANCE", "country": "IN", "lat": 30.7333, "lng": 76.7794, "phone": "+911100000001", "response_time": 8,  "is_available": True},
    {"name": "PGIMER Ambulance Chandigarh",        "category": "AMBULANCE", "country": "IN", "lat": 30.7650, "lng": 76.7780, "phone": "+911100000002", "response_time": 10, "is_available": True},
    {"name": "Ludhiana Ambulance Central",         "category": "AMBULANCE", "country": "IN", "lat": 30.9010, "lng": 75.8573, "phone": "+911100000003", "response_time": 12, "is_available": True},
    {"name": "Amritsar Ambulance Service",         "category": "AMBULANCE", "country": "IN", "lat": 31.6340, "lng": 74.8723, "phone": "+911100000004", "response_time": 14, "is_available": True},
    {"name": "Jalandhar Ambulance Unit",           "category": "AMBULANCE", "country": "IN", "lat": 31.3260, "lng": 75.5762, "phone": "+911100000005", "response_time": 11, "is_available": True},
    {"name": "Patiala Civil Hospital Ambulance",   "category": "AMBULANCE", "country": "IN", "lat": 30.3398, "lng": 76.3869, "phone": "+911100000006", "response_time": 13, "is_available": True},
    {"name": "Chandigarh Fire Station Sector 17",  "category": "FIRE",      "country": "IN", "lat": 30.7410, "lng": 76.7880, "phone": "+911100000007", "response_time": 9,  "is_available": True},
    {"name": "Ludhiana Fire Brigade",              "category": "FIRE",      "country": "IN", "lat": 30.9050, "lng": 75.8610, "phone": "+911100000008", "response_time": 11, "is_available": True},
    {"name": "Amritsar Fire Station",              "category": "FIRE",      "country": "IN", "lat": 31.6380, "lng": 74.8760, "phone": "+911100000009", "response_time": 13, "is_available": True},
    {"name": "Chandigarh Police Sector 3",         "category": "POLICE",    "country": "IN", "lat": 30.7460, "lng": 76.7950, "phone": "+911100000010", "response_time": 6,  "is_available": True},
    {"name": "Ludhiana Police Commissioner",       "category": "POLICE",    "country": "IN", "lat": 30.9000, "lng": 75.8550, "phone": "+911100000011", "response_time": 8,  "is_available": True},
    {"name": "Amritsar City Police",               "category": "POLICE",    "country": "IN", "lat": 31.6300, "lng": 74.8700, "phone": "+911100000012", "response_time": 7,  "is_available": True},
    {"name": "Patiala Police Station",             "category": "POLICE",    "country": "IN", "lat": 30.3350, "lng": 76.3820, "phone": "+911100000013", "response_time": 9,  "is_available": True},
    {"name": "Punjab Towing Services Chandigarh",  "category": "TOWING",    "country": "IN", "lat": 30.7380, "lng": 76.7850, "phone": "+911100000014", "response_time": 18, "is_available": True},
    {"name": "Ludhiana Road Recovery",             "category": "TOWING",    "country": "IN", "lat": 30.8980, "lng": 75.8530, "phone": "+911100000015", "response_time": 22, "is_available": True},
    {"name": "Ropar Highway Towing",               "category": "TOWING",    "country": "IN", "lat": 30.9639, "lng": 76.5195, "phone": "+911100000016", "response_time": 20, "is_available": True},

    # ── INDIA — DELHI NCR ──
    {"name": "Delhi Ambulance Network",            "category": "AMBULANCE", "country": "IN", "lat": 28.6139, "lng": 77.2090, "phone": "+911200000001", "response_time": 9,  "is_available": True},
    {"name": "AIIMS Delhi Ambulance",              "category": "AMBULANCE", "country": "IN", "lat": 28.5672, "lng": 77.2100, "phone": "+911200000002", "response_time": 11, "is_available": True},
    {"name": "Gurgaon Ambulance Service",          "category": "AMBULANCE", "country": "IN", "lat": 28.4595, "lng": 77.0266, "phone": "+911200000003", "response_time": 12, "is_available": True},
    {"name": "Noida Ambulance Unit",               "category": "AMBULANCE", "country": "IN", "lat": 28.5355, "lng": 77.3910, "phone": "+911200000004", "response_time": 13, "is_available": True},
    {"name": "Delhi Fire Service Central",         "category": "FIRE",      "country": "IN", "lat": 28.6280, "lng": 77.2190, "phone": "+911200000005", "response_time": 10, "is_available": True},
    {"name": "Delhi Fire Station Karol Bagh",      "category": "FIRE",      "country": "IN", "lat": 28.6520, "lng": 77.1900, "phone": "+911200000006", "response_time": 12, "is_available": True},
    {"name": "Connaught Place Police",             "category": "POLICE",    "country": "IN", "lat": 28.6315, "lng": 77.2167, "phone": "+911200000007", "response_time": 6,  "is_available": True},
    {"name": "Delhi Police South District",        "category": "POLICE",    "country": "IN", "lat": 28.5500, "lng": 77.2000, "phone": "+911200000008", "response_time": 8,  "is_available": True},
    {"name": "Delhi Road Towing Service",          "category": "TOWING",    "country": "IN", "lat": 28.6200, "lng": 77.2000, "phone": "+911200000009", "response_time": 16, "is_available": True},

    # ── INDIA — MUMBAI / MAHARASHTRA ──
    {"name": "Mumbai Ambulance Service",           "category": "AMBULANCE", "country": "IN", "lat": 19.0760, "lng": 72.8777, "phone": "+911300000001", "response_time": 10, "is_available": True},
    {"name": "KEM Hospital Ambulance",             "category": "AMBULANCE", "country": "IN", "lat": 19.0024, "lng": 72.8416, "phone": "+911300000002", "response_time": 12, "is_available": True},
    {"name": "Pune Ambulance Service",             "category": "AMBULANCE", "country": "IN", "lat": 18.5204, "lng": 73.8567, "phone": "+911300000003", "response_time": 11, "is_available": True},
    {"name": "Nagpur Ambulance Central",           "category": "AMBULANCE", "country": "IN", "lat": 21.1458, "lng": 79.0882, "phone": "+911300000004", "response_time": 8,  "is_available": True},
    {"name": "Mumbai Fire Brigade HQ",             "category": "FIRE",      "country": "IN", "lat": 18.9647, "lng": 72.8258, "phone": "+911300000005", "response_time": 8,  "is_available": True},
    {"name": "Pune Fire Station",                  "category": "FIRE",      "country": "IN", "lat": 18.5250, "lng": 73.8600, "phone": "+911300000006", "response_time": 10, "is_available": True},
    {"name": "Colaba Police Station",              "category": "POLICE",    "country": "IN", "lat": 18.9067, "lng": 72.8147, "phone": "+911300000007", "response_time": 7,  "is_available": True},
    {"name": "Pune City Police",                   "category": "POLICE",    "country": "IN", "lat": 18.5200, "lng": 73.8553, "phone": "+911300000008", "response_time": 8,  "is_available": True},
    {"name": "Mumbai Express Towing",              "category": "TOWING",    "country": "IN", "lat": 19.0500, "lng": 72.8500, "phone": "+911300000009", "response_time": 18, "is_available": True},

    # ── INDIA — BANGALORE / KARNATAKA ──
    {"name": "Bangalore Ambulance Service",        "category": "AMBULANCE", "country": "IN", "lat": 12.9716, "lng": 77.5946, "phone": "+911400000001", "response_time": 9,  "is_available": True},
    {"name": "Manipal Hospital Ambulance",         "category": "AMBULANCE", "country": "IN", "lat": 12.9550, "lng": 77.6100, "phone": "+911400000002", "response_time": 11, "is_available": True},
    {"name": "Mysore Ambulance Unit",              "category": "AMBULANCE", "country": "IN", "lat": 12.2958, "lng": 76.6394, "phone": "+911400000003", "response_time": 13, "is_available": True},
    {"name": "Bangalore Fire Station Central",     "category": "FIRE",      "country": "IN", "lat": 12.9750, "lng": 77.5950, "phone": "+911400000004", "response_time": 8,  "is_available": True},
    {"name": "Bangalore City Police",              "category": "POLICE",    "country": "IN", "lat": 12.9700, "lng": 77.5900, "phone": "+911400000005", "response_time": 7,  "is_available": True},
    {"name": "Bangalore Towing Services",          "category": "TOWING",    "country": "IN", "lat": 12.9720, "lng": 77.5960, "phone": "+911400000006", "response_time": 17, "is_available": True},

    # ── INDIA — CHENNAI / TAMIL NADU ──
    {"name": "Chennai Ambulance Service",          "category": "AMBULANCE", "country": "IN", "lat": 13.0827, "lng": 80.2707, "phone": "+911500000001", "response_time": 10, "is_available": True},
    {"name": "Apollo Hospital Ambulance Chennai",  "category": "AMBULANCE", "country": "IN", "lat": 13.0600, "lng": 80.2500, "phone": "+911500000002", "response_time": 12, "is_available": True},
    {"name": "Coimbatore Ambulance Unit",          "category": "AMBULANCE", "country": "IN", "lat": 11.0168, "lng": 76.9558, "phone": "+911500000003", "response_time": 11, "is_available": True},
    {"name": "Chennai Fire Station",               "category": "FIRE",      "country": "IN", "lat": 13.0850, "lng": 80.2750, "phone": "+911500000004", "response_time": 9,  "is_available": True},
    {"name": "Chennai City Police",                "category": "POLICE",    "country": "IN", "lat": 13.0800, "lng": 80.2700, "phone": "+911500000005", "response_time": 7,  "is_available": True},
    {"name": "Chennai Road Towing",                "category": "TOWING",    "country": "IN", "lat": 13.0830, "lng": 80.2710, "phone": "+911500000006", "response_time": 19, "is_available": True},

    # ── INDIA — KOLKATA / WEST BENGAL ──
    {"name": "Kolkata Ambulance Service",          "category": "AMBULANCE", "country": "IN", "lat": 22.5726, "lng": 88.3639, "phone": "+911600000001", "response_time": 11, "is_available": True},
    {"name": "SSKM Hospital Ambulance",            "category": "AMBULANCE", "country": "IN", "lat": 22.5350, "lng": 88.3400, "phone": "+911600000002", "response_time": 13, "is_available": True},
    {"name": "Kolkata Fire Brigade",               "category": "FIRE",      "country": "IN", "lat": 22.5750, "lng": 88.3650, "phone": "+911600000003", "response_time": 10, "is_available": True},
    {"name": "Kolkata Police HQ",                  "category": "POLICE",    "country": "IN", "lat": 22.5700, "lng": 88.3600, "phone": "+911600000004", "response_time": 8,  "is_available": True},
    {"name": "Kolkata Towing Services",            "category": "TOWING",    "country": "IN", "lat": 22.5730, "lng": 88.3640, "phone": "+911600000005", "response_time": 20, "is_available": True},

    # ── INDIA — HYDERABAD / TELANGANA ──
    {"name": "Hyderabad Ambulance Service",        "category": "AMBULANCE", "country": "IN", "lat": 17.3850, "lng": 78.4867, "phone": "+911700000001", "response_time": 9,  "is_available": True},
    {"name": "NIMS Hospital Ambulance",            "category": "AMBULANCE", "country": "IN", "lat": 17.4000, "lng": 78.4700, "phone": "+911700000002", "response_time": 11, "is_available": True},
    {"name": "Hyderabad Fire Station",             "category": "FIRE",      "country": "IN", "lat": 17.3900, "lng": 78.4900, "phone": "+911700000003", "response_time": 9,  "is_available": True},
    {"name": "Hyderabad City Police",              "category": "POLICE",    "country": "IN", "lat": 17.3850, "lng": 78.4860, "phone": "+911700000004", "response_time": 7,  "is_available": True},
    {"name": "Hyderabad Towing Unit",              "category": "TOWING",    "country": "IN", "lat": 17.3860, "lng": 78.4870, "phone": "+911700000005", "response_time": 18, "is_available": True},

    # ── INDIA — RAJASTHAN ──
    {"name": "Jaipur Ambulance Service",           "category": "AMBULANCE", "country": "IN", "lat": 26.9124, "lng": 75.7873, "phone": "+911800000001", "response_time": 10, "is_available": True},
    {"name": "SMS Hospital Ambulance Jaipur",      "category": "AMBULANCE", "country": "IN", "lat": 26.9050, "lng": 75.7900, "phone": "+911800000002", "response_time": 12, "is_available": True},
    {"name": "Jaipur Fire Station",                "category": "FIRE",      "country": "IN", "lat": 26.9130, "lng": 75.7880, "phone": "+911800000003", "response_time": 10, "is_available": True},
    {"name": "Jaipur City Police",                 "category": "POLICE",    "country": "IN", "lat": 26.9120, "lng": 75.7870, "phone": "+911800000004", "response_time": 7,  "is_available": True},
    {"name": "Jaipur Towing Service",              "category": "TOWING",    "country": "IN", "lat": 26.9125, "lng": 75.7875, "phone": "+911800000005", "response_time": 20, "is_available": True},

    # ── UK — LONDON ──
    {"name": "London Ambulance Service",           "category": "AMBULANCE", "country": "GB", "lat": 51.5074, "lng": -0.1278, "phone": "+441100000001", "response_time": 8,  "is_available": True},
    {"name": "St Thomas Hospital Ambulance",       "category": "AMBULANCE", "country": "GB", "lat": 51.4988, "lng": -0.1187, "phone": "+441100000002", "response_time": 10, "is_available": True},
    {"name": "London Fire Brigade Central",        "category": "FIRE",      "country": "GB", "lat": 51.5033, "lng": -0.1195, "phone": "+441100000003", "response_time": 7,  "is_available": True},
    {"name": "Metropolitan Police Central",        "category": "POLICE",    "country": "GB", "lat": 51.5050, "lng": -0.1350, "phone": "+441100000004", "response_time": 6,  "is_available": True},
    {"name": "London Recovery Towing",             "category": "TOWING",    "country": "GB", "lat": 51.5100, "lng": -0.1200, "phone": "+441100000005", "response_time": 20, "is_available": True},
    {"name": "AA Roadside Recovery London",        "category": "TOWING",    "country": "GB", "lat": 51.4900, "lng": -0.1400, "phone": "+441100000006", "response_time": 25, "is_available": True},

    # ── UK — MANCHESTER ──
    {"name": "NWAS Manchester Ambulance",          "category": "AMBULANCE", "country": "GB", "lat": 53.4808, "lng": -2.2426, "phone": "+441200000001", "response_time": 9,  "is_available": True},
    {"name": "Manchester Fire Station",            "category": "FIRE",      "country": "GB", "lat": 53.4750, "lng": -2.2400, "phone": "+441200000002", "response_time": 8,  "is_available": True},
    {"name": "GMP City Centre Police",             "category": "POLICE",    "country": "GB", "lat": 53.4839, "lng": -2.2446, "phone": "+441200000003", "response_time": 7,  "is_available": True},
    {"name": "Manchester Towing Services",         "category": "TOWING",    "country": "GB", "lat": 53.4800, "lng": -2.2300, "phone": "+441200000004", "response_time": 22, "is_available": True},

    # ── UK — BIRMINGHAM ──
    {"name": "West Midlands Ambulance",            "category": "AMBULANCE", "country": "GB", "lat": 52.4862, "lng": -1.8904, "phone": "+441300000001", "response_time": 9,  "is_available": True},
    {"name": "Birmingham Fire Station",            "category": "FIRE",      "country": "GB", "lat": 52.4800, "lng": -1.8950, "phone": "+441300000002", "response_time": 8,  "is_available": True},
    {"name": "West Midlands Police",               "category": "POLICE",    "country": "GB", "lat": 52.4850, "lng": -1.8900, "phone": "+441300000003", "response_time": 7,  "is_available": True},
    {"name": "Birmingham Towing",                  "category": "TOWING",    "country": "GB", "lat": 52.4860, "lng": -1.8910, "phone": "+441300000004", "response_time": 21, "is_available": True},

    # ── UK — EDINBURGH ──
    {"name": "Scottish Ambulance Edinburgh",       "category": "AMBULANCE", "country": "GB", "lat": 55.9533, "lng": -3.1883, "phone": "+441400000001", "response_time": 10, "is_available": True},
    {"name": "Edinburgh Fire Station",             "category": "FIRE",      "country": "GB", "lat": 55.9500, "lng": -3.1900, "phone": "+441400000002", "response_time": 9,  "is_available": True},
    {"name": "Police Scotland Edinburgh",          "category": "POLICE",    "country": "GB", "lat": 55.9520, "lng": -3.1870, "phone": "+441400000003", "response_time": 8,  "is_available": True},
    {"name": "Edinburgh Recovery Services",        "category": "TOWING",    "country": "GB", "lat": 55.9530, "lng": -3.1880, "phone": "+441400000004", "response_time": 23, "is_available": True},

    # ── USA — NEW YORK ──
    {"name": "FDNY EMS Manhattan",                 "category": "AMBULANCE", "country": "US", "lat": 40.7128, "lng": -74.0060, "phone": "+12100000001", "response_time": 7,  "is_available": True},
    {"name": "Bellevue Hospital EMS",              "category": "AMBULANCE", "country": "US", "lat": 40.7396, "lng": -73.9756, "phone": "+12100000002", "response_time": 9,  "is_available": True},
    {"name": "FDNY Engine Company 1",              "category": "FIRE",      "country": "US", "lat": 40.7127, "lng": -74.0059, "phone": "+12100000003", "response_time": 6,  "is_available": True},
    {"name": "NYPD Midtown North",                 "category": "POLICE",    "country": "US", "lat": 40.7614, "lng": -73.9776, "phone": "+12100000004", "response_time": 5,  "is_available": True},
    {"name": "NYC Towing & Recovery",              "category": "TOWING",    "country": "US", "lat": 40.7200, "lng": -74.0000, "phone": "+12100000005", "response_time": 15, "is_available": True},

    # ── USA — LOS ANGELES ──
    {"name": "LAFD EMS Division",                  "category": "AMBULANCE", "country": "US", "lat": 34.0522, "lng": -118.2437, "phone": "+12130000001", "response_time": 8,  "is_available": True},
    {"name": "Cedars-Sinai Ambulance",             "category": "AMBULANCE", "country": "US", "lat": 34.0752, "lng": -118.3801, "phone": "+12130000002", "response_time": 11, "is_available": True},
    {"name": "LAFD Station 9",                     "category": "FIRE",      "country": "US", "lat": 34.0430, "lng": -118.2673, "phone": "+12130000003", "response_time": 7,  "is_available": True},
    {"name": "LAPD Central Division",              "category": "POLICE",    "country": "US", "lat": 34.0480, "lng": -118.2468, "phone": "+12130000004", "response_time": 6,  "is_available": True},
    {"name": "LA Express Towing",                  "category": "TOWING",    "country": "US", "lat": 34.0500, "lng": -118.2500, "phone": "+12130000005", "response_time": 18, "is_available": True},

    # ── USA — CHICAGO ──
    {"name": "Chicago Fire EMS",                   "category": "AMBULANCE", "country": "US", "lat": 41.8781, "lng": -87.6298, "phone": "+13120000001", "response_time": 8,  "is_available": True},
    {"name": "Northwestern Hospital Ambulance",    "category": "AMBULANCE", "country": "US", "lat": 41.8950, "lng": -87.6210, "phone": "+13120000002", "response_time": 10, "is_available": True},
    {"name": "CFD Engine Company 1",               "category": "FIRE",      "country": "US", "lat": 41.8780, "lng": -87.6290, "phone": "+13120000003", "response_time": 7,  "is_available": True},
    {"name": "CPD District 1",                     "category": "POLICE",    "country": "US", "lat": 41.8800, "lng": -87.6280, "phone": "+13120000004", "response_time": 6,  "is_available": True},
    {"name": "Chicago Towing Services",            "category": "TOWING",    "country": "US", "lat": 41.8785, "lng": -87.6295, "phone": "+13120000005", "response_time": 16, "is_available": True},

    # ── USA — HOUSTON ──
    {"name": "Houston EMS",                        "category": "AMBULANCE", "country": "US", "lat": 29.7604, "lng": -95.3698, "phone": "+17130000001", "response_time": 9,  "is_available": True},
    {"name": "Houston Fire Department EMS",        "category": "FIRE",      "country": "US", "lat": 29.7610, "lng": -95.3700, "phone": "+17130000002", "response_time": 8,  "is_available": True},
    {"name": "Houston Police Department",          "category": "POLICE",    "country": "US", "lat": 29.7600, "lng": -95.3690, "phone": "+17130000003", "response_time": 7,  "is_available": True},
    {"name": "Houston Towing & Recovery",          "category": "TOWING",    "country": "US", "lat": 29.7605, "lng": -95.3695, "phone": "+17130000004", "response_time": 17, "is_available": True},

    # ── USA — PHOENIX ──
    {"name": "Phoenix Fire EMS",                   "category": "AMBULANCE", "country": "US", "lat": 33.4484, "lng": -112.0740, "phone": "+16020000001", "response_time": 9,  "is_available": True},
    {"name": "Phoenix Fire Department",            "category": "FIRE",      "country": "US", "lat": 33.4490, "lng": -112.0745, "phone": "+16020000002", "response_time": 8,  "is_available": True},
    {"name": "Phoenix Police Department",          "category": "POLICE",    "country": "US", "lat": 33.4480, "lng": -112.0735, "phone": "+16020000003", "response_time": 7,  "is_available": True},
    {"name": "Phoenix Towing Services",            "category": "TOWING",    "country": "US", "lat": 33.4485, "lng": -112.0740, "phone": "+16020000004", "response_time": 18, "is_available": True},

    # ── UAE — DUBAI ──
    {"name": "Dubai Ambulance Service",            "category": "AMBULANCE", "country": "AE", "lat": 25.2048, "lng": 55.2708, "phone": "+97100000001", "response_time": 7,  "is_available": True},
    {"name": "Rashid Hospital Ambulance",          "category": "AMBULANCE", "country": "AE", "lat": 25.2285, "lng": 55.3273, "phone": "+97100000002", "response_time": 9,  "is_available": True},
    {"name": "Dubai Civil Defence HQ",             "category": "FIRE",      "country": "AE", "lat": 25.1972, "lng": 55.2744, "phone": "+97100000003", "response_time": 6,  "is_available": True},
    {"name": "Dubai Police HQ",                    "category": "POLICE",    "country": "AE", "lat": 25.1865, "lng": 55.2614, "phone": "+97100000004", "response_time": 5,  "is_available": True},
    {"name": "Dubai Recovery Services",            "category": "TOWING",    "country": "AE", "lat": 25.2000, "lng": 55.2700, "phone": "+97100000005", "response_time": 12, "is_available": True},
    {"name": "Emirates Road Towing Dubai",         "category": "TOWING",    "country": "AE", "lat": 25.2200, "lng": 55.3000, "phone": "+97100000006", "response_time": 15, "is_available": True},

    # ── UAE — ABU DHABI ──
    {"name": "Abu Dhabi Ambulance",                "category": "AMBULANCE", "country": "AE", "lat": 24.4539, "lng": 54.3773, "phone": "+97200000001", "response_time": 8,  "is_available": True},
    {"name": "Abu Dhabi Civil Defence",            "category": "FIRE",      "country": "AE", "lat": 24.4672, "lng": 54.3601, "phone": "+97200000002", "response_time": 7,  "is_available": True},
    {"name": "Abu Dhabi Police Central",           "category": "POLICE",    "country": "AE", "lat": 24.4860, "lng": 54.3705, "phone": "+97200000003", "response_time": 6,  "is_available": True},
    {"name": "Abu Dhabi Towing Authority",         "category": "TOWING",    "country": "AE", "lat": 24.4600, "lng": 54.3700, "phone": "+97200000004", "response_time": 14, "is_available": True},

    # ── UAE — SHARJAH ──
    {"name": "Sharjah Ambulance Service",          "category": "AMBULANCE", "country": "AE", "lat": 25.3573, "lng": 55.3910, "phone": "+97300000001", "response_time": 9,  "is_available": True},
    {"name": "Sharjah Civil Defence",              "category": "FIRE",      "country": "AE", "lat": 25.3580, "lng": 55.3920, "phone": "+97300000002", "response_time": 8,  "is_available": True},
    {"name": "Sharjah Police",                     "category": "POLICE",    "country": "AE", "lat": 25.3570, "lng": 55.3900, "phone": "+97300000003", "response_time": 7,  "is_available": True},
    {"name": "Sharjah Towing Services",            "category": "TOWING",    "country": "AE", "lat": 25.3575, "lng": 55.3915, "phone": "+97300000004", "response_time": 16, "is_available": True},
]

FAKE_REPORT = {
    "status": "ACTIVE",
    "bystander": {"name": "Priya Sharma", "phone": "+919876543210"},
    "location": {"lat": 30.9639, "lng": 76.5195, "address": "Ropar, Punjab", "country": "IN"},
    "assessment": {
        "category": "TRAUMA",
        "severity_score": 7,
        "victim_count": 2,
        "conscious": True,
        "answers": {},
        "image_url": None,
        "cv_notes": None
    },
    "report_summary": "Two-vehicle collision near Ropar. Two victims, one unconscious. Moderate severity.",
    "dispatch": {
        "locked": False,
        "locked_categories": [],
        "services_notified": [],
        "services_accepted": [],
        "services_declined": [],
        "services_timed_out": []
    },
    "memory": {
        "bystander_stress_level": None,
        "last_instruction_given": None,
        "victim_condition_update": None,
        "language_preference": None
    },
    "chat_history": []
}

TEST_USER = {
    "full_name": "Test Admin",
    "phone": "+917823953966",
    "is_verified": True,
    "is_admin": True
}


async def seed():
    await create_users_table()
    await create_services_table()
    await create_dispatch_log_table()
    conn = await get_conn()

    await conn.execute("DELETE FROM users")
    await conn.execute("""
        INSERT INTO users (full_name, phone, is_verified, is_admin)
        VALUES ($1, $2, $3, $4)
    """, TEST_USER["full_name"], TEST_USER["phone"], TEST_USER["is_verified"], TEST_USER["is_admin"])
    print(f"✅ Seeded test user: {TEST_USER['full_name']} ({TEST_USER['phone']})")

    await conn.execute("DELETE FROM services")
    await conn.executemany("""
        INSERT INTO services (name, category, country, lat, lng, phone, is_available, response_time)
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
    """, [(s["name"], s["category"], s["country"], s["lat"], s["lng"], s["phone"], s["is_available"], s["response_time"]) for s in SERVICES])

    print(f"✅ Seeded {len(SERVICES)} services into Postgres")
    await conn.close()

    report_id = await create_report(FAKE_REPORT)
    print(f"✅ Seeded fake report into MongoDB: {report_id}")

    from postgres import query_services
    results = await query_services("AMBULANCE", 30.9639, 76.5195, country="IN")
    print("\nTop 3 AMBULANCE services near Ropar:")
    for i, r in enumerate(results, 1):
        print(f"  {i}. {r['name']} — {r['distance_km']:.2f}km — {r['response_time']}min")

    results = await query_services("TOWING", 51.5074, -0.1278, country="GB")
    print("\nTop 3 TOWING services near London:")
    for i, r in enumerate(results, 1):
        print(f"  {i}. {r['name']} — {r['distance_km']:.2f}km — {r['response_time']}min")


if __name__ == "__main__":
    asyncio.run(seed())