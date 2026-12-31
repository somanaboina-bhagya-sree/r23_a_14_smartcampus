"""Browser smoke test: drives the real web app against a real backend with a throw-away database.
The 3D map style is served from a tiny local stand-in (extruded boxes) so the test works offline.

Setup (once):  pip install playwright && playwright install chromium   (run inside the backend venv)
Before running: cd web && npm run build      (the backend serves web/dist)
Run:           python web/e2e/smoke_test.py
"""
import json, os, subprocess, sys, time, shutil, base64, re, tempfile, urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

HERE = Path(__file__).resolve().parent
ROOT = str(HERE.parents[1] / "backend")
TMP = tempfile.mkdtemp(prefix="smartcampus_e2e_")
DB = f"{TMP}/e2e.db"; UP = f"{TMP}/uploads"
SHOTS = HERE / "shots"; SHOTS.mkdir(exist_ok=True)
for f in (DB,):
    if os.path.exists(f): os.remove(f)
shutil.rmtree(UP, ignore_errors=True)
env = {**os.environ, "DATABASE_URL": f"sqlite:///{DB}", "UPLOAD_DIR": UP}
PY = os.environ.get("BACKEND_PYTHON", sys.executable)  # python that has the backend requirements installed
subprocess.run([PY, "scripts/seed_demo.py"], cwd=ROOT, env=env, check=True, capture_output=True)
srv = subprocess.Popen([PY, "-m", "uvicorn", "app.main:app", "--port", "8000"], cwd=ROOT, env=env,
                       stdout=open(f"{TMP}/uvicorn.log", "w"), stderr=subprocess.STDOUT)
for _ in range(40):
    try: urllib.request.urlopen("http://localhost:8000/health"); break
    except Exception: time.sleep(0.5)

if not (HERE.parents[0] / 'dist').exists(): sys.exit('Run `npm run build` in web/ first.')
# tiny valid 1x1 PNG
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")
FIX = f"{TMP}/fix.png"; open(FIX, "wb").write(PNG)

problems = []
URL = "http://localhost:8000/"
PW = "Demo@12345"

IDS = {"student": "21CS001", "admin": "admin@demo.edu", "staff": "electric@demo.edu", "faculty": "faculty@demo.edu"}

def login(page, who, ident=None, pw=PW):
    """who = the login tab: student (roll number) | faculty | staff | admin (Gmail / email)."""
    page.goto(URL + "#/login")
    page.get_by_role("button", name=who.capitalize(), exact=True).click()
    page.get_by_label("Roll number" if who == "student" else "Gmail / email").fill(ident or IDS[who])
    page.get_by_label(re.compile(r"^Password")).fill(pw)
    page.get_by_role("button", name=f"Sign in as {who}").click()
    page.wait_for_selector(".sidebar, .topbar")

def logout(page):
    page.evaluate("localStorage.clear()")
    page.goto(URL + "#/login"); page.reload()

# Stand-in for the online 3D style: a flat background plus extruded boxes around the campus centre.
def fake_style():
    feats = []
    for i in range(-3, 4):
        for j in range(-2, 3):
            if (i + j) % 2 == 0: continue
            lng, lat = 78.4867 + i * 0.0006, 17.3850 + j * 0.0005
            d = 0.00019
            feats.append({"type": "Feature", "properties": {"h": 14 + (i * 7 + j * 13) % 26},
                          "geometry": {"type": "Polygon", "coordinates": [[[lng-d, lat-d], [lng+d, lat-d], [lng+d, lat+d], [lng-d, lat+d], [lng-d, lat-d]]]}})
    return json.dumps({"version": 8, "sources": {"b": {"type": "geojson", "data": {"type": "FeatureCollection", "features": feats}}},
        "layers": [{"id": "bg", "type": "background", "paint": {"background-color": "#ece9e4"}},
                   {"id": "b3d", "type": "fill-extrusion", "source": "b", "paint": {"fill-extrusion-color": "#bdbdc6", "fill-extrusion-height": ["get", "h"], "fill-extrusion-opacity": 0.95}}]})

try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 1366, "height": 850})
        page = ctx.new_page()
        page.route("**/tiles.openfreemap.org/**", lambda r: r.fulfill(status=200, content_type="application/json", body=fake_style()))
        page.route("**/tile.openstreetmap.org/**", lambda r: r.abort())
        def on_console(m):
            # Network failures are judged per URL in on_resp below; this only keeps genuine script errors.
            if m.type == "error" and "Failed to load resource" not in m.text and "ERR_" not in m.text:
                problems.append("console: " + m.text)
        page.on("console", on_console)
        page.on("pageerror", lambda e: problems.append("pageerror: " + str(e)))
        def on_resp(r):
            u = r.url
            if not u.startswith(URL) or r.status < 400: return
            if re.search(r"/campus/campus-\d\.jpg$", u): return          # optional photos you may add yourself
            if "/auth/login" in u and r.status in (401, 403): return      # deliberate wrong password / wrong tab
            if r.status in (401, 409): return
            problems.append(f"HTTP {r.status} {u}")
        page.on("response", on_resp)

        # --- login page: portal tabs, bad password, wrong tab, student registration with a roll number
        page.goto(URL); page.wait_for_url("**#/login")
        expect(page.locator(".portal-tab")).to_have_text(["Student", "Faculty", "Staff", "Admin"])
        expect(page.get_by_label("Roll number")).to_be_visible()
        page.screenshot(path=f"{SHOTS}/01_login_student.png")
        page.get_by_label("Roll number").fill("21CS001"); page.get_by_label(re.compile(r"^Password")).fill("wrong")
        page.get_by_role("button", name="Sign in as student").click()
        expect(page.locator(".alert.error")).to_contain_text("Incorrect roll number or password")
        page.get_by_role("button", name="Admin", exact=True).click()
        expect(page.get_by_label("Gmail / email")).to_be_visible()
        expect(page.get_by_label("Roll number")).to_have_count(0)
        expect(page.get_by_role("button", name="Register")).to_have_count(0)   # no public sign-up for admin
        page.screenshot(path=f"{SHOTS}/01b_login_admin.png")
        # admin credentials on the Staff tab are refused
        page.get_by_role("button", name="Staff", exact=True).click()
        page.get_by_label("Gmail / email").fill("admin@demo.edu"); page.get_by_label(re.compile(r"^Password")).fill(PW)
        page.get_by_role("button", name="Sign in as staff").click()
        expect(page.locator(".alert.error")).to_contain_text("This is an admin account")
        # register a brand-new student with only a roll number
        page.goto(URL + "#/register")
        page.get_by_label("Full name").fill("Ravi Kumar"); page.get_by_label("Roll number").fill("22ec555")
        page.get_by_label(re.compile(r"^Password")).fill("Passw0rd!x"); page.get_by_label("Confirm password").fill("Different1!")
        page.get_by_role("button", name="Create account").click()
        expect(page.locator(".alert.error")).to_contain_text("Passwords do not match")
        page.get_by_label("Confirm password").fill("Passw0rd!x")
        page.screenshot(path=f"{SHOTS}/01c_register_student.png")
        page.get_by_role("button", name="Create account").click()
        expect(page.locator("h1")).to_contain_text("Hello, Ravi", timeout=8000)
        expect(page.locator(".who")).to_contain_text("22EC555")
        logout(page); login(page, "student", "22ec555", "Passw0rd!x")      # lower-case roll number still works
        expect(page.locator("h1")).to_contain_text("Hello, Ravi")
        logout(page)

        # --- student: create complaint
        login(page, "student")
        expect(page.locator("h1")).to_contain_text("Hello, Demo")
        page.screenshot(path=f"{SHOTS}/02_student_home.png")
        page.get_by_role("link", name="+ New complaint").click()
        page.get_by_label("Short title").fill("Socket sparking in Hostel A")
        page.get_by_label("What is the problem?").fill("Power socket in Hostel A is sparking and smells burnt, many students affected")
        page.get_by_role("button", name="Suggest category & priority").click()
        expect(page.locator(".alert.info")).to_contain_text("AI suggests", timeout=8000)
        page.get_by_label("Location (building, room)").fill("Hostel A")
        page.locator(".map").click(position={"x": 200, "y": 120})
        expect(page.get_by_text("Pinned ")).to_be_visible()
        page.locator("input[type=file]").set_input_files(FIX)
        expect(page.locator(".thumb img")).to_have_count(1)
        page.screenshot(path=f"{SHOTS}/03_new_complaint.png", full_page=True)
        page.get_by_role("button", name="Submit complaint").click()
        expect(page.locator(".success h1")).to_contain_text("SC-", timeout=8000)
        code = page.locator(".success h1").inner_text()
        print("created", code)
        page.screenshot(path=f"{SHOTS}/04_submitted.png")
        page.get_by_role("link", name="View complaint").click()
        expect(page.get_by_text("Wrong category?")).to_be_visible()
        expect(page.locator(".gallery img")).to_have_count(1, timeout=8000)
        page.screenshot(path=f"{SHOTS}/05_student_detail.png", full_page=True)

        # --- admin: review + assign
        logout(page); login(page, "admin")
        expect(page.locator("h1")).to_have_text("Dashboard")
        expect(page.get_by_text("Needs your review (1)")).to_be_visible()
        page.screenshot(path=f"{SHOTS}/06_admin_dash.png")
        page.locator(".row-link", has_text="Socket sparking").click()
        page.get_by_label("Final category").select_option("electrical")
        page.get_by_label("Final priority").select_option("critical")
        page.get_by_role("button", name="Confirm decision").click()
        expect(page.locator(".toast").last).to_contain_text("Decision saved")
        page.get_by_label("Staff member").select_option(label="Demo Electrician")
        page.get_by_role("button", name="Assign", exact=True).click()
        expect(page.locator(".toast").last).to_contain_text("Assigned")
        expect(page.locator(".page-head .pill").first).to_have_text("Assigned")
        page.screenshot(path=f"{SHOTS}/07_admin_detail.png", full_page=True)
        # 3D map: canvas renders, the open complaint shows as a pin, popup works, 2D/3D toggle works
        page.get_by_role("link", name="Campus map").click()
        expect(page.locator(".maplibregl-canvas")).to_be_visible(timeout=10000)
        expect(page.locator(".pin")).to_have_count(1, timeout=10000)
        page.wait_for_timeout(1800)
        page.screenshot(path=f"{SHOTS}/12_map_3d.png")
        page.locator(".pin").click()
        expect(page.locator(".maplibregl-popup-content")).to_contain_text("Socket sparking")
        page.get_by_role("button", name="Flat 2D").click(); page.wait_for_timeout(1200)
        page.screenshot(path=f"{SHOTS}/12b_map_flat.png")
        expect(page.get_by_role("button", name="3D view")).to_be_visible()

        # --- staff: work + evidence + resolve
        logout(page); login(page, "staff")
        expect(page.locator("h1")).to_have_text("My tasks")
        page.screenshot(path=f"{SHOTS}/08_staff_home.png")
        page.locator(".row-link", has_text="Socket sparking").click()
        expect(page.get_by_role("button", name="Mark resolved")).to_be_disabled()
        page.get_by_role("button", name="Start work").click()
        expect(page.locator(".page-head .pill").first).to_have_text("In progress")
        page.locator("label.btn:has-text('Upload fix photo') input").set_input_files(FIX)
        expect(page.locator(".gallery figure")).to_have_count(2, timeout=8000)
        page.get_by_role("button", name="Mark resolved").click()
        expect(page.locator(".page-head .pill").first).to_have_text("Resolved")

        # --- student: feedback -> closed
        logout(page); login(page, "student")
        page.get_by_role("link", name="My complaints").click()
        page.locator("tbody a", has_text="Socket sparking").first.click()
        page.get_by_label("5 stars").click()
        page.get_by_role("button", name="Submit feedback").click()
        expect(page.locator(".page-head .pill").first).to_have_text("Closed")
        page.screenshot(path=f"{SHOTS}/09_student_closed.png", full_page=True)
        page.get_by_role("link", name="Notifications").click()
        expect(page.locator(".row-link.notif").first).to_be_visible()
        page.screenshot(path=f"{SHOTS}/10_notifications.png")
        # assistant
        page.get_by_role("link", name="Assistant").click()
        page.get_by_placeholder("Type your question…").fill("What are the library timings?")
        page.get_by_role("button", name="Send").click()
        expect(page.locator(".bubble.bot").nth(1)).to_be_visible(timeout=10000)
        page.get_by_placeholder("Type your question…").fill(f"status of {code}")
        page.get_by_role("button", name="Send").click()
        expect(page.locator(".bubble.bot").nth(2)).to_contain_text("closed", timeout=10000)
        page.screenshot(path=f"{SHOTS}/11_assistant.png")
        # map
        page.get_by_role("link", name="Campus map").click()
        expect(page.locator(".maplibregl-canvas")).to_be_visible(timeout=10000); page.wait_for_timeout(800)
        # profile
        page.get_by_role("link", name="Profile").click()
        page.get_by_label("Phone").fill("9999999999"); page.get_by_role("button", name="Save profile").click()
        expect(page.locator(".toast").last).to_contain_text("Profile saved")

        # --- admin: analytics, users, departments, list filters
        logout(page); login(page, "admin")
        page.get_by_role("link", name="Analytics").click()
        expect(page.locator(".recharts-responsive-container").first).to_be_visible(); page.wait_for_timeout(1200)
        page.screenshot(path=f"{SHOTS}/13_analytics.png", full_page=True)
        page.get_by_role("link", name="Users").click()
        page.get_by_label("Role").select_option("student")
        page.get_by_label("Full name").fill("Made Student"); page.get_by_label("Roll number").fill("ADM777")
        page.get_by_label("Temporary password").fill("Passw0rd!x")
        page.get_by_role("button", name="Create account").click()
        expect(page.locator(".toast").last).to_contain_text("Account created")
        expect(page.locator("tr", has_text="ADM777")).to_be_visible()
        page.get_by_label("Role").select_option("staff")
        page.get_by_label("Full name").fill("New Plumber"); page.get_by_label("Gmail / email").fill("newp@demo.edu")
        page.get_by_label("Temporary password").fill("Passw0rd!x")
        page.get_by_label("Department").select_option(label="Plumbing Department")
        page.get_by_role("button", name="Create account").click()
        expect(page.locator(".toast").last).to_contain_text("Account created")
        row = page.locator("tr", has_text="newp@demo.edu")
        row.get_by_role("button", name="Deactivate").click()
        expect(row.locator(".pill")).to_have_text("Inactive")
        page.screenshot(path=f"{SHOTS}/14_users.png", full_page=True)
        page.get_by_role("link", name="Departments").click()
        page.get_by_label("Department name").fill("Security Office"); page.get_by_role("button", name="Add department").click()
        expect(page.get_by_text("Security Office")).to_be_visible()
        page.get_by_role("link", name="Complaints", exact=True).click()
        page.get_by_role("button", name="Closed").click()
        expect(page.locator("tbody tr")).to_have_count(1)
        page.get_by_role("button", name="Submitted").click()
        expect(page.get_by_text("No complaints match.")).to_be_visible()
        page.screenshot(path=f"{SHOTS}/15_admin_list.png")

        # --- route guard: student cannot open /analytics
        logout(page); login(page, "student")
        page.goto(URL + "#/analytics"); page.wait_for_selector(".sidebar")
        assert page.locator("h1").inner_text().startswith("Hello"), "guard failed"

        # --- mobile viewport
        m = b.new_context(viewport={"width": 390, "height": 800}, is_mobile=True, has_touch=True)
        mp = m.new_page()
        mp.route("**/tiles.openfreemap.org/**", lambda r: r.fulfill(status=200, content_type="application/json", body=fake_style()))
        mp.goto(URL + "#/login"); mp.screenshot(path=f"{SHOTS}/16a_mobile_login.png"); mp.get_by_label("Roll number").fill("21CS001"); mp.get_by_label(re.compile(r"^Password")).fill(PW)
        mp.get_by_role("button", name="Sign in as student").click(); mp.wait_for_selector(".topbar")
        mp.screenshot(path=f"{SHOTS}/16_mobile_home.png")
        mp.get_by_label("Open menu").click(); mp.wait_for_timeout(400)
        mp.screenshot(path=f"{SHOTS}/17_mobile_menu.png")
        mp.goto(URL + "#/complaints/new"); mp.wait_for_timeout(500)
        # horizontal overflow check
        ov = mp.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
        print("mobile horizontal overflow px:", ov)
        mp.screenshot(path=f"{SHOTS}/18_mobile_form.png", full_page=True)
        b.close()
    print("E2E FLOW PASSED")
except Exception:
    import traceback; traceback.print_exc(); print("E2E FAILED"); failed = True
else:
    failed = False
finally:
    srv.terminate()
# A 401 from the deliberate wrong-password step is expected; anything else is a real problem.
real = problems
print("PROBLEMS:", real or "none")
sys.exit(1 if (failed or real) else 0)
