# tests/test_service_commission.py
from app.services.commission import calculate_commission
from app.db import models
from app.db.base import db_session
from app.db import crud


def test_calculate_commission_basic():
    assert calculate_commission(1000.0, 0.02) == 20.0
    assert calculate_commission(0.0, 0.02) == 0.0
    assert calculate_commission(999.99, 0.02) == 20.0  # rounding to 2 decimals


def test_close_deal_and_commission_tx():
    with db_session() as db:
        # Setup users and deal
        buyer = crud.create_user(db, email="buyer_comm@example.com", password="x", role=models.RoleEnum.buyer)
        seller = crud.create_user(db, email="seller_comm@example.com", password="x", role=models.RoleEnum.seller)
        deal = crud.create_deal(
            db,
            title="Commission Test",
            description=None,
            trade_type="Test",
            country="Canada",
            province_state=None,
            currency="CAD",
            buyer_id=buyer.id,
            seller_id=seller.id,
            buyer_offer_min=100.0,
            buyer_limit_max=120.0,
            seller_offer_min_ask=130.0,
            seller_reserve_max_ask=150.0,
            commission_percentage=0.02,
        )
        deal, tx = crud.close_deal_with_commission(db, deal, final_price=125.0)
        assert deal.status == models.DealStatusEnum.CLOSED
        assert deal.commission_amount == 2.5
        assert tx.amount == 2.5
        assert tx.status == models.TransactionStatusEnum.PENDING
