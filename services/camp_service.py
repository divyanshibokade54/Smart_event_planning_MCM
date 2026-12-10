"""Camp service entry points used by Streamlit modules."""

from crud.camps import (
    create_camp,
    create_location,
    delete_camp,
    delete_location,
    get_all_camps,
    get_all_locations,
    update_camp as _crud_update_camp,
    update_location,
)
from services.camp_distribution_service import (
    cancellation_alternatives,
    cancellation_email,
    camp_load,
    camp_loads,
    suggest_camps,
)
from database.models import MedicalCamp, PatientRegistration, RegistrationStatus
from sqlalchemy.orm import Session


def notify_camp_change(db: Session, camp: MedicalCamp, previous_date, previous_start, previous_end) -> int:
    """Send the B5 notification hook when a camp schedule changes."""
    if (camp.camp_date, camp.start_time, camp.end_time) == (previous_date, previous_start, previous_end):
        return 0
    from services.emergency_service import send_notification
    registrations = db.query(PatientRegistration).filter(
        PatientRegistration.camp_id == camp.id,
        PatientRegistration.status != RegistrationStatus.CANCELLED,
    ).all()
    message = f"Camp '{camp.name}' schedule changed to {camp.camp_date} {camp.start_time or ''}-{camp.end_time or ''}."
    notified = 0
    for registration in registrations:
        if registration.patient and registration.patient.email:
            send_notification("email", f"To: {registration.patient.email}; {message}")
            notified += 1
    return notified


def update_camp(db: Session, camp_id: int, **changes: object):
    camp = db.get(MedicalCamp, camp_id)
    if camp is None:
        raise ValueError("Camp not found")
    previous = (camp.camp_date, camp.start_time, camp.end_time)
    updated = _crud_update_camp(db, camp_id, **changes)
    notify_camp_change(db, updated, *previous)
    return updated

__all__ = [
    "create_camp",
    "create_location",
    "delete_camp",
    "delete_location",
    "get_all_camps",
    "get_all_locations",
    "update_camp",
    "update_location",
    "suggest_camps",
    "camp_load",
    "camp_loads",
    "cancellation_alternatives",
    "cancellation_email",
    "notify_camp_change",
]
