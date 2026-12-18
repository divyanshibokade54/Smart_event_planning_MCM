"""Live emergency coordination panel for administrators."""

import pandas as pd
import streamlit as st

from database.models import EmergencyResponseLog, EmergencySeverity, EmergencyStatus
from modules.emergency_management import (
    acknowledge_alert,
    get_all_alerts,
    get_response_time_metric,
    raise_alert,
    resolve_alert,
)
from utils.auth_guard import require_role
from utils.db_session import get_session


st.set_page_config(page_title="Medical Camp Management", page_icon="MC", layout="wide")

st.markdown(
    """
    <style>
    .stApp {
        background-color: #f3f8fd;
    }

    .block-container {
        max-width: 100%;
        padding: 2rem 4% 3rem 4%;
    }

    .emergency-header {
        background: linear-gradient(120deg, #16365c, #1976c9);
        padding: 28px 32px;
        border-radius: 16px;
        margin-bottom: 25px;
        box-shadow: 0 5px 16px rgba(22,54,92,0.12);
    }

    .emergency-header h1 {
        color: white;
        font-size: 30px;
        margin: 0;
    }

    .emergency-header p {
        color: #e4f1ff;
        font-size: 15px;
        margin: 8px 0 0 0;
    }

    h2, h3, h4 {
        color: #16365c;
    }

    div[data-testid="stMetric"] {
        background: white;
        border: 1px solid #dceafa;
        border-radius: 12px;
        padding: 16px;
        box-shadow: 0 2px 8px rgba(22,54,92,0.05);
    }

    div[data-testid="stExpander"] {
        background: white;
        border: 1px solid #dceafa;
        border-radius: 12px;
        margin-bottom: 12px;
    }

    div[data-testid="stForm"] {
        background: white;
        border: 1px solid #dceafa;
        border-radius: 12px;
        padding: 20px;
    }

    div.stButton > button,
    div[data-testid="stFormSubmitButton"] > button {
        background-color: #1976c9;
        color: white;
        border: none;
        border-radius: 8px;
        font-weight: 600;
    }

    div.stButton > button:hover,
    div[data-testid="stFormSubmitButton"] > button:hover {
        background-color: #125b9c;
        color: white;
    }

    div[data-testid="stDataFrame"] {
        border: 1px solid #dceafa;
        border-radius: 10px;
        overflow: hidden;
    }

    div[data-testid="stAlert"] {
        border-radius: 10px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

require_role("ADMIN")
st.markdown(
    """
    <div class="emergency-header">
        <h1> Emergency Coordination Center</h1>
        <p>
            Monitor emergency incidents, manage alert severity,
            coordinate medical responses and track resolution progress.
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)

db = get_session()
try:
    # ── Emergency Dashboard Overview ───────────────────────────────────
    st.markdown("###  Emergency Overview")
    alerts = get_all_alerts(db)
    active_alerts = [a for a in alerts if a.status != EmergencyStatus.RESOLVED]
    metric = get_response_time_metric(db)

    m1, m2, m3, m4 = st.columns(4)
    m1.metric(" Active Emergencies", len(active_alerts))
    m2.metric(" Total Alerts", len(alerts))
    m3.metric("⏱ Avg Acknowledge", f"{metric['average_acknowledgement_minutes'] or '—'} min")
    m4.metric(" Avg Resolution", f"{metric['average_resolution_minutes'] or '—'} min")

    st.divider()

    # ── Manual raise-alert form ──────────────────────────────────────────
    st.markdown("###  Emergency Management")

    with st.expander(" Raise New Emergency Alert", expanded=False):
        from modules.camp_management import get_all_camps

        camps = get_all_camps(db)
        if not camps:
            st.warning("No camps available.")
        else:
            with st.form("raise_alert_form"):
                selected_camp = st.selectbox(
                    "Camp", camps, format_func=lambda c: f"{c.name} (ID {c.id})"
                )
                severity = st.selectbox("Severity", [s.value for s in EmergencySeverity])
                description = st.text_area("Description")
                submitted = st.form_submit_button(" Raise Alert")
            if submitted:
                if not description.strip():
                    st.error("Please enter a description.")
                else:
                    try:
                        raise_alert(
                            db,
                            selected_camp.id,
                            severity,
                            description,
                            st.session_state.get("user_id"),
                        )
                        st.success("Emergency alert raised successfully.")
                        st.rerun()
                    except ValueError as exc:
                        st.error(str(exc))

    # ── Severity color helpers ───────────────────────────────────────────
    _SEVERITY_COLOR = {
        EmergencySeverity.CRITICAL: "#dc3545",
        EmergencySeverity.HIGH: "#fd7e14",
        EmergencySeverity.MEDIUM: "#ffc107",
        EmergencySeverity.LOW: "#17a2b8",
    }

    # ── Alert table ──────────────────────────────────────────────────────
    if alerts:
        rows = []
        for item in alerts:
            patient_name = "—"
            if item.registration and item.registration.patient:
                patient_name = item.registration.patient.full_name
            rows.append(
                {
                    "ID": item.id,
                    "Camp": item.camp.name,
                    "Severity": item.severity.value,
                    "Status": item.status.value,
                    "Patient": patient_name,
                    "Assigned Doctor": (
                        item.assigned_doctor.full_name if item.assigned_doctor else "Not assigned"
                    ),
                    "Created": item.created_at,
                    "Resolved": (
                        item.resolved_at.strftime("%Y-%m-%d %H:%M")
                        if item.resolved_at
                        else "-"
                    ),
                }
            )
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    else:
        st.info("No emergency alerts recorded yet.")

    # ── Per-alert cards with actions and log timeline ─────────────────────
    for alert in alerts:
        severity_color = _SEVERITY_COLOR.get(alert.severity, "#6c757d")
        patient_info = ""
        if alert.registration and alert.registration.patient:
            p = alert.registration.patient
            patient_info = f" — Patient: **{p.full_name}** (Token #{alert.registration.token.token_number if alert.registration.token else '—'})"

        header = f"Alert #{alert.id} — **{alert.severity.value}**: {alert.description}{patient_info}"

        if alert.severity == EmergencySeverity.CRITICAL:
            st.error(header)
        elif alert.severity == EmergencySeverity.HIGH:
            st.warning(header)
        elif alert.severity == EmergencySeverity.MEDIUM:
            st.info(header)
        else:
            st.success(header)

        col_ack, col_resolve, col_log = st.columns([1, 1, 2])

        if alert.status != EmergencyStatus.RESOLVED:
            if alert.status == EmergencyStatus.OPEN and col_ack.button(
                " Acknowledge", key=f"admin_ack_{alert.id}"
            ):
                acknowledge_alert(db, alert.id, st.session_state.get("user_id"))
                st.rerun()
            if col_resolve.button(" Resolve", key=f"admin_resolve_{alert.id}"):
                resolve_alert(db, alert.id, st.session_state.get("user_id"))
                st.rerun()

        # Response log timeline
        with col_log.expander(" Response Log"):
            from sqlalchemy import select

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
