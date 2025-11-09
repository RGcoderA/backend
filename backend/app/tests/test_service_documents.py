# tests/test_service_documents.py
import os
from pathlib import Path

import pytest

from app.db.base import db_session
from app.db import models, crud
from app.services import documents as docs_module


@pytest.fixture(autouse=True)
def temp_output_dir(tmp_path, monkeypatch):
    # Ensure documents write into a temp directory
    monkeypatch.setenv("OUTPUT_DIR", str(tmp_path))
    # Monkeypatch PDF writer to avoid system dependencies in CI
    def fake_write_pdf_to_disk(html_path: Path) -> Path:
        pdf_path = html_path.with_suffix(".pdf")
        pdf_path.write_bytes(b"%PDF-1.4\n% Mock PDF for tests\n")
        return pdf_path
    monkeypatch.setattr(docs_module, "write_pdf_to_disk", fake_write_pdf_to_disk)
    yield


def test_generate_icpo_document_creates_files():
    with db_session() as db:
        buyer = crud.create_user(db, email="buyer_doc@example.com", password="x", role=models.RoleEnum.buyer)
        seller = crud.create_user(db, email="seller_doc@example.com", password="x", role=models.RoleEnum.seller)
        deal = crud.create_deal(
            db,
            title="Docs Deal",
            description="Testing ICPO generation",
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

        doc = docs_module.generate_document_for_deal(db, deal_id=deal.id, doc_type=models.DocumentTypeEnum.ICPO)
        assert doc.id is not None
        assert doc.html_path and Path(doc.html_path).exists()
        assert doc.pdf_path and Path(doc.pdf_path).exists()

        # Validate disclaimer present in HTML
        html_text = Path(doc.html_path).read_text(encoding="utf-8")
        assert "TEMPLATE — NOT LEGAL ADVICE" in html_text
