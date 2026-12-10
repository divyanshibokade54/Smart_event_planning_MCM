"""Thin dashboard entry point for the Streamlit home page."""

from services.dashboard_service import get_dashboard_metrics
from services.analytics_service import (
    bed_occupancy,
    camp_performance,
    doctor_utilization,
    emergency_response_time,
    live_emergencies,
    patient_stats,
    queue_health,
    registrations_over_time,
    resource_consumption,
)

__all__ = ["get_dashboard_metrics", "patient_stats", "doctor_utilization", "resource_consumption",
           "camp_performance", "bed_occupancy", "queue_health", "emergency_response_time",
           "registrations_over_time", "live_emergencies"]
