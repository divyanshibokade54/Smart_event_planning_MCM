"""Consultation, completion, admission, discharge, and access tests."""

from datetime import date
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from crud.camps import create_camp, create_location
from crud.care import create_bed
from crud.doctors import create_doctor, create_doctor_allocation, create_specialization
from crud.patients import create_patient
from database.connection import Base
from database.models import PatientType, TokenStatus
from services.consultation_service import admit_current_patient, call_next_patient, complete_current_patient, discharge_current_patient, get_free_beds, save_consultation
from services.patient_service import register_for_camp

@pytest.fixture
def db() -> Session:
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _record): connection.execute("PRAGMA foreign_keys=ON")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as session: yield session
    Base.metadata.drop_all(engine)

def visit(db, patient_type=PatientType.OUTPATIENT):
    location = create_location(db, "Consultation Centre", "Road", "Bengaluru")
    camp = create_camp(db, "Consultation Camp", date.today(), location.id, capacity=10)
    specialty = create_specialization(db, "Consultation Medicine")
    doctor = create_doctor(db, "Dr Consultation", specialty.id)
    create_doctor_allocation(db, doctor.id, camp.id)
    patient = create_patient(db, "Consultation Patient", "+919999001111", age=40)
    registration, _ = register_for_camp(db, patient.id, camp.id, patient_type, {"current_symptoms": "Cough", "symptom_duration_days": 2, "severity": 2})
    return doctor, registration, call_next_patient(db, doctor.id, camp.id)

def test_save_and_complete(db):
    doctor, registration, token = visit(db)
    consultation = save_consultation(db, doctor.id, token.id, "Viral infection", "Rest", "Follow up")
    assert consultation.registration_id == registration.id and consultation.started_at and consultation.ended_at
    assert complete_current_patient(db, doctor.id, token.id).status == TokenStatus.COMPLETED

def test_admit_and_discharge(db):
    doctor, registration, token = visit(db, PatientType.INPATIENT)
    bed = create_bed(db, token.camp_id, "B-01")
    assert get_free_beds(db, doctor.id, token.id)[0].id == bed.id
    assert admit_current_patient(db, doctor.id, token.id, bed.id).registration_id == registration.id
    assert bed.is_occupied
    assert discharge_current_patient(db, doctor.id, token.id).discharged_at is not None
    assert not bed.is_occupied

def test_other_doctor_cannot_access_current_patient(db):
    doctor, _registration, token = visit(db)
    other = create_doctor(db, "Dr Other", doctor.specialization_id)
    with pytest.raises(ValueError, match="not in your consultation queue"):
        save_consultation(db, other.id, token.id, "Unauthorized")
    with pytest.raises(ValueError, match="not in your consultation queue"):
        complete_current_patient(db, other.id, token.id)
