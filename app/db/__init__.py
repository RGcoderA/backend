# app/db/__init__.py
# Database package exposing models and session utilities.
from .base import get_db  # noqa: F401
from . import models  # noqa: F401
