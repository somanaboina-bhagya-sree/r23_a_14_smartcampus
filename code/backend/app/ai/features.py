"""Shared feature helpers (used by training scripts AND the live API so they never drift)."""
import pandas as pd

from app.constants import SAFETY_KEYWORDS

LOCATION_TYPES = {
    "hostel": ["hostel", "dorm", "mess", "warden"],
    "lab": ["lab", "workshop", "server room"],
    "classroom": ["classroom", "lecture", "seminar", "auditorium", "block", "department"],
    "library": ["library", "reading room"],
    "canteen": ["canteen", "cafeteria", "food court"],
    "outdoor": ["road", "gate", "parking", "ground", "garden", "playground", "walkway", "bus"],
}


def location_type(name: str) -> str:
    n = (name or "").lower()
    for t, kws in LOCATION_TYPES.items():
        if any(k in n for k in kws):
            return t
    return "other"


def has_safety_keyword(text: str) -> bool:
    t = (text or "").lower()
    return any(k in t for k in SAFETY_KEYWORDS)


def priority_frame(text, category, severity, affected, location_name, history_count) -> pd.DataFrame:
    return pd.DataFrame([{
        "text": text, "category": category or "other", "severity": int(severity),
        "affected_users": int(affected), "location_type": location_type(location_name),
        "history_count": int(history_count),
    }])
