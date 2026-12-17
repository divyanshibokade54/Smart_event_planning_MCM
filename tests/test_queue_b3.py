"""Focused tests for the B3 smart queue."""

from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import create_engine, event, select
from typing import Generator
from sqlalchemy.orm import Session, sessionmaker

from crud.camps import create_camp, create_location
from crud.care import create_consultation
from crud.doctors import create_doctor, create_doctor_allocation, create_specialization
from crud.patients import create_patient, create_registration
from databse.connection import Base
from databse.models import CampType, PatientType, Specialization, TokenPriority, TokenStatus
from modules.queue_management import (
    assign_doctor,
    call_next,
    generate_token,
    get_queue,
    predict_waiting_time,
)
from services.patient_service import register_for_camp
from services.settings_service import get_setting


@pytest.fixture
def db() -> Generator[Session, None, None]:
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


def make_camp(db: Session, camp_type: CampType = CampType.GENERAL, capacity: int = 100):
    location = create_location(db, "B3 Health Center", "1 B3 Road", "Bengaluru")
    return create_camp(db, "B3 Camp", date.today(), location.id, camp_type=camp_type, capacity=capacity)


def register(db: Session, camp_id: int, index: int, **intake_changes):
    patient = create_patient(db, f"B3 Patient {index}", f"+91990000{index:04d}", age=30)
    intake = {"current_symptoms": "Routine", "severity": 1, "is_pregnant": False}
    intake.update(intake_changes)
    registration, _ = register_for_camp(db, patient.id, camp_id, PatientType.OUTPATIENT, intake)
    return registration


def make_doctor(db: Session, camp_id: int, name: str, specialization: str, avg: int = 10):
    specialty = db.scalar(select(Specialization).where(Specialization.name == specialization))
    specialty = specialty or create_specialization(db, specialization)
    doctor = create_doctor(db, name, specialty.id, avg_consultation_minutes=avg)
    create_doctor_allocation(db, doctor.id, camp_id)
    return doctor


def test_numbers_are_sequential_per_camp(db: Session):
    first_camp = make_camp(db)
    second_camp = make_camp(db)
    first = register(db, first_camp.id, 1)
    second = register(db, first_camp.id, 2)
    other_camp = register(db, second_camp.id, 3)

    assert first.token.token_number == 1
    assert second.token.token_number == 2
    assert other_camp.token.token_number == 1


def test_priority_and_aging_order(db: Session):
    camp = make_camp(db)
    urgent = register(db, camp.id, 1, current_symptoms="chest pain")
    senior = register(db, camp.id, 2, is_pregnant=True)
    aged_normal = register(db, camp.id, 3)
    new_normal = register(db, camp.id, 4)
    aged_normal.token.issued_at = datetime.now() - timedelta(minutes=get_setting(db, "queue.aging_minutes") + 1)
    db.commit()

    ordered = get_queue(db, camp.id)
    assert [item.id for item in ordered] == [urgent.token.id, senior.token.id, aged_normal.token.id, new_normal.token.id]


def test_waiting_time_uses_real_average_after_ten_consultations(db: Session):
    camp = make_camp(db, capacity=30)
    doctors = [make_doctor(db, camp.id, "Dr One", "General Medicine"), make_doctor(db, camp.id, "Dr Two", "General Medicine")]
    historical = []
    for index in range(10):
        patient = create_patient(db, f"History Patient {index}", f"+91880000{index:04d}", age=30)
        registration = create_registration(db, camp.id, patient.id, PatientType.OUTPATIENT)
        historical.append(registration)
    started = datetime.now() - timedelta(hours=1)
    for registration in historical:
        create_consultation(db, registration.id, doctors[0].id, started_at=started, ended_at=started + timedelta(minutes=20))

    first = register(db, camp.id, 100)
    second = register(db, camp.id, 101)
    target = register(db, camp.id, 102)
    minutes, explanation = predict_waiting_time(db, target.token.id)

    assert minutes == 20
    assert "completed consultations" in explanation
    assert first.token.status == TokenStatus.WAITING
    assert second.token.status == TokenStatus.WAITING


def test_call_next_skips_a_no_show_and_calls_next(db: Session):
    camp = make_camp(db)
    doctor = make_doctor(db, camp.id, "Dr Queue", "General Medicine")
    first = register(db, camp.id, 1)
    second = register(db, camp.id, 2)
    called = call_next(db, camp.id, doctor.id)
    assert called.id == first.token.id
    called.called_at = datetime.now() - timedelta(minutes=get_setting(db, "queue.no_show_minutes") + 1)
    db.commit()

    next_token = call_next(db, camp.id, doctor.id)

    assert called.status == TokenStatus.SKIPPED
    assert next_token.id == second.token.id
    assert next_token.status == TokenStatus.IN_CONSULTATION


def test_assign_doctor_prefers_matching_specialization_before_queue_length(db: Session):
    camp = make_camp(db, camp_type=CampType.EYE)
    matching_doctor = make_doctor(db, camp.id, "Dr Eye", "Ophthalmology")
    shorter_general_queue_doctor = make_doctor(db, camp.id, "Dr General", "General Medicine")
    queued = register(db, camp.id, 1)
    target = register(db, camp.id, 2)
    queued.token.doctor_id = matching_doctor.id
    db.commit()

    selected = assign_doctor(db, camp.id, target.token.id)

    assert selected.id == matching_doctor.id
    assert target.token.doctor_id == matching_doctor.id
    assert shorter_general_queue_doctor.id != selected.id


def test_assign_doctor_uses_shortest_queue_when_specialization_is_equal(db: Session):
    camp = make_camp(db)
    first_doctor = make_doctor(db, camp.id, "Dr First", "General Medicine")
    second_doctor = make_doctor(db, camp.id, "Dr Second", "General Medicine")
    queued = register(db, camp.id, 1)
    target = register(db, camp.id, 2)
    queued.token.doctor_id = first_doctor.id
    db.commit()

    selected = assign_doctor(db, camp.id, target.token.id)

    assert selected.id == second_doctor.id
    assert target.token.doctor_id == second_doctor.id


def test_generate_token_rejects_duplicate_registration_token(db: Session):
    camp = make_camp(db)
    registration = register(db, camp.id, 1)
    with pytest.raises(ValueError, match="already has a token"):
        generate_token(db, registration.id, TokenPriority.NORMAL)