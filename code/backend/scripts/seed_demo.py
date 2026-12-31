"""DEMO DATA ONLY: creates sample users so you can log in. Passwords are 'Demo@12345'. Never use in production."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select
from app.core.security import hash_password
from app.db.session import Base, SessionLocal, engine, ensure_schema
from app import models
from app.main import DEPARTMENTS

Base.metadata.create_all(engine)
ensure_schema()
with SessionLocal() as db:
    for n in DEPARTMENTS:
        if not db.scalar(select(models.Department).where(models.Department.name == n)):
            db.add(models.Department(name=n))
    db.commit()
    dep = {d.name: d.id for d in db.scalars(select(models.Department))}
    ROLL = {"student@demo.edu": "21CS001", "student2@demo.edu": "21CS002"}   # students sign in with these roll numbers
    users = [("Demo Admin", "admin@demo.edu", "admin", None), ("Demo Student", "student@demo.edu", "student", None),
             ("Demo Student Two", "student2@demo.edu", "student", None),
             ("Demo Faculty", "faculty@demo.edu", "faculty", None),
             ("Demo Electrician", "electric@demo.edu", "staff", dep["Electrical Department"]),
             ("Demo Plumber", "plumber@demo.edu", "staff", dep["Plumbing Department"]),
             ("Demo IT Staff", "it@demo.edu", "staff", dep["IT Department"])]
    for name, email, role, d in users:
        u = db.scalar(select(models.User).where(models.User.email == email))
        if not u:
            db.add(models.User(name=name, email=email, role=role, department_id=d, roll_no=ROLL.get(email),
                               password_hash=hash_password("Demo@12345")))
        elif role == "student" and not u.roll_no:   # database made by an older version
            u.roll_no = ROLL.get(email)
    db.commit()
print("Demo users ready (password Demo@12345).\n  Student  (roll no): 21CS001, 21CS002\n  Admin / Staff / Faculty (email): admin@demo.edu, electric@demo.edu, plumber@demo.edu, it@demo.edu, faculty@demo.edu")
