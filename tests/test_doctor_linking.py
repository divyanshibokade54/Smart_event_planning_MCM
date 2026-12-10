"""Doctor profile/account linking and queue ownership tests."""

from datetime import date

import pytest
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import Session, sessionmaker

from crud.camps import create_camp, create_location
from crud.doctors import create_doctor, create_doctor_allocation, create_specialization
from database.connection import Base
from database.models import Doctor, UserRole
from services.auth_service import authenticate, register_user
from services.doctor_service import link_doctor_user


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


def test_doctor_profile_can_link_once_and_reject_reuse(db: Session):
    admin = register_user(db, "Admin", "admin-link@example.com", "secret123", UserRole.ADMIN, actor_role=UserRole.ADMIN)
    first_user = register_user(db, "Doctor One", "doctor-one@example.com", "secret123", UserRole.DOCTOR, actor_role=admin.role)
    second_user = register_user(db, "Doctor Two", "doctor-two@example.com", "secret123", UserRole.DOCTOR, actor_role=admin.role)
    specialization = create_specialization(db, "Linking Medicine")
    first = create_doctor(db, "Dr One", specialization.id)
    second = create_doctor(db, "Dr Two", specialization.id)

    link_doctor_user(db, first.id, first_user.id)
    assert first.user_id == first_user.id

    with pytest.raises(ValueError, match="already linked"):
        link_doctor_user(db, second.id, first_user.id)

    link_doctor_user(db, first.id, second_user.id)
    assert first.user_id == second_user.id


def test_linked_doctor_sees_only_own_allocated_queue(db: Session):
    admin = register_user(db, "Admin", "admin-queue@example.com", "secret123", UserRole.ADMIN, actor_role=UserRole.ADMIN)
    doctor_user = register_user(db, "Queue Doctor", "queue-doctor@example.com", "secret123", UserRole.DOCTOR, actor_role=admin.role)
    other_user = register_user(db, "Other Doctor", "other-doctor@example.com", "secret123", UserRole.DOCTOR, actor_role=admin.role)
    specialization = create_specialization(db, "Queue Medicine")
    doctor = create_doctor(db, "Dr Queue", specialization.id)
    other_doctor = create_doctor(db, "Dr Other", specialization.id)
    link_doctor_user(db, doctor.id, doctor_user.id)
    link_doctor_user(db, other_doctor.id, other_user.id)

    first_location = create_location(db, "Queue Centre 1", "Road 1", "Bengaluru")
    second_location = create_location(db, "Queue Centre 2", "Road 2", "Mysuru")
    first_camp = create_camp(db, "Doctor One Camp", date.today(), first_location.id)
    second_camp = create_camp(db, "Doctor Two Camp", date.today(), second_location.id)
    create_doctor_allocation(db, doctor.id, first_camp.id)
    create_doctor_allocation(db, other_doctor.id, second_camp.id)

    authenticated = authenticate(db, "queue-doctor@example.com", "secret123")
    linked_profile = db.scalar(select(Doctor).where(Doctor.user_id == authenticated.id))
    visible_allocations = [item.camp_id for item in linked_profile.allocations]

    assert visible_allocations == [first_camp.id]
    assert second_camp.id not in visible_allocations
