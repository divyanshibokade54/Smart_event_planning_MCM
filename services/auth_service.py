"""Authentication and account-management services."""

import hashlib
import hmac
import secrets

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database.models import Patient, User, UserRole


PBKDF2_ITERATIONS = 200_000


def _normalise_role(role: UserRole | str) -> UserRole:
    """Convert a role string into the project enum."""
    return role if isinstance(role, UserRole) else UserRole(role.upper())


def hash_password(password: str) -> str:
    """Return a salted PBKDF2 password in the form salt$hash."""
    if len(password) < 6:
        raise ValueError("Password must contain at least 6 characters")
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        PBKDF2_ITERATIONS,
    ).hex()
    return f"{salt}${digest}"


def verify_password(password: str, stored_password: str) -> bool:
    """Verify a plain password against a salt$hash value."""
    try:
        salt, expected_hash = stored_password.split("$", maxsplit=1)
    except ValueError:
        return False
    actual_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        PBKDF2_ITERATIONS,
    ).hex()
    return hmac.compare_digest(actual_hash, expected_hash)


def register_user(
    db: Session,
    full_name: str,
    email: str,
    password: str,
    role: UserRole | str = UserRole.PATIENT,
    phone: str | None = None,
    patient_id: int | None = None,
    actor_role: UserRole | str | None = None,
) -> User:
    """Create an account and link patient accounts to a patient profile."""
    selected_role = _normalise_role(role)
    acting_role = _normalise_role(actor_role) if actor_role is not None else None
    if selected_role != UserRole.PATIENT and acting_role != UserRole.ADMIN:
        raise ValueError("Only an admin can create doctor, coordinator, or admin accounts")
    if selected_role == UserRole.PATIENT and not phone and patient_id is None:
        raise ValueError("Phone is required for a patient account")

    clean_email = email.strip().lower()
    user = User(
        full_name=full_name.strip(),
        email=clean_email,
        password_hash=hash_password(password),
        role=selected_role,
        phone=phone,
        is_active=True,
    )
    try:
        db.add(user)
        db.flush()

        if selected_role == UserRole.PATIENT:
            patient = db.get(Patient, patient_id) if patient_id is not None else db.scalar(
                select(Patient).where(Patient.email == clean_email)
            )
            if patient is None:
                patient = Patient(full_name=full_name.strip(), phone=phone or "", email=clean_email, user_id=user.id)
                db.add(patient)
            else:
                if patient.user_id is not None:
                    raise ValueError("This patient already has an account")
                patient.user_id = user.id
                patient.email = clean_email
        db.commit()
        db.refresh(user)
        return user
    except IntegrityError as exc:
        db.rollback()
        raise ValueError("An account with this email already exists") from exc
    except ValueError:
        db.rollback()
        raise


def authenticate(db: Session, email: str, password: str) -> User | None:
    """Return an active user when the email and password are correct."""
    user = db.scalar(select(User).where(User.email == email.strip().lower()))
    if user is None or not user.is_active or not verify_password(password, user.password_hash):
        return None
    return user


def change_password(db: Session, user_id: int, current_password: str, new_password: str) -> User:
    """Change a password after verifying the current password."""
    user = db.get(User, user_id)
    if user is None:
        raise ValueError("User not found")
    if not verify_password(current_password, user.password_hash):
        raise ValueError("Current password is incorrect")
    user.password_hash = hash_password(new_password)
    try:
        db.commit()
        db.refresh(user)
        return user
    except IntegrityError as exc:
        db.rollback()
        raise ValueError("Password could not be changed") from exc


def get_all_users(db: Session, limit: int = 100, offset: int = 0) -> list[User]:
    """Return users for the admin user-management page."""
    return list(db.scalars(select(User).order_by(User.full_name).limit(limit).offset(offset)).all())


def set_user_active(db: Session, user_id: int, is_active: bool) -> User:
    """Activate or deactivate a user account."""
    user = db.get(User, user_id)
    if user is None:
        raise ValueError("User not found")
    user.is_active = is_active
    try:
        db.commit()
        db.refresh(user)
        return user
    except IntegrityError as exc:
        db.rollback()
        raise ValueError("User status could not be changed") from exc


def reset_password(db: Session, user_id: int, new_password: str) -> User:
    """Reset a user's password from the admin page."""
    user = db.get(User, user_id)
    if user is None:
        raise ValueError("User not found")
    user.password_hash = hash_password(new_password)
    try:
        db.commit()
        db.refresh(user)
        return user
    except IntegrityError as exc:
        db.rollback()
        raise ValueError("Password could not be reset") from exc
