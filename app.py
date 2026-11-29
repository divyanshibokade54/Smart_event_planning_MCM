"""Streamlit entry point with login and role-based navigation."""

import streamlit as st

from database.init_db import initialize_database
from database.models import UserRole
from modules.authentication import login_user, register_patient_account
from modules.dashboard import get_dashboard_metrics
from modules.emergency_management import get_unread_notification_count
from utils.db_session import get_session


st.set_page_config(page_title="Medical Camp Management", page_icon="🏥", layout="wide")


initialize_database()


def _set_login_state(user) -> None:
    """Store the small amount of identity data needed by the views."""
    st.session_state.update(
        {
            "logged_in": True,
            "user_id": user.id,
            "username": user.email,
            "full_name": user.full_name,
            "role": user.role.value,
            "patient_id": user.patient_profile.id if user.patient_profile else None,
        }
    )


def _logout() -> None:
    """Clear login state for this browser session."""
    for key in ("logged_in", "user_id", "username", "full_name", "role", "patient_id"):
        st.session_state.pop(key, None)
    st.rerun()


def _render_login() -> None:
    """Render login and patient self-registration forms."""
    st.title("Medical Camp Management")
    st.write("Sign in to continue. Patients can create their own account.")
    login_tab, register_tab = st.tabs(["Login", "Patient self-registration"])

    with login_tab:
        with st.form("login_form"):
            email = st.text_input("Email")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Login")
        if submitted:
            db = get_session()
            try:
                user = login_user(db, email, password)
                if user is None:
                    st.error("Invalid email, password, or inactive account.")
                else:
                    _set_login_state(user)
                    st.success("Login successful.")
                    st.rerun()
            finally:
                db.close()

    with register_tab:
        with st.form("patient_registration_form"):
            full_name = st.text_input("Full name")
            registration_email = st.text_input("Email", key="registration_email")
            phone = st.text_input("Phone")
            registration_password = st.text_input("Password", type="password", key="registration_password")
            register_submitted = st.form_submit_button("Create patient account")
        if register_submitted:
            db = get_session()
            try:
                register_patient_account(db, full_name, registration_email, phone, registration_password)
                st.success("Account created. You can now log in.")
            except ValueError as exc:
                st.error(str(exc))
            finally:
                db.close()


def _home_page() -> None:
    """Show live database metrics for the logged-in user."""
    st.title("Medical Camp Dashboard")
    db = get_session()
    try:
        metrics = get_dashboard_metrics(db)
    finally:
        db.close()
    columns = st.columns(7)
    labels = (
        ("Camps", "total_camps"),
        ("Registrations", "total_patients_registered"),
        ("OPD", "opd_count"),
        ("IPD", "ipd_count"),
        ("Doctors", "total_doctors"),
        ("Low stock", "low_stock_resources"),
        ("Open alerts", "open_emergency_alerts"),
    )
    for column, (label, key) in zip(columns, labels):
        column.metric(label, metrics[key])
    st.info("Use the navigation menu to open the pages allowed for your role.")


def _pages_for_role(role: str):
    """Return only the pages allowed for the current role."""
    dashboard = st.Page(_home_page, title="Dashboard", icon="🏠", default=True)
    if role == UserRole.ADMIN.value:
        return {
            "Administration": [
                dashboard,
                st.Page("views/admin/1_Camps.py", title="Camps", icon="📅"),
                st.Page("views/admin/2_Patient_Registration.py", title="Patient Registration", icon="🧑‍⚕️"),
                st.Page("views/admin/3_Doctors.py", title="Doctors", icon="👨‍⚕️"),
                st.Page("views/admin/4_Resources.py", title="Resources", icon="📦"),
                st.Page("views/admin/5_Users.py", title="User Management", icon="👥"),
                st.Page("views/admin/6_Emergency.py", title="Emergency Coordination", icon="🚨"),
                st.Page("views/admin/6_Settings.py", title="Application Settings", icon="⚙️"),
            ]
        }
    if role == UserRole.COORDINATOR.value:
        return {
            "Coordination": [
                dashboard,
                st.Page("views/admin/1_Camps.py", title="Camps", icon="📅"),
                st.Page("views/admin/4_Resources.py", title="Resources", icon="📦"),
            ]
        }
    if role == UserRole.DOCTOR.value:
        return {
            "Doctor Workspace": [
                dashboard,
                st.Page("views/doctor/1_Queue.py", title="My Queue", icon="🔢"),
                st.Page("views/doctor/2_Consultations.py", title="Consultations", icon="🩺"),
                st.Page("views/doctor/3_Emergency.py", title="Emergency Alerts", icon="🚨"),
            ]
        }
    return {
        "Patient Workspace": [
            dashboard,
            st.Page("views/patient/1_Profile.py", title="My Profile", icon="👤"),
            st.Page("views/patient/2_Camps.py", title="Available Camps", icon="📅"),
            st.Page("views/patient/3_Registrations.py", title="My Token", icon="🧾"),
            st.Page("views/patient/4_Notifications.py", title="Notifications", icon="🔔"),
        ]
    }


if not st.session_state.get("logged_in", False):
    _render_login()
    st.stop()

with st.sidebar:
    st.write(f"Signed in as **{st.session_state.get('full_name', '')}**")
    st.caption(st.session_state.get("role", ""))
    notification_db = get_session()
    try:
        unread_count = get_unread_notification_count(notification_db, st.session_state["user_id"])
    finally:
        notification_db.close()
    st.caption(f"Unread notifications: {unread_count}")
    if st.button("Log out"):
        _logout()

navigation = st.navigation(_pages_for_role(st.session_state["role"]))
navigation.run()
