"""Emergency alerts assigned to the signed-in doctor."""

import streamlit as st
from sqlalchemy import select

from database.models import EmergencyResponseLog, EmergencySeverity, EmergencyStatus
from modules.doctor_management import get_all_doctors
from modules.emergency_management import acknowledge_alert, get_all_alerts, resolve_alert
from utils.auth_guard import require_role
from utils.db_session import get_session


st.set_page_config(page_title="Medical Camp Management", page_icon="🚨", layout="wide")
require_role("DOCTOR")
st.title("🚨 Emergency Alerts")

db = get_session()
try:
    doctor = next(
        (item for item in get_all_doctors(db) if item.user_id == st.session_state.get("user_id")),
        None,
    )
    if doctor is None:
        st.error("No doctor profile is linked to this account.")
        st.stop()

    all_alerts = get_all_alerts(db)
    # Show assigned active alerts
    assigned_alerts = [
        item
        for item in all_alerts
        if item.assigned_doctor_id == doctor.id and item.status != EmergencyStatus.RESOLVED
    ]

    if not assigned_alerts:
        st.success("✅ No active emergency alerts are assigned to you.")
    else:
        st.metric("🔴 Active Assigned Alerts", len(assigned_alerts))
        st.divider()

    for alert in assigned_alerts:
        # Build header with patient details
        patient_info = ""
        if alert.registration and alert.registration.patient:
            p = alert.registration.patient
            token_num = (
                f"Token #{alert.registration.token.token_number}"
                if alert.registration.token
                else "No token"
            )
            patient_info = f" — Patient: **{p.full_name}** ({token_num})"

        header = f"Alert #{alert.id} — **{alert.severity.value}**: {alert.description}{patient_info}"

        if alert.severity == EmergencySeverity.CRITICAL:
            st.error(header)
        elif alert.severity == EmergencySeverity.HIGH:
            st.warning(header)
        elif alert.severity == EmergencySeverity.MEDIUM:
            st.info(header)
        else:
            st.success(header)

        left, right, log_col = st.columns([1, 1, 2])

        if alert.status == EmergencyStatus.OPEN and left.button(
            "✅ Acknowledge", key=f"doctor_ack_{alert.id}"
        ):
            acknowledge_alert(db, alert.id, st.session_state.get("user_id"))
            st.rerun()
        if right.button("🏁 Resolve", key=f"doctor_resolve_{alert.id}"):
            resolve_alert(db, alert.id, st.session_state.get("user_id"))
            st.rerun()

        # Response log timeline
        with log_col.expander("📋 Response Log"):
            logs = list(
                db.scalars(
                    select(EmergencyResponseLog)
                    .where(EmergencyResponseLog.alert_id == alert.id)
                    .order_by(EmergencyResponseLog.timestamp.asc())
                ).all()
            )
            if logs:
                for log in logs:
                    st.caption(
                        f"**{log.action}** by {log.actor or 'SYSTEM'} "
                        f"at {log.timestamp.strftime('%H:%M:%S') if log.timestamp else '—'}"
                    )
                    if log.details:
                        st.text(f"  └ {log.details}")
            else:
                st.caption("No response log entries.")
finally:
    db.close()
