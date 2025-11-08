# app/schemas/user.py
from typing import Optional
from pydantic import BaseModel, EmailStr
from app.db.models import RoleEnum


class UserBase(BaseModel):
    email: EmailStr
    full_name: Optional[str] = None
    role: RoleEnum = RoleEnum.buyer


class UserCreate(UserBase):
    password: str


class UserRead(UserBase):
    id: int
    is_active: bool

    class Config:
        orm_mode = True
