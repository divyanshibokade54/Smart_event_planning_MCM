"""Camp service entry points used by Streamlit modules."""

from crud.camps import (
    create_camp,
    create_location,
    delete_camp,
    delete_location,
    get_all_camps,
    get_all_locations,
    update_camp,
    update_location,
)
from services.camp_distribution_service import (
    cancellation_alternatives,
    cancellation_email,
    camp_load,
    camp_loads,
    suggest_camps,
)

__all__ = [
    "create_camp",
    "create_location",
    "delete_camp",
    "delete_location",
    "get_all_camps",
    "get_all_locations",
    "update_camp",
    "update_location",
    "suggest_camps",
    "camp_load",
    "camp_loads",
    "cancellation_alternatives",
    "cancellation_email",
]
