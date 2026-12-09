"""B6 camp distribution, inventory, staffing, and doctor-allocation tests."""

from datetime import date, time, timedelta

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from crud.camps import create_camp, create_location
from crud.doctors import create_availability, create_doctor, create_specialization
from crud.resources import create_resource, create_staff
from database.connection import Base
from database.models import CampType, ResourceCategory
from services.camp_distribution_service import suggest_camps
from services.doctor_service import allocate_doctor
from services.resource_service import allocate_resource, allocate_staff


@pytest.fixture
def db() -> Session:
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def foreign_keys(connection, _record):
        connection.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as session:
        yield session
    Base.metadata.drop_all(engine)


def camp(db, name, when, *, city="Bengaluru", camp_type=CampType.GENERAL, capacity=10, start=time(9), end=time(12)):
    location = create_location(db, f"{name} location", "Road", city)
    return create_camp(db, name, when, location.id, capacity=capacity, camp_type=camp_type,
                       target_city=city, start_time=start, end_time=end)


def test_suggestions_prioritise_city_type_capacity_then_date(db):
    when = date.today() + timedelta(days=10)
    exact = camp(db, "Exact", when, capacity=20, camp_type=CampType.EYE)
    camp(db, "Wrong type", when, capacity=100, camp_type=CampType.DENTAL)
    camp(db, "Later exact", when + timedelta(days=2), capacity=20, camp_type=CampType.EYE)
    assert suggest_camps(db, "Bengaluru", CampType.EYE, date.today())[0].id == exact.id


def test_stock_never_goes_negative(db):
    target = camp(db, "Camp", date.today() + timedelta(days=1))
    resource = create_resource(db, "Gloves", ResourceCategory.MEDICINE, quantity_available=2)
    with pytest.raises(ValueError, match="cannot go below zero"):
        allocate_resource(db, target.id, resource.id, 3)
    assert resource.quantity_available == 2


def test_staff_overlap_is_rejected(db):
    first = camp(db, "First", date.today() + timedelta(days=1))
    second = camp(db, "Second", first.camp_date, start=time(11), end=time(14))
    staff = create_staff(db, "Nurse", "Nurse")
    allocate_staff(db, staff.id, first.id, "Nurse")
    with pytest.raises(ValueError, match="overlapping"):
        allocate_staff(db, staff.id, second.id, "Nurse")


def test_doctor_unavailable_is_rejected(db):
    target = camp(db, "Camp", date.today() + timedelta(days=1))
    specialization = create_specialization(db, "General Medicine")
    doctor = create_doctor(db, "Dr Rao", specialization.id)
    create_availability(db, doctor.id, target.camp_date - timedelta(days=1), time(9), time(12))
    with pytest.raises(ValueError, match="unavailable"):
        allocate_doctor(db, doctor.id, target.id)
