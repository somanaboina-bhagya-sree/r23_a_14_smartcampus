import os, tempfile
_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
os.environ["UPLOAD_DIR"] = f"{_tmp}/up"
os.environ["ALLOW_OPEN_ADMIN_SIGNUP"] = "true"

import pytest
from fastapi.testclient import TestClient
from app.main import app

P = "/api/v1"


@pytest.fixture(scope="module")
def c():
    with TestClient(app) as client:
        yield client


_rolls = iter(range(1, 1000))


def reg(c, name, email, role="student"):
    body = {"name": name, "email": email, "password": "Passw0rd!x", "role": role}
    if role == "student":
        body["roll_no"] = f"T{next(_rolls):03d}"
    r = c.post(f"{P}/auth/register", json=body)
    assert r.status_code == 201, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}, r.json()["user"]["id"]


def test_full_flow(c):
    assert c.get("/health").json()["status"] == "ok"
    s, _ = reg(c, "Stu Dent", "s@t.edu")
    other, _ = reg(c, "Other Stu", "o@t.edu")
    adm, _ = reg(c, "Ad Min", "a@t.edu", "admin")
    stf, stf_id = reg(c, "Sta Ff", "st@t.edu", "staff")
    assert c.post(f"{P}/auth/login", json={"email": "s@t.edu", "password": "bad"}).status_code == 401
    assert c.get(f"{P}/complaints").status_code == 401

    r = c.post(f"{P}/complaints", headers=s, json={"title": "Socket sparking", "description":
               "Power socket in Hostel A is sparking and smells burnt, many students affected",
               "location_name": "Hostel A", "latitude": 17.38, "longitude": 78.48, "reported_severity": 4, "affected_users": 20})
    assert r.status_code == 201, r.text
    cid = r.json()["complaint"]["id"]
    comp = r.json()["complaint"]
    assert comp["ai_category"] == "electrical"
    assert comp["needs_review"] is True  # safety issue -> human review
    assert comp["final_category"] is None  # AI never final for safety issues

    assert c.get(f"{P}/complaints/{cid}", headers=other).status_code == 403   # privacy
    assert c.get(f"{P}/complaints/{cid}", headers=s).status_code == 200
    assert c.post(f"{P}/complaints/{cid}/assign", headers=adm, json={"staff_id": stf_id}).status_code == 409  # not reviewed

    r = c.patch(f"{P}/complaints/{cid}/review", headers=adm, json={"final_category": "electrical", "final_priority": "critical"})
    assert r.json()["department_id"] and r.json()["ai_priority"] != "bogus"
    assert r.json()["status"] == "under_review"
    assert c.post(f"{P}/complaints/{cid}/assign", headers=adm, json={"staff_id": stf_id}).json()["status"] == "assigned"
    assert c.get(f"{P}/complaints", headers=stf).json()[0]["id"] == cid
    assert c.get(f"{P}/complaints", headers=other).json() == []
    assert c.post(f"{P}/complaints/{cid}/status", headers=stf, json={"status": "in_progress"}).status_code == 200
    assert c.post(f"{P}/complaints/{cid}/status", headers=stf, json={"status": "resolved"}).status_code == 409  # no evidence
    png = b"\x89PNG\r\n\x1a\n" + b"0" * 50
    assert c.post(f"{P}/complaints/{cid}/evidence", headers=stf, files={"file": ("e.png", png, "image/png")}).status_code == 201
    assert c.post(f"{P}/complaints/{cid}/images", headers=s, files={"file": ("x.exe", b"MZ", "application/x-msdownload")}).status_code == 415
    assert c.post(f"{P}/complaints/{cid}/status", headers=stf, json={"status": "resolved"}).status_code == 200
    assert c.post(f"{P}/complaints/{cid}/feedback", headers=s, json={"rating": 5}).status_code == 201
    assert [h["new_status"] for h in c.get(f"{P}/complaints/{cid}/history", headers=s).json()][-1] == "closed"

    a = c.get(f"{P}/analytics/summary", headers=adm).json()
    assert a["total"] == 1 and a["resolved"] == 1
    assert c.get(f"{P}/analytics/summary", headers=s).status_code == 403
    assert len(c.get(f"{P}/notifications", headers=s).json()) >= 3
    m = c.get(f"{P}/map/complaints", headers=other).json()
    assert all("description" not in x for x in m)


def test_chatbot_privacy_and_rag(c):
    s, _ = reg(c, "Chat Stu", "cs@t.edu")
    r = c.post(f"{P}/chatbot/ask", headers=s, json={"question": "How do I submit a complaint?"}).json()
    assert r["sources"] and r["mode"] in ("retrieval_only", "gemini_rag")
    r = c.post(f"{P}/chatbot/ask", headers=s, json={"question": "status of SC-2099-00001"}).json()
    assert "can't find" in r["answer"]


def test_iot_requires_human_review(c):
    adm, _ = reg(c, "Iot Admin", "ia@t.edu", "admin")
    assert c.post(f"{P}/iot/readings", json={"device_id": "e1", "sensor_type": "water_leak", "value": 1}, headers={"X-Device-Key": "no"}).status_code == 401
    assert c.post(f"{P}/iot/readings", json={"device_id": "e1", "sensor_type": "water_leak", "value": 1.0, "location_name": "Hostel B"},
                  headers={"X-Device-Key": "change-me-device-key"}).json()["alert"] is True
    al = c.get(f"{P}/iot/alerts", headers=adm).json()
    assert al[0]["status"] == "pending"
    r = c.post(f"{P}/iot/alerts/{al[0]['id']}/review", headers=adm, json={"action": "confirm"}).json()
    assert r["complaint_id"]


def test_users_expose_active_flag(c):
    adm, _ = reg(c, "Flag Admin", "flag@t.edu", "admin")
    _, uid = reg(c, "Toggle Me", "toggle@t.edu")
    users = c.get(f"{P}/users", headers=adm).json()
    assert all("is_active" in u for u in users)
    assert c.patch(f"{P}/users/{uid}/active?active=false", headers=adm).json()["is_active"] is False
    assert c.post(f"{P}/auth/login", json={"email": "toggle@t.edu", "password": "Passw0rd!x"}).status_code == 401


def test_roll_number_accounts_and_portals(c):
    # Student registers with a roll number only (no email), then signs in with it (case-insensitive)
    r = c.post(f"{P}/auth/register", json={"name": "Roll Student", "roll_no": "21cs777", "password": "Passw0rd!x"})
    assert r.status_code == 201, r.text
    assert r.json()["user"]["roll_no"] == "21CS777" and r.json()["user"]["role"] == "student"
    ok = c.post(f"{P}/auth/login", json={"roll_no": " 21cs777 ", "password": "Passw0rd!x", "portal": "student"})
    assert ok.status_code == 200 and ok.json()["user"]["roll_no"] == "21CS777"
    assert c.post(f"{P}/auth/login", json={"roll_no": "21CS777", "password": "nope"}).status_code == 401

    # duplicates and validation
    dup = c.post(f"{P}/auth/register", json={"name": "Dup", "roll_no": "21CS777", "password": "Passw0rd!x"})
    assert dup.status_code == 409
    assert c.post(f"{P}/auth/register", json={"name": "No Roll", "password": "Passw0rd!x"}).status_code == 422
    assert c.post(f"{P}/auth/register", json={"name": "Bad Roll", "roll_no": "a b!", "password": "Passw0rd!x"}).status_code == 422
    assert c.post(f"{P}/auth/register", json={"name": "No Mail", "role": "faculty", "password": "Passw0rd!x"}).status_code == 422
    assert c.post(f"{P}/auth/login", json={"password": "x"}).status_code == 422                       # no identifier
    assert c.post(f"{P}/auth/login", json={"email": "a@b.co", "roll_no": "X123", "password": "x"}).status_code == 422

    # every role has its own login tab: right password but wrong tab is refused
    reg(c, "Portal Admin", "padmin@t.edu", "admin")
    wrong = c.post(f"{P}/auth/login", json={"email": "padmin@t.edu", "password": "Passw0rd!x", "portal": "staff"})
    assert wrong.status_code == 403 and "admin" in wrong.json()["detail"]
    assert c.post(f"{P}/auth/login", json={"email": "padmin@t.edu", "password": "Passw0rd!x", "portal": "admin"}).status_code == 200
    # a student's roll number does not work on the staff tab
    assert c.post(f"{P}/auth/login", json={"roll_no": "21CS777", "password": "Passw0rd!x", "portal": "staff"}).status_code == 403


def test_admin_creates_accounts_with_roll_numbers(c):
    adm, _ = reg(c, "Roll Admin", "radmin@t.edu", "admin")
    r = c.post(f"{P}/users", headers=adm, json={"name": "Made Student", "role": "student", "roll_no": "ADM001", "password": "Passw0rd!x"})
    assert r.status_code == 201 and r.json()["roll_no"] == "ADM001"
    assert c.post(f"{P}/users", headers=adm, json={"name": "Again", "role": "student", "roll_no": "adm001", "password": "Passw0rd!x"}).status_code == 409
    r = c.post(f"{P}/users", headers=adm, json={"name": "Made Staff", "role": "staff", "email": "ms@t.edu", "roll_no": "IGNORED1", "password": "Passw0rd!x"})
    assert r.status_code == 201 and r.json()["roll_no"] is None   # roll numbers belong to students only


def test_staff_signup_closed_when_not_enabled(c, monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "ALLOW_OPEN_ADMIN_SIGNUP", False)
    r = c.post(f"{P}/auth/register", json={"name": "Sneaky", "email": "sneaky@t.edu", "role": "admin", "password": "Passw0rd!x"})
    assert r.status_code == 403


def test_ensure_schema_upgrades_old_database(tmp_path):
    """A users table made by the previous version (no roll_no) is upgraded in place, keeping its rows."""
    from sqlalchemy import create_engine, inspect, text
    from app.db.session import ensure_schema
    eng = create_engine(f"sqlite:///{tmp_path}/old.db")
    with eng.begin() as conn:
        conn.execute(text("CREATE TABLE users (id INTEGER PRIMARY KEY, name VARCHAR(120), email VARCHAR(255))"))
        conn.execute(text("INSERT INTO users (name, email) VALUES ('Old User', 'old@t.edu')"))
    ensure_schema(eng)
    ensure_schema(eng)  # idempotent
    assert "roll_no" in {col["name"] for col in inspect(eng).get_columns("users")}
    with eng.connect() as conn:
        assert conn.execute(text("SELECT name FROM users")).scalar() == "Old User"


def test_duplicates_are_shown_once_and_urgent_alerts_reach_admin_and_staff(c):
    adm, adm_id = reg(c, "Dup Admin", "dupadmin@t.edu", "admin")
    stf, stf_id = reg(c, "Dup Staff", "dupstaff@t.edu", "staff")
    s1, _ = reg(c, "Dup One", "dup1@t.edu")
    s2, _ = reg(c, "Dup Two", "dup2@t.edu")
    body = {"title": "Wi-Fi down in library", "description": "Wi-Fi keeps disconnecting in the library, cannot attend online classes",
            "location_name": "Central Library Dup", "reported_severity": 2, "affected_users": 3}

    first = c.post(f"{P}/complaints", headers=s1, json=body)
    assert first.status_code == 201, first.text
    # same person pressing Submit twice -> no second copy
    again = c.post(f"{P}/complaints", headers=s1, json=body).json()
    assert again["already_submitted"] is True and again["complaint"]["id"] == first.json()["complaint"]["id"]
    # another person reports the same problem -> merged into the original
    second = c.post(f"{P}/complaints", headers=s2, json=body).json()
    assert second["possible_duplicate"] is True
    root_id = first.json()["complaint"]["id"]
    assert second["complaint"]["duplicate_of_id"] == root_id

    ids = [x["id"] for x in c.get(f"{P}/complaints?limit=200", headers=adm).json() if x["location_name"] == "Central Library Dup"]
    assert ids == [root_id]                                                    # admin sees ONE complaint
    assert c.get(f"{P}/complaints/{root_id}", headers=adm).json()["similar_count"] == 1
    mine = c.get(f"{P}/complaints", headers=s2).json()                         # the second reporter can still track theirs
    assert len(mine) == 1 and mine[0]["duplicate_of_code"]

    # urgent complaint -> one notification each for the admin AND the local staff
    r = c.post(f"{P}/complaints", headers=s1, json={"title": "Live wire exposed", "description":
               "Exposed live wire sparking near the main gate, danger of electric shock to everyone",
               "location_name": "Main Gate Dup", "reported_severity": 5, "affected_users": 50})
    assert r.status_code == 201, r.text
    code = r.json()["complaint"]["code"]
    for who in (adm, stf):
        hits = [n for n in c.get(f"{P}/notifications", headers=who).json() if code in n["title"] and "IMMEDIATE" in n["title"]]
        assert len(hits) == 1


def test_photo_ai_endpoint_without_key_is_graceful(c):
    import io
    from PIL import Image
    s, _ = reg(c, "Photo Stu", "photo@t.edu")
    buf = io.BytesIO(); Image.new("RGB", (64, 64), "red").save(buf, "JPEG")
    r = c.post(f"{P}/complaints/analyze-photo", headers=s, files={"file": ("a.jpg", buf.getvalue(), "image/jpeg")})
    assert r.status_code == 200, r.text
    body = r.json()
    assert "note" in body and body["category"] in (None, *__import__("app.constants", fromlist=["CATEGORIES"]).CATEGORIES)
    assert c.post(f"{P}/complaints/analyze-photo", headers=s, files={"file": ("a.txt", b"hi", "text/plain")}).status_code == 415
    assert c.post(f"{P}/complaints/analyze-photo", files={"file": ("a.jpg", buf.getvalue(), "image/jpeg")}).status_code == 401
