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

__all__ = [
    "create_camp",
    "create_location",
    "delete_camp",
    "delete_location",
    "get_all_camps",
    "get_all_locations",
    "update_camp",
    "update_location",
]
