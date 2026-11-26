"""Doctor service entry points used by Streamlit modules."""

from crud.camps import get_all_camps
from crud.doctors import (
    create_availability,
    create_doctor,
    create_doctor_allocation,
    create_specialization,
    delete_doctor,
    delete_specialization,
    get_all_doctors,
    get_all_doctor_allocations,
    get_all_specializations,
    update_doctor,
    update_specialization,
)

__all__ = [
    "create_availability",
    "create_doctor",
    "create_doctor_allocation",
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
