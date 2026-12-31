"""Auto-delete old complaints. Complaints older than COMPLAINT_RETENTION_DAYS (default 30 = one month)
are soft-deleted: hidden from every list, then hard-deleted together with their images on the next
maintenance run. Run automatically at API start-up and via POST /admin/purge-old-complaints."""
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.core.config import settings
from app.core.logging import log


def purge_old_complaints(db) -> dict:
    cutoff = datetime.now(timezone.utc) - timedelta(days=settings.COMPLAINT_RETENTION_DAYS)
    from app.models import Complaint, ComplaintImage

    # Step 1: mark old ones as deleted (hidden from lists immediately).
    stale = db.scalars(select(Complaint).where(Complaint.created_at < cutoff, Complaint.deleted_at.is_(None))).all()
    now = datetime.now(timezone.utc)
    for c in stale:
        c.deleted_at = now
    if stale:
        db.commit()

    # Step 2: hard-delete anything already marked in an earlier run.
    gone = db.scalars(select(Complaint).where(Complaint.deleted_at.is_not(None))).all()
    files = []
    for c in gone:
        files += [i.path for i in c.images]
    for c in gone:
        db.delete(c)
    if gone:
        db.commit()
        for p in files:
            f = settings.UPLOAD_DIR / p
            if f.exists():
                f.unlink(missing_ok=True)
    if stale or gone:
        log.info("Retention: hid %d, deleted %d complaints (cutoff %s)", len(stale), len(gone), cutoff)
    return {"hidden": len(stale), "deleted": len(gone), "retention_days": settings.COMPLAINT_RETENTION_DAYS}
