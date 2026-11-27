"""Emergency-management entry points for application views."""

from services.emergency_service import (
    create_alert,
    get_alert_by_id,
    get_all_alerts,
    update_alert,
    delete_alert,
    create_notification,
    get_notification_by_id,
    get_all_notifications,
    update_notification,
    delete_notification,
)

__all__ = [
    "create_alert",
    "get_alert_by_id",
    "get_all_alerts",
    "update_alert",
    "delete_alert",
    "create_notification",
    "get_notification_by_id",
    "get_all_notifications",
    "update_notification",
    "delete_notification",
]