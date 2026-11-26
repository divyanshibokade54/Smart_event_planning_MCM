"""Patient-only data access services."""

from sqlalchemy.orm import Session

from crud.emergency import get_all_notifications
from crud.patients import get_all_registrations, get_patient_by_id, update_patient
from crud.queue import get_all_tokens


def _check_owner(patient_id: int, requester_patient_id: int) -> None:
    """Ensure a patient can access only their own records."""
    if patient_id != requester_patient_id:
        raise ValueError("Patients can access only their own data")


def get_own_profile(db: Session, patient_id: int, requester_patient_id: int):
    """Return the logged-in patient's profile."""
    _check_owner(patient_id, requester_patient_id)
    patient = get_patient_by_id(db, patient_id)
    if patient is None:
        raise ValueError("Patient profile not found")
    return patient


def get_own_registrations(db: Session, patient_id: int, requester_patient_id: int):
    """Return registrations belonging to the logged-in patient."""
    _check_owner(patient_id, requester_patient_id)
    return get_all_registrations(db, patient_id=patient_id)


def get_own_tokens(db: Session, patient_id: int, requester_patient_id: int):
    """Return tokens belonging to the logged-in patient."""
    registrations = get_own_registrations(db, patient_id, requester_patient_id)
    tokens = []
    for registration in registrations:
        tokens.extend(get_all_tokens(db, registration_id=registration.id))
    return tokens


def get_own_notifications(db: Session, user_id: int, requester_user_id: int):
    """Return notifications for the logged-in user's account only."""
    if user_id != requester_user_id:
        raise ValueError("Users can access only their own notifications")
    return get_all_notifications(db, recipient_user_id=user_id)


def update_own_profile(db: Session, patient_id: int, requester_patient_id: int, **changes):
    """Update only the logged-in patient's profile."""
    _check_owner(patient_id, requester_patient_id)
    return update_patient(db, patient_id, **changes)
