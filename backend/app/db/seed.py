# app/db/seed.py
from sqlalchemy.orm import Session
from app.db import models
from app.db.crud import create_user, create_deal, add_message
from app.db.base import init_db
from app.core.config import settings


def seed(db: Session):
    init_db()

    # Create admin, buyer, seller
    admin = create_user(db, email=settings.ADMIN_EMAIL, password=settings.ADMIN_PASSWORD, full_name="Admin", role=models.RoleEnum.admin)
    buyer = create_user(db, email="buyer@example.com", password="buyer123!", full_name="Buyer One", role=models.RoleEnum.buyer)
    seller = create_user(db, email="seller@example.com", password="seller123!", full_name="Seller One", role=models.RoleEnum.seller)

    # Create a sample deal
    deal = create_deal(
        db,
        title="1000 MT Wheat Purchase",
        description="Canadian hard red spring wheat.",
        trade_type="Agri",
        country="Canada",
        province_state="ON",
        currency="CAD",
        buyer_id=buyer.id,
        seller_id=seller.id,
        buyer_offer_min=380.0,
        buyer_limit_max=420.0,
        seller_offer_min_ask=430.0,
        seller_reserve_max_ask=470.0,
        commission_percentage=0.02,
    )

    # Sample messages
    add_message(db, deal_id=deal.id, sender_id=buyer.id, body="Looking to purchase at CAD 400/MT.")
    add_message(db, deal_id=deal.id, sender_id=seller.id, body="Our ask is CAD 450/MT FOB.")

    return {"admin_id": admin.id, "buyer_id": buyer.id, "seller_id": seller.id, "deal_id": deal.id}
