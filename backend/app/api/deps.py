from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from pydantic import ValidationError
from sqlalchemy.orm import Session
from typing import Generator

from app.db.base import SessionLocal
from app.db import models, crud
from app.core import security, config
from app.schemas import token as token_schema

# Load settings
settings = config.get_settings()

# This tells FastAPI which URL will be used to get the token
oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl=f"{settings.API_V1_STR}/auth/login"
)

def get_db() -> Generator:
    """
    Dependency that provides a SQLAlchemy database session.
    It ensures the session is always closed after the request.
    """
    try:
        db = SessionLocal()
        yield db
    finally:
        db.close()

def get_current_user(
    db: Session = Depends(get_db), token: str = Depends(oauth2_scheme)
) -> models.User:
    """
    Dependency to get the current user from a JWT token.
    Validates the token, decodes it, and fetches the user from the DB.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[security.ALGORITHM]
        )
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
        
        # The "sub" field in our token stores the user's email
        token_data = token_schema.TokenData(username=username)

    except (JWTError, ValidationError):
        raise credentials_exception
    
    user = crud.user.get_by_email(db, email=token_data.username)
    
    if user is None:
        raise credentials_exception
    return user

def get_current_active_user(
    current_user: models.User = Depends(get_current_user),
) -> models.User:
    """
    Dependency to check if the user fetched from the token is active.
    Raises an exception if the user is marked as inactive.
    """
    if not current_user.is_active:
        raise HTTPException(status_code=400, detail="Inactive user")
    return current_user