"""Medical Camp Management System - Main Streamlit Application."""

import pandas as pd
import streamlit as st
import base64
from pathlib import Path

from database.init_db import initialize_database
from database.models import UserRole
from modules.authentication import login_user, register_patient_account
from modules.dashboard import get_dashboard_metrics
from modules.emergency_management import get_unread_notification_count
from utils.db_session import get_session


# ==========================================================
# PAGE CONFIGURATION
# ==========================================================

st.set_page_config(
    page_title="Medical Camp Management",
    page_icon="🏥",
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

/* Homepage navigation */
.home-nav {
    background: rgba(255, 255, 255, 0.92);
    padding: 15px 22px;
    border-radius: 14px;
    border: 1px solid #dceafa;
    box-shadow: 0 4px 15px rgba(30, 90, 150, 0.08);
}

/* Primary buttons */
div.stButton > button[kind="primary"] {
    background: linear-gradient(120deg, #1976c9, #12569b);
    color: white;
    border: none;
    border-radius: 10px;
    padding: 10px 22px;
    font-weight: 600;
    transition: 0.2s ease;
}

div.stButton > button[kind="primary"]:hover {
    background: #104b83;
    border: none;
    color: white;
}

/* Smooth section spacing */
section.main > div {
    padding-top: 1rem;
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

    for key in (
        "logged_in",
        "user_id",
        "username",
        "full_name",
        "role",
        "patient_id",
    ):
        st.session_state.pop("show_login", None)
        st.session_state.pop(key, None)

    st.rerun()


# ==========================================================
# LOGIN PAGE
# ==========================================================

def _render_public_home() -> None:
    """Public landing page for the Medical Camp Management System."""

    assets_dir = Path(__file__).parent / "assets"

    bg_path = assets_dir / "medical_bg.png"
    doctor_path = assets_dir / "doctor_consultation.jpg"

    if not bg_path.exists():
        st.error(f"Background image not found: {bg_path}")
        return

    if not doctor_path.exists():
        st.error(f"Doctor image not found: {doctor_path}")
        return

    bg_base64 = base64.b64encode(
        bg_path.read_bytes()
    ).decode("utf-8")

    st.markdown(f"""
        <style>
        .stApp {{
            background-image:
                linear-gradient(
                    rgba(220, 239, 255, 0.87),
                    rgba(220, 239, 255, 0.87)
                ),
                url("data:image/png;base64,{bg_base64}");
            background-size: cover;
            background-position: center;
            background-repeat: no-repeat;
            background-attachment: fixed;
        }}

        .block-container {{
            padding-top: 1.5rem;
        }}
        </style>
    """, unsafe_allow_html=True)
    # Top navigation
    nav_left, nav_right = st.columns([5, 1])
    st.markdown(
    '<div class="home-nav"></div>',
    unsafe_allow_html=True
)

    with nav_left:
        st.markdown(
            """
            <h2 style="color:#16365c; margin-bottom:0;">
                🏥 Medical Camp Management
            </h2>
            <p style="color:#64748b; margin-top:0;">
                Smart Healthcare • Better Community Care
            </p>
            """,
            unsafe_allow_html=True,
        )

        with nav_right:
         if st.button(
            "🔐 Login",
            type="primary",
            use_container_width=True,
            key="public_home_login_btn"
        ):
            st.session_state["show_login"] = True
            st.rerun()

    st.divider()

    # Main hero section
    hero_left, hero_right = st.columns([1.5, 1])

    with hero_left:
        st.markdown(
            """
            <div style="padding:35px 10px 25px 5px;">
                <p style="color:#1976c9; font-weight:700;
                          letter-spacing:2px;">
                    HEALTHCARE FOR EVERY COMMUNITY
                </p>
                <h1 style="font-size:42px; color:#16365c;
                           line-height:1.2;">
                    Bringing Quality Healthcare Closer to You
                </h1>
                <p style="font-size:17px; color:#526477;
                          line-height:1.8;">
                    Our Medical Camp Management System helps
                    organize medical camps, simplify patient
                    registration, coordinate doctors and medical
                    resources, and provide better healthcare
                    services to communities.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        with hero_right:
         st.image(
            str(doctor_path),
            use_container_width=True
        )

    # About section
    st.markdown(
        "<h2 style='text-align:center;color:#16365c;'>"
        "About Our Medical Camp System</h2>",
        unsafe_allow_html=True,
    )

    st.markdown(
        """
        <p style="text-align:center; color:#64748b;
                  font-size:16px; line-height:1.8;">
            The platform provides a centralized solution for
            planning and managing medical camps. It supports
            patient registration, doctor coordination, resource
            management, smart queue handling and emergency
            monitoring.
        </p>
        """,
        unsafe_allow_html=True,
    )

    st.write("")
    st.divider()

    # Healthcare overview
    st.markdown("## 📊 Healthcare Overview")
    st.caption(
        "A quick overview of healthcare activities managed by the platform."
    )

    db = get_session()
    try:
        metrics = get_dashboard_metrics(db)
    finally:
        db.close()

    overview = st.columns(4)

    overview_cards = [
        ("🏥", "Medical Camps", metrics["total_camps"]),
        ("🧑‍🤝‍🧑", "Registered Patients",
         metrics["total_patients_registered"]),
        ("👨‍⚕️", "Active Doctors", metrics["total_doctors"]),
        ("🚨", "Open Emergency Alerts",
         metrics["open_emergency_alerts"]),
    ]

    for column, (icon, label, value) in zip(overview, overview_cards):
        with column:
            _metric_card(icon, label, value)

    st.write("")
    st.divider()

    # Platform features
    st.markdown(
        "<h2 style='text-align:center;color:#16365c;'>"
        "Our Healthcare Services</h2>",
        unsafe_allow_html=True,
    )

    feature_columns = st.columns(3)

    features = [
        ("📝", "Patient Registration",
         "Simple and organized patient registration."),
        ("👨‍⚕️", "Doctor Coordination",
         "Manage doctors and coordinate healthcare services."),
        ("📦", "Resource Management",
         "Monitor medical supplies and available resources."),
        ("🔢", "Smart Queue Management",
         "Organize patient queues and reduce waiting confusion."),
        ("🚨", "Emergency Coordination",
         "Monitor emergency alerts and response activities."),
        ("📊", "Healthcare Analytics",
         "View healthcare activity and operational statistics."),
    ]

    for index, (icon, title, description) in enumerate(features):
        with feature_columns[index % 3]:
            st.markdown(
                f"""
                <div style="
                    background:white;
                    border:1px solid #e2eaf3;
                    border-radius:14px;
                    padding:20px;
                    margin-bottom:15px;
                    min-height:145px;">
                    <div style="font-size:28px;">{icon}</div>
                    <h4 style="color:#16365c;">{title}</h4>
                    <p style="color:#64748b;font-size:14px;">
                        {description}
                    </p>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.markdown(
        """
        <div style="text-align:center; padding:25px;
                    color:#64748b;">
            <b>Medical Camp Management System</b><br>
            Smarter coordination. Better healthcare. Healthier communities.
        </div>
        """,
        unsafe_allow_html=True,
    )

def _render_login() -> None:
    """Display login and patient registration."""

    # Load homepage images
    assets_dir = Path(__file__).parent / "assets"

    bg_path = assets_dir / "medical_bg.png"
    doctor_path = assets_dir / "doctor_consultation.jpg"


    if not bg_path.exists():
        st.error(f"Background image not found: {bg_path}")
        return

    if not doctor_path.exists():
        st.error(f"Doctor image not found: {doctor_path}")
        return
    bg_base64 = base64.b64encode(
        bg_path.read_bytes()
    ).decode("utf-8")
    

    # Convert background image to Base64

    # Apply background image with a light blue overlay
    st.markdown(f"""
    <style>
    .stApp {{
        background-image:
            linear-gradient(
                rgba(220, 239, 255, 0.87),
                rgba(220, 239, 255, 0.87)
            ),
            url("data:image/png;base64,{bg_base64}");

        background-size: cover;
        background-position: center;
        background-repeat: no-repeat;
        background-attachment: fixed;
    }}

        .block-container {{
        padding-top: 1.5rem;
        padding-bottom: 2rem;
        max-width: 1100px;
    }}

    .dashboard-header {{
        text-align: center;
        background: rgba(255, 255, 255, 0.92);
        padding: 22px;
        border-radius: 16px;
        border: 1px solid #dceafa;
        margin-bottom: 20px;
        box-shadow: 0 4px 15px rgba(30, 90, 150, 0.08);
    }}

    .dashboard-header h1 {{
        color: #16365c;
        font-size: 30px;
        margin-bottom: 8px;
    }}

    .dashboard-header p {{
        color: #64748b;
        font-size: 15px;
        margin-bottom: 0;
    }}

    div[data-testid="stTabs"] button {{
        color: #16365c;
        font-weight: 600;
    }}

    div[data-testid="stForm"] {{
        background: rgba(255, 255, 255, 0.96);
        padding: 25px;
        border: 1px solid #dceafa;
        border-radius: 14px;
        box-shadow: 0 4px 15px rgba(30, 90, 150, 0.07);
    }}

    div.stButton > button,
    div[data-testid="stFormSubmitButton"] > button {{
        background-color: #1976c9;
        color: white;
        border: none;
        border-radius: 8px;
        font-weight: 600;
        padding: 10px 18px;
    }}

    div.stButton > button:hover,
    div[data-testid="stFormSubmitButton"] > button:hover {{
        background-color: #125b9c;
        color: white;
        border: none;
    }}
    </style>
    """, unsafe_allow_html=True)

    # Convert doctor image to Base64
    doctor_base64 = base64.b64encode(
        doctor_path.read_bytes()
    ).decode("utf-8")

    if st.button("← Back to Home"):
        st.session_state["show_login"] = False
        st.rerun()

   
    # Sign-in page layout
    visual_col, form_col = st.columns(
        [1, 1.15],
        gap="large"
    )

    with visual_col:
        st.markdown(
            """
            <div style="
                background: linear-gradient(145deg, #16365c, #1976c9);
                padding: 30px;
                border-radius: 18px;
                color: white;
                min-height: 180px;
            ">
                <h2 style="color:white;">
                    🏥 Medical Camp Management
                </h2>
                <h3 style="color:white;">
                    Your Health, Our Priority
                </h3>
                <p style="color:#e4f1ff; line-height:1.7;">
                    Smart healthcare coordination for better
                    medical camp management and community care.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.image(
            str(doctor_path),
            use_container_width=True
        )

    with form_col:
        st.subheader("Welcome Back")
        st.caption(
            "Sign in to access your healthcare workspace."
        )


        login_tab, register_tab = st.tabs(
            ["🔐 Login", "📝 Patient Registration"]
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
                "views/doctor/1_Queue.py",
                title="My Queue",
                icon="🔢",
            ),
            st.Page(
                "views/doctor/2_Consultations.py",
                title="Consultations",
                icon="🩺",
            ),
            st.Page(
                "views/doctor/3_Emergency.py",
                title="Emergency Alerts",
                icon="🚨",
            ),
        ]
    }
    return {
        "Patient Workspace": [
            dashboard,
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

    if st.session_state.get("show_login", False):
        _render_login()
    else:
        _render_public_home()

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
