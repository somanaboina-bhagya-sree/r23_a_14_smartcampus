from datetime import datetime, timezone
import re

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai import rag
from app.core.config import settings
from app.db.session import get_db
from app.deps import current_user, require
from app.models import (Assignment, Complaint, Feedback, IoTAlert, Notification, User)
from app.schemas import ChatIn, IoTReading, IoTReview, NotificationOut
from app.services import complaints as svc
from app.services import retention

router = APIRouter()
CODE_RE = re.compile(r"SC-\d{4}-\d{5}", re.I)


# ---------- notifications ----------
@router.get("/notifications", response_model=list[NotificationOut], tags=["notifications"])
def notifications(u: User = Depends(current_user), db: Session = Depends(get_db)):
    return db.scalars(select(Notification).where(Notification.user_id == u.id)
                      .order_by(Notification.id.desc()).limit(100)).all()


@router.post("/notifications/{nid}/read", tags=["notifications"])
def mark_read(nid: int, u: User = Depends(current_user), db: Session = Depends(get_db)):
    n = db.get(Notification, nid)
    if not n or n.user_id != u.id:
        raise HTTPException(404, "Not found")
    n.is_read = True
    db.commit()
    return {"ok": True}


# ---------- chatbot ----------
@router.post("/chatbot/ask", tags=["chatbot"])
def ask(d: ChatIn, u: User = Depends(current_user), db: Session = Depends(get_db)):
    m = CODE_RE.search(d.question)
    if m:  # status lookup is authenticated + scoped to the caller's own complaints
        c = db.scalar(select(Complaint).where(Complaint.code == m.group(0).upper()))
        if not c or (c.reporter_id != u.id and u.role != "admin"):
            return {"answer": "I can't find a complaint with that ID in your account.", "sources": [], "mode": "status"}
        return {"answer": f"Complaint {c.code} ('{c.title}') is currently **{c.status.replace('_', ' ')}**.",
                "sources": [], "mode": "status"}
    return rag.answer(d.question)


# ---------- map (public fields only: no description, no reporter) ----------
@router.get("/map/complaints", tags=["map"])
def map_complaints(category: str | None = None, u: User = Depends(current_user), db: Session = Depends(get_db)):
    q = select(Complaint).where(Complaint.latitude.is_not(None), Complaint.status.not_in(["closed"]),
                                Complaint.deleted_at.is_(None), Complaint.duplicate_of_id.is_(None))
    if category:
        q = q.where(Complaint.final_category == category)
    return [{"id": c.id, "code": c.code, "title": c.title, "lat": c.latitude, "lng": c.longitude,
             "category": c.final_category or c.ai_category, "priority": c.final_priority, "status": c.status}
            for c in db.scalars(q.limit(500)).all()]


@router.get("/map/hotspots", tags=["map"])
def hotspots(min_count: int = 3, _: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.execute(select(Complaint.location_name, func.count(Complaint.id), func.avg(Complaint.latitude),
                             func.avg(Complaint.longitude)).where(Complaint.location_name != "", Complaint.deleted_at.is_(None),
                                                   Complaint.duplicate_of_id.is_(None))
                      .group_by(Complaint.location_name).having(func.count(Complaint.id) >= min_count)
                      .order_by(func.count(Complaint.id).desc())).all()
    return [{"location": r[0], "count": r[1], "lat": r[2], "lng": r[3]} for r in rows]


# ---------- analytics ----------
@router.get("/analytics/summary", tags=["analytics"])
def summary(_: User = Depends(require("admin")), db: Session = Depends(get_db)):
    uniq = (Complaint.deleted_at.is_(None), Complaint.duplicate_of_id.is_(None))  # one complaint per problem
    total = db.scalar(select(func.count(Complaint.id)).where(*uniq)) or 0
    pending = db.scalar(select(func.count(Complaint.id)).where(Complaint.status.in_(svc.OPEN), *uniq)) or 0
    resolved = db.scalar(select(func.count(Complaint.id)).where(Complaint.status.in_(["resolved", "closed"]), *uniq)) or 0

    def group(col):
        return {str(k or "unassigned"): v for k, v in db.execute(select(col, func.count(Complaint.id)).where(*uniq).group_by(col))}

    done = db.scalars(select(Complaint).where(Complaint.resolved_at.is_not(None), *uniq)).all()
    hrs = [(c.resolved_at - c.created_at.replace(tzinfo=c.resolved_at.tzinfo)).total_seconds() / 3600 for c in done]
    monthly = {}
    for (d,) in db.execute(select(Complaint.created_at).where(*uniq)):
        monthly[d.strftime("%Y-%m")] = monthly.get(d.strftime("%Y-%m"), 0) + 1
    from app.models import Department
    dept = {n: c for n, c in db.execute(select(Department.name, func.count(Complaint.id)).join(
        Complaint, (Complaint.department_id == Department.id) & Complaint.deleted_at.is_(None) & Complaint.duplicate_of_id.is_(None), isouter=True).group_by(Department.name))}
    staff = []
    for s in db.scalars(select(User).where(User.role == "staff")):
        ids = [a for a in db.scalars(select(Assignment.complaint_id).where(Assignment.staff_id == s.id))]
        res = db.scalar(select(func.count(Complaint.id)).where(Complaint.id.in_(ids), Complaint.status.in_(["resolved", "closed"]))) if ids else 0
        rating = db.scalar(select(func.avg(Feedback.rating)).where(Feedback.complaint_id.in_(ids))) if ids else None
        staff.append({"name": s.name, "assigned": len(ids), "resolved": res or 0,
                      "avg_rating": round(rating, 2) if rating else None})
    return {"total": total, "pending": pending, "resolved": resolved,
            "needs_review": db.scalar(select(func.count(Complaint.id)).where(Complaint.needs_review, *uniq)) or 0,
            "by_department": dept, "by_priority": group(Complaint.final_priority), "by_category": group(Complaint.final_category),
            "monthly": dict(sorted(monthly.items())),
            "avg_resolution_hours": round(sum(hrs) / len(hrs), 2) if hrs else None, "staff_performance": staff}


@router.post("/admin/purge-old-complaints", tags=["analytics"])
def purge(_: User = Depends(require("admin")), db: Session = Depends(get_db)):
    return retention.purge_old_complaints(db)


@router.post("/admin/escalate-overdue", tags=["analytics"])
def escalate(_: User = Depends(require("admin")), db: Session = Depends(get_db)):
    return {"escalated": svc.escalate_overdue(db)}


# ---------- IoT ----------
THRESH = {"water_leak": 0.5, "temperature": 45.0, "air_quality": 150.0}


@router.post("/iot/readings", status_code=202, tags=["iot"])
def reading(r: IoTReading, x_device_key: str = Header(default=""), db: Session = Depends(get_db)):
    if x_device_key != settings.IOT_DEVICE_KEY:
        raise HTTPException(401, "Bad device key")
    th = THRESH[r.sensor_type]
    if r.value >= th:
        db.add(IoTAlert(device_id=r.device_id, sensor_type=r.sensor_type, value=r.value, threshold=th,
                        location_name=r.location_name))
        db.commit()
        return {"alert": True}
    return {"alert": False}


@router.get("/iot/alerts", tags=["iot"])
def alerts(_: User = Depends(require("admin", "staff")), db: Session = Depends(get_db)):
    return [{"id": a.id, "device_id": a.device_id, "sensor_type": a.sensor_type, "value": a.value,
             "threshold": a.threshold, "location_name": a.location_name, "status": a.status,
             "linked_complaint_id": a.linked_complaint_id, "created_at": a.created_at.isoformat()}
            for a in db.scalars(select(IoTAlert).order_by(IoTAlert.id.desc()).limit(100))]


@router.post("/iot/alerts/{aid}/review", tags=["iot"])
def review_alert(aid: int, d: IoTReview, u: User = Depends(require("admin", "staff")), db: Session = Depends(get_db)):
    from app.schemas import ComplaintIn
    a = db.get(IoTAlert, aid)
    if not a or a.status != "pending":
        raise HTTPException(404, "Pending alert not found")
    a.reviewed_by = u.id
    if d.action == "dismiss":
        a.status = "dismissed"
    else:  # human-confirmed -> creates a maintenance complaint (still goes through the normal pipeline)
        a.status = "confirmed"
        c, _ = svc.create(db, u, ComplaintIn(
            title=f"IoT alert: {a.sensor_type} at {a.location_name or a.device_id}",
            description=f"Sensor {a.device_id} reported {a.value} (threshold {a.threshold}). Confirmed by {u.name}.",
            location_name=a.location_name, reported_severity=4))
        a.linked_complaint_id = c.id
    db.commit()
    return {"status": a.status, "complaint_id": a.linked_complaint_id}
