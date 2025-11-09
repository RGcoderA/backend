# app/db/crud.py
from typing import Optional, List, Tuple
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy import or_

from app.db import models
from app.core.security import get_password_hash, verify_password
from app.core.config import settings


# Users
def get_user_by_email(db: Session, email: str) -> Optional[models.User]:
    return db.query(models.User).filter(models.User.email == email).first()


def create_user(db: Session, *, email: str, password: str, full_name: Optional[str] = None, role: models.RoleEnum = models.RoleEnum.buyer) -> models.User:
    user = models.User(
        email=email,
        hashed_password=get_password_hash(password),
        full_name=full_name,
        role=role,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    profile = models.Profile(user_id=user.id, company=None, country=settings.DEFAULT_COUNTRY)
    db.add(profile)
    db.commit()
    db.refresh(user)
    return user


def authenticate_user(db: Session, email: str, password: str) -> Optional[models.User]:
    user = get_user_by_email(db, email)
    if not user:
        return None
    if not verify_password(password, user.hashed_password):
        return None
    return user


# Deals
def create_deal(
    db: Session,
    *,
    title: str,
    description: Optional[str],
    trade_type: Optional[str],
    country: str,
    province_state: Optional[str],
    currency: str,
    buyer_id: int,
    seller_id: int,
    buyer_offer_min: Optional[float] = None,
    buyer_limit_max: Optional[float] = None,
    seller_offer_min_ask: Optional[float] = None,
    seller_reserve_max_ask: Optional[float] = None,
    commission_percentage: float = settings.DEFAULT_COMMISSION_PERCENT,
) -> models.Deal:
    deal = models.Deal(
        title=title,
        description=description,
        trade_type=trade_type,
        country=country,
        province_state=province_state,
        currency=currency,
        buyer_id=buyer_id,
        seller_id=seller_id,
        buyer_offer_min=buyer_offer_min,
        buyer_limit_max=buyer_limit_max,
        seller_offer_min_ask=seller_offer_min_ask,
        seller_reserve_max_ask=seller_reserve_max_ask,
        commission_percentage=commission_percentage,
        status=models.DealStatusEnum.OPEN,
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )
    db.add(deal)
    db.commit()
    db.refresh(deal)
    _audit(db, user_id=buyer_id, deal_id=deal.id, action="DEAL_CREATE", details={"title": title})
    return deal


def list_deals_for_user(db: Session, user_id: int) -> List[models.Deal]:
    return (
        db.query(models.Deal)
        .filter(or_(models.Deal.buyer_id == user_id, models.Deal.seller_id == user_id))
        .order_by(models.Deal.created_at.desc())
        .all()
    )


def get_deal(db: Session, deal_id: int) -> Optional[models.Deal]:
    return db.query(models.Deal).filter(models.Deal.id == deal_id).first()


def update_deal_recommendation(
    db: Session,
    deal: models.Deal,
    *,
    recommended_price: Optional[float],
    recommended_low: Optional[float],
    recommended_high: Optional[float],
    reason: str,
) -> models.Deal:
    deal.recommended_price = recommended_price
    deal.recommended_low = recommended_low
    deal.recommended_high = recommended_high
    deal.recommendation_reason = reason
    deal.updated_at = datetime.utcnow()
    db.add(deal)
    db.commit()
    db.refresh(deal)
    _audit(db, deal_id=deal.id, action="NEGOTIATE_RECOMMEND", details={"price": recommended_price, "range": [recommended_low, recommended_high]})
    return deal


def close_deal_with_commission(db: Session, deal: models.Deal, final_price: float) -> Tuple[models.Deal, models.Transaction]:
    # Commission calculation
    commission = round(final_price * deal.commission_percentage, 2)
    deal.status = models.DealStatusEnum.CLOSED
    deal.commission_amount = commission
    deal.updated_at = datetime.utcnow()
    db.add(deal)
    db.commit()
    db.refresh(deal)

    tx = models.Transaction(
        deal_id=deal.id,
        amount=commission,
        type=models.TransactionTypeEnum.COMMISSION,
        status=models.TransactionStatusEnum.PENDING,
        provider="MOCK",
        currency=deal.currency,
    )
    db.add(tx)
    db.commit()
    db.refresh(tx)

    _audit(db, deal_id=deal.id, action="DEAL_CLOSE", details={"final_price": final_price, "commission": commission})
    return deal, tx


# Messages
def add_message(db: Session, *, deal_id: int, sender_id: int, body: str) -> models.Message:
    msg = models.Message(deal_id=deal_id, sender_id=sender_id, body=body)
    db.add(msg)
    db.commit()
    db.refresh(msg)
    _audit(db, deal_id=deal_id, user_id=sender_id, action="MESSAGE_ADD", details={"body_len": len(body)})
    return msg


def list_messages(db: Session, deal_id: int) -> List[models.Message]:
    return db.query(models.Message).filter(models.Message.deal_id == deal_id).order_by(models.Message.created_at.asc()).all()


# Documents
def create_document_record(
    db: Session, *, deal_id: int, doc_type: models.DocumentTypeEnum, html_path: Optional[str], pdf_path: Optional[str], metadata: Optional[dict]
) -> models.Document:
    doc = models.Document(deal_id=deal_id, doc_type=doc_type, html_path=html_path, pdf_path=pdf_path, metadata=metadata)
    db.add(doc)
    db.commit()
    db.refresh(doc)
    _audit(db, deal_id=deal_id, action="DOCUMENT_CREATE", details={"type": doc_type, "pdf_path": pdf_path})
    return doc


# Transactions
def update_transaction_status(db: Session, tx: models.Transaction, status: models.TransactionStatusEnum, provider_ref: Optional[str] = None) -> models.Transaction:
    tx.status = status
    tx.provider_ref = provider_ref
    db.add(tx)
    db.commit()
    db.refresh(tx)
    _audit(db, deal_id=tx.deal_id, action="TRANSACTION_UPDATE", details={"tx_id": tx.id, "status": status})
    return tx


# Audit
def _audit(db: Session, *, action: str, deal_id: Optional[int] = None, user_id: Optional[int] = None, details: Optional[dict] = None) -> models.AuditLog:
    log = models.AuditLog(action=action, deal_id=deal_id, user_id=user_id, details=details or {})
    db.add(log)
    db.commit()
    return log
