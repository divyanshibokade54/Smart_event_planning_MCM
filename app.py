"""Medical Camp Management System - Main Streamlit Application."""

from urllib.parse import urlparse
from pathlib import Path
import runpy

import pandas as pd
import streamlit as st

from chatbot.chatbot_service import clear_chat_history
from chatbot.chat_widget import render_chat_widget
from database.init_db import initialize_database
from database.models import UserRole
from home import render_public_home
from modules.authentication import login_user, register_patient_account
from modules.dashboard import get_dashboard_metrics
from modules.emergency_management import get_unread_notification_count
from utils.auth_navigation import resolve_auth_page
from utils.db_session import get_session


# ==========================================================
# PAGE CONFIGURATION
# ==========================================================

st.set_page_config(
    page_title="Medical Camp Management",
    layout="wide",
    initial_sidebar_state="expanded",
)


# ==========================================================
# CUSTOM CSS
# ==========================================================

st.markdown(
    """
    <style>

    /* Main background */

    .stApp {
        background-color: #f4f7fb;
    }

    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 2rem;
    }

    /* Headings */

    h1, h2, h3 {
        color: #16365c;
    }

    /* Dashboard header */

    .dashboard-header {
        background: linear-gradient(120deg, #123d70, #1976c9);
        padding: 30px;
        border-radius: 16px;
        color: white;
        margin-bottom: 25px;
        box-shadow: 0 5px 18px rgba(20, 70, 120, 0.15);
    }

    .dashboard-header h1 {
        color: white;
        font-size: 30px;
        margin-bottom: 5px;
    }

    .dashboard-header p {
        color: #e5f1ff;
        font-size: 15px;
        margin-bottom: 0;
    }

    /* Metric cards */

    .metric-card {
        background: white;
        padding: 20px;
        border-radius: 14px;
        border: 1px solid #e6edf5;
        min-height: 125px;
        box-shadow: 0 3px 12px rgba(20, 60, 100, 0.04);
    }

    .metric-icon {
        font-size: 25px;
        margin-bottom: 10px;
    }

    .metric-label {
        font-size: 13px;
        color: #718096;
        font-weight: 500;
    }

    .metric-number {
        font-size: 29px;
        color: #16365c;
        font-weight: 750;
        margin-top: 5px;
    }

    /* General cards */

    .content-card {
        background: white;
        padding: 22px;
        border-radius: 14px;
        border: 1px solid #e6edf5;
        margin-bottom: 18px;
    }

    .alert-card {
        background: #fff5f5;
        border-left: 5px solid #e53e3e;
        padding: 18px;
        border-radius: 10px;
        margin-bottom: 15px;
    }

    .success-card {
        background: #f0fff4;
        border-left: 5px solid #38a169;
        padding: 18px;
        border-radius: 10px;
    }

    /* Sidebar */

    section[data-testid="stSidebar"] {
        background-color: #ffffff;
        border-right: 1px solid #e5edf5;
    }

    /* Buttons */

    div.stButton > button {
        border-radius: 9px;
        font-weight: 600;
    }

    /* Tables */

    div[data-testid="stDataFrame"] {
        border-radius: 10px;
        overflow: hidden;
    }

    </style>
    """,
    unsafe_allow_html=True,
)


# ==========================================================
# LOGIN SESSION
# ==========================================================

initialize_database()
def _set_login_state(user) -> None:
    """Store user information in the current browser session."""

    clear_chat_history(st.session_state)
    st.session_state.update(
        {
            "logged_in": True,
            "user_id": user.id,
            "username": user.email,
            "full_name": user.full_name,
            "role": user.role.value,
            "patient_id": (
                user.patient_profile.id
                if user.patient_profile
                else None
            ),
        }
    )


def _logout() -> None:
    """Clear login information."""

    clear_chat_history(st.session_state)
    for key in (
        "logged_in",
        "user_id",
        "username",
        "full_name",
        "role",
        "patient_id",
    ):
        st.session_state.pop(key, None)

    st.rerun()


# ==========================================================
# LOGIN PAGE
# ==========================================================

def _render_login() -> None:
    """Display login and patient registration."""

    st.markdown(
        """
        <div class="dashboard-header">
            <h1>Medical Camp Management</h1>
            <p>
                Smart healthcare coordination and medical camp
                administration platform.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    left, center, right = st.columns([1, 2, 1])

    with center:

        st.subheader("Welcome Back")
        st.caption("Sign in to access your healthcare workspace.")

        login_tab, register_tab = st.tabs(
            ["Login", "Patient Registration"]
        )

        # LOGIN

        with login_tab:

            with st.form("login_form"):

                email = st.text_input(
                    "Email Address",
                    placeholder="Enter your email",
                )

                password = st.text_input(
                    "Password",
                    type="password",
                    placeholder="Enter your password",
                )

                submitted = st.form_submit_button(
                    "Login",
                    use_container_width=True,
                )

            if submitted:

                db = get_session()

                try:

                    user = login_user(db, email, password)

                    if user is None:

                        st.error(
                            "Invalid email, password, or inactive account."
                        )

                    else:

                        _set_login_state(user)

                        st.success("Login successful!")

                        st.rerun()

                finally:
                    db.close()

        # PATIENT REGISTRATION

        with register_tab:

            with st.form("patient_registration_form"):

                full_name = st.text_input("Full Name")

                registration_email = st.text_input(
                    "Email Address",
                    key="registration_email",
                )

                phone = st.text_input("Phone Number")

                registration_password = st.text_input(
                    "Password",
                    type="password",
                    key="registration_password",
                )

                register_submitted = st.form_submit_button(
                    "Create Patient Account",
                    use_container_width=True,
                )

            if register_submitted:

                db = get_session()

                try:

                    register_patient_account(
                        db,
                        full_name,
                        registration_email,
                        phone,
                        registration_password,
                    )

                    st.success(
                        "Account created successfully. You can now log in."
                    )

                except ValueError as exc:

                    st.error(str(exc))

                finally:
                    db.close()


# ==========================================================
# METRIC CARD
# ==========================================================

def _metric_card(icon, label, value):

    st.markdown(
        f"""
        <div class="metric-card">
            <div class="metric-icon">{icon}</div>
            <div class="metric-label">{label}</div>
            <div class="metric-number">{value}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


# ==========================================================
# ADMIN DASHBOARD
# ==========================================================

def _home_page() -> None:
    """Display the redesigned dashboard."""

    full_name = st.session_state.get("full_name", "User")
    role = st.session_state.get("role", "USER")

    # Fetch database metrics

    db = get_session()

    try:
        metrics = get_dashboard_metrics(db)

    finally:
        db.close()

    # ------------------------------------------------------
    # HEADER
    # ------------------------------------------------------

    st.markdown(
        f"""
        <div class="dashboard-header">
            <h1>🏥 Welcome, {full_name}!</h1>
            <p>
                Medical Camp Management Dashboard
                &nbsp; | &nbsp; {role}
            </p>
            <p>
                Monitor healthcare activities and manage
                medical camp operations from one place.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # ------------------------------------------------------
    # KEY STATISTICS
    # ------------------------------------------------------

    st.subheader("📊 Healthcare Overview")

    row1 = st.columns(4)

    cards1 = [
        ("🏥", "Total Medical Camps", metrics["total_camps"]),
        ("🧑‍🤝‍🧑", "Patient Registrations", metrics["total_patients_registered"]),
        ("👨‍⚕️", "Active Doctors", metrics["total_doctors"]),
        ("🚨", "Open Emergency Alerts", metrics["open_emergency_alerts"]),
    ]

    for column, (icon, label, value) in zip(row1, cards1):

        with column:
            _metric_card(icon, label, value)

    st.write("")

    row2 = st.columns(3)

    cards2 = [
        ("🩺", "OPD Patients", metrics["opd_count"]),
        ("🛏️", "IPD Patients", metrics["ipd_count"]),
        ("📦", "Low Stock Resources", metrics["low_stock_resources"]),
    ]

    for column, (icon, label, value) in zip(row2, cards2):

        with column:
            _metric_card(icon, label, value)

    st.write("")
    st.divider()

    # ------------------------------------------------------
    # CHARTS
    # ------------------------------------------------------

    st.subheader("📈 Patient Analytics")

    chart_col1, chart_col2 = st.columns(2)

    with chart_col1:

        st.markdown("#### OPD vs IPD Registrations")

        patient_data = pd.DataFrame(
            {
                "Patient Type": ["OPD", "IPD"],
                "Registrations": [
                    metrics["opd_count"],
                    metrics["ipd_count"],
                ],
            }
        )

        if patient_data["Registrations"].sum() > 0:

            st.bar_chart(
                patient_data.set_index("Patient Type"),
                use_container_width=True,
            )

        else:

            st.info("No patient registrations available yet.")

    with chart_col2:

        st.markdown("#### Healthcare Activity Distribution")

        activity_data = pd.DataFrame(
            {
                "Category": [
                    "Camps",
                    "Doctors",
                    "OPD",
                    "IPD",
                ],
                "Count": [
                    metrics["total_camps"],
                    metrics["total_doctors"],
                    metrics["opd_count"],
                    metrics["ipd_count"],
                ],
            }
        )

        if activity_data["Count"].sum() > 0:

            st.bar_chart(
                activity_data.set_index("Category"),
                use_container_width=True,
            )

        else:

            st.info("No activity data available yet.")

    st.divider()

    # ------------------------------------------------------
    # SYSTEM ALERTS
    # ------------------------------------------------------

    st.subheader("🔔 System Notifications")

    alert_col1, alert_col2 = st.columns(2)

    with alert_col1:

        if metrics["open_emergency_alerts"] > 0:

            st.markdown(
                f"""
                <div class="alert-card">
                    <h4>🚨 Emergency Alerts</h4>
                    <p>
                        There are
                        <b>{metrics["open_emergency_alerts"]}</b>
                        open emergency alerts that require attention.
                    </p>
                </div>
                """,
                unsafe_allow_html=True,
            )

        else:

            st.markdown(
                """
                <div class="success-card">
                    <h4>✅ Emergency Status</h4>
                    <p>No open emergency alerts.</p>
                </div>
                """,
                unsafe_allow_html=True,
            )

    with alert_col2:

        if metrics["low_stock_resources"] > 0:

            st.warning(
                f"📦 {metrics['low_stock_resources']} resources "
                "are below their reorder levels."
            )

        else:

            st.success("✅ All resources are above reorder levels.")

    st.divider()

    # ------------------------------------------------------
    # QUICK ACTIONS
    # ------------------------------------------------------

    st.subheader("⚡ Quick Access")

    st.caption(
        "Use the navigation menu to open the relevant management pages."
    )

    if role == UserRole.ADMIN.value:

        quick_col1, quick_col2, quick_col3, quick_col4 = st.columns(4)

        with quick_col1:
            st.markdown("### 🏥")
            st.write("**Medical Camps**")
            st.caption("Create and manage camps.")

            if st.button("Manage Camps", use_container_width=True):
                st.switch_page("views/admin/1_Camps.py")

        with quick_col2:
            st.markdown("### 🧑‍⚕️")
            st.write("**Patient Registration**")
            st.caption("Manage patient registrations.")

            if st.button("View Patients", use_container_width=True):
                st.switch_page("views/admin/2_Patient_Registration.py")

        with quick_col3:
            st.markdown("### 👨‍⚕️")
            st.write("**Doctors**")
            st.caption("Manage doctor information.")

            if st.button("Manage Doctors", use_container_width=True):
                st.switch_page("views/admin/3_Doctors.py")

        with quick_col4:
            st.markdown("### 📦")
            st.write("**Resources**")
            st.caption("Monitor medical inventory.")

            if st.button("Manage Resources", use_container_width=True):
                st.switch_page("views/admin/4_Resources.py")

    elif role == UserRole.COORDINATOR.value:

        col1, col2 = st.columns(2)

        with col1:

            st.write("**🏥 Medical Camps**")

            if st.button("Manage Camps", use_container_width=True):
                st.switch_page("views/admin/1_Camps.py")

        with col2:

            st.write("**📦 Resources**")

            if st.button("Manage Resources", use_container_width=True):
                st.switch_page("views/admin/4_Resources.py")

    elif role == UserRole.DOCTOR.value:

        col1, col2 = st.columns(2)

        with col1:

            st.write("**🔢 My Queue**")

            if st.button("Open My Queue", use_container_width=True):
                st.switch_page("views/doctor/1_Queue.py")

        with col2:

            st.write("**🩺 Consultations**")

            if st.button("Open Consultations", use_container_width=True):
                st.switch_page("views/doctor/2_Consultations.py")

    else:

        col1, col2 = st.columns(2)

        with col1:

            st.write("**📅 Available Camps**")

            if st.button("Explore Camps", use_container_width=True):
                st.switch_page("views/patient/2_Camps.py")

        with col2:

            st.write("**🧾 My Registrations**")

            if st.button("View My Token", use_container_width=True):
                st.switch_page("views/patient/3_Registrations.py")

    # ------------------------------------------------------
    # FOOTER
    # ------------------------------------------------------

    st.write("")

    st.markdown(
        """
        <div style="
            text-align:center;
            color:#8a9bb0;
            padding:20px;
            font-size:13px;
        ">
            Medical Camp Management System
            <br>
            Healthcare coordination made smarter.
        </div>
        """,
        unsafe_allow_html=True,
    )


# ==========================================================
# ROLE-BASED NAVIGATION
# ==========================================================

def _pages_for_role(role: str):

    dashboard = st.Page(
        _home_page,
        title="Dashboard",
        icon="🏠",
        default=True,
    )
    if role == UserRole.ADMIN.value:

        return {
            "Administration": [
                st.Page(
                    "chatbot/chatbot_ui.py",
                     title="Medical Camp Assistant",
                     icon="🤖",
                     url_path="assistant",
                ),
                st.Page(
                    "views/admin/dashboard.py",
                    title="Analytics Dashboard",
                    icon="📊",
                    default=True,
                ),
                st.Page(
                    "views/admin/1_Camps.py",
                    title="Camps",
                    icon="📅",
                ),
                st.Page(
                    "views/admin/2_Patient_Registration.py",
                    title="Patient Registration",
                    icon="🧑‍⚕️",
                ),
                st.Page(
                    "views/admin/3_Doctors.py",
                    title="Doctors",
                    icon="👨‍⚕️",
                ),
                st.Page(
                    "views/admin/4_Resources.py",
                    title="Resources",
                    icon="📦",
                ),
                st.Page(
                    "views/admin/6_Live_Queue.py",
                    title="Live Queue",
                    icon="🔢",
                ),
                st.Page(
                    "views/admin/5_Users.py",
                    title="User Management",
                    icon="👥",
                ),
            ]
        }

    if role == UserRole.COORDINATOR.value:

        return {
            "Coordination": [
                dashboard,
                st.Page(
                     "chatbot/chatbot_ui.py",
                      title="Medical Camp Assistant",
                      icon="🤖",
                      url_path="assistant",
                ),
                st.Page(
                    "views/admin/6_Live_Queue.py",
                    title="Live Queue",
                    icon="🔢",
                ),
                st.Page(
                    "views/admin/1_Camps.py",
                    title="Camps",
                    icon="📅",
                ),
                st.Page(
                    "views/admin/4_Resources.py",
                    title="Resources",
                    icon="📦",
                ),
            ]
        }

    if role == UserRole.DOCTOR.value:

        return {
            "Doctor Workspace": [
                dashboard,
                st.Page(
                    "chatbot/chatbot_ui.py",
                     title="Medical Camp Assistant",
                     icon="🤖",
                     url_path="assistant",
                ),
                st.Page(
                    "views/doctor/1_Queue.py",
                    title="My Queue",
                    icon="🔢",
                ),
                st.Page(
                    "views/doctor/2_Consultations.py",
                    title="Consultations",
                    icon="🩺",
                ),
            ]
        }

    return {
        "Patient Workspace": [
            dashboard,
            st.Page(
                "chatbot/chatbot_ui.py",
                 title="Medical Camp Assistant",
                 icon="🤖",
                 url_path="assistant",
            ),
            st.Page(
                "views/patient/1_Profile.py",
                title="My Profile",
                icon="👤",
            ),
            st.Page(
                "views/patient/2_Camps.py",
                title="Available Camps",
                icon="📅",
            ),
            st.Page(
                "views/patient/3_Registrations.py",
                title="My Token",
                icon="🧾",
            ),
            st.Page(
                "views/patient/4_Notifications.py",
                title="Notifications",
                icon="🔔",
            ),
        ]
    }


# ==========================================================
# APPLICATION ENTRY POINT
# ==========================================================

if not st.session_state.get("logged_in", False):
    # The entrypoint owns public routing.  The public home is rendered here,
    # while the dedicated login and registration pages are selected by URL.
    current_url = getattr(st.context, "url", "")
    if isinstance(current_url, bytes):
        current_url = current_url.decode("utf-8", errors="ignore")
    requested_path = urlparse(str(current_url)).path.rstrip("/").lower()
    auth_route = str(st.query_params.get("auth", ""))
    auth_page = resolve_auth_page(requested_path, auth_route)

    if auth_page is not None:
        # st.navigation takes ownership of the page registry after the first
        # authenticated run. Render public auth screens directly instead of
        # calling st.switch_page(), which cannot find an unregistered page in
        # that same browser session.
        auth_path = Path(__file__).resolve().parent / "pages" / auth_page
        runpy.run_path(str(auth_path), run_name=f"__auth_{auth_page}__")
        st.stop()

    render_public_home()
    render_chat_widget()
    st.stop()


# SIDEBAR

with st.sidebar:

    st.markdown("## 🏥 Medical Camp")

    st.caption("Healthcare Management Platform")

    st.divider()

    st.write("### Welcome")

    st.write(f"**{st.session_state.get('full_name', '')}**")

    st.caption(st.session_state.get("role", ""))

    st.caption(st.session_state.get("username", ""))

    st.divider()

    st.markdown("### Account")

    if st.button("🚪 Log Out", use_container_width=True):

        _logout()


# NAVIGATION

navigation = st.navigation(
    _pages_for_role(st.session_state["role"])
)

navigation.run()
if navigation.url_path != "assistant":
    render_chat_widget()
