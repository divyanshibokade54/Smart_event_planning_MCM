"""Resource service entry points used by Streamlit modules."""

from crud.camps import get_all_camps
from crud.resources import (
    create_resource,
    create_resource_allocation,
    delete_resource,
    get_all_resource_allocations,
    get_all_resources,
    update_resource,
)

__all__ = [
    "create_resource",
    "create_resource_allocation",
    "delete_resource",
    "get_all_camps",
    "get_all_resource_allocations",
    "get_all_resources",
    "update_resource",
]
