# app/schemas/deal.py
from typing import Optional, List
from pydantic import BaseModel, Field, condecimal
from app.db.models import DealStatusEnum


class DealBase(BaseModel):
    title: str
    description: Optional[str] = None
    trade_type: Optional[str] = None
    country: str = "Canada"
    province_state: Optional[str] = None
    currency: str = "CAD"
    buyer_offer_min: Optional[float] = None
    buyer_limit_max: Optional[float] = None
    seller_offer_min_ask: Optional[float] = None
    seller_reserve_max_ask: Optional[float] = None
    commission_percentage: float = 0.02


class DealCreate(DealBase):
    buyer_id: int
    seller_id: int


class DealRead(DealBase):
    id: int
    buyer_id: int
    seller_id: int
    status: DealStatusEnum
    recommended_price: Optional[float] = None
    recommended_low: Optional[float] = None
    recommended_high: Optional[float] = None
    recommendation_reason: Optional[str] = None
    commission_amount: Optional[float] = None

    class Config:
        orm_mode = True


class MessageCreate(BaseModel):
    deal_id: int
    sender_id: int
    body: str = Field(..., min_length=1, max_length=5000)


class MessageRead(BaseModel):
    id: int
    deal_id: int
    sender_id: int
    body: str

    class Config:
        orm_mode = True


class NegotiationRequest(BaseModel):
    buyer_offer: Optional[float] = None
    buyer_limit: Optional[float] = None
    seller_offer: Optional[float] = None
    seller_reserve: Optional[float] = None
    buyer_concession: float = 0.2
    seller_concession: float = 0.2


class NegotiationResult(BaseModel):
    recommended_price: Optional[float]
    low: Optional[float]
    high: Optional[float]
    reason: str
    steps: List[str] = []
