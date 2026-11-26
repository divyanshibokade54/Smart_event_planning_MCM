"""Admin-only user account management."""

import pandas as pd
import streamlit as st

from database.models import UserRole
from services.auth_service import get_all_users, register_user, reset_password, set_user_active
from utils.auth_guard import require_role
from utils.db_session import get_session


st.set_page_config(page_title="Medical Camp Management", page_icon="🏥", layout="wide")
require_role("ADMIN")
st.title("User Management")

db = get_session()
try:
    st.subheader("Create staff account")
    with st.form("create_user_form"):
        full_name = st.text_input("Full name")
        email = st.text_input("Email")
        phone = st.text_input("Phone")
        role = st.selectbox("Role", [UserRole.ADMIN, UserRole.COORDINATOR, UserRole.DOCTOR], format_func=lambda item: item.value)
        password = st.text_input("Temporary password", type="password")
        create_clicked = st.form_submit_button("Create account")
    if create_clicked:
        try:
            register_user(
                db,
                full_name=full_name,
                email=email,
                password=password,
                role=role,
                phone=phone or None,
                actor_role=UserRole.ADMIN,
            )
            st.success("User account created.")
            st.rerun()
        except ValueError as exc:
            st.error(str(exc))

    users = get_all_users(db)
    st.subheader("Accounts")
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "ID": user.id,
                    "Name": user.full_name,
                    "Email": user.email,
                    "Role": user.role.value,
                    "Active": user.is_active,
                }
                for user in users
            ]
        ),
        use_container_width=True,
        hide_index=True,
    )

    if users:
        options = {f"{user.full_name} - {user.email} (ID {user.id})": user for user in users}
        selected_label = st.selectbox("Select an account", list(options))
        selected_user = options[selected_label]
        col1, col2 = st.columns(2)
        with col1:
            if st.button("Deactivate" if selected_user.is_active else "Activate"):
                try:
                    set_user_active(db, selected_user.id, not selected_user.is_active)
                    st.success("Account status updated.")
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))
        with col2:
            with st.form("reset_password_form"):
                new_password = st.text_input("New password", type="password")
                reset_clicked = st.form_submit_button("Reset password")
            if reset_clicked:
                try:
                    reset_password(db, selected_user.id, new_password)
                    st.success("Password reset successfully.")
                except ValueError as exc:
                    st.error(str(exc))
finally:
    db.close()
