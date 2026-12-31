from sqlalchemy import select
from sqlalchemy.orm import Session

from app.constants import CATEGORY_TO_DEPARTMENT
from app.models import Department, Notification, User


def notify(db: Session, user_id: int, title: str, body: str, complaint_id: int | None = None):
    """Store an in-app notification. The web app shows these in the bell menu and Notifications page."""
    db.add(Notification(user_id=user_id, title=title, body=body, complaint_id=complaint_id))


def admins(db: Session) -> list[User]:
    return list(db.scalars(select(User).where(User.role == "admin", User.is_active.is_(True))).all())


def local_staff(db: Session, department_id: int | None = None, category: str | None = None) -> list[User]:
    """Staff of the department that handles this complaint (the 'local' staff).
    If the department is not decided yet, it is derived from the category. If that department has
    no staff (or nothing is known), every active staff member is alerted so nothing urgent is missed."""
    if department_id is None and category:
        dname = CATEGORY_TO_DEPARTMENT.get(category)
        if dname:
            department_id = db.scalar(select(Department.id).where(Department.name == dname))
    q = select(User).where(User.role == "staff", User.is_active.is_(True))
    if department_id:
        dept_staff = db.scalars(q.where(User.department_id == department_id)).all()
        if dept_staff:
            return list(dept_staff)
    return list(db.scalars(q).all())


def notify_urgent(db: Session, title: str, body: str, complaint_id: int, department_id: int | None = None,
                  category: str | None = None, extra_user_ids: list[int] | None = None) -> int:
    """Send ONE urgent notification to every higher admin and to the local (department) staff.
    A person never receives the same urgent message twice. Returns how many people were notified."""
    ids = {a.id for a in admins(db)} | {s.id for s in local_staff(db, department_id, category)}
    ids |= set(extra_user_ids or [])
    for uid in ids:
        notify(db, uid, title, body, complaint_id)
    return len(ids)
