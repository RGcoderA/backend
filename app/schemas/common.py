# app/schemas/common.py
from typing import Optional
from datetime import datetime
from pydantic import BaseModel


class Timestamped(BaseModel):
    created_at: Optional[datetime] = None

    class Config:
        orm_mode = True
