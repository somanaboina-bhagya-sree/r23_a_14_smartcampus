from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai import duplicates, priority as prio, text_classifier
from app.ai.features import location_type
from app.constants import CATEGORY_TO_DEPARTMENT, DEADLINE_HOURS
from app.core.config import settings
from app.models import Assignment, Complaint, Department, StatusHistory, User
from app.services.notifications import admins, notify, notify_urgent

OPEN = ("submitted", "under_review", "assigned", "in_progress")


def next_code(db: Session) -> str:
    n = db.scalar(select(func.count(Complaint.id))) or 0
    year = datetime.now(timezone.utc).year
    code = f"SC-{year}-{n + 1:05d}"
    while db.scalar(select(Complaint.id).where(Complaint.code == code)):
        n += 1
        code = f"SC-{year}-{n + 1:05d}"
    return code


def _norm(t: str | None) -> str:
    return " ".join((t or "").lower().split())


def find_repeat(db: Session, user: User, data) -> Complaint | None:
    """Same person sending the exact same complaint again (double click, retry): return the one they already have."""
    since = datetime.now(timezone.utc) - timedelta(days=1)
    rows = db.scalars(select(Complaint).where(
        Complaint.reporter_id == user.id, Complaint.deleted_at.is_(None), Complaint.created_at >= since,
        Complaint.status.in_(OPEN))).all()
    for r in rows:
        if _norm(r.title) == _norm(data.title) and _norm(r.description) == _norm(data.description):
            return r
    return None


def history_count(db: Session, location_name: str) -> int:
    if not location_name:
        return 0
    return db.scalar(select(func.count(Complaint.id)).where(
        func.lower(Complaint.location_name) == location_name.lower())) or 0


def analyse(db: Session, text, severity, affected, location_name, user_category=None):
    """Run AI models. Returns a dict of predictions (None where a model is unavailable)."""
    cat = text_classifier.predict(text)
    ai_cat, conf = (cat if cat else (None, None))
    cat_for_prio = ai_cat or user_category
    p, src, safety = prio.predict(text, cat_for_prio, severity, affected, location_name,
                                  history_count(db, location_name))
    return {"category": ai_cat, "confidence": conf, "priority": p, "priority_source": src, "safety": safety}


def route(db: Session, c: Complaint):
    """Set department + deadline from FINAL category/priority (deterministic mapping)."""
    dname = CATEGORY_TO_DEPARTMENT.get(c.final_category or "")
    dept = db.scalar(select(Department).where(Department.name == dname)) if dname else None
    c.department_id = dept.id if dept else None
    if c.final_priority:
        c.deadline = c.created_at + timedelta(hours=DEADLINE_HOURS[c.final_priority])


def set_status(db: Session, c: Complaint, new: str, by: int | None, note: str | None = None):
    old = c.status
    c.status = new
    if new == "resolved":
        c.resolved_at = datetime.now(timezone.utc)
    db.add(StatusHistory(complaint_id=c.id, old_status=old, new_status=new, changed_by=by, note=note))
    notify(db, c.reporter_id, f"Complaint {c.code}: {new.replace('_', ' ')}", note or f"Status changed to {new}.", c.id)
    # People who reported the same problem were merged into this complaint: keep them informed too.
    for d in db.scalars(select(Complaint).where(Complaint.duplicate_of_id == c.id, Complaint.deleted_at.is_(None))).all():
        d.status = new
        if new == "resolved":
            d.resolved_at = c.resolved_at
        notify(db, d.reporter_id, f"Complaint {d.code}: {new.replace('_', ' ')}",
               f"Your report was merged with {c.code}. Status: {new.replace('_', ' ')}.", d.id)


def create(db: Session, user: User, data) -> tuple[Complaint, bool]:
    text = f"{data.title}. {data.description}"
    a = analyse(db, text, data.reported_severity, data.affected_users, data.location_name, data.category)
    c = Complaint(code=next_code(db), reporter_id=user.id, title=data.title, description=data.description,
                  location_name=data.location_name, latitude=data.latitude, longitude=data.longitude,
                  reported_severity=data.reported_severity, affected_users=data.affected_users,
                  user_category=data.category, ai_category=a["category"], ai_category_confidence=a["confidence"],
                  ai_priority=a["priority"], ai_priority_source=a["priority_source"])
    reasons = []
    if a["category"] is None:
        reasons.append("no AI model available")
    elif a["confidence"] < settings.CONFIDENCE_REVIEW_THRESHOLD:
        reasons.append("low classifier confidence")
    if a["safety"]:
        reasons.append("possible safety issue")
    if a["priority"] in ("critical", "high"):
        reasons.append("high-priority recommendation")
    if data.category and a["category"] and data.category != a["category"]:
        reasons.append("user category differs from AI")
    # Auto-accept only confident, non-safety, non-urgent predictions. Everything else needs a human.
    auto = not reasons and a["category"] is not None and a["priority"] is not None
    c.needs_review = not auto
    c.review_reason = "; ".join(reasons) or None
    if auto:
        c.final_category, c.final_priority = a["category"], a["priority"]
    elif not a["category"] and data.category:
        c.final_category = None  # wait for admin; user category only a hint
    db.add(c)
    db.flush()

    # ---- duplicate detection: link to the ORIGINAL (root) open complaint about the same problem ----
    loc = _norm(data.location_name)
    q = select(Complaint).where(Complaint.status.in_(OPEN), Complaint.id != c.id,
                                Complaint.deleted_at.is_(None), Complaint.duplicate_of_id.is_(None))
    cat_guess = a["category"] or data.category
    if loc:
        q = q.where(func.lower(func.trim(Complaint.location_name)) == loc)
    elif cat_guess:  # no location typed: compare only with open complaints of the same category
        q = q.where((Complaint.final_category == cat_guess) | (Complaint.ai_category == cat_guess))
    else:
        q = q.where(Complaint.id == -1)
    cands = [(x.id, f"{x.title}. {x.description}") for x in db.scalars(q).all()]
    root_id = duplicates.find_duplicate(text, cands)
    root = db.get(Complaint, root_id) if root_id else None
    if root:
        c.duplicate_of_id = root.id
        c.needs_review = False                      # the original is already being handled
        c.review_reason = None
        c.final_category, c.final_priority = root.final_category, root.final_priority
        c.department_id, c.deadline, c.status = root.department_id, root.deadline, root.status
        db.add(StatusHistory(complaint_id=c.id, old_status=None, new_status=root.status, changed_by=user.id,
                             note=f"Merged with {root.code} (same problem)"))
        notify(db, user.id, f"Complaint {c.code} merged with {root.code}",
               f"Someone already reported this problem. We linked your report to {root.code} and will update you on it.", c.id)
        db.commit()
        return c, True

    if auto:
        route(db, c)
    db.add(StatusHistory(complaint_id=c.id, old_status=None, new_status="submitted", changed_by=user.id,
                         note="Complaint submitted"))
    notify(db, user.id, f"Complaint {c.code} received", "We have received your complaint.", c.id)

    urgent = a["priority"] in ("critical", "high") or bool(a["safety"])
    if urgent:
        # Immediate action: ONE message to every higher admin AND the local (department) staff.
        tag = "IMMEDIATE ACTION" if (a["priority"] == "critical" or a["safety"]) else "HIGH PRIORITY"
        body = (f"{tag}: {c.title}\nLocation: {data.location_name or 'unspecified'} · "
                f"AI priority: {a['priority'] or 'pending'}"
                + (" · POSSIBLE SAFETY ISSUE" if a["safety"] else ""))
        notify_urgent(db, f"{tag}: {c.code}", body, c.id, department_id=c.department_id,
                      category=c.final_category or a["category"] or data.category)
    elif c.needs_review:
        for adm in admins(db):
            notify(db, adm.id, f"Review needed: {c.code}", c.review_reason or "Manual review", c.id)
    db.commit()
    return c, False


def escalate_overdue(db: Session) -> int:
    now = datetime.now(timezone.utc)
    rows = db.scalars(select(Complaint).where(Complaint.status.in_(OPEN), Complaint.escalated.is_(False),
                                              Complaint.deleted_at.is_(None), Complaint.duplicate_of_id.is_(None),
                                              Complaint.deadline.is_not(None))).all()
    n = 0
    for c in rows:
        dl = c.deadline if c.deadline.tzinfo else c.deadline.replace(tzinfo=timezone.utc)
        if dl < now:
            c.escalated = True
            n += 1
            assigned = list(db.scalars(select(Assignment.staff_id).where(Assignment.complaint_id == c.id, Assignment.active)))
            notify_urgent(db, f"IMMEDIATE ACTION — OVERDUE: {c.code}",
                          f"Deadline passed for '{c.title}'. Escalated to higher authorities for immediate action.",
                          c.id, department_id=c.department_id, category=c.final_category, extra_user_ids=assigned)
    db.commit()
    return n
