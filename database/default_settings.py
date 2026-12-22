"""Seed-only defaults for administrator-managed application settings.

These are demonstration defaults, not service fallbacks. Runtime code reads
the values through ``services.settings_service`` so administrators can change
them without editing Python.
"""

import json

from database.models import SettingValueType


DEFAULT_SETTINGS: tuple[tuple[str, str, SettingValueType, str], ...] = (
    ("camp.public_available_statuses", json.dumps(["PLANNED", "ONGOING"]), SettingValueType.JSON, "Camp lifecycle statuses included in public available and upcoming camp answers."),
    ("queue.aging_minutes", "45", SettingValueType.INTEGER, "Minutes before a NORMAL token ages to the next priority."),
    ("queue.no_show_minutes", "10", SettingValueType.INTEGER, "Minutes after calling before a patient is treated as a no-show."),
    ("queue.default_consultation_minutes", "10", SettingValueType.INTEGER, "Fallback consultation duration before enough real consultations exist."),
    ("queue.real_average_min_consultations", "10", SettingValueType.INTEGER, "Completed consultations required before using the real average."),
    ("queue.aging_from_priority", "NORMAL", SettingValueType.STRING, "Priority that can age."),
    ("queue.aging_to_priority", "SENIOR", SettingValueType.STRING, "Priority assigned when aging occurs."),
    ("queue.priority_order", json.dumps(["EMERGENCY", "URGENT", "SENIOR", "NORMAL"]), SettingValueType.JSON, "Highest to lowest queue priority."),
    ("queue.camp_specializations", json.dumps({
        "GENERAL": "General Medicine",
        "EYE": "Ophthalmology",
        "DENTAL": "Dentistry",
        "WOMENS_HEALTH": "Gynecology",
        "PEDIATRIC": "Pediatrics",
        "CARDIAC": "Cardiology",
    }), SettingValueType.JSON, "Camp type to preferred specialization name."),
    ("triage.min_severity", "1", SettingValueType.INTEGER, "Minimum accepted intake severity."),
    ("triage.max_severity", "5", SettingValueType.INTEGER, "Maximum accepted intake severity."),
    ("triage.senior_age", "60", SettingValueType.INTEGER, "Age at which a patient receives senior priority."),
    ("triage.senior_priority", "SENIOR", SettingValueType.STRING, "Priority assigned by age."),
    ("triage.pregnancy_priority", "SENIOR", SettingValueType.STRING, "Priority assigned to a pregnant patient."),
    ("triage.severity_priority_map", json.dumps({"5": "URGENT"}), SettingValueType.JSON, "Severity-to-token-priority rules."),
    ("triage.keyword_rules", json.dumps([
        {"keyword": "chest pain", "priority": "URGENT", "description": "Possible cardiac emergency"},
        {"keyword": "breathing difficulty", "priority": "URGENT", "description": "Possible respiratory emergency"},
        {"keyword": "unconscious", "priority": "EMERGENCY", "description": "Loss of consciousness"},
        {"keyword": "severe bleeding", "priority": "EMERGENCY", "description": "Severe bleeding reported"},
        {"keyword": "stroke", "priority": "EMERGENCY", "description": "Possible stroke symptoms"},
    ]), SettingValueType.JSON, "Keyword rules used by intake auto-triage."),
    ("triage.alert_severity_by_priority", json.dumps({"URGENT": "HIGH", "EMERGENCY": "CRITICAL"}), SettingValueType.JSON, "Emergency severity raised by urgent token priorities."),
    ("triage.alert_trigger_priorities", json.dumps(["URGENT", "EMERGENCY"]), SettingValueType.JSON, "Token priorities that automatically raise emergency alerts."),
    ("emergency.match_specializations", json.dumps(["General Medicine", "Emergency Medicine"]), SettingValueType.JSON, "Specializations preferred for emergency allocation."),
    ("emergency.queue_priority_by_severity", json.dumps({"LOW": "NORMAL", "MEDIUM": "URGENT", "HIGH": "URGENT", "CRITICAL": "EMERGENCY"}), SettingValueType.JSON, "Queue priority applied to a patient's emergency token."),
    ("emergency.auto_triage_message", "Automatic triage alert for token {token_number}: {description}", SettingValueType.STRING, "Message template for alerts raised from registration triage."),
    ("notifications.critical_staff_enabled", "true", SettingValueType.BOOLEAN, "Notify all linked camp staff for critical alerts."),
    ("notifications.email_mode", "IN_APP", SettingValueType.STRING, "Notification mode used until email delivery is implemented."),
    ("notifications.in_app_template", "Emergency alert {alert_id}: {severity} at {camp}. {description}", SettingValueType.STRING, "In-app emergency notification template."),
    ("notifications.email_template", "Emergency alert {alert_id}: {severity} at {camp}", SettingValueType.STRING, "Future email notification template."),
    ("resources.expiry_warning_days", "30", SettingValueType.INTEGER, "Days before expiry when a resource should be highlighted."),
    ("resources.default_reorder_level", "2", SettingValueType.INTEGER, "Default reorder level for new resources."),
)
