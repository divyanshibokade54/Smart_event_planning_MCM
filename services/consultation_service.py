"""Secure consultation and inpatient workflows for doctors."""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from crud.care import create_admission, create_consultation, get_all_beds, update_admission
from database.models import Admission, Doctor, DoctorAllocation, MedicalCamp, Token, TokenStatus
from services.queue_service import call_next, complete_token


def get_doctor_for_user(db: Session, user_id: int | None) -> Doctor | None:
    return db.scalar(select(Doctor).where(Doctor.user_id == user_id, Doctor.is_active.is_(True))) if user_id else None


def get_doctor_camps(db: Session, doctor_id: int) -> list[MedicalCamp]:
    return list(db.scalars(select(MedicalCamp).join(DoctorAllocation, DoctorAllocation.camp_id == MedicalCamp.id)
                           .where(DoctorAllocation.doctor_id == doctor_id).order_by(MedicalCamp.camp_date)).all())


def get_current_token(db: Session, doctor_id: int) -> Token | None:
    return db.scalar(select(Token).where(Token.doctor_id == doctor_id, Token.status == TokenStatus.IN_CONSULTATION))


def _owned_token(db: Session, doctor_id: int, token_id: int) -> Token:
    token = db.get(Token, token_id)
    if token is None:
        raise ValueError("Token not found")
    if token.doctor_id != doctor_id or token.status != TokenStatus.IN_CONSULTATION:
        raise ValueError("This patient is not in your consultation queue")
    return token


def call_next_patient(db: Session, doctor_id: int, camp_id: int) -> Token:
    if db.scalar(select(DoctorAllocation.id).where(DoctorAllocation.doctor_id == doctor_id, DoctorAllocation.camp_id == camp_id)) is None:
        raise ValueError("You are not allocated to this camp")
    return call_next(db, camp_id, doctor_id)


def save_consultation(db: Session, doctor_id: int, token_id: int, diagnosis=None, prescription=None, notes=None):
    token = _owned_token(db, doctor_id, token_id)
    return create_consultation(db, token.registration_id, doctor_id, diagnosis, prescription, notes,
                               token.called_at or datetime.now(), datetime.now())


def complete_current_patient(db: Session, doctor_id: int, token_id: int) -> Token:
    token = _owned_token(db, doctor_id, token_id)
    return complete_token(db, token.id)


def get_free_beds(db: Session, doctor_id: int, token_id: int):
    token = _owned_token(db, doctor_id, token_id)
    return get_all_beds(db, camp_id=token.camp_id, is_occupied=False, limit=500)


def admit_current_patient(db: Session, doctor_id: int, token_id: int, bed_id: int, notes=None) -> Admission:
    token = _owned_token(db, doctor_id, token_id)
    return create_admission(db, token.registration_id, bed_id, notes=notes)


def discharge_current_patient(db: Session, doctor_id: int, token_id: int) -> Admission:
    token = _owned_token(db, doctor_id, token_id)
    admission = token.registration.admission
    if admission is None or admission.discharged_at is not None:
        raise ValueError("This patient has no active admission")
    return update_admission(db, admission.id, discharged_at=datetime.now())


__all__ = ["get_doctor_for_user", "get_doctor_camps", "get_current_token", "call_next_patient", "save_consultation",
           "complete_current_patient", "get_free_beds", "admit_current_patient", "discharge_current_patient"]
