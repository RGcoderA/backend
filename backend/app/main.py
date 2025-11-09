from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.api.router import api_router  # Imports all your endpoints
from app.db.base import init_db

# Initialize the FastAPI app
app = FastAPI(
    title=settings.APP_NAME,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    debug=settings.DEBUG
)

# Set all CORS enabled origins
if settings.BACKEND_CORS_ORIGINS:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[str(origin) for origin in settings.BACKEND_CORS_ORIGINS],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
@app.get("/users/me", tags=["Users & Profiles"])
def read_current_user(current_user: str = "demo_user"):
    """
    Endpoint to get the current authenticated user's info.
    This is a placeholder; replace with actual user retrieval logic.
    """
    return {"username": current_user}



@app.on_event("startup")
def on_startup():
    """
    Initialize the database on startup.
    Creates tables if they don't exist.
    """
    init_db()

@app.get("/health", tags=["Health Check"])
def health_check():
    """
    Simple health check endpoint to verify the service is up.
    """
    return {
        "status": "ok", 
        "app_name": settings.APP_NAME, 
        "environment": settings.ENV
    }

# --- THIS IS THE KEY LINE ---
# It includes all routes from auth.py, deals.py, users.py, and documents.py
# which were imported by router.py
app.include_router(api_router)
# -----------------------------

# Root endpoint for convenience
@app.get("/", include_in_schema=False)
def root():
    return {"message": f"Welcome to the {settings.APP_NAME} API"}