"""Read-only analytics queries for the administrator dashboard (B7)."""

from collections import Counter
from datetime import date, datetime, timedelta

import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from database.models import (
    Bed, CampStatus, Consultation, Doctor, DoctorAllocation, EmergencyAlert,
    EmergencyResponseLog, EmergencyStatus, Gender, MedicalCamp, Patient,
    PatientRegistration, PatientType, RegistrationStatus, Resource,
    ResourceAllocation, Token, TokenStatus,
)


def _registrations(db: Session, camp_id: int | None = None):
    statement = select(PatientRegistration).order_by(PatientRegistration.registered_at)
    if camp_id is not None:
        statement = statement.where(PatientRegistration.camp_id == camp_id)
    return list(db.scalars(statement).all())


def patient_stats(db: Session, camp_id: int | None = None) -> dict[str, object]:
    registrations = _registrations(db, camp_id)
    patients = [item.patient for item in registrations]
    age_groups = Counter()
    for patient in patients:
        age = patient.age
        group = "Unknown" if age is None else "0-17" if age < 18 else "18-39" if age < 40 else "40-59" if age < 60 else "60+"
        age_groups[group] += 1
    return {
        "total": len(registrations),
        "opd": sum(item.patient_type == PatientType.OUTPATIENT for item in registrations),
        "ipd": sum(item.patient_type == PatientType.INPATIENT for item in registrations),
        "gender": dict(Counter((patient.gender.value if patient.gender else "Unknown") for patient in patients)),
        "age_groups": dict(age_groups),
        "status": dict(Counter(item.status.value for item in registrations)),
    }


def doctor_utilization(db: Session, camp_id: int | None = None) -> pd.DataFrame:
    doctors = list(db.scalars(select(Doctor).order_by(Doctor.full_name)).all())
    rows = []
    for doctor in doctors:
        allocation_statement = select(DoctorAllocation).where(DoctorAllocation.doctor_id == doctor.id)
        if camp_id is not None:
            allocation_statement = allocation_statement.where(DoctorAllocation.camp_id == camp_id)
        allocations = list(db.scalars(allocation_statement).all())
        consultation_statement = select(Consultation).where(Consultation.doctor_id == doctor.id)
        if camp_id is not None:
            consultation_statement = consultation_statement.join(PatientRegistration, PatientRegistration.id == Consultation.registration_id).where(PatientRegistration.camp_id == camp_id)
        consultations = list(db.scalars(consultation_statement).all())
        minutes = sum((item.ended_at - item.started_at).total_seconds() / 60 for item in consultations if item.started_at and item.ended_at)
        rows.append({"Doctor": doctor.full_name, "Doctor ID": doctor.id, "Active": doctor.is_active,
                     "Camp assignments": len(allocations), "Consultations": len(consultations),
                     "Consultation minutes": round(minutes, 1)})
    return pd.DataFrame(rows)


def resource_consumption(db: Session, camp_id: int | None = None) -> pd.DataFrame:
    statement = select(ResourceAllocation)
    if camp_id is not None:
        statement = statement.where(ResourceAllocation.camp_id == camp_id)
    allocations = list(db.scalars(statement).all())
    totals: dict[int, int] = Counter(item.resource_id for item in allocations)
    resources = {item.id: item for item in db.scalars(select(Resource)).all()}
    return pd.DataFrame([{"Resource": resources[item_id].name, "Resource ID": item_id, "Consumed": quantity,
                          "Unit": resources[item_id].unit} for item_id, quantity in totals.items() if item_id in resources])


def camp_performance(db: Session, camp_id: int | None = None) -> pd.DataFrame:
    statement = select(MedicalCamp).order_by(MedicalCamp.camp_date)
    if camp_id is not None:
        statement = statement.where(MedicalCamp.id == camp_id)
    rows = []
    for camp in db.scalars(statement).all():
        registrations = [item for item in camp.registrations if item.status != RegistrationStatus.CANCELLED]
        completed = sum(item.status == RegistrationStatus.COMPLETED for item in registrations)
        waits = [((item.token.called_at - item.token.issued_at).total_seconds() / 60) for item in registrations
                 if item.token and item.token.called_at and item.token.issued_at]
        camp_alerts = list(db.scalars(select(EmergencyAlert).where(EmergencyAlert.camp_id == camp.id)).all())
        response_values = [(item.acknowledged_at - item.created_at).total_seconds() / 60 for item in camp_alerts
                           if item.created_at and item.acknowledged_at]
        rows.append({"Camp": camp.name, "Camp ID": camp.id, "Date": camp.camp_date,
                     "Registrations": len(registrations), "Capacity": camp.capacity,
                     "Capacity %": round(len(registrations) * 100 / camp.capacity, 1),
                     "Completion %": round(completed * 100 / len(registrations), 1) if registrations else 0,
                     "Average waiting minutes": round(sum(waits) / len(waits), 1) if waits else 0,
                     "Emergencies": len(camp_alerts),
                     "Average emergency response minutes": round(sum(response_values) / len(response_values), 1) if response_values else 0,
                     "Status": camp.status.value})
    return pd.DataFrame(rows)


def bed_occupancy(db: Session, camp_id: int | None = None) -> dict[str, int | float]:
    statement = select(Bed)
    if camp_id is not None:
        statement = statement.where(Bed.camp_id == camp_id)
    beds = list(db.scalars(statement).all())
    occupied = sum(item.is_occupied for item in beds)
    return {"total": len(beds), "occupied": occupied, "available": len(beds) - occupied,
            "occupancy_rate": round(occupied * 100 / len(beds), 1) if beds else 0}


def queue_health(db: Session, camp_id: int | None = None) -> dict[str, object]:
    statement = select(Token).where(Token.status.in_((TokenStatus.WAITING, TokenStatus.IN_CONSULTATION)))
    if camp_id is not None:
        statement = statement.where(Token.camp_id == camp_id)
    tokens = list(db.scalars(statement).all())
    doctors = list(db.scalars(select(Doctor).where(Doctor.is_active.is_(True))).all())
    allocated_ids = {item.doctor_id for item in db.scalars(select(DoctorAllocation)).all()
                     if camp_id is None or item.camp_id == camp_id}
    busy_ids = {item.doctor_id for item in tokens if item.doctor_id is not None}
    return {"waiting": sum(item.status == TokenStatus.WAITING for item in tokens),
            "in_consultation": sum(item.status == TokenStatus.IN_CONSULTATION for item in tokens),
            "active_doctors": len(doctors), "allocated_doctors": len(allocated_ids),
            "idle_doctors": [doctor.full_name for doctor in doctors if doctor.id in allocated_ids and doctor.id not in busy_ids]}


def emergency_response_time(db: Session, camp_id: int | None = None) -> float | None:
    statement = select(EmergencyAlert).where(EmergencyAlert.acknowledged_at.is_not(None))
    if camp_id is not None:
        statement = statement.where(EmergencyAlert.camp_id == camp_id)
    alerts = list(db.scalars(statement).all())
    values = [(item.acknowledged_at - item.created_at).total_seconds() / 60 for item in alerts if item.created_at and item.acknowledged_at]
    return round(sum(values) / len(values), 1) if values else None


def registrations_over_time(db: Session, camp_id: int | None = None) -> pd.DataFrame:
    registrations = _registrations(db, camp_id)
    counts = Counter(item.registered_at.date() for item in registrations if item.registered_at)
    return pd.DataFrame([{"Date": item, "Registrations": count} for item, count in sorted(counts.items())])


def live_emergencies(db: Session, camp_id: int | None = None) -> list[EmergencyAlert]:
    statement = (
        select(EmergencyAlert)
        .options(selectinload(EmergencyAlert.camp))
        .where(EmergencyAlert.status != EmergencyStatus.RESOLVED)
        .order_by(EmergencyAlert.created_at.desc())
    )
    if camp_id is not None:
        statement = statement.where(EmergencyAlert.camp_id == camp_id)
    return list(db.scalars(statement).all())


__all__ = ["patient_stats", "doctor_utilization", "resource_consumption", "camp_performance", "bed_occupancy",
           "queue_health", "emergency_response_time", "registrations_over_time", "live_emergencies"]
