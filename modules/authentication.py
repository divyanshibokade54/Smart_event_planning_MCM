"""Thin authentication entry points for Streamlit views."""

from sqlalchemy.orm import Session

from database.models import User, UserRole
from services.auth_service import authenticate, change_password, register_user


def register_patient_account(db: Session, full_name: str, email: str, phone: str, password: str) -> User:
    """Register a patient account without allowing privileged roles."""
    return register_user(db, full_name, email, password, UserRole.PATIENT, phone=phone)


def login_user(db: Session, email: str, password: str) -> User | None:
    """Authenticate a user for the login view."""
    return authenticate(db, email, password)


def update_password(db: Session, user_id: int, current_password: str, new_password: str) -> User:
    """Change a user's own password."""
    return change_password(db, user_id, current_password, new_password)
