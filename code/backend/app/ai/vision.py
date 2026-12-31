"""Photo -> complaint category suggestion.

Order of preference:
  1. Gemini vision (needs GEMINI_API_KEY; free key at https://aistudio.google.com/apikey)
  2. YOLO with YOUR trained weights (YOLO_WEIGHTS)
  3. Nothing available -> the app tells the user to pick the category themselves.
The result is only a SUGGESTION. Staff still confirm the final category.
"""
import base64
import io
import json
import re
import tempfile
from pathlib import Path

import httpx

from app.constants import CATEGORIES, YOLO_CLASS_TO_CATEGORY
from app.core.config import settings
from app.core.logging import log

PROMPT = (
    "You help the maintenance team of a college campus. Look at this photo and decide what kind of campus "
    "complaint it shows. Choose `category` from EXACTLY this list: " + ", ".join(CATEGORIES) + ".\n"
    "Guide: electrical = wires, sockets, switch boards, fans, lights, sparks, burnt fittings; "
    "water_supply = leaking pipes or taps, water tanks, water on the floor; "
    "infrastructure = potholes, cracked walls or roofs, broken doors/gates/roads, wrongly parked vehicles blocking paths; "
    "sanitation = garbage, overflowing bins, dirty washrooms or classrooms; "
    "hostel = hostel rooms, beds, mess or hostel facilities; "
    "it_wifi = computers, projectors, routers, network equipment; "
    "academic_facilities = broken benches, desks, boards, lab equipment; other = anything else or not a campus problem.\n"
    "Reply with JSON only, no markdown: "
    '{"category": "...", "confidence": 0.0-1.0, "label": "2-5 words naming what is shown", '
    '"title": "short complaint title", "description": "one factual sentence about what is visible", '
    '"safety": true or false (true only if there is a danger to people, e.g. exposed live wires, fire, smoke)}'
)


def available() -> bool:
    return bool(settings.GEMINI_API_KEY) or bool(settings.YOLO_WEIGHTS)


def _shrink(data: bytes, mime: str) -> tuple[bytes, str]:
    """Send a smaller copy to Gemini (faster, cheaper). Falls back to the original if Pillow is missing."""
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(data))
        im.thumbnail((1280, 1280))
        out = io.BytesIO()
        im.convert("RGB").save(out, "JPEG", quality=88)
        return out.getvalue(), "image/jpeg"
    except Exception:
        return data, mime


def _parse(text: str) -> dict | None:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
    except ValueError:
        return None
    cat = str(d.get("category", "other")).strip().lower()
    if cat not in CATEGORIES:
        cat = "other"
    try:
        conf = max(0.0, min(1.0, float(d.get("confidence", 0.5))))
    except (TypeError, ValueError):
        conf = 0.5
    clip = lambda v, n: str(v or "").strip()[:n]  # noqa: E731
    return {"category": cat, "confidence": conf, "label": clip(d.get("label"), 60), "title": clip(d.get("title"), 120),
            "description": clip(d.get("description"), 300), "safety": bool(d.get("safety"))}


def _gemini(data: bytes, mime: str) -> dict | None:
    data, mime = _shrink(data, mime)
    try:
        r = httpx.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{settings.GEMINI_MODEL}:generateContent",
            headers={"x-goog-api-key": settings.GEMINI_API_KEY},
            json={"contents": [{"parts": [{"inline_data": {"mime_type": mime, "data": base64.b64encode(data).decode()}},
                                          {"text": PROMPT}]}],
                  "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json"}},
            timeout=40)
        r.raise_for_status()
        out = _parse(r.json()["candidates"][0]["content"]["parts"][0]["text"])
        return {**out, "source": "gemini"} if out else None
    except Exception as e:
        log.error("Gemini vision failed: %s", e)
        return None


def _yolo(data: bytes) -> dict | None:
    from app.ai import yolo_detector
    if not yolo_detector.available():
        return None
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "photo.jpg"
        p.write_bytes(data)
        det = yolo_detector.detect(str(p))
    if not det:
        return None
    cat = YOLO_CLASS_TO_CATEGORY.get(det["cls"], "other")
    label = det["cls"].replace("_", " ")
    return {"category": cat, "confidence": det["conf"], "label": label, "title": label.capitalize(),
            "description": f"The photo appears to show: {label}.", "safety": False, "source": "yolo"}


def analyze(data: bytes, mime: str) -> dict:
    res = None
    if settings.GEMINI_API_KEY:
        res = _gemini(data, mime)
    if res is None and settings.YOLO_WEIGHTS:
        res = _yolo(data)
    if res:
        return {"available": True, **res, "note": "AI suggestion only. Staff confirm the final category."}
    if not available():
        note = "Photo AI is not set up. Add GEMINI_API_KEY to backend/.env (free key) and restart the backend."
    else:
        note = "The AI could not read this photo. Please choose the category yourself."
    return {"available": available(), "source": None, "category": None, "confidence": None, "label": "",
            "title": "", "description": "", "safety": False, "note": note}
