# app/services/metrics.py
from typing import Dict
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.db import models


def get_user_metrics(db: Session, user_id: int) -> Dict[str, float]:
    """
    Compute simple live metrics per user from existing tables.
    """
    deals_open = (
        db.query(func.count(models.Deal.id))
        .filter(
            ((models.Deal.buyer_id == user_id) | (models.Deal.seller_id == user_id))
            & (models.Deal.status == models.DealStatusEnum.OPEN)
        )
        .scalar()
    )
    deals_closed = (
        db.query(func.count(models.Deal.id))
        .filter(
            ((models.Deal.buyer_id == user_id) | (models.Deal.seller_id == user_id))
            & (models.Deal.status == models.DealStatusEnum.CLOSED)
        )
        .scalar()
    )
    messages_count = (
        db.query(func.count(models.Message.id))
        .filter(models.Message.sender_id == user_id)
        .scalar()
    )
    total_commission = (
        db.query(func.coalesce(func.sum(models.Transaction.amount), 0.0))
        .filter(
            models.Transaction.type == models.TransactionTypeEnum.COMMISSION,
            models.Transaction.status == models.TransactionStatusEnum.SUCCESS,
            models.Transaction.deal_id.in_(
                db.query(models.Deal.id).filter(
                    (models.Deal.buyer_id == user_id) | (models.Deal.seller_id == user_id)
                )
            ),
        )
        .scalar()
    )

    return {
        "deals_open": float(deals_open or 0),
        "deals_closed": float(deals_closed or 0),
        "messages_sent": float(messages_count or 0),
        "commission_earned": float(total_commission or 0.0),
    }


def get_admin_metrics(db: Session) -> Dict[str, float]:
    """
    Simple aggregate metrics for admin dashboard.
    """
    deals_total = db.query(func.count(models.Deal.id)).scalar()
    commissions_inflight = (
        db.query(func.coalesce(func.sum(models.Transaction.amount), 0.0))
        .filter(
            models.Transaction.type == models.TransactionTypeEnum.COMMISSION,
            models.Transaction.status == models.TransactionStatusEnum.PENDING,
        )
        .scalar()
    )
    commissions_paid = (
        db.query(func.coalesce(func.sum(models.Transaction.amount), 0.0))
        .filter(
            models.Transaction.type == models.TransactionTypeEnum.COMMISSION,
            models.Transaction.status == models.TransactionStatusEnum.SUCCESS,
        )
        .scalar()
    )
    return {
        "deals_total": float(deals_total or 0),
        "commissions_pending": float(commissions_inflight or 0.0),
        "commissions_paid": float(commissions_paid or 0.0),
    }
