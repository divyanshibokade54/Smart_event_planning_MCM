"""Patient profile, medical-history, and camp-registration services."""

from collections.abc import Mapping

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from crud.emergency import get_all_notifications
from crud.patients import get_all_registrations, get_patient_by_id, update_patient
from crud.queue import get_all_tokens
from services.emergency_service import raise_alert
from services.queue_service import generate_token
from services.settings_service import get_setting
from database.models import (
    CampStatus,
    MedicalCamp,
    Patient,
    PatientMedicalHistory,
    PatientRegistration,
    PatientType,
    RegistrationIntake,
    RegistrationStatus,
    TokenPriority,
)


def _check_owner(patient_id: int, requester_patient_id: int) -> None:
    """Ensure a patient can access only their own records."""
    if patient_id != requester_patient_id:
        raise ValueError("Patients can access only their own data")


def _get_patient_or_raise(db: Session, patient_id: int) -> Patient:
    """Return a patient or raise a readable error."""
    patient = db.get(Patient, patient_id)
    if patient is None:
        raise ValueError("Patient profile not found")
    if patient.age is not None and not 0 <= patient.age <= 120:
        raise ValueError("Patient age must be between 0 and 120")
    return patient


def get_own_profile(db: Session, patient_id: int, requester_patient_id: int) -> Patient:
    """Return the logged-in patient's profile."""
    _check_owner(patient_id, requester_patient_id)
    return _get_patient_or_raise(db, patient_id)


def update_profile(db: Session, patient_id: int, requester_patient_id: int, **changes: object) -> Patient:
    """Update the logged-in patient's basic profile."""
    _check_owner(patient_id, requester_patient_id)
    return update_patient(db, patient_id, **changes)


def update_own_profile(db: Session, patient_id: int, requester_patient_id: int, **changes: object) -> Patient:
    """Backward-compatible name for updating a patient's profile."""
    return update_profile(db, patient_id, requester_patient_id, **changes)


def update_medical_history(
    db: Session,
    patient_id: int,
    requester_patient_id: int,
    **changes: object,
) -> PatientMedicalHistory:
    """Create or update the one reusable history record for a patient."""
    _check_owner(patient_id, requester_patient_id)
    patient = _get_patient_or_raise(db, patient_id)
    history = db.scalar(select(PatientMedicalHistory).where(PatientMedicalHistory.patient_id == patient_id))
    if history is None:
        history = PatientMedicalHistory(patient_id=patient_id)
        db.add(history)
    for field, value in changes.items():
        if hasattr(history, field):
            setattr(history, field, value)
    if "blood_group" in changes:
        patient.blood_group = changes["blood_group"]
    try:
        db.commit()
        db.refresh(history)
        return history
    except IntegrityError as exc:
        db.rollback()
        raise ValueError("Medical history could not be saved") from exc


def get_own_registrations(db: Session, patient_id: int, requester_patient_id: int) -> list[PatientRegistration]:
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


def _normalise_intake(intake: Mapping[str, object] | object) -> dict[str, object]:
    """Convert a mapping or intake dataclass into plain values."""
    if isinstance(intake, Mapping):
        return dict(intake)
    values = getattr(intake, "__dict__", None)
    if values is None:
        raise ValueError("Registration intake must be a mapping or intake data object")
    return dict(values)


def _triage_priority(db: Session, patient: Patient, intake: dict[str, object]) -> TokenPriority:
    """Calculate queue priority from administrator-managed triage settings."""
    symptoms = str(intake.get("current_symptoms") or "").lower()
    severity = int(intake.get("severity") or get_setting(db, "triage.min_severity"))
    rules = get_setting(db, "triage.keyword_rules")
    priority_order = {value: index for index, value in enumerate(get_setting(db, "queue.priority_order"))}
    matched_priorities = [
        str(rule["priority"])
        for rule in rules
        if rule.get("active", True) and str(rule.get("keyword", "")).lower() in symptoms
    ]
    severity_priority = get_setting(db, "triage.severity_priority_map").get(str(severity))
    if severity_priority:
        matched_priorities.append(str(severity_priority))
    if matched_priorities:
        return TokenPriority(min(matched_priorities, key=lambda value: priority_order[value]))
    if patient.age is not None and patient.age >= get_setting(db, "triage.senior_age"):
        return TokenPriority(get_setting(db, "triage.senior_priority"))
    if intake.get("is_pregnant") is True:
        return TokenPriority(get_setting(db, "triage.pregnancy_priority"))
    return TokenPriority(get_setting(db, "queue.priority_order")[-1])


def register_for_camp(
    db: Session,
    patient_id: int,
    camp_id: int,
    patient_type: PatientType,
    intake: Mapping[str, object] | object,
    *,
    raised_by: int | None = None,
) -> tuple[PatientRegistration, TokenPriority]:
    """Register a patient and intake, returning the registration and triage priority."""
    patient = _get_patient_or_raise(db, patient_id)
    camp = db.get(MedicalCamp, camp_id)
    if camp is None:
        raise ValueError("Camp not found")
    if camp.status in {CampStatus.CANCELLED, CampStatus.COMPLETED}:
        raise ValueError("Patients cannot register for a cancelled or completed camp")

    existing = db.scalar(
        select(PatientRegistration).where(
            PatientRegistration.camp_id == camp_id,
            PatientRegistration.patient_id == patient_id,
        )
    )
    if existing is not None:
        raise ValueError("Patient already registered for this camp")

    active_count = db.scalar(
        select(func.count(PatientRegistration.id)).where(
            PatientRegistration.camp_id == camp_id,
            PatientRegistration.status != RegistrationStatus.CANCELLED,
        )
    ) or 0
    if active_count >= camp.capacity:
        raise ValueError("Camp capacity has been reached")

    intake_values = _normalise_intake(intake)
    try:
        symptom_duration_days = int(intake_values.get("symptom_duration_days", 0))
        severity = int(intake_values.get("severity") or get_setting(db, "triage.min_severity"))
    except (TypeError, ValueError) as exc:
        raise ValueError("Symptom duration and severity must be numbers") from exc
    if symptom_duration_days < 0:
        raise ValueError("Symptom duration cannot be negative")
    min_severity = get_setting(db, "triage.min_severity")
    max_severity = get_setting(db, "triage.max_severity")
    if not min_severity <= severity <= max_severity:
        raise ValueError(f"Severity must be between {min_severity} and {max_severity}")
    intake_values["symptom_duration_days"] = symptom_duration_days
    intake_values["severity"] = severity
    priority = _triage_priority(db, patient, intake_values)
    registration = PatientRegistration(
        camp_id=camp_id,
        patient_id=patient_id,
        patient_type=patient_type,
        symptoms=str(intake_values.get("current_symptoms") or "") or None,
        status=RegistrationStatus.REGISTERED,
    )
    intake_row = RegistrationIntake(
        registration=registration,
        current_symptoms=str(intake_values.get("current_symptoms") or "") or None,
        symptom_duration_days=symptom_duration_days,
        severity=severity,
        temperature=str(intake_values.get("temperature") or "") or None,
        blood_pressure=str(intake_values.get("blood_pressure") or "") or None,
        is_pregnant=intake_values.get("is_pregnant"),
        emergency_contact_name=str(intake_values.get("emergency_contact_name") or "") or None,
        emergency_contact_phone=str(intake_values.get("emergency_contact_phone") or "") or None,
        consent_to_notifications=bool(intake_values.get("consent_to_notifications", False)),
    )
    db.add(registration)
    db.add(intake_row)
    try:
        # Flush both B2 rows, then issue B3's token before the single commit.
        # This keeps registration, intake, and token creation atomic.
        db.flush()
        token = generate_token(db, registration.id, priority, commit=False)
        if priority.value in get_setting(db, "triage.alert_trigger_priorities"):
            alert_severity = get_setting(db, "triage.alert_severity_by_priority").get(priority.value)
            alert_message = get_setting(db, "emergency.auto_triage_message").format(
                token_number=token.token_number,
                description=registration.symptoms or "",
            )
            raise_alert(
                db,
                camp_id=camp_id,
                severity=alert_severity,
                description=alert_message,
                raised_by=raised_by if raised_by is not None else patient.user_id,
                registration_id=registration.id,
                commit=False,
            )
        db.commit()
        db.refresh(registration)
        return registration, priority
    except (IntegrityError, ValueError) as exc:
        db.rollback()
        if isinstance(exc, ValueError):
            raise
        raise ValueError("Patient registration could not be saved") from exc
