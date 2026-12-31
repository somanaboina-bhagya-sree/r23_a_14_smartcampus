from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import create_token, hash_password, verify_password
from app.db.session import get_db
from app.deps import current_user, require
from app.models import Department, User
from app.schemas import (AdminUserCreate, ChangePasswordIn, DepartmentIn, DepartmentOut, LoginIn,
                         ProfileUpdate, RegisterIn, TokenOut, UserOut)
from app.core.config import settings as cfg

router = APIRouter(tags=["auth & users"])


def _placeholder_email(roll_no: str) -> str:
    # Students sign in with their roll number; the email column is required, so students without
    # an email get a reserved ".invalid" address that can never receive mail.
    return f"{roll_no.lower().replace('/', '-')}@students.invalid"


def _new_user(d, role: str, department_id=None) -> User:
    email = d.email.lower() if d.email else _placeholder_email(d.roll_no)
    roll = d.roll_no if role == "student" else None
    return User(name=d.name.strip(), email=email, roll_no=roll, password_hash=hash_password(d.password),
                role=role, phone=d.phone, department_id=department_id)


def _check_unique(db: Session, u: User):
    if db.scalar(select(User).where(User.email == u.email)):
        raise HTTPException(409, "Email already registered")
    if u.roll_no and db.scalar(select(User).where(User.roll_no == u.roll_no)):
        raise HTTPException(409, "Roll number already registered")


@router.post("/auth/register", response_model=TokenOut, status_code=201)
def register(d: RegisterIn, db: Session = Depends(get_db)):
    if d.role in ("staff", "admin") and not settings.ALLOW_OPEN_ADMIN_SIGNUP:
        raise HTTPException(403, "Staff and admin accounts are created by an administrator")
    u = _new_user(d, d.role)
    _check_unique(db, u)
    db.add(u)
    db.commit()
    return TokenOut(access_token=create_token(u.id, u.role), user=UserOut.model_validate(u))


@router.post("/auth/login", response_model=TokenOut)
def login(d: LoginIn, db: Session = Depends(get_db)):
    if d.roll_no:
        u = db.scalar(select(User).where(User.roll_no == d.roll_no))
    else:
        u = db.scalar(select(User).where(User.email == d.email.lower()))
    if not u or not verify_password(d.password, u.password_hash) or not u.is_active:
        raise HTTPException(401, "Incorrect roll number or password" if d.roll_no else "Incorrect email or password")
    if d.portal and u.role != d.portal:  # only revealed after the password was correct
        art = "an" if u.role[0] in "aeiou" else "a"
        raise HTTPException(403, f"This is {art} {u.role} account. Please use the {u.role} login tab.")
    return TokenOut(access_token=create_token(u.id, u.role), user=UserOut.model_validate(u))


@router.get("/auth/me", response_model=UserOut)
def me(u: User = Depends(current_user)):
    return u


@router.patch("/auth/me", response_model=UserOut)
def update_me(d: ProfileUpdate, u: User = Depends(current_user), db: Session = Depends(get_db)):
    for k, v in d.model_dump(exclude_unset=True).items():
        setattr(u, k, v)
    db.commit()
    return u


@router.patch("/auth/change-password")
def change_password(d: ChangePasswordIn, u: User = Depends(current_user), db: Session = Depends(get_db)):
    from app.core.security import hash_password, verify_password
    if not verify_password(d.current_password, u.password_hash):
        raise HTTPException(400, "Current password is incorrect")
    if d.new_password == d.current_password:
        raise HTTPException(400, "New password must be different from the current one")
    u.password_hash = hash_password(d.new_password)
    u.last_password_change = datetime.now(timezone.utc)
    db.commit()
    return {"ok": True, "message": "Password changed successfully"}


@router.post("/auth/photo", response_model=UserOut)
async def upload_photo(file: UploadFile = File(...), u: User = Depends(current_user), db: Session = Depends(get_db)):
    import uuid
    from app.constants import ALLOWED_AVATAR
    ext = ALLOWED_AVATAR.get(file.content_type)
    if not ext:
        raise HTTPException(415, "Only JPEG, PNG or WebP images are allowed")
    data = await file.read()
    if len(data) > 5 * 1024 * 1024:
        raise HTTPException(413, "Photo too large (max 5 MB)")
    cfg.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    name = f"avatar_{uuid.uuid4().hex}{ext}"
    (cfg.UPLOAD_DIR / name).write_bytes(data)
    if u.photo_path and (cfg.UPLOAD_DIR / u.photo_path).exists():
        (cfg.UPLOAD_DIR / u.photo_path).unlink()  # remove the old photo
    u.photo_path = name
    db.commit()
    return u


@router.delete("/auth/photo", response_model=UserOut)
def delete_photo(u: User = Depends(current_user), db: Session = Depends(get_db)):
    if u.photo_path:
        f = cfg.UPLOAD_DIR / u.photo_path
        if f.exists():
            f.unlink()
        u.photo_path = None
        db.commit()
    return u


@router.get("/auth/photo/{path}")
def serve_photo(path: str, u: User = Depends(current_user)):
    from fastapi.responses import FileResponse
    if "/" in path or "\\" in path or ".." in path:
        raise HTTPException(400, "Bad path")
    f = cfg.UPLOAD_DIR / path
    if not f.exists():
        raise HTTPException(404, "Photo not found")
    return FileResponse(f)


@router.get("/users", response_model=list[UserOut])
def list_users(role: str | None = None, department_id: int | None = None,
               _: User = Depends(require("admin")), db: Session = Depends(get_db)):
    q = select(User)
    if role:
        q = q.where(User.role == role)
    if department_id:
        q = q.where(User.department_id == department_id)
    return db.scalars(q.order_by(User.id)).all()


@router.post("/users", response_model=UserOut, status_code=201)
def create_user(d: AdminUserCreate, _: User = Depends(require("admin")), db: Session = Depends(get_db)):
    u = _new_user(d, d.role, d.department_id)
    _check_unique(db, u)
    db.add(u)
    db.commit()
    return u


@router.patch("/users/{uid}/active", response_model=UserOut)
def set_active(uid: int, active: bool, _: User = Depends(require("admin")), db: Session = Depends(get_db)):
    u = db.get(User, uid)
    if not u:
        raise HTTPException(404, "User not found")
    u.is_active = active
    db.commit()
    return u


@router.get("/departments", response_model=list[DepartmentOut])
def departments(_: User = Depends(current_user), db: Session = Depends(get_db)):
    return db.scalars(select(Department).order_by(Department.name)).all()


@router.post("/departments", response_model=DepartmentOut, status_code=201)
def add_department(d: DepartmentIn, _: User = Depends(require("admin")), db: Session = Depends(get_db)):
    if db.scalar(select(Department).where(Department.name == d.name)):
        raise HTTPException(409, "Department exists")
    x = Department(name=d.name, head_user_id=d.head_user_id)
    db.add(x)
    db.commit()
    return x


@router.put("/departments/{did}", response_model=DepartmentOut)
def edit_department(did: int, d: DepartmentIn, _: User = Depends(require("admin")), db: Session = Depends(get_db)):
    x = db.get(Department, did)
    if not x:
        raise HTTPException(404, "Department not found")
    x.name, x.head_user_id = d.name, d.head_user_id
    db.commit()
    return x
