"""Live queue idle-doctor monitoring test."""

from modules.queue_management import find_idle_doctors_with_waiting_patients
from tests.test_queue_b3 import make_camp, register
from crud.doctors import create_doctor, create_doctor_allocation, create_specialization
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from database.connection import Base


@pytest.fixture
def db() -> Session:
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _record):
        connection.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as session:
        yield session
    Base.metadata.drop_all(engine)


def test_idle_doctor_is_reported_when_patients_are_waiting(db):
    camp = make_camp(db)
    specialty = create_specialization(db, "Live Queue Medicine")
    doctor = create_doctor(db, "Dr Idle", specialty.id)
    create_doctor_allocation(db, doctor.id, camp.id)
    register(db, camp.id, 901)
    flags = find_idle_doctors_with_waiting_patients(db, camp.id)
    assert len(flags) == 1
    assert flags[0]["doctor_id"] == doctor.id
    assert flags[0]["waiting_patients"] == 1
