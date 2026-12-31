import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.ai import vision, yolo_detector
from app.constants import CATEGORIES, PRIORITIES, STATUSES, YOLO_CLASS_TO_CATEGORY
from app.core.config import settings
from app.db.session import get_db
from app.deps import current_user, require
from app.models import (Assignment, Complaint, ComplaintImage, Feedback, StatusHistory, Suggestion, User)
from app.schemas import (AssignIn, ComplaintIn, ComplaintOut, FeedbackIn, HistoryOut, PredictIn, ReviewIn,
                         StatusIn, SuggestionIn)
from app.services import complaints as svc
from app.services.notifications import local_staff, notify

router = APIRouter(tags=["complaints"])
ALLOWED_IMG = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
MAX_IMG = 8 * 1024 * 1024
NEXT = {"submitted": ["under_review", "assigned"], "under_review": ["assigned"],
        "assigned": ["in_progress"], "in_progress": ["resolved"], "resolved": ["closed", "in_progress"], "closed": []}


def can_view(u: User, c: Complaint, db: Session) -> bool:
    if u.role == "admin" or c.reporter_id == u.id:
        return True
    if u.role == "staff":
        return db.scalar(select(Assignment.id).where(Assignment.complaint_id == c.id,
                                                     Assignment.staff_id == u.id, Assignment.active)) is not None
    return False


def decorate(db: Session, rows):
    """Attach 'N similar reports merged' and the original's code, without changing the database."""
    rows = list(rows) if not isinstance(rows, Complaint) else [rows]
    ids = [c.id for c in rows]
    counts = dict(db.execute(select(Complaint.duplicate_of_id, func.count(Complaint.id)).where(
        Complaint.duplicate_of_id.in_(ids), Complaint.deleted_at.is_(None)).group_by(Complaint.duplicate_of_id)).all()) if ids else {}
    roots = {c.duplicate_of_id for c in rows if c.duplicate_of_id}
    codes = dict(db.execute(select(Complaint.id, Complaint.code).where(Complaint.id.in_(roots))).all()) if roots else {}
    for c in rows:
        c.similar_count = counts.get(c.id, 0)
        c.duplicate_of_code = codes.get(c.duplicate_of_id)
    return rows


def get_or_404(db, cid) -> Complaint:
    c = db.get(Complaint, cid)
    if not c:
        raise HTTPException(404, "Complaint not found")
    return c


@router.post("/complaints/predict")
def predict(d: PredictIn, _: User = Depends(current_user), db: Session = Depends(get_db)):
    a = svc.analyse(db, d.description, d.reported_severity, d.affected_users, d.location_name)
    return {**a, "note": "AI suggestion only. Final decision is reviewed by staff."}


@router.post("/complaints/analyze-photo")
def analyze_photo(file: UploadFile = File(...), _: User = Depends(current_user)):
    """Look at a photo BEFORE the complaint is filed and suggest its category. Nothing is stored."""
    if file.content_type not in ALLOWED_IMG:
        raise HTTPException(415, "Only JPEG, PNG or WebP images are allowed")
    data = file.file.read(MAX_IMG + 1)
    if len(data) > MAX_IMG:
        raise HTTPException(413, "Image too large (max 8 MB)")
    return vision.analyze(data, file.content_type)


@router.post("/complaints", response_model=dict, status_code=201)
def create(d: ComplaintIn, u: User = Depends(require("student", "faculty", "admin")), db: Session = Depends(get_db)):
    if d.category and d.category not in CATEGORIES:
        raise HTTPException(422, f"category must be one of {CATEGORIES}")
    again = svc.find_repeat(db, u, d)
    if again:  # same person, same text, still open: do not create a second copy
        decorate(db, again)
        return {"complaint": ComplaintOut.model_validate(again).model_dump(mode="json"), "possible_duplicate": False,
                "already_submitted": True,
                "message": f"You already submitted this complaint as {again.code}. No new copy was created."}
    c, dup = svc.create(db, u, d)
    decorate(db, c)
    return {"complaint": ComplaintOut.model_validate(c).model_dump(mode="json"), "possible_duplicate": dup,
            "already_submitted": False,
            "message": (f"Complaint {c.code} submitted and linked to an existing report of the same problem." if dup
                        else f"Complaint {c.code} submitted.")}


@router.get("/complaints", response_model=list[ComplaintOut])
def list_complaints(status: str | None = None, department_id: int | None = None, needs_review: bool | None = None,
                    limit: int = 100, offset: int = 0, u: User = Depends(current_user), db: Session = Depends(get_db)):
    q = select(Complaint).where(Complaint.deleted_at.is_(None))
    if u.role in ("student", "faculty"):
        q = q.where(Complaint.reporter_id == u.id)  # reporters keep seeing their own report (marked "merged")
    elif u.role == "staff":
        q = q.where(Complaint.duplicate_of_id.is_(None))  # one complaint per problem, not one per reporter
        q = q.where(Complaint.id.in_(select(Assignment.complaint_id).where(Assignment.staff_id == u.id, Assignment.active)))
    if u.role == "admin":
        q = q.where(Complaint.duplicate_of_id.is_(None))  # merged copies are counted inside the original
    if status:
        q = q.where(Complaint.status == status)
    if department_id and u.role == "admin":
        q = q.where(Complaint.department_id == department_id)
    if needs_review is not None and u.role == "admin":
        q = q.where(Complaint.needs_review == needs_review)
    return decorate(db, db.scalars(q.order_by(Complaint.created_at.desc()).limit(min(limit, 200)).offset(offset)).all())


@router.get("/complaints/{cid}", response_model=ComplaintOut)
def get_complaint(cid: int, u: User = Depends(current_user), db: Session = Depends(get_db)):
    c = get_or_404(db, cid)
    if not can_view(u, c, db):
        raise HTTPException(403, "You cannot view this complaint")
    return decorate(db, c)[0]


@router.get("/complaints/{cid}/history", response_model=list[HistoryOut])
def history(cid: int, u: User = Depends(current_user), db: Session = Depends(get_db)):
    c = get_or_404(db, cid)
    if not can_view(u, c, db):
        raise HTTPException(403, "You cannot view this complaint")
    return db.scalars(select(StatusHistory).where(StatusHistory.complaint_id == cid).order_by(StatusHistory.id)).all()


def _save_image(f: UploadFile, data: bytes) -> str:
    ext = ALLOWED_IMG.get(f.content_type)
    if not ext:
        raise HTTPException(415, "Only JPEG, PNG or WebP images are allowed")
    if len(data) > MAX_IMG:
        raise HTTPException(413, "Image too large (max 8 MB)")
    settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    name = f"{uuid.uuid4().hex}{ext}"  # random name: never trust client filename
    (settings.UPLOAD_DIR / name).write_bytes(data)
    return name


@router.post("/complaints/{cid}/images", response_model=dict, status_code=201)
async def upload_image(cid: int, file: UploadFile = File(...), u: User = Depends(current_user),
                       db: Session = Depends(get_db)):
    c = get_or_404(db, cid)
    if c.reporter_id != u.id and u.role != "admin":
        raise HTTPException(403, "Only the reporter can attach images")
    name = _save_image(file, await file.read())
    img = ComplaintImage(complaint_id=cid, path=name, kind="report", uploaded_by=u.id)
    det = yolo_detector.detect(str(settings.UPLOAD_DIR / name))
    if det:
        img.yolo_class, img.yolo_confidence = det["cls"], det["conf"]
        hint = YOLO_CLASS_TO_CATEGORY.get(det["cls"])
        if hint and c.ai_category and hint != c.ai_category:
            c.needs_review = True
            c.review_reason = ((c.review_reason + "; ") if c.review_reason else "") + "image suggests different category"
    db.add(img)
    db.commit()
    return {"image_id": img.id, "detection": det, "detection_enabled": yolo_detector.available()}


@router.post("/complaints/{cid}/evidence", response_model=dict, status_code=201)
async def upload_evidence(cid: int, file: UploadFile = File(...), u: User = Depends(require("staff", "admin")),
                          db: Session = Depends(get_db)):
    c = get_or_404(db, cid)
    if not can_view(u, c, db):
        raise HTTPException(403, "Not assigned to you")
    name = _save_image(file, await file.read())
    img = ComplaintImage(complaint_id=cid, path=name, kind="evidence", uploaded_by=u.id)
    db.add(img)
    db.commit()
    return {"image_id": img.id}


@router.get("/images/{iid}")
def get_image(iid: int, u: User = Depends(current_user), db: Session = Depends(get_db)):
    img = db.get(ComplaintImage, iid)
    if not img:
        raise HTTPException(404, "Image not found")
    if not can_view(u, db.get(Complaint, img.complaint_id), db):
        raise HTTPException(403, "Forbidden")
    return FileResponse(settings.UPLOAD_DIR / img.path)


@router.patch("/complaints/{cid}/review", response_model=ComplaintOut)
def review(cid: int, d: ReviewIn, u: User = Depends(require("admin")), db: Session = Depends(get_db)):
    if d.final_category not in CATEGORIES or d.final_priority not in PRIORITIES:
        raise HTTPException(422, "Invalid category or priority")
    c = get_or_404(db, cid)
    c.final_category, c.final_priority = d.final_category, d.final_priority  # AI columns untouched
    c.needs_review, c.reviewed_by = False, u.id
    svc.route(db, c)
    if c.status == "submitted":
        svc.set_status(db, c, "under_review", u.id, "Reviewed by admin")
    if d.final_priority in ("critical", "high"):  # local staff of that department are told straight away
        tag = "IMMEDIATE ACTION" if d.final_priority == "critical" else "HIGH PRIORITY"
        for st in local_staff(db, c.department_id, c.final_category):
            notify(db, st.id, f"{tag}: {c.code}", f"{tag}: {c.title}\nLocation: {c.location_name or 'unspecified'}", c.id)
    db.commit()
    return decorate(db, c)[0]


@router.post("/complaints/{cid}/correct-category", response_model=ComplaintOut)
def user_correct(cid: int, category: str, u: User = Depends(current_user), db: Session = Depends(get_db)):
    """Reporter flags a wrong AI category: goes back to admin review."""
    c = get_or_404(db, cid)
    if c.reporter_id != u.id:
        raise HTTPException(403, "Only the reporter can do this")
    if category not in CATEGORIES:
        raise HTTPException(422, "Invalid category")
    c.user_category, c.needs_review, c.review_reason = category, True, "reporter disputed category"
    db.commit()
    return c


@router.post("/complaints/{cid}/assign", response_model=ComplaintOut)
def assign(cid: int, d: AssignIn, u: User = Depends(require("admin")), db: Session = Depends(get_db)):
    c = get_or_404(db, cid)
    staff = db.get(User, d.staff_id)
    if not staff or staff.role != "staff":
        raise HTTPException(422, "staff_id must be a staff user")
    if c.final_category is None:
        raise HTTPException(409, "Review the complaint (set final category/priority) before assigning")
    for a in db.scalars(select(Assignment).where(Assignment.complaint_id == cid, Assignment.active)):
        a.active = False
    db.add(Assignment(complaint_id=cid, staff_id=staff.id, department_id=c.department_id, assigned_by=u.id,
                      due_at=d.due_at or c.deadline))
    svc.set_status(db, c, "assigned", u.id, f"Assigned to {staff.name}")
    notify(db, staff.id, f"New task {c.code}", c.title, c.id)
    db.commit()
    return c


@router.post("/complaints/{cid}/status", response_model=ComplaintOut)
def change_status(cid: int, d: StatusIn, u: User = Depends(require("staff", "admin")), db: Session = Depends(get_db)):
    if d.status not in STATUSES:
        raise HTTPException(422, "Unknown status")
    c = get_or_404(db, cid)
    if not can_view(u, c, db):
        raise HTTPException(403, "Not assigned to you")
    if u.role == "staff" and d.status not in ("in_progress", "resolved"):
        raise HTTPException(403, "Staff can only set in_progress or resolved")
    if u.role == "staff" and d.status == "resolved" and not any(i.kind == "evidence" for i in c.images):
        raise HTTPException(409, "Upload resolution evidence before marking resolved")
    if d.status not in NEXT[c.status] and u.role != "admin":
        raise HTTPException(409, f"Cannot move from {c.status} to {d.status}")
    svc.set_status(db, c, d.status, u.id, d.note)
    db.commit()
    return c


@router.post("/complaints/{cid}/feedback", status_code=201)
def feedback(cid: int, d: FeedbackIn, u: User = Depends(current_user), db: Session = Depends(get_db)):
    c = get_or_404(db, cid)
    if c.reporter_id != u.id or c.status not in ("resolved", "closed"):
        raise HTTPException(403, "Feedback only by reporter after resolution")
    if db.scalar(select(Feedback.id).where(Feedback.complaint_id == cid)):
        raise HTTPException(409, "Feedback already given")
    db.add(Feedback(complaint_id=cid, user_id=u.id, rating=d.rating, comment=d.comment))
    if c.status == "resolved":
        svc.set_status(db, c, "closed", u.id, "Closed after feedback")
    db.commit()
    return {"ok": True}


@router.post("/suggestions", status_code=201)
def suggest(d: SuggestionIn, u: User = Depends(current_user), db: Session = Depends(get_db)):
    db.add(Suggestion(user_id=u.id, text=d.text))
    db.commit()
    return {"ok": True}
