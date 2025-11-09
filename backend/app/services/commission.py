# app/services/commission.py
from typing import Optional, Tuple
from sqlalchemy.orm import Session
from app.core.config import settings
from app.db import models
from app.db import crud


def calculate_commission(amount: float, percentage: Optional[float] = None) -> float:
    """
    Calculate commission rounded to 2 decimals.
    """
    pct = percentage if percentage is not None else settings.DEFAULT_COMMISSION_PERCENT
    return round(float(amount) * float(pct), 2)


def close_deal_and_create_commission_tx(db: Session, deal: models.Deal, final_price: float) -> Tuple[models.Deal, models.Transaction]:
    """
    Close the deal, compute commission, and create a pending transaction.
    Delegates persistence to CRUD to maintain audit trail.
    """
    return crud.close_deal_with_commission(db, deal, final_price)
