"""Patient-registration service entry points for administrative views."""

from crud.camps import get_all_camps
from crud.patients import (
    create_patient,
    create_registration,
    delete_patient,
    delete_registration,
    get_all_patients,
    get_all_registrations,
    update_patient,
    update_registration,
)

__all__ = [
    "create_patient",
    "create_registration",
    "delete_patient",
    "delete_registration",
    "get_all_camps",
    "get_all_patients",
    "get_all_registrations",
    "update_patient",
    "update_registration",
]
