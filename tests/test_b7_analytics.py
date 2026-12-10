"""B7 analytics tests using a deterministic seed-like dataset."""

from datetime import date

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from database.connection import Base
from database.models import Gender, MedicalCamp, Patient, PatientRegistration, PatientType, RegistrationStatus
from services.analytics_service import camp_performance, patient_stats


@pytest.fixture
def db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _record):
        connection.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as session:
        yield session
    Base.metadata.drop_all(engine)


def test_analytics_counts_seed_like_data(db):
    from crud.camps import create_camp, create_location

    location = create_location(db, "Analytics Centre", "Analytics Road", "Bengaluru")
    camp = create_camp(db, "Analytics Camp", date.today(), location.id, capacity=10)
    patients = [
        Patient(full_name="OPD Patient", phone="9000000001", age=25, gender=Gender.FEMALE),
        Patient(full_name="IPD Patient", phone="9000000002", age=65, gender=Gender.MALE),
    ]
    db.add_all(patients)
    db.flush()
    db.add_all([
        PatientRegistration(camp_id=camp.id, patient_id=patients[0].id, patient_type=PatientType.OUTPATIENT, status=RegistrationStatus.REGISTERED),
        PatientRegistration(camp_id=camp.id, patient_id=patients[1].id, patient_type=PatientType.INPATIENT, status=RegistrationStatus.COMPLETED),
    ])
    db.commit()

    stats = patient_stats(db, camp.id)
    assert stats["total"] == 2
    assert stats["opd"] == 1
    assert stats["ipd"] == 1
    assert stats["gender"] == {"FEMALE": 1, "MALE": 1}
    assert camp_performance(db, camp.id).iloc[0]["Registrations"] == 2
