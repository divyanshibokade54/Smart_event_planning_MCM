"""Read-only dashboard metrics assembled from CRUD operations."""

from sqlalchemy.orm import Session

from crud.camps import get_all_camps
from crud.doctors import get_all_doctors
from crud.emergency import get_all_alerts
from crud.patients import get_all_registrations
from crud.resources import get_all_resources
from database.models import EmergencyStatus, PatientType


def get_dashboard_metrics(db: Session) -> dict[str, int]:
    """Return the live counts shown on the Streamlit home page."""
    camps = get_all_camps(db, limit=100000)
    registrations = get_all_registrations(db, limit=100000)
    doctors = get_all_doctors(db, is_active=True, limit=100000)
    resources = get_all_resources(db, limit=100000)
    alerts = get_all_alerts(db, status=EmergencyStatus.OPEN, limit=100000)
    return {
        "total_camps": len(camps),
        "total_patients_registered": len(registrations),
        "opd_count": sum(item.patient_type == PatientType.OUTPATIENT for item in registrations),
        "ipd_count": sum(item.patient_type == PatientType.INPATIENT for item in registrations),
        "total_doctors": len(doctors),
        "low_stock_resources": sum(item.quantity_available < item.reorder_level for item in resources),
        "open_emergency_alerts": len(alerts),
    }
