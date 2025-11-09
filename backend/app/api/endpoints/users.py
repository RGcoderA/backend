from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import models
from app.schemas import user as user_schema
from app.api import deps

router = APIRouter()

@router.get("/me", response_model=user_schema.User)
def get_current_user_profile(
    *,
    current_user: models.User = Depends(deps.get_current_active_user)
):
    """
    Get the full profile for the currently authenticated user.
    """
    return current_user

@router.get("/profile/summary", response_model=user_schema.UserMetrics)
def get_user_profile_summary(
    *,
    db: Session = Depends(deps.get_db),
    current_user: models.User = Depends(deps.get_current_active_user)
):
    """
    Get the current user's private profile summary.
    Includes metrics and funds tracking.
    
    Note: The user object from the token might be stale.
    This endpoint returns the latest metrics directly from the object.
    """
    return user_schema.UserMetrics(
        deals_open=current_user.deals_open,
        deals_closed=current_user.deals_closed,
        deals_cancelled=current_user.deals_cancelled,
        funds_available=current_user.funds_available,
        commission_earned=current_user.commission_earned,
        commission_paid=current_user.commission_paid,
    )