from datetime import datetime
from typing import Optional

import re

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.constants import CATEGORIES, PRIORITIES, STATUSES


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


ROLL_RE = re.compile(r"^[A-Z0-9][A-Z0-9/_-]{2,29}$")


def clean_roll(v):
    if v is None:
        return None
    v = v.strip().upper()
    if not v:
        return None
    if not ROLL_RE.match(v):
        raise ValueError("Roll number must be 3-30 characters: letters, digits, - _ /")
    return v


class RegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: Optional[EmailStr] = None
    roll_no: Optional[str] = None
    password: str = Field(min_length=8, max_length=72)
    role: str = Field(default="student", pattern="^(student|faculty|staff|admin)$")
    phone: Optional[str] = None

    @field_validator("roll_no")
    @classmethod
    def _roll(cls, v):
        return clean_roll(v)

    @model_validator(mode="after")
    def _identity(self):
        if self.role == "student" and not self.roll_no:
            raise ValueError("Roll number is required for students")
        if self.role != "student" and not self.email:
            raise ValueError("Email is required for faculty, staff and admin accounts")
        return self


class LoginIn(BaseModel):
    """Students sign in with a roll number; faculty, staff and admin with an email address.
    `portal` is the login tab the person used; the API refuses accounts of a different role."""
    email: Optional[EmailStr] = None
    roll_no: Optional[str] = None
    password: str
    portal: Optional[str] = Field(default=None, pattern="^(student|faculty|staff|admin)$")

    @field_validator("roll_no")
    @classmethod
    def _roll(cls, v):
        return clean_roll(v)

    @model_validator(mode="after")
    def _one_identifier(self):
        if bool(self.email) == bool(self.roll_no):
            raise ValueError("Provide either an email or a roll number")
        return self


class UserOut(ORM):
    id: int
    name: str
    email: str
    roll_no: Optional[str] = None
    role: str
    phone: Optional[str] = None
    photo_path: Optional[str] = None
    department_id: Optional[int] = None
    is_active: bool = True


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ProfileUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    phone: Optional[str] = None


class ChangePasswordIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=72)
    new_password: str = Field(min_length=8, max_length=72)


class AdminUserCreate(RegisterIn):
    department_id: Optional[int] = None


class DepartmentIn(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    head_user_id: Optional[int] = None


class DepartmentOut(ORM):
    id: int
    name: str
    head_user_id: Optional[int] = None


class ComplaintIn(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=10, max_length=4000)
    location_name: str = Field(default="", max_length=200)
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)
    reported_severity: int = Field(default=2, ge=1, le=5)
    affected_users: int = Field(default=1, ge=1, le=100000)
    category: Optional[str] = None


class PredictIn(BaseModel):
    description: str = Field(min_length=5)
    location_name: str = ""
    reported_severity: int = Field(default=2, ge=1, le=5)
    affected_users: int = Field(default=1, ge=1)


class ImageOut(ORM):
    id: int
    kind: str
    yolo_class: Optional[str] = None
    yolo_confidence: Optional[float] = None


class ComplaintOut(ORM):
    id: int
    code: str
    title: str
    description: str
    location_name: str
    latitude: Optional[float]
    longitude: Optional[float]
    reported_severity: int
    affected_users: int
    status: str
    ai_category: Optional[str]
    ai_category_confidence: Optional[float]
    ai_priority: Optional[str]
    ai_priority_source: Optional[str]
    final_category: Optional[str]
    final_priority: Optional[str]
    needs_review: bool
    review_reason: Optional[str]
    department_id: Optional[int]
    duplicate_of_id: Optional[int]
    deadline: Optional[datetime]
    escalated: bool
    created_at: datetime
    resolved_at: Optional[datetime]
    images: list[ImageOut] = []
    similar_count: int = 0                 # other reports merged into this one
    duplicate_of_code: Optional[str] = None


class ReviewIn(BaseModel):
    final_category: str
    final_priority: str


class AssignIn(BaseModel):
    staff_id: int
    due_at: Optional[datetime] = None


class StatusIn(BaseModel):
    status: str
    note: Optional[str] = None


class FeedbackIn(BaseModel):
    rating: int = Field(ge=1, le=5)
    comment: Optional[str] = None


class HistoryOut(ORM):
    old_status: Optional[str]
    new_status: str
    note: Optional[str]
    changed_at: datetime


class NotificationOut(ORM):
    id: int
    title: str
    body: str
    complaint_id: Optional[int]
    is_read: bool
    created_at: datetime


class ChatIn(BaseModel):
    question: str = Field(min_length=2, max_length=1000)


class IoTReading(BaseModel):
    device_id: str
    sensor_type: str = Field(pattern="^(water_leak|temperature|air_quality)$")
    value: float
    location_name: str = ""


class IoTReview(BaseModel):
    action: str = Field(pattern="^(confirm|dismiss)$")


class SuggestionIn(BaseModel):
    text: str = Field(min_length=5, max_length=2000)
