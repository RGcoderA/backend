# app/services/documents.py
import os
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, Any, Tuple

from jinja2 import Environment, FileSystemLoader, select_autoescape
from weasyprint import HTML, CSS  # Ensure WeasyPrint is installed
from sqlalchemy.orm import Session

from app.db import models
from app.db import crud

# Paths
BASE_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = BASE_DIR / "templates"
OUTPUT_ROOT = Path(os.getenv("OUTPUT_DIR", "storage")) / "documents"
OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)

JINJA_ENV = Environment(
    loader=FileSystemLoader(str(TEMPLATES_DIR)),
    autoescape=select_autoescape(["html", "xml"]),
)

DOC_TEMPLATE_MAP = {
    models.DocumentTypeEnum.ICPO: "icpo.html",
    models.DocumentTypeEnum.SCO: "sco.html",
    models.DocumentTypeEnum.PROCEDURE: "procedure.html",
}

STYLESHEET_PATH = TEMPLATES_DIR / "_styles.css"


def _build_common_context(deal: models.Deal) -> Dict[str, Any]:
    buyer = deal.buyer
    seller = deal.seller
    return {
        "now": datetime.utcnow(),
        "deal": deal,
        "buyer": {"id": buyer.id, "name": buyer.full_name or buyer.email, "email": buyer.email},
        "seller": {"id": seller.id, "name": seller.full_name or seller.email, "email": seller.email},
        "recommended": {
            "price": deal.recommended_price,
            "low": deal.recommended_low,
            "high": deal.recommended_high,
            "reason": deal.recommendation_reason,
        },
        "commission": {
            "percent": deal.commission_percentage,
            "amount": deal.commission_amount,
            "currency": deal.currency,
        },
        "legal": {
            "disclaimer": "*** TEMPLATE — NOT LEGAL ADVICE — CONSULT A LICENSED ATTORNEY ***",
            "jurisdiction_note": "Templates prioritize Canadian usage; consult counsel for jurisdictional compliance, then adapt for US as needed.",
        },
    }


def render_document_html(doc_type: models.DocumentTypeEnum, context: Dict[str, Any]) -> str:
    template_name = DOC_TEMPLATE_MAP[doc_type]
    template = JINJA_ENV.get_template(template_name)
    return template.render(**context)


def write_html_to_disk(deal_id: int, doc_type: models.DocumentTypeEnum, html: str) -> Path:
    out_dir = OUTPUT_ROOT / f"deal_{deal_id}"
    out_dir.mkdir(parents=True, exist_ok=True)
    html_path = out_dir / f"{doc_type.value.lower()}_{deal_id}.html"
    html_path.write_text(html, encoding="utf-8")
    return html_path


def write_pdf_to_disk(html_path: Path) -> Path:
    pdf_path = html_path.with_suffix(".pdf")
    HTML(filename=str(html_path)).write_pdf(
        target=str(pdf_path),
        stylesheets=[CSS(filename=str(STYLESHEET_PATH))],
    )
    return pdf_path


def generate_document_for_deal(
    db: Session,
    *,
    deal_id: int,
    doc_type: models.DocumentTypeEnum,
    extra_metadata: Optional[Dict[str, Any]] = None,
) -> models.Document:
    """
    Render Jinja2 HTML + convert to PDF via WeasyPrint, persist Document row, and return it.
    """
    deal = crud.get_deal(db, deal_id)
    if not deal:
        raise ValueError(f"Deal {deal_id} not found")

    context = _build_common_context(deal)
    if extra_metadata:
        context["extra"] = extra_metadata

    html = render_document_html(doc_type, context)
    html_path = write_html_to_disk(deal.id, doc_type, html)
    pdf_path = write_pdf_to_disk(html_path)

    meta = {
        "deal_id": deal.id,
        "doc_type": doc_type.value,
        "generated_at": datetime.utcnow().isoformat(),
        "recommended_price": deal.recommended_price,
        "commission_percent": deal.commission_percentage,
    }
    if extra_metadata:
        meta["extra"] = extra_metadata

    document = crud.create_document_record(
        db,
        deal_id=deal.id,
        doc_type=doc_type,
        html_path=str(html_path),
        pdf_path=str(pdf_path),
        metadata=meta,
    )
    return document
