from fastapi import APIRouter, Depends, HTTPException, status, Response
from sqlalchemy.orm import Session
from redis import Redis, exceptions as redis_exceptions
from rq import Queue
import os

from app.db import models, crud
from app.schemas import document as doc_schema
from app.api import deps
from app.workers import tasks
from app.core.config import get_settings

router = APIRouter()
settings = get_settings()

# --- RQ & Redis Dependencies ---

def get_redis_conn() -> Redis:
    """
    Dependency to get a Redis connection.
    Handles connection errors gracefully.
    """
    try:
        r = Redis.from_url(settings.REDIS_URL, decode_responses=True)
        r.ping()
        return r
    except redis_exceptions.ConnectionError as e:
        print(f"Redis connection failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, 
            detail="Could not connect to Redis service."
        )

def get_task_queue(redis: Redis = Depends(get_redis_conn)) -> Queue:
    """
    Dependency to get the 'pdf_generation' RQ queue.
    """
    return Queue("pdf_generation", connection=redis)

# --- Endpoints ---

@router.post(
    "/generate", 
    response_model=doc_schema.DocumentJob, 
    status_code=status.HTTP_202_ACCEPTED
)
def generate_document(
    *,
    db: Session = Depends(deps.get_db),
    doc_in: doc_schema.DocumentCreate,
    q: Queue = Depends(get_task_queue),
    current_user: models.User = Depends(deps.get_current_active_user)
):
    """
    Queue a job to generate a document (SCO, ICPO, etc.).
    """
    
    # 1. Fetch the deal to get context
    deal = crud.deal.get(db, id=doc_in.deal_id)
    if not deal:
        raise HTTPException(status_code=404, detail="Deal not found")
        
    # 2. Verify user is part of this deal
    if current_user.id not in [deal.buyer_id, deal.seller_id]:
        raise HTTPException(status_code=403, detail="Not authorized for this deal")
        
    # 3. Get related user data for the template
    buyer = crud.user.get(db, id=deal.buyer_id)
    seller = crud.user.get(db, id=deal.seller_id)

    # 4. Create the data payload for the Jinja2 template
    template_data = {
        "deal_id": deal.id,
        "buyer_name": buyer.full_name,
        "seller_name": seller.full_name,
        "product": deal.title,
        "quantity_mt": 10000, # Mock data - this should be on the deal model
        "price_per_mt": deal.final_price / 10000 if deal.final_price else deal.seller_offer,
        "total_price": deal.final_price or (deal.seller_offer * 10000),
        "document_id": f"DOC-{doc_in.doc_type.upper()}-{deal.id}"
    }
    
    # 5. Enqueue the background task
    try:
        job = q.enqueue(
            tasks.async_generate_pdf,
            user_id=current_user.id,
            doc_type=doc_in.doc_type,
            template_data=template_data,
            db_url=str(settings.DATABASE_URL) # Pass DB URL string to worker
        )
        
        return doc_schema.DocumentJob(
            job_id=job.id, 
            status=job.get_status(),
            message="PDF generation has been queued."
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=500, 
            detail=f"Failed to queue job: {e}"
        )

@router.get(
    "/status/{job_id}", 
    response_model=doc_schema.DocumentJob
)
def get_document_job_status(
    job_id: str,
    q: Queue = Depends(get_task_queue)
):
    """
    Check the status of a PDF generation job.
    If 'finished', 'result' will contain the document record.
    """
    job = q.fetch_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
        
    status = job.get_status()
    result = job.result
    
    response = {
        "job_id": job.id,
        "status": status,
    }
    
    if status == "finished":
        response["message"] = "PDF generated successfully."
        # The worker task returns the created Document record as a dict
        response["result"] = result 
    elif status == "failed":
        response["message"] = "PDF generation failed."
        response["result"] = str(job.exc_info)
    else:
        response["message"] = "Job is processing."
        
    return response

@router.get(
    "/{doc_id}/download",
    responses={
        200: {
            "content": {"application/pdf": {}},
            "description": "The generated PDF file.",
        },
        404: {"description": "Document not found or file missing."},
        403: {"description": "Not authorized."},
    }
)
def download_document(
    *,
    db: Session = Depends(deps.get_db),
    doc_id: int,
    current_user: models.User = Depends(deps.get_current_active_user)
):
    """
    Download a generated PDF document.
    """
    doc = crud.document.get(db, id=doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document record not found.")
        
    # Verify user owns this document
    if doc.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized.")
        
    # File path is relative to the container root, e.g., /app/examples/sco_1_1.pdf
    file_path = doc.file_path 
    
    if not os.path.exists(file_path):
        raise HTTPException(
            status_code=404, 
            detail="File not found on server. It may have been deleted or not generated."
        )
        
    try:
        with open(file_path, "rb") as f:
            pdf_bytes = f.read()
            
        file_name = os.path.basename(file_path)
        return Response(
            content=pdf_bytes, 
            media_type="application/pdf",
            headers={
                "Content-Disposition": f"attachment; filename={file_name}"
            }
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Could not read file: {e}"
        )