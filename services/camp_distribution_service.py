"""Camp discovery, capacity, and cancellation-support rules for B6."""

from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from database.models import CampStatus, CampType, Location, MedicalCamp, PatientRegistration, RegistrationStatus


def _value(value: object) -> str:
    return getattr(value, "value", value).__str__().upper()


def camp_load(db: Session, camp_id: int) -> dict[str, int]:
    """Return the admin-facing registration/capacity view for one camp."""
    camp = db.get(MedicalCamp, camp_id)
    if camp is None:
        raise ValueError("Camp not found")
    registrations = int(db.scalar(select(func.count(PatientRegistration.id)).where(
        PatientRegistration.camp_id == camp_id,
        PatientRegistration.status != RegistrationStatus.CANCELLED,
    )) or 0)
    return {"camp_id": camp.id, "registrations": registrations, "capacity": camp.capacity,
            "remaining_capacity": max(camp.capacity - registrations, 0)}


def camp_loads(db: Session, camps: list[MedicalCamp] | None = None) -> list[dict[str, int]]:
    """Return registration load for each camp, suitable for an admin table."""
    return [camp_load(db, camp.id) for camp in (camps if camps is not None else db.scalars(select(MedicalCamp)).all())]


def suggest_camps(db: Session, city: str | None, needed_type: CampType | str | None, date: date) -> list[MedicalCamp]:
    """Rank accepting camps by city/type fit, capacity, and date proximity."""
    if not isinstance(date, __import__("datetime").date):
        raise TypeError("date must be a datetime.date")
    requested_city = (city or "").strip().casefold()
    requested_type = _value(needed_type) if needed_type is not None else None
    camps = list(db.scalars(select(MedicalCamp).join(Location, isouter=True)).all())
    ranked: list[tuple[tuple[int, int, int, int, int], MedicalCamp]] = []
    for camp in camps:
        if camp.status in {CampStatus.CANCELLED, CampStatus.COMPLETED} or camp.camp_date < date:
            continue
        load = camp_load(db, camp.id)
        if load["remaining_capacity"] <= 0:
            continue
        camp_city = (camp.target_city or (camp.location.city if camp.location else "") or "").casefold()
        city_match = int(bool(requested_city and camp_city == requested_city))
        type_match = int(requested_type is not None and _value(camp.camp_type) == requested_type)
        days_away = abs((camp.camp_date - date).days)
        # More room is preferable; date proximity breaks ties after the fit scores.
        key = (city_match, type_match, load["remaining_capacity"], -days_away, -camp.id)
        ranked.append((key, camp))
    ranked.sort(key=lambda item: item[0], reverse=True)
    return [camp for _, camp in ranked]


def cancellation_alternatives(db: Session, camp: MedicalCamp, limit: int = 3) -> list[MedicalCamp]:
    """Find alternatives for a cancelled/full camp."""
    return suggest_camps(db, camp.target_city or (camp.location.city if camp.location else None), camp.camp_type, camp.camp_date)[:limit]


def cancellation_email(db: Session, camp_id: int) -> str:
    """Build the B5 cancellation message, including replacement camps."""
    camp = db.get(MedicalCamp, camp_id)
    if camp is None:
        raise ValueError("Camp not found")
    alternatives = cancellation_alternatives(db, camp)
    options = "; ".join(f"{item.name} ({item.camp_date:%d %b %Y})" for item in alternatives)
    suffix = f" Suggested alternatives: {options}." if options else " No suitable alternative is currently available."
    return f"Camp '{camp.name}' on {camp.camp_date:%d %b %Y} is unavailable.{suffix}"


__all__ = ["camp_load", "camp_loads", "suggest_camps", "cancellation_alternatives", "cancellation_email"]
