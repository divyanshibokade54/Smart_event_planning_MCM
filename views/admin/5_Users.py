
"""Admin-only user account management."""

import pandas as pd
import streamlit as st

from database.models import UserRole
from services.doctor_service import link_doctor_user
from crud.doctors import get_all_doctors
from utils.auth_guard import require_role
from utils.db_session import get_session
from utils.api_client import (
    APIError,
    get_users,
    create_user,
    patch_user,
    reset_user_password,
)


# --------------------------------------------------
# PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="User Management | Medical Camp",
    page_icon="🏥",
    layout="wide",
)

require_role("ADMIN")


# --------------------------------------------------
# CUSTOM CSS
# --------------------------------------------------


st.markdown("""
<style>
.stApp {
    background-color: #f3f8fd;
}

.block-container {
    max-width: 100%;
    padding: 2rem 3% 3rem 3%;
}

h1, h2, h3, h4 {
    color: #16365c;
}

/* Page Header */
.page-header {
    background: linear-gradient(120deg, #16365c, #1976c9);
    padding: 30px 34px;
    border-radius: 16px;
    margin-bottom: 28px;
    box-shadow: 0 5px 18px rgba(22, 54, 92, 0.12);
}

.page-header h1 {
    color: white !important;
    font-size: 32px;
    font-weight: 750;
    margin-bottom: 8px;
}

.page-header p {
    color: #e4f1ff;
    font-size: 15px;
    margin-bottom: 0;
}

/* Subtitle */
.page-subtitle {
    color: #64748b;
    font-size: 15px;
    margin-top: -10px;
    margin-bottom: 25px;
}

/* Metric Cards */
.metric-card {
    background: white;
    padding: 22px;
    border-radius: 14px;
    border: 1px solid #dceafa;
    box-shadow: 0 3px 12px rgba(22, 54, 92, 0.05);
    min-height: 110px;
}

.metric-label {
    color: #64748b;
    font-size: 14px;
    font-weight: 600;
}

.metric-value {
    color: #1976c9;
    font-size: 30px;
    font-weight: 750;
    margin-top: 8px;
}

/* Forms */
div[data-testid="stForm"] {
    background-color: white;
    padding: 22px;
    border-radius: 14px;
    border: 1px solid #dceafa;
}

/* Tabs */
div[data-testid="stTabs"] button {
    color: #16365c;
    font-weight: 600;
}

div[data-testid="stTabs"] button[aria-selected="true"] {
    color: #1976c9;
}

/* Buttons */
div.stButton > button,
div[data-testid="stFormSubmitButton"] > button {
    background-color: #1976c9;
    color: white;
    border-radius: 9px;
    border: none;
    font-weight: 600;
    padding: 8px 16px;
}

div.stButton > button:hover,
div[data-testid="stFormSubmitButton"] > button:hover {
    background-color: #125b9c;
    color: white;
}

/* Tables */
div[data-testid="stDataFrame"] {
    border: 1px solid #dceafa;
    border-radius: 12px;
    overflow: hidden;
}

/* Inputs */
div[data-testid="stTextInput"] input,
div[data-testid="stSelectbox"] div[data-baseweb="select"] {
    border-radius: 8px;
}

/* Expanders */
div[data-testid="stExpander"] {
    background: white;
    border: 1px solid #dceafa;
    border-radius: 12px;
}

/* Alerts */
div[data-testid="stAlert"] {
    border-radius: 10px;
}

</style>
""", unsafe_allow_html=True)

st.markdown(
    """
    <div class="page-header">
        <h1>👥 User Management</h1>
        <p>
            Create staff accounts, manage access permissions,
            monitor account activity and maintain account security.
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)
# --------------------------------------------------
# DATABASE SESSION
# --------------------------------------------------

db = get_session()

try:

    # --------------------------------------------------
    # FETCH USERS THROUGH FASTAPI
    # --------------------------------------------------

    try:
        users = get_users()

    except APIError as exc:
        st.error(f"Unable to load users from FastAPI: {exc}")
        st.stop()

    # Doctor profiles are still retrieved through the database
    # because doctor profile linking is handled by the existing service.

    doctor_profiles = get_all_doctors(db, limit=500)

    # --------------------------------------------------
    # ACCOUNT STATISTICS
    # --------------------------------------------------

    total_users = len(users)

    active_users = sum(
        1 for user in users if user["is_active"]
    )

    inactive_users = total_users - active_users

    admin_count = sum(
        1 for user in users if user["role"] == UserRole.ADMIN.value
    )

    coordinator_count = sum(
        1 for user in users if user["role"] == UserRole.COORDINATOR.value
    )

    doctor_count = sum(
        1 for user in users if user["role"] == UserRole.DOCTOR.value
    )

    # --------------------------------------------------
    # SUMMARY CARDS
    # --------------------------------------------------

    st.subheader("Account Overview")

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.markdown(
            f"""
            <div class="metric-card">
                <div class="metric-label">Total Accounts</div>
                <div class="metric-value">{total_users}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with col2:
        st.markdown(
            f"""
            <div class="metric-card">
                <div class="metric-label">Active Accounts</div>
                <div class="metric-value">{active_users}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with col3:
        st.markdown(
            f"""
            <div class="metric-card">
                <div class="metric-label">Inactive Accounts</div>
                <div class="metric-value">{inactive_users}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with col4:
        st.markdown(
            f"""
            <div class="metric-card">
                <div class="metric-label">Administrators</div>
                <div class="metric-value">{admin_count}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.write("")

    # --------------------------------------------------
    # ROLE DISTRIBUTION
    # --------------------------------------------------

    with st.expander("View account role distribution"):

        role_col1, role_col2, role_col3 = st.columns(3)

        role_col1.metric("Administrators", admin_count)
        role_col2.metric("Coordinators", coordinator_count)
        role_col3.metric("Doctors", doctor_count)

    st.divider()

    # --------------------------------------------------
    # TABS
    # --------------------------------------------------

    tab1, tab2, tab3 = st.tabs(
        [
            "➕ Create Account",
            "📋 All Accounts",
            "⚙️ Manage Account",
        ]
    )

    # ==================================================
    # TAB 1: CREATE ACCOUNT
    # ==================================================

    with tab1:

        st.subheader("Create Staff Account")

        st.caption(
            "Register a new administrator, coordinator, or doctor."
        )

        with st.form("create_user_form", clear_on_submit=True):

            col1, col2 = st.columns(2)

            with col1:
                full_name = st.text_input(
                    "Full Name *",
                    placeholder="Enter full name",
                )

                email = st.text_input(
                    "Email Address *",
                    placeholder="example@email.com",
                )

            with col2:
                phone = st.text_input(
                    "Phone Number",
                    placeholder="Enter phone number",
                )

                role = st.selectbox(
                    "Account Role *",
                    [
                        UserRole.ADMIN,
                        UserRole.COORDINATOR,
                        UserRole.DOCTOR,
                    ],
                    format_func=lambda item: item.value,
                )

                doctor_profile_id = None

                if role == UserRole.DOCTOR:

                    available_doctors = [
                        doctor
                        for doctor in doctor_profiles
                        if doctor.user_id is None
                    ]

                    doctor_options = {
                        "Do not link now": None
                    }

                    doctor_options.update({
                        f"{doctor.full_name} (ID {doctor.id})": doctor.id
                        for doctor in available_doctors
                    })

                    selected_doctor = st.selectbox(
                        "Link doctor profile",
                        list(doctor_options.keys()),
                        help="Only doctor profiles without an account are shown.",
                    )

                    doctor_profile_id = doctor_options[selected_doctor]

            password = st.text_input(
                "Temporary Password *",
                type="password",
                placeholder="Enter temporary password",
            )

            st.info(
                "The newly created account will use the selected role "
                "and temporary password."
            )

            create_clicked = st.form_submit_button(
                "➕ Create Account",
                use_container_width=True,
            )

        if create_clicked:

            if not full_name.strip():
                st.error("Please enter the full name.")

            elif not email.strip():
                st.error("Please enter the email address.")

            elif not password:
                st.error("Please enter a temporary password.")

            else:

                try:

                    # Create account through FastAPI

                    created_user = create_user({
                        "full_name": full_name.strip(),
                        "email": email.strip(),
                        "password": password,
                        "role": role.value,
                        "phone": phone.strip() or None,
                    })

                    # Link doctor profile using existing service

                    if (
                        role == UserRole.DOCTOR
                        and doctor_profile_id is not None
                    ):

                        try:
                            link_doctor_user(
                                db,
                                doctor_profile_id,
                                created_user["id"],
                            )

                        except ValueError as exc:
                            st.warning(
                                "The account was created, but doctor "
                                f"profile linking failed: {exc}"
                            )
                            st.rerun()

                    st.success(
                        "Staff account created successfully!"
                    )

                    st.rerun()

                except APIError as exc:
                    st.error(str(exc))

    # ==================================================
    # TAB 2: ALL ACCOUNTS
    # ==================================================

    with tab2:

        st.subheader("Registered Accounts")

        st.caption(
            "Search and filter all user accounts in the system."
        )

        if users:

            # Convert API dictionaries into a DataFrame

            user_data = [
                {
                    "ID": user["id"],
                    "Full Name": user["user_name"],
                    "Email": user["email"],
                    "Role": user["role"],
                    "Phone": user["phone"] or "-",
                    "Status": (
                        "Active" if user["is_active"] else "Inactive"
                    ),
                }
                for user in users
            ]

            df = pd.DataFrame(user_data)

            # Search and filters

            search_col, role_col, status_col = st.columns(3)

            with search_col:
                search_text = st.text_input(
                    "🔍 Search Account",
                    placeholder="Search name or email",
                )

            with role_col:
                selected_role = st.selectbox(
                    "Filter by Role",
                    ["All"] + sorted(df["Role"].unique().tolist()),
                )

            with status_col:
                selected_status = st.selectbox(
                    "Filter by Status",
                    ["All", "Active", "Inactive"],
                )

            filtered_df = df.copy()

            if search_text:

                filtered_df = filtered_df[
                    filtered_df["Full Name"].str.contains(
                        search_text,
                        case=False,
                        na=False,
                    )
                    |
                    filtered_df["Email"].str.contains(
                        search_text,
                        case=False,
                        na=False,
                    )
                ]

            if selected_role != "All":

                filtered_df = filtered_df[
                    filtered_df["Role"] == selected_role
                ]

            if selected_status != "All":

                filtered_df = filtered_df[
                    filtered_df["Status"] == selected_status
                ]

            st.write(
                f"Showing **{len(filtered_df)}** of "
                f"**{total_users}** accounts."
            )

            st.dataframe(
                filtered_df,
                use_container_width=True,
                hide_index=True,
            )

            # Role distribution chart

            st.write("")
            st.subheader("Role Distribution")

            role_chart = (
                df["Role"]
                .value_counts()
                .rename_axis("Role")
                .reset_index(name="Number of Users")
            )

            st.bar_chart(
                role_chart.set_index("Role"),
                use_container_width=True,
            )

        else:
            st.info("No user accounts have been created yet.")

    # ==================================================
    # TAB 3: MANAGE ACCOUNT
    # ==================================================

    with tab3:

        st.subheader("Manage Existing Account")

        st.caption(
            "Activate or deactivate an account and reset its password."
        )

        if users:

            options = {
                f"{user['user_name']} — {user['email']} "
                f"(ID {user['id']})": user
                for user in users
            }

            selected_label = st.selectbox(
                "Select User Account",
                list(options.keys()),
            )

            selected_user = options[selected_label]

            st.divider()

            # --------------------------------------------------
            # SELECTED USER DETAILS
            # --------------------------------------------------

            st.markdown("### Account Details")

            detail_col1, detail_col2 = st.columns(2)

            with detail_col1:

                st.write("**Full Name**")
                st.write(selected_user["user_name"])

                st.write("**Email Address**")
                st.write(selected_user["email"])

                st.write("**Phone Number**")
                st.write(
                    selected_user["phone"] or "Not provided"
                )

            with detail_col2:

                st.write("**Account ID**")
                st.write(selected_user["id"])

                st.write("**Role**")
                st.write(selected_user["role"])

                st.write("**Account Status**")

                if selected_user["is_active"]:
                    st.success("● Active")
                else:
                    st.error("● Inactive")

            st.divider()

            # --------------------------------------------------
            # ACTIVATE / DEACTIVATE ACCOUNT
            # --------------------------------------------------

            st.markdown("### Account Status")

            status_col1, status_col2 = st.columns([2, 3])

            with status_col1:

                button_label = (
                    "Deactivate Account"
                    if selected_user["is_active"]
                    else "Activate Account"
                )

                if st.button(
                    button_label,
                    use_container_width=True,
                ):

                    try:

                        patch_user(
                            selected_user["id"],
                            {
                                "is_active": not selected_user["is_active"]
                            },
                        )

                        st.success("Account status updated.")

                        st.rerun()

                    except APIError as exc:
                        st.error(str(exc))

            with status_col2:

                if selected_user["is_active"]:

                    st.info(
                        "This user can currently access the system, "
                        "subject to their assigned role."
                    )

                else:

                    st.warning(
                        "This account is currently inactive."
                    )

            st.divider()

            # --------------------------------------------------
            # RESET PASSWORD
            # --------------------------------------------------

            st.markdown("### Reset Password")

            with st.form("reset_password_form"):

                new_password = st.text_input(
                    "New Password",
                    type="password",
                    placeholder="Enter the new password",
                )

                confirm_password = st.text_input(
                    "Confirm New Password",
                    type="password",
                    placeholder="Re-enter the new password",
                )

                reset_clicked = st.form_submit_button(
                    "🔐 Reset Password",
                    use_container_width=True,
                )

            if reset_clicked:

                if not new_password:

                    st.error("Please enter a new password.")

                elif new_password != confirm_password:

                    st.error("The passwords do not match.")

                else:

                    try:

                        reset_user_password(
                            selected_user["id"],
                            new_password,
                        )

                        st.success(
                            "Password reset successfully!"
                        )

                    except APIError as exc:
                        st.error(str(exc))

        else:

            st.info("There are no accounts available to manage.")

    # ==================================================
    # DOCTOR PROFILE LINKING
    # ==================================================

    st.divider()

    st.subheader("Link Doctor Profiles to Accounts")

    st.caption(
        "A doctor account can be linked to only one doctor profile, "
        "and each profile can have one account."
    )

    if doctor_profiles:

        profile_options = {
            f"{doctor.full_name} (ID {doctor.id})": doctor
            for doctor in doctor_profiles
        }

        selected_profile_label = st.selectbox(
            "Doctor Profile",
            list(profile_options.keys()),
            key="link_doctor_profile",
        )

        selected_profile = profile_options[selected_profile_label]

        doctor_users = {
            "Unlinked": None
        }

        doctor_users.update({
            f"{user['user_name']} — {user['email']}": user["id"]
            for user in users
            if user["role"] == UserRole.DOCTOR.value
        })

        current_user_label = next(
            (
                label
                for label, user_id in doctor_users.items()
                if user_id == selected_profile.user_id
            ),
            "Unlinked",
        )

        selected_user_label = st.selectbox(
            "Doctor Account",
            list(doctor_users.keys()),
            index=list(doctor_users.keys()).index(
                current_user_label
            ),
            key="link_doctor_account",
        )

        if st.button(
            "Link Doctor Account",
            key="link_doctor_button",
        ):

            try:

                selected_doctor_user_id = doctor_users[
                    selected_user_label
                ]

                if selected_doctor_user_id is None:

                    st.error("Select a DOCTOR account to link.")

                else:

                    link_doctor_user(
                        db,
                        selected_profile.id,
                        selected_doctor_user_id,
                    )

                    st.success(
                        "Doctor profile linked successfully."
                    )

                    st.rerun()

            except ValueError as exc:
                st.error(str(exc))

finally:
    db.close()
