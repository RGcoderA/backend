# app/services/payments_mock.py
import time
from typing import Tuple
from sqlalchemy.orm import Session

from app.db import models
from app.db import crud


def _mock_provider_ref(prefix: str, entity_id: int) -> str:
    return f"{prefix}-{entity_id}-{int(time.time())}"


def process_commission_payment(db: Session, tx: models.Transaction) -> models.Transaction:
    """
    MOCK: Marks a commission transaction as SUCCESS with a fake provider ref.
    Replace with Stripe or other provider in production.
    """
    return crud.update_transaction_status(
        db, tx, status=models.TransactionStatusEnum.SUCCESS, provider_ref=_mock_provider_ref("MOCKPAY", tx.id)
    )


def simulate_escrow_flow(db: Session, deal: models.Deal, amount: float) -> Tuple[models.Transaction, models.Transaction]:
    """
    MOCK escrow: create a pending ESCROW, then immediately DISBURSEMENT as SUCCESS.
    """
    escrow = models.Transaction(
        deal_id=deal.id,
        amount=amount,
        currency=deal.currency,
        type=models.TransactionTypeEnum.ESCROW,
        status=models.TransactionStatusEnum.PENDING,
        provider="MOCK",
    )
    db.add(escrow)
    db.commit()
    db.refresh(escrow)

    escrow = crud.update_transaction_status(
        db, escrow, status=models.TransactionStatusEnum.SUCCESS, provider_ref=_mock_provider_ref("ESCROW", escrow.id)
    )

    disb = models.Transaction(
        deal_id=deal.id,
        amount=amount,
        currency=deal.currency,
        type=models.TransactionTypeEnum.DISBURSEMENT,
        status=models.TransactionStatusEnum.PENDING,
        provider="MOCK",
    )
    db.add(disb)
    db.commit()
    db.refresh(disb)

    disb = crud.update_transaction_status(
        db, disb, status=models.TransactionStatusEnum.SUCCESS, provider_ref=_mock_provider_ref("PAYOUT", disb.id)
    )

    return escrow, disb
