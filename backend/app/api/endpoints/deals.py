import json
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List

from app.db import models, crud
from app.schemas import deal as deal_schema
from app.api import deps
from app.services.negotiation import negotiation_service
from app.services.commission import process_commission_for_closed_deal
from app.services.metrics import update_user_metrics

router = APIRouter()

@router.post(
    "/", 
    response_model=deal_schema.Deal, 
    status_code=status.HTTP_201_CREATED
)
def create_deal(
    *,
    db: Session = Depends(deps.get_db),
    deal_in: deal_schema.DealCreate,
    current_user: models.User = Depends(deps.get_current_active_user)
):
    """
    Create a new deal. User must be a seller to initiate.
    """
    if current_user.role != models.UserRole.seller:
        raise HTTPException(
            status_code=403, 
            detail="Only sellers can create deals."
        )
    
    # Ensure seller_id in the payload matches the authenticated user
    if deal_in.seller_id != current_user.id:
        raise HTTPException(
            status_code=403,
            detail="Cannot create a deal on behalf of another seller."
        )
        
    buyer = crud.user.get(db, id=deal_in.buyer_id)
    if not buyer or buyer.role != models.UserRole.buyer:
        raise HTTPException(
            status_code=404,
            detail="Buyer not found or user is not a buyer."
        )
    
    deal = crud.deal.create(db=db, obj_in=deal_in)
    
    # Update metrics for both parties
    update_user_metrics(db, user_id=deal.buyer_id)
    update_user_metrics(db, user_id=deal.seller_id)
    
    return deal

@router.get("/", response_model=List[deal_schema.Deal])
def get_user_deals(
    *,
    db: Session = Depends(deps.get_db),
    current_user: models.User = Depends(deps.get_current_active_user)
):
    """
    Get all deals associated with the current user (as buyer or seller).
    """
    deals = crud.deal.get_multi_by_user(db, user_id=current_user.id)
    return deals


@router.get("/{deal_id}", response_model=deal_schema.Deal)
def get_deal_by_id(
    *,
    db: Session = Depends(deps.get_db),
    deal_id: int,
    current_user: models.User = Depends(deps.get_current_active_user)
):
    """
    Get a specific deal by its ID.
    """
    deal = crud.deal.get(db=db, id=deal_id)
    if not deal:
        raise HTTPException(status_code=404, detail="Deal not found")
    
    if current_user.id not in [deal.buyer_id, deal.seller_id]:
        raise HTTPException(status_code=403, detail="Not authorized for this deal")
        
    return deal


@router.post(
    "/{deal_id}/negotiate", 
    response_model=deal_schema.NegotiationResponse
)
def negotiate_deal(
    *,
    db: Session = Depends(deps.get_db),
    deal_id: int,
    offer_in: deal_schema.NegotiationOffer,
    current_user: models.User = Depends(deps.get_current_active_user)
):
    """
    Submit a negotiation offer (from buyer) or counter-offer (from seller).
    """
    deal = crud.deal.get(db=db, id=deal_id)
    if not deal:
        raise HTTPException(status_code=404, detail="Deal not found")

    if current_user.id not in [deal.buyer_id, deal.seller_id]:
        raise HTTPException(status_code=403, detail="Not authorized for this deal")
        
    if deal.status == models.DealStatus.closed:
        raise HTTPException(status_code=400, detail="Deal is already closed")
    if deal.status == models.DealStatus.cancelled:
        raise HTTPException(status_code=400, detail="Deal has been cancelled")

    # Update the deal state based on who sent the offer
    if current_user.id == deal.buyer_id:
        deal.buyer_offer = offer_in.amount
    else: # User is seller
        deal.seller_offer = offer_in.amount
        
    deal.status = models.DealStatus.negotiating
    db.add(deal)
    db.commit()

    # Run the negotiation algorithm
    result = negotiation_service.negotiate(
        buyer_offer=deal.buyer_offer,
        buyer_limit=deal.buyer_limit,
        seller_offer=deal.seller_offer,
        seller_reserve=deal.seller_reserve
    )

    # Create an audit trail message
    audit_message = models.Message(
        deal_id=deal.id,
        author_id=current_user.id,
        content=result["message"],
        is_negotiation_event=True,
        negotiation_data=json.dumps(result["audit_trail"])
    )
    db.add(audit_message)

    # If deal is struck, update deal state and process commission
    if result["deal_struck"]:
        deal.final_price = result["final_price"]
        deal.status = models.DealStatus.closed
        db.add(deal)
        
        # Process payments and commission
        try:
            process_commission_for_closed_deal(db, deal)
        except Exception as e:
            # If payment fails, roll back deal status
            deal.status = models.DealStatus.negotiating
            deal.final_price = None
            db.add(deal)
            db.commit()
            
            # Log this critical error
            print(f"CRITICAL: Payment processing failed for deal {deal.id}: {e}")
            
            raise HTTPException(
                status_code=500, 
                detail=f"Deal agreed but payment processing failed. Admin notified."
            )
    
    db.commit()
    db.refresh(deal)
    
    return result