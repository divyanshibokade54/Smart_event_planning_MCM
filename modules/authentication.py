"""Thin authentication entry points for Streamlit views."""

import os
import time

import streamlit as st
from dotenv import load_dotenv
from sqlalchemy import select
from sqlalchemy.orm import Session

from database.models import User, UserRole
from chatbot.chatbot_service import clear_chat_history
from services.auth_service import authenticate, change_password, register_user

load_dotenv()


DEMO_ACCOUNT_EMAILS = {
    "Administrator": os.getenv("DEMO_ADMIN_EMAIL", "admin@medicalcamp.local"),
    "Doctor": os.getenv("DEMO_DOCTOR_EMAIL", "doctor@medicalcamp.local"),
    "Coordinator": os.getenv("DEMO_COORDINATOR_EMAIL", "coordinator@medicalcamp.local"),
    "Patient": os.getenv("DEMO_PATIENT_EMAIL", "patient@medicalcamp.local"),
}


def email_is_registered(db: Session, email: str) -> bool:
    """Return whether a normalized email is already attached to an account."""
    normalized_email = email.strip().lower()
    return db.scalar(select(User.id).where(User.email == normalized_email)) is not None


def set_login_session(user: User) -> None:
    """Store the authenticated identity and role in Streamlit session state."""
    clear_chat_history(st.session_state)
    st.session_state.update(
        {
            "logged_in": True,
            "user_id": user.id,
            "username": user.email,
            "full_name": user.full_name,
            "role": user.role.value,
            "patient_id": user.patient_profile.id if user.patient_profile else None,
            "welcome_pending": True,
        }
    )
    st.session_state.pop("login_attempts", None)


def login_cooldown_remaining(email: str, now: float | None = None) -> int:
    """Return the remaining lockout duration for this username in seconds."""
    timestamp = time.time() if now is None else now
    entry = st.session_state.get("login_attempts", {}).get(email.strip().lower(), {})
    return max(0, int(entry.get("locked_until", 0) - timestamp + 0.999))


def record_login_failure(email: str, now: float | None = None) -> int:
    """Record a failed attempt and lock the username for 60 seconds at five failures."""
    timestamp = time.time() if now is None else now
    attempts = dict(st.session_state.get("login_attempts", {}))
    key = email.strip().lower()
    entry = dict(attempts.get(key, {}))
    if entry.get("locked_until", 0) > timestamp:
        return max(0, int(entry["locked_until"] - timestamp + 0.999))
    failures = int(entry.get("failures", 0)) + 1
    entry = {"failures": failures, "locked_until": 0}
    if failures >= 5:
        entry = {"failures": 0, "locked_until": timestamp + 60}
    attempts[key] = entry
    st.session_state["login_attempts"] = attempts
    return max(0, int(entry["locked_until"] - timestamp + 0.999))


def clear_login_failures(email: str) -> None:
    """Clear failed attempts for a username after successful authentication."""
    attempts = dict(st.session_state.get("login_attempts", {}))
    attempts.pop(email.strip().lower(), None)
    st.session_state["login_attempts"] = attempts


def register_patient_account(db: Session, full_name: str, email: str, phone: str, password: str) -> User:
    """Register a patient account without allowing privileged roles."""
    return register_user(db, full_name, email, password, UserRole.PATIENT, phone=phone)


def login_user(db: Session, email: str, password: str) -> User | None:
    """Authenticate a user for the login view."""
    return authenticate(db, email, password)


def update_password(db: Session, user_id: int, current_password: str, new_password: str) -> User:
    """Change a user's own password."""
    return change_password(db, user_id, current_password, new_password)
