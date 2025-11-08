# app/workers/tasks.py
import os
from rq import Queue
from redis import Redis
from sqlalchemy.orm import Session

from app.db.base import db_session
from app.db import models, crud
from app.services.documents import generate_document_for_deal
from app.services.negotiation import negotiate_and_persist_for_deal

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")


def get_queue(name: str = "dealbridge") -> Queue:
    connection = Redis.from_url(REDIS_URL)
    return Queue(name, connection=connection)


def async_generate_pdf(deal_id: int, doc_type: str):
    """
    RQ task: render and write PDF for a given deal and document type.
    """
    with db_session() as db:  # type: Session
        generate_document_for_deal(db, deal_id=deal_id, doc_type=models.DocumentTypeEnum(doc_type))


def async_run_negotiation(deal_id: int, buyer_concession: float = 0.2, seller_concession: float = 0.2):
    """
    RQ task: compute negotiation recommendation and persist to deal.
    """
    with db_session() as db:  # type: Session
        deal = crud.get_deal(db, deal_id)
        if not deal:
            return
        negotiate_and_persist_for_deal(db, deal=deal, buyer_concession=buyer_concession, seller_concession=seller_concession)
