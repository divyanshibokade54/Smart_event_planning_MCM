"""Doctor allocation and workload rules used by Streamlit modules."""

from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from crud.camps import get_all_camps
from crud.doctors import (
    create_availability,
    create_doctor,
    create_doctor_allocation as _crud_create_doctor_allocation,
    create_specialization,
    delete_doctor,
    delete_specialization,
    get_all_doctors,
    get_all_doctor_allocations,
    get_all_specializations,
    update_doctor,
    update_specialization,
)
from database.models import Doctor, DoctorAllocation, DoctorAvailability, MedicalCamp


def allocate_doctor(db: Session, doctor_id: int, camp_id: int, room_label: str | None = None) -> DoctorAllocation:
    """Allocate only an active doctor whose availability covers the camp."""
    doctor = db.get(Doctor, doctor_id)
    camp = db.get(MedicalCamp, camp_id)
    if doctor is None:
        raise ValueError("Doctor not found")
    if camp is None:
        raise ValueError("Camp not found")
    if not doctor.is_active:
        raise ValueError("Doctor is not active")
    availability = db.scalar(select(DoctorAvailability).where(
        DoctorAvailability.doctor_id == doctor_id,
        DoctorAvailability.available_date == camp.camp_date,
        (DoctorAvailability.start_time <= camp.start_time) if camp.start_time else True,
        (DoctorAvailability.end_time >= camp.end_time) if camp.end_time else True,
    ))
    if availability is None:
        raise ValueError("Doctor is unavailable for this camp date and time")
    for allocation in db.scalars(select(DoctorAllocation).where(DoctorAllocation.doctor_id == doctor_id)).all():
        other = allocation.camp
        if other.camp_date == camp.camp_date and (
            camp.start_time is None or camp.end_time is None or other.start_time is None or other.end_time is None
            or (camp.start_time < other.end_time and other.start_time < camp.end_time)
        ):
            raise ValueError("Doctor is already allocated to an overlapping camp")
    return _crud_create_doctor_allocation(db, doctor_id, camp_id, room_label)


# Keep the existing page/API name while routing it through B6 validation.
create_doctor_allocation = allocate_doctor


def doctor_workload(db: Session, doctor_id: int | None = None) -> list[dict[str, object]]:
    """Return allocation counts and camp details per doctor."""
    statement = select(Doctor).order_by(Doctor.full_name)
    if doctor_id is not None:
        statement = statement.where(Doctor.id == doctor_id)
    rows = []
    for doctor in db.scalars(statement).all():
        allocations = list(db.scalars(select(DoctorAllocation).where(DoctorAllocation.doctor_id == doctor.id)
                                     .order_by(DoctorAllocation.id)).all())
        rows.append({"doctor": doctor, "doctor_id": doctor.id, "doctor_name": doctor.full_name,
                     "camp_count": len(allocations), "camps": [item.camp for item in allocations]})
    return rows

__all__ = [
    "create_availability",
    "create_doctor",
    "create_doctor_allocation",
    "allocate_doctor",
    "doctor_workload",
    "create_specialization",
    "delete_doctor",
    "delete_specialization",
    "get_all_camps",
    "get_all_doctors",
    "get_all_doctor_allocations",
    "get_all_specializations",
    "update_doctor",
    "update_specialization",
]
