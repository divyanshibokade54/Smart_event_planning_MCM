"""Resource allocation and staffing rules used by Streamlit modules."""

from datetime import date, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from crud.camps import get_all_camps
from crud.resources import (
    create_resource,
    create_resource_allocation as _crud_create_resource_allocation,
    create_staff_allocation as _crud_create_staff_allocation,
    delete_resource,
    get_all_resource_allocations,
    get_all_resources,
    update_resource,
)
from database.models import CampStatus, MedicalCamp, Resource, ResourceAllocation, ResourceCategory, Staff, StaffAllocation

# B6 planning rules: quantity needed per registered/expected patient.
# Administrators can replace these values without changing allocation logic.
RESOURCE_RULES: dict[ResourceCategory, float] = {
    ResourceCategory.MEDICINE: 1.0,
    ResourceCategory.EQUIPMENT: 0.10,
    ResourceCategory.LOGISTICS: 0.25,
    ResourceCategory.STAFF: 0.0,
}


def allocate_resource(db: Session, camp_id: int, resource_id: int, quantity: int, notes: str | None = None) -> ResourceAllocation:
    """Atomically reserve stock and create an allocation."""
    if quantity <= 0:
        raise ValueError("Allocation quantity must be greater than zero")
    if db.get(MedicalCamp, camp_id) is None:
        raise ValueError("Camp not found")
    if db.get(Resource, resource_id) is None:
        raise ValueError("Resource not found")
    try:
        changed = db.execute(update(Resource).where(Resource.id == resource_id, Resource.quantity_available >= quantity)
                             .values(quantity_available=Resource.quantity_available - quantity)).rowcount
        if changed != 1:
            raise ValueError("Resource quantity_available cannot go below zero")
        allocation = ResourceAllocation(camp_id=camp_id, resource_id=resource_id, quantity=quantity, notes=notes)
        db.add(allocation)
        db.commit()
        db.refresh(allocation)
        trigger_low_stock_alert(db, allocation.resource)
        return allocation
    except Exception:
        db.rollback()
        raise


# Keep the existing page/API name while routing it through B6 validation.
create_resource_allocation = allocate_resource


def trigger_low_stock_alert(db: Session, resource: Resource) -> bool:
    """Trigger the existing B5 notification hook when stock reaches its threshold."""
    if resource.quantity_available > resource.reorder_level:
        return False
    from services.emergency_service import send_notification
    send_notification("email", f"Low stock alert: {resource.name} has {resource.quantity_available} {resource.unit} remaining.")
    return True


def return_resource(db: Session, allocation_id: int, quantity: int | None = None) -> ResourceAllocation | None:
    """Return all or part of an allocation to stock."""
    allocation = db.get(ResourceAllocation, allocation_id)
    if allocation is None:
        raise ValueError("Resource allocation not found")
    returned = allocation.quantity if quantity is None else quantity
    if returned <= 0 or returned > allocation.quantity:
        raise ValueError("Returned quantity is invalid")
    resource = db.get(Resource, allocation.resource_id)
    resource.quantity_available += returned
    if returned == allocation.quantity:
        db.delete(allocation)
        result = None
    else:
        allocation.quantity -= returned
        result = allocation
    db.commit()
    if result is not None:
        db.refresh(result)
    return result


def get_low_stock(db: Session) -> list[Resource]:
    return list(db.scalars(select(Resource).where(Resource.quantity_available <= Resource.reorder_level).order_by(Resource.name)).all())


def get_expiry_warnings(db: Session, as_of: date | None = None, within_days: int = 30) -> list[Resource]:
    today = as_of or date.today()
    cutoff = today + timedelta(days=within_days)
    return list(db.scalars(select(Resource).where(Resource.expiry_date.is_not(None), Resource.expiry_date <= cutoff)
                          .order_by(Resource.expiry_date, Resource.name)).all())


def suggest_resources(db: Session, camp_id: int, expected_patients: int | None = None) -> list[dict[str, object]]:
    """Suggest quantities based on camp capacity and the configurable rules."""
    camp = db.get(MedicalCamp, camp_id)
    if camp is None:
        raise ValueError("Camp not found")
    patients = camp.capacity if expected_patients is None else expected_patients
    if patients < 0:
        raise ValueError("expected_patients cannot be negative")
    return [{"resource": resource, "suggested_quantity": int(patients * RESOURCE_RULES.get(resource.category, 0))}
            for resource in db.scalars(select(Resource).order_by(Resource.category, Resource.name)).all()
            if RESOURCE_RULES.get(resource.category, 0) > 0]


def _overlap(first: MedicalCamp, second: MedicalCamp) -> bool:
    if first.camp_date != second.camp_date:
        return False
    if first.start_time is None or first.end_time is None or second.start_time is None or second.end_time is None:
        return True
    return first.start_time < second.end_time and second.start_time < first.end_time


def allocate_staff(db: Session, staff_id: int, camp_id: int, duty_role: str) -> StaffAllocation:
    staff = db.get(Staff, staff_id)
    camp = db.get(MedicalCamp, camp_id)
    if staff is None:
        raise ValueError("Staff member not found")
    if camp is None:
        raise ValueError("Camp not found")
    if not staff.is_available:
        raise ValueError("Staff member is not available")
    for allocation in db.scalars(select(StaffAllocation).where(StaffAllocation.staff_id == staff_id)).all():
        if _overlap(camp, allocation.camp):
            raise ValueError("Staff member is already booked for an overlapping camp")
    return _crud_create_staff_allocation(db, staff_id, camp_id, duty_role)

__all__ = [
    "create_resource",
    "create_resource_allocation",
    "allocate_resource",
    "return_resource",
    "get_low_stock",
    "get_expiry_warnings",
    "suggest_resources",
    "allocate_staff",
    "trigger_low_stock_alert",
    "RESOURCE_RULES",
    "delete_resource",
    "get_all_camps",
    "get_all_resource_allocations",
    "get_all_resources",
    "update_resource",
]
