# app/schemas/document.py
from typing import Optional, Dict, Any
from pydantic import BaseModel
from app.db.models import DocumentTypeEnum


class DocumentCreate(BaseModel):
    deal_id: int
    doc_type: DocumentTypeEnum
    metadata: Optional[Dict[str, Any]] = None


class DocumentRead(BaseModel):
    id: int
    deal_id: int
    doc_type: DocumentTypeEnum
    html_path: Optional[str]
    pdf_path: Optional[str]
    metadata: Optional[dict]

    class Config:
        orm_mode = True
