# tests/conftest.py
import os
import tempfile
from typing import Generator

import pytest
from fastapi import FastAPI, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import create_access_token, get_current_user
from app.db.base import init_db, get_db, db_session
from app.db import models, crud
from app.services.negotiation import negotiate_and_persist_for_deal
from app.services.documents import generate_document_for_deal
from app.services.commission import close_deal_and_create_commission_tx
from app.services.payments_mock import process_commission_payment

# Use a temporary SQLite DB file for isolation per test session
TEST_DB_FILE = os.getenv("TEST_DB_FILE", os.path.join(tempfile.gettempdir(), "dealbridge_test.db"))
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_FILE}"


def override_get_db() -> Generator[Session, None, None]:
    with db_session() as session:
        yield session


def create_test_app() -> FastAPI:
    app = FastAPI(title="DealBridge Test API", version="0.1")

    @app.on_event("startup")
    def _startup():
        init_db()

    # Auth endpoints
    @app.post("/api/auth/register")
    def register(email: str, password: str, full_name: str = "", role: str = "buyer", db: Session = Depends(override_get_db)):
        try:
            user = crud.create_user(
                db,
                email=email,
                password=password,
                full_name=full_name or None,
                role=models.RoleEnum(role),
            )
            return {"id": user.id, "email": user.email}
        except Exception as e:
            raise HTTPException(status_code=400, detail=str(e))

    @app.post("/api/auth/token")
    def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(override_get_db)):
        # Username field carries email in OAuth2PasswordRequestForm
        user = crud.authenticate_user(db, email=form_data.username, password=form_data.password)
        if not user:
            raise HTTPException(status_code=400, detail="Incorrect email or password")
        token = create_access_token(str(user.id))
        return {"access_token": token, "token_type": "bearer"}

    @app.get("/api/me")
    def me(current=Depends(get_current_user)):
        return {"id": current.id, "email": current.email, "role": current.role.value}

    # Deals endpoints (minimal versions for tests)
    @app.post("/api/deals")
    def create_deal_api(payload: dict, db: Session = Depends(override_get_db)):
        deal = crud.create_deal(
            db,
            title=payload["title"],
            description=payload.get("description"),
            trade_type=payload.get("trade_type"),
            country=payload.get("country", settings.DEFAULT_COUNTRY),
            province_state=payload.get("province_state"),
            currency=payload.get("currency", settings.DEFAULT_CURRENCY),
            buyer_id=payload["buyer_id"],
            seller_id=payload["seller_id"],
            buyer_offer_min=payload.get("buyer_offer_min"),
            buyer_limit_max=payload.get("buyer_limit_max"),
            seller_offer_min_ask=payload.get("seller_offer_min_ask"),
            seller_reserve_max_ask=payload.get("seller_reserve_max_ask"),
            commission_percentage=payload.get("commission_percentage", settings.DEFAULT_COMMISSION_PERCENT),
        )
        return {"id": deal.id, "status": deal.status.value}

    @app.get("/api/deals/{deal_id}")
    def get_deal_api(deal_id: int, db: Session = Depends(override_get_db)):
        deal = crud.get_deal(db, deal_id)
        if not deal:
            raise HTTPException(status_code=404, detail="Deal not found")
        return {"id": deal.id, "title": deal.title, "status": deal.status.value}

    @app.post("/api/deals/{deal_id}/messages")
    def post_message_api(deal_id: int, sender_id: int, body: str, db: Session = Depends(override_get_db)):
        msg = crud.add_message(db, deal_id=deal_id, sender_id=sender_id, body=body)
        return {"id": msg.id, "deal_id": msg.deal_id, "sender_id": msg.sender_id, "body": msg.body}

    @app.post("/api/deals/{deal_id}/negotiate")
    def negotiate_api(deal_id: int, buyer_concession: float = 0.2, seller_concession: float = 0.2, db: Session = Depends(override_get_db)):
        deal = crud.get_deal(db, deal_id)
        if not deal:
            raise HTTPException(status_code=404, detail="Deal not found")
        deal = negotiate_and_persist_for_deal(db, deal=deal, buyer_concession=buyer_concession, seller_concession=seller_concession)
        return {
            "recommended_price": deal.recommended_price,
            "low": deal.recommended_low,
            "high": deal.recommended_high,
        }

    @app.post("/api/deals/{deal_id}/documents")
    def generate_doc_api(deal_id: int, doc_type: str, db: Session = Depends(override_get_db)):
        doc = generate_document_for_deal(db, deal_id=deal_id, doc_type=models.DocumentTypeEnum(doc_type))
        return {"id": doc.id, "pdf_path": doc.pdf_path, "html_path": doc.html_path}

    @app.post("/api/deals/{deal_id}/close")
    def close_deal_api(deal_id: int, final_price: float, db: Session = Depends(override_get_db)):
        deal = crud.get_deal(db, deal_id)
        if not deal:
            raise HTTPException(status_code=404, detail="Deal not found")
        deal, tx = close_deal_and_create_commission_tx(db, deal, final_price)
        tx = process_commission_payment(db, tx)
        return {"deal_id": deal.id, "commission": deal.commission_amount, "tx_status": tx.status.value}

    return app


@pytest.fixture(scope="session")
def client() -> Generator[TestClient, None, None]:
    app = create_test_app()
    with TestClient(app) as c:
        yield c
