"""B4 emergency allocation, escalation, notification, and metric tests."""

from datetime import date

import pytest
from sqlalchemy import create_engine, event, select
from typing import Generator
from sqlalchemy.orm import Session, sessionmaker

from crud.camps import create_camp, create_location
from crud.doctors import create_doctor, create_doctor_allocation, create_specialization
from crud.patients import create_patient
from databse.connection import Base
from databse.models import (
    AlertNotification,
    EmergencyAlert,
    EmergencyResponseLog,
    EmergencySeverity,
    EmergencyStatus,
    PatientType,
    Specialization,
    Staff,
    StaffAllocation,
    TokenPriority,
    TokenStatus,
    User,
    UserRole,
)
from services.emergency_service import acknowledge_alert, get_response_time_metric, raise_alert, resolve_alert
from services.patient_service import register_for_camp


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


def user(db: Session, name: str, role: UserRole) -> User:
    item = User(full_name=name, email=f"{name.lower().replace(' ', '.')}@b4.test", password_hash="test", role=role, is_active=True)
    db.add(item)
    db.commit()
    return item


def camp(db: Session):
    location = create_location(db, "B4 Center", "B4 Road", "Bengaluru")
    return create_camp(db, "B4 Camp", date.today(), location.id, capacity=20)


def doctor(db: Session, camp_id: int, name: str, specialization: str, user_id: int | None = None):
    specialty = db.scalar(select(Specialization).where(Specialization.name == specialization))
    specialty = specialty or create_specialization(db, specialization)
    item = create_doctor(db, name, specialty.id, user_id=user_id)
    create_doctor_allocation(db, item.id, camp_id)
    return item


def registration(db: Session, camp_id: int, index: int):
    patient = create_patient(db, f"B4 Patient {index}", f"+91991100{index:04d}", age=30)
    result, _ = register_for_camp(
        db,
        patient.id,
        camp_id,
        PatientType.OUTPATIENT,
        {"current_symptoms": "Routine", "severity": 1, "is_pregnant": False},
    )
    return result


def test_matching_free_doctor_is_allocated_first(db: Session):
    current_camp = camp(db)
    assigned_user = user(db, "Assigned Doctor", UserRole.DOCTOR)
    matching = doctor(db, current_camp.id, "General Doctor", "General Medicine", assigned_user.id)
    doctor(db, current_camp.id, "Other Doctor", "Dermatology")
    patient_registration = registration(db, current_camp.id, 1)

    alert = raise_alert(db, current_camp.id, EmergencySeverity.HIGH, "Urgent symptoms", None, patient_registration.id)

    assert alert.assigned_doctor_id == matching.id
    assert patient_registration.token.doctor_id == matching.id
    assert db.scalar(select(EmergencyResponseLog).where(EmergencyResponseLog.alert_id == alert.id, EmergencyResponseLog.action == "DOCTOR_ASSIGNED")) is not None


def test_any_free_doctor_is_used_when_no_specialist_matches(db: Session):
    current_camp = camp(db)
    first = doctor(db, current_camp.id, "Dermatology Doctor", "Dermatology")
    doctor(db, current_camp.id, "Pediatric Doctor", "Pediatrics")

    alert = raise_alert(db, current_camp.id, EmergencySeverity.HIGH, "No specialist match", None)

    assigned_log = db.scalar(select(EmergencyResponseLog).where(EmergencyResponseLog.alert_id == alert.id, EmergencyResponseLog.action == "DOCTOR_ASSIGNED"))
    assert alert.assigned_doctor_id == first.id
    assert assigned_log.details.endswith("strategy=FREE")


def test_busy_doctor_with_shortest_queue_is_selected_and_normal_queue_logged(db: Session):
    current_camp = camp(db)
    first = doctor(db, current_camp.id, "Busy One", "General Medicine")
    second = doctor(db, current_camp.id, "Busy Two", "General Medicine")
    first_registration = registration(db, current_camp.id, 20)
    second_registration = registration(db, current_camp.id, 21)
    first_registration.token.doctor_id = first.id
    first_registration.token.status = TokenStatus.IN_CONSULTATION
    second_registration.token.doctor_id = second.id
    second_registration.token.status = TokenStatus.IN_CONSULTATION
    db.commit()

    target = registration(db, current_camp.id, 22)
    alert = raise_alert(db, current_camp.id, EmergencySeverity.CRITICAL, "All doctors are busy", None, target.id)

    assert alert.assigned_doctor_id == first.id
    assert db.scalar(select(EmergencyResponseLog).where(EmergencyResponseLog.alert_id == alert.id, EmergencyResponseLog.action == "NORMAL_QUEUE_PAUSED")) is not None


def test_critical_alert_notifies_doctor_admin_coordinator_and_staff(db: Session):
    current_camp = camp(db)
    admin = user(db, "B4 Admin", UserRole.ADMIN)
    coordinator = user(db, "B4 Coordinator", UserRole.COORDINATOR)
    doctor_user = user(db, "B4 Doctor", UserRole.DOCTOR)
    staff_user = user(db, "B4 Nurse", UserRole.DOCTOR)
    assigned_doctor = doctor(db, current_camp.id, "Assigned", "General Medicine", doctor_user.id)
    staff = Staff(user_id=staff_user.id, full_name="B4 Nurse", role_title="Nurse", is_available=True)
    db.add(staff)
    db.commit()
    db.add(StaffAllocation(staff_id=staff.id, camp_id=current_camp.id, duty_role="Nurse"))
    db.commit()

    alert = raise_alert(db, current_camp.id, EmergencySeverity.CRITICAL, "Critical event", admin.id)
    recipients = set(db.scalars(select(AlertNotification.recipient_user_id).where(AlertNotification.alert_id == alert.id)).all())

    assert {admin.id, coordinator.id, doctor_user.id, staff_user.id}.issubset(recipients)
    assert alert.assigned_doctor_id == assigned_doctor.id


def test_no_doctor_escalates_and_notifies_admin_and_coordinator(db: Session):
    current_camp = camp(db)
    admin = user(db, "No Doctor Admin", UserRole.ADMIN)
    coordinator = user(db, "No Doctor Coordinator", UserRole.COORDINATOR)

    alert = raise_alert(db, current_camp.id, EmergencySeverity.HIGH, "No staff available", admin.id)

    assert alert.assigned_doctor_id is None
    assert db.scalar(select(EmergencyResponseLog).where(EmergencyResponseLog.alert_id == alert.id, EmergencyResponseLog.action == "NO DOCTOR AVAILABLE")) is not None
    recipients = set(db.scalars(select(AlertNotification.recipient_user_id).where(AlertNotification.alert_id == alert.id)).all())
    assert {admin.id, coordinator.id}.issubset(recipients)


def test_acknowledge_resolve_and_response_metric(db: Session):
    current_camp = camp(db)
    admin = user(db, "Metric Admin", UserRole.ADMIN)
    alert = raise_alert(db, current_camp.id, EmergencySeverity.MEDIUM, "Metric event", admin.id)

    acknowledge_alert(db, alert.id, admin.id)
    resolve_alert(db, alert.id, admin.id)
    metric = get_response_time_metric(db, alert.id)

    assert db.get(type(alert), alert.id).status == EmergencyStatus.RESOLVED
    assert metric["alerts_acknowledged"] == 1
    assert metric["average_acknowledgement_minutes"] is not None
    assert metric["average_resolution_minutes"] is not None


def test_b2_emergency_triage_raises_alert_and_promotes_token(db: Session):
    current_camp = camp(db)
    patient = create_patient(db, "Emergency Patient", "+919911009999", age=30)

    created, priority = register_for_camp(
        db,
        patient.id,
        current_camp.id,
        PatientType.OUTPATIENT,
        {"current_symptoms": "unconscious", "severity": 2, "is_pregnant": False},
    )

    assert priority == TokenPriority.EMERGENCY
    alert = db.scalar(select(EmergencyAlert).where(EmergencyAlert.registration_id == created.id))
    assert alert is not None
    assert alert.severity == EmergencySeverity.CRITICAL
    assert created.token.priority == TokenPriority.EMERGENCY