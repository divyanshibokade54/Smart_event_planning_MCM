"""B2 tests for medical history, intake, registration, and triage."""

from datetime import date

import pytest
from sqlalchemy import create_engine, event
from typing import Generator
from sqlalchemy.orm import Session, sessionmaker

from crud.camps import create_camp, create_location
from crud.patients import create_patient
from databse.connection import Base
from databse.models import CampStatus, PatientType, TokenPriority
from services.patient_service import (
    register_for_camp,
    update_medical_history,
)


@pytest.fixture
def db() -> Generator[Session, None, None]:
    """Create a clean database for B2 tests."""
    test_engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})

    @event.listens_for(test_engine, "connect")
    def enable_foreign_keys(dbapi_connection, connection_record) -> None:
        del connection_record
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(test_engine)
    test_session = sessionmaker(bind=test_engine, expire_on_commit=False)
    with test_session() as session:
        yield session
    Base.metadata.drop_all(test_engine)


def make_camp(db: Session, status: CampStatus = CampStatus.PLANNED, capacity: int = 5):
    """Create a camp for one test."""
    location = create_location(db, "B2 Health Center", "1 B2 Road", "Bengaluru")
    return create_camp(db, "B2 Camp", date.today(), location.id, status=status, capacity=capacity)


def intake(**changes):
    """Return valid default intake values with optional overrides."""
    values = {
        "current_symptoms": "Fever and tiredness",
        "symptom_duration_days": 2,
        "severity": 2,
        "temperature": "99 F",
        "blood_pressure": "120/80",
        "is_pregnant": False,
        "emergency_contact_name": "Family Contact",
        "emergency_contact_phone": "+919999000000",
        "consent_to_notifications": True,
    }
    values.update(changes)
    return values


def test_history_is_created_and_updated_once(db: Session):
    """Saving history twice updates one row instead of creating duplicates."""
    patient = create_patient(db, "Asha Rao", "+919999000001", age=30)
    first = update_medical_history(db, patient.id, patient.id, allergies="Dust")
    second = update_medical_history(db, patient.id, patient.id, allergies="Dust and pollen")

    assert first.id == second.id
    assert second.allergies == "Dust and pollen"


def test_registration_saves_intake_and_urgent_priority(db: Session):
    """Red flags or severity five produce urgent triage priority."""
    camp = make_camp(db)
    patient = create_patient(db, "Ravi Rao", "+919999000002", age=35)
    registration, priority = register_for_camp(
        db,
        patient.id,
        camp.id,
        PatientType.OUTPATIENT,
        intake(current_symptoms="chest pain", severity=2),
    )

    assert priority == TokenPriority.URGENT
    assert registration.intake.current_symptoms == "chest pain"
    assert registration.intake.severity == 2


def test_admin_style_registration_gets_token(db: Session):
    """The admin registration flow uses the same intake/triage/token service."""
    camp = make_camp(db)
    patient = create_patient(db, "Admin Registered Patient", "+919999000099", age=30)

    registration, priority = register_for_camp(
        db,
        patient.id,
        camp.id,
        PatientType.OUTPATIENT,
        {
            "current_symptoms": "Fever",
            "symptom_duration_days": 3,
            "severity": 2,
        },
    )

    assert registration.intake is not None
    assert registration.intake.current_symptoms == "Fever"
    assert registration.token is not None
    assert registration.token.token_number == 1
    assert priority == TokenPriority.NORMAL


def test_senior_or_pregnant_patient_gets_senior_priority(db: Session):
    """Age sixty or pregnancy produces senior priority when not urgent."""
    camp = make_camp(db)
    patient = create_patient(db, "Meena Rao", "+919999000003", age=60)
    _, priority = register_for_camp(db, patient.id, camp.id, PatientType.OUTPATIENT, intake())

    assert priority == TokenPriority.SENIOR


def test_cancelled_or_completed_camp_rejects_registration(db: Session):
    """Patients cannot register for closed camps."""
    patient = create_patient(db, "Neha Rao", "+919999000004", age=30)
    cancelled = make_camp(db, CampStatus.CANCELLED)
    completed = make_camp(db, CampStatus.COMPLETED)

    with pytest.raises(ValueError, match="cancelled or completed"):
        register_for_camp(db, patient.id, cancelled.id, PatientType.OUTPATIENT, intake())
    with pytest.raises(ValueError, match="cancelled or completed"):
        register_for_camp(db, patient.id, completed.id, PatientType.OUTPATIENT, intake())


def test_invalid_severity_and_duplicate_registration_are_rejected(db: Session):
    """Intake severity and duplicate registration rules are enforced."""
    camp = make_camp(db)
    patient = create_patient(db, "Ira Rao", "+919999000005", age=30)

    with pytest.raises(ValueError, match="Severity must be between"):
        register_for_camp(db, patient.id, camp.id, PatientType.OUTPATIENT, intake(severity=6))

    register_for_camp(db, patient.id, camp.id, PatientType.OUTPATIENT, intake())
    with pytest.raises(ValueError, match="already registered"):
        register_for_camp(db, patient.id, camp.id, PatientType.OUTPATIENT, intake())