"""Emergency response orchestration and notification services."""

from datetime import datetime

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from crud.emergency import (
    create_alert,
    create_notification,
    delete_alert,
    delete_notification,
    get_alert_by_id,
    get_all_alerts,
    get_all_notifications,
    get_notification_by_id,
    update_alert,
    update_notification,
)
from database.models import (
    AlertNotification,
    Doctor,
    DoctorAllocation,
    EmergencyAlert,
    EmergencyResponseLog,
    EmergencySeverity,
    EmergencyStatus,
    MedicalCamp,
    PatientRegistration,
    Staff,
    StaffAllocation,
    Token,
    TokenPriority,
    TokenStatus,
    User,
    UserRole,
)
from services.settings_service import get_setting


def _now() -> datetime:
    return datetime.now()


def _severity(value: EmergencySeverity | str) -> EmergencySeverity:
    return value if isinstance(value, EmergencySeverity) else EmergencySeverity(str(value).upper())


def _actor_label(db: Session, actor: int | str | None) -> str:
    if actor is None:
        return "SYSTEM"
    if isinstance(actor, int):
        user = db.get(User, actor)
        return user.full_name if user else str(actor)
    return str(actor)


def _active_allocated_doctors(db: Session, camp_id: int) -> list[Doctor]:
    statement = (
        select(Doctor)
        .join(DoctorAllocation, DoctorAllocation.doctor_id == Doctor.id)
        .outerjoin(User, User.id == Doctor.user_id)
        .where(
            DoctorAllocation.camp_id == camp_id,
            Doctor.is_active.is_(True),
            or_(Doctor.user_id.is_(None), User.is_active.is_(True)),
        )
        .order_by(Doctor.id)
    )
    return list(db.scalars(statement).all())


def _doctor_is_free(db: Session, doctor_id: int, camp_id: int) -> bool:
    return db.scalar(
        select(Token.id).where(
            Token.doctor_id == doctor_id,
            Token.camp_id == camp_id,
            Token.status == TokenStatus.IN_CONSULTATION,
        )
    ) is None


def _doctor_queue_length(db: Session, doctor_id: int, camp_id: int) -> int:
    return int(
        db.scalar(
            select(func.count(Token.id)).where(
                Token.doctor_id == doctor_id,
                Token.camp_id == camp_id,
                Token.status.in_((TokenStatus.WAITING, TokenStatus.IN_CONSULTATION)),
            )
        )
        or 0
    )


def _doctor_matches_emergency(db: Session, doctor: Doctor, camp_id: int) -> bool:
    configured = {str(item).strip().lower() for item in get_setting(db, "emergency.match_specializations")}
    camp = db.get(MedicalCamp, camp_id)
    camp_mapping = get_setting(db, "queue.camp_specializations")
    if camp is not None:
        camp_specialization = camp_mapping.get(camp.camp_type.value)
        if isinstance(camp_specialization, str):
            configured.add(camp_specialization.strip().lower())
        elif camp_specialization:
            configured.update(str(item).strip().lower() for item in camp_specialization)
    return bool(doctor.specialization and doctor.specialization.name.strip().lower() in configured)


def _choose_doctor(db: Session, camp_id: int) -> tuple[Doctor | None, str]:
    doctors = _active_allocated_doctors(db, camp_id)
    free = [doctor for doctor in doctors if _doctor_is_free(db, doctor.id, camp_id)]
    matching_free = [doctor for doctor in free if _doctor_matches_emergency(db, doctor, camp_id)]
    if matching_free:
        return min(matching_free, key=lambda doctor: (_doctor_queue_length(db, doctor.id, camp_id), doctor.id)), "MATCHING_FREE"
    if free:
        return min(free, key=lambda doctor: (_doctor_queue_length(db, doctor.id, camp_id), doctor.id)), "FREE"
    if doctors:
        return min(doctors, key=lambda doctor: (_doctor_queue_length(db, doctor.id, camp_id), doctor.id)), "PAUSE_NORMAL_QUEUE"
    return None, "NO_DOCTOR_AVAILABLE"


def _add_log(db: Session, alert_id: int, action: str, actor: int | str | None, details: str | None = None) -> EmergencyResponseLog:
    log = EmergencyResponseLog(
        alert_id=alert_id,
        action=action,
        actor=_actor_label(db, actor),
        timestamp=_now(),
        details=details,
    )
    db.add(log)
    db.flush()
    return log


def _camp_staff_user_ids(db: Session, camp_id: int) -> set[int]:
    doctor_user_ids = set(
        db.scalars(
            select(Doctor.user_id)
            .join(DoctorAllocation, DoctorAllocation.doctor_id == Doctor.id)
            .where(DoctorAllocation.camp_id == camp_id, Doctor.user_id.is_not(None))
        ).all()
    )
    staff_user_ids = set(
        db.scalars(
            select(Staff.user_id)
            .join(StaffAllocation, StaffAllocation.staff_id == Staff.id)
            .where(StaffAllocation.camp_id == camp_id, Staff.user_id.is_not(None))
        ).all()
    )
    return {int(user_id) for user_id in doctor_user_ids | staff_user_ids if user_id is not None}


def _add_notification(db: Session, alert: EmergencyAlert, recipient_user_id: int, message: str) -> AlertNotification | None:
    recipient = db.get(User, recipient_user_id)
    if recipient is None or not recipient.is_active:
        return None
    existing = db.scalar(
        select(AlertNotification).where(
            AlertNotification.alert_id == alert.id,
            AlertNotification.recipient_user_id == recipient_user_id,
        )
    )
    if existing is not None:
        return existing
    notification = AlertNotification(alert_id=alert.id, recipient_user_id=recipient_user_id, is_read=False)
    db.add(notification)
    db.flush()
    send_notification(get_setting(db, "notifications.email_mode"), message)
    return notification


def send_notification(channel: str, message: str) -> None:
    """B5 delivery stub; B4 persists in-app rows and leaves delivery pluggable."""
    del channel, message


def _raise_alert(
    db: Session,
    camp_id: int,
    severity: EmergencySeverity | str,
    description: str,
    raised_by: int | None,
    registration_id: int | None = None,
) -> EmergencyAlert:
    camp = db.get(MedicalCamp, camp_id)
    if camp is None:
        raise ValueError("Camp not found")
    if raised_by is not None and db.get(User, raised_by) is None:
        raise ValueError("Raising user not found")
    registration = db.get(PatientRegistration, registration_id) if registration_id is not None else None
    if registration_id is not None and (registration is None or registration.camp_id != camp_id):
        raise ValueError("Registration must belong to the alert camp")
    alert = EmergencyAlert(
        camp_id=camp_id,
        registration_id=registration_id,
        description=description,
        severity=_severity(severity),
        raised_by=raised_by,
        status=EmergencyStatus.OPEN,
        created_at=_now(),
    )
    db.add(alert)
    db.flush()
    _add_log(db, alert.id, "ALERT_RAISED", raised_by, description)

    token = registration.token if registration is not None else None
    queue_priority_name = get_setting(db, "emergency.queue_priority_by_severity").get(alert.severity.value)
    if token is not None and queue_priority_name:
        token.priority = TokenPriority(queue_priority_name)
        if token.status == TokenStatus.WAITING:
            token.expected_call_time = _now()
        db.flush()
        _add_log(db, alert.id, "TOKEN_MOVED_TO_TOP", raised_by, f"Token {token.token_number} priority set to {queue_priority_name}")

    doctor, allocation_action = _choose_doctor(db, camp_id)
    if doctor is not None:
        alert.assigned_doctor_id = doctor.id
        if token is not None:
            token.doctor_id = doctor.id
        _add_log(db, alert.id, "DOCTOR_ASSIGNED", raised_by, f"{doctor.full_name}; strategy={allocation_action}")
        if allocation_action == "PAUSE_NORMAL_QUEUE":
            _add_log(db, alert.id, "NORMAL_QUEUE_PAUSED", raised_by, "Assigned doctor has an active normal queue.")
    else:
        _add_log(db, alert.id, "NO DOCTOR AVAILABLE", raised_by, "Escalated to administrators and coordinators.")

    message = get_setting(db, "notifications.in_app_template").format(
        alert_id=alert.id,
        severity=alert.severity.value,
        camp=camp.name,
        description=description,
    )
    recipient_ids: set[int] = set(
        db.scalars(
            select(User.id).where(User.is_active.is_(True), User.role.in_((UserRole.ADMIN, UserRole.COORDINATOR)))
        ).all()
    )
    if doctor is not None and doctor.user_id is not None:
        recipient_ids.add(doctor.user_id)
    if doctor is None:
        recipient_ids.update(
            db.scalars(
                select(User.id).where(User.is_active.is_(True), User.role.in_((UserRole.ADMIN, UserRole.COORDINATOR)))
            ).all()
        )
    if alert.severity == EmergencySeverity.CRITICAL and get_setting(db, "notifications.critical_staff_enabled"):
        recipient_ids.update(_camp_staff_user_ids(db, camp_id))
    for recipient_id in recipient_ids:
        _add_notification(db, alert, int(recipient_id), message)
    return alert


def raise_alert(
    db: Session,
    camp_id: int,
    severity: EmergencySeverity | str,
    description: str,
    raised_by: int | None,
    registration_id: int | None = None,
    *,
    commit: bool = True,
) -> EmergencyAlert:
    """Create and coordinate an alert as one transaction."""
    try:
        alert = _raise_alert(db, camp_id, severity, description, raised_by, registration_id)
        if commit:
            db.commit()
            db.refresh(alert)
        return alert
    except (IntegrityError, ValueError):
        if commit:
            db.rollback()
        raise


def acknowledge_alert(db: Session, alert_id: int, actor: int | str | None = None) -> EmergencyAlert:
    alert = db.get(EmergencyAlert, alert_id)
    if alert is None:
        raise ValueError("Emergency alert not found")
    if alert.status == EmergencyStatus.OPEN:
        alert.status = EmergencyStatus.ACKNOWLEDGED
        alert.acknowledged_at = _now()
        _add_log(db, alert.id, "ACKNOWLEDGED", actor)
    db.commit()
    db.refresh(alert)
    return alert


def resolve_alert(db: Session, alert_id: int, actor: int | str | None = None) -> EmergencyAlert:
    alert = db.get(EmergencyAlert, alert_id)
    if alert is None:
        raise ValueError("Emergency alert not found")
    if alert.status != EmergencyStatus.RESOLVED:
        alert.status = EmergencyStatus.RESOLVED
        if alert.acknowledged_at is None:
            alert.acknowledged_at = _now()
        alert.resolved_at = _now()
        _add_log(db, alert.id, "RESOLVED", actor)
    db.commit()
    db.refresh(alert)
    return alert


def get_response_time_metric(db: Session, alert_id: int | None = None) -> dict[str, float | int | None]:
    statement = select(EmergencyAlert).where(EmergencyAlert.acknowledged_at.is_not(None))
    if alert_id is not None:
        statement = statement.where(EmergencyAlert.id == alert_id)
    alerts = list(db.scalars(statement).all())
    acknowledgement_times = [
        (alert.acknowledged_at - alert.created_at).total_seconds() / 60
        for alert in alerts
        if alert.created_at and alert.acknowledged_at
    ]
    resolution_times = [
        (alert.resolved_at - alert.created_at).total_seconds() / 60
        for alert in alerts
        if alert.created_at and alert.resolved_at
    ]
    return {
        "alert_id": alert_id,
        "alerts_acknowledged": len(acknowledgement_times),
        "average_acknowledgement_minutes": round(sum(acknowledgement_times) / len(acknowledgement_times), 2) if acknowledgement_times else None,
        "average_resolution_minutes": round(sum(resolution_times) / len(resolution_times), 2) if resolution_times else None,
    }


response_time_metric = get_response_time_metric


def get_unread_notification_count(db: Session, recipient_user_id: int) -> int:
    return int(
        db.scalar(
            select(func.count(AlertNotification.id)).where(
                AlertNotification.recipient_user_id == recipient_user_id,
                AlertNotification.is_read.is_(False),
            )
        )
        or 0
    )


def mark_notification_read(db: Session, notification_id: int, recipient_user_id: int) -> AlertNotification:
    notification = db.get(AlertNotification, notification_id)
    if notification is None or notification.recipient_user_id != recipient_user_id:
        raise ValueError("Notification not found")
    notification.is_read = True
    db.commit()
    db.refresh(notification)
    return notification


__all__ = [
    "acknowledge_alert",
    "create_alert",
    "create_notification",
    "delete_alert",
    "delete_notification",
    "get_alert_by_id",
    "get_all_alerts",
    "get_all_notifications",
    "get_notification_by_id",
    "get_response_time_metric",
    "get_unread_notification_count",
    "mark_notification_read",
    "raise_alert",
    "resolve_alert",
    "response_time_metric",
    "send_notification",
    "update_alert",
    "update_notification",
]
