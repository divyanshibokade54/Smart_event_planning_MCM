"""Thin patient-management entry points for Streamlit views."""

from services.patient_service import (
    get_own_notifications,
    get_own_profile,
    get_own_registrations,
    get_own_tokens,
    register_for_camp,
    update_medical_history,
    update_profile,
    update_own_profile,
)
from services.registration_service import *  # noqa: F403

__all__ = [
    "get_own_notifications",
    "get_own_profile",
    "get_own_registrations",
    "get_own_tokens",
    "register_for_camp",
    "update_medical_history",
    "update_profile",
    "update_own_profile",
]
