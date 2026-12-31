CATEGORIES = ["electrical", "water_supply", "infrastructure", "sanitation",
              "hostel", "it_wifi", "academic_facilities", "other"]
PRIORITIES = ["low", "medium", "high", "critical"]
STATUSES = ["submitted", "under_review", "assigned", "in_progress", "resolved", "closed"]
ROLES = ["student", "faculty", "staff", "admin"]

# Deterministic, explainable routing: final category -> department name.
CATEGORY_TO_DEPARTMENT = {
    "electrical": "Electrical Department",
    "water_supply": "Plumbing Department",
    "infrastructure": "Civil Maintenance Department",
    "sanitation": "Cleaning Department",
    "hostel": "Hostel Administration",
    "it_wifi": "IT Department",
    "academic_facilities": "Civil Maintenance Department",
}
DEPARTMENTS = sorted(set(CATEGORY_TO_DEPARTMENT.values()))

# Resolution deadlines (hours) by final priority.
DEADLINE_HOURS = {"critical": 4, "high": 24, "medium": 72, "low": 168}

# YOLO class -> complaint category hint (only for classes YOU trained).
YOLO_CLASS_TO_CATEGORY = {
    "pothole": "infrastructure", "wall_crack": "infrastructure",
    "overflowing_bin": "sanitation", "damaged_furniture": "academic_facilities",
}

# Safety keywords force at least HIGH priority + mandatory human review.
SAFETY_KEYWORDS = ["spark", "short circuit", "shock", "live wire", "exposed wire", "fire", "smoke",
                   "gas leak", "collapse", "falling", "flood", "burning", "electrocut"]

ALLOWED_AVATAR = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}

# Examples shown in the app so users understand what the AI suggestion covers.
AI_SUGGESTION_EXAMPLES = [
    ("Car parking", "Cars parked in front of the main block block the walkway near the gate"),
    ("Cleaning", "Classroom 204 has not been cleaned for three days, dust everywhere"),
    ("Electrical", "Fan in lab 3 is sparking and the switch board smells burnt"),
    ("Water", "Water pipe leaking near hostel washroom, water spreading on the floor"),
    ("Wi-Fi", "Wi-Fi keeps disconnecting in the library, cannot attend online classes"),
]
