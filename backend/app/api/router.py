from fastapi import APIRouter

from app.api.endpoints import auth, users, deals, documents
from app.core.config import get_settings

settings = get_settings()

# This is the main router for the /api/v1 prefix
api_router = APIRouter(prefix=settings.API_V1_STR)

# Include sub-routers
api_router.include_router(auth.router, prefix="/auth", tags=["Authentication"])
api_router.include_router(users.router, prefix="/users", tags=["Users & Profiles"])
api_router.include_router(deals.router, prefix="/deals", tags=["Deals & Negotiation"])
api_router.include_router(documents.router, prefix="/documents", tags=["Documents"])