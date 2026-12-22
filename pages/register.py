"""Patient-only registration page."""

from __future__ import annotations

import base64
import re
from pathlib import Path

import streamlit as st

from modules.authentication import email_is_registered, register_patient_account
from theme import apply_auth_theme
from utils.db_session import get_session


def _toggle_registration_password() -> None:
    """Toggle both registration password fields; visibility defaults off."""
    st.session_state["registration_password_visible"] = not st.session_state.get(
        "registration_password_visible", False
    )


assets_dir = Path(__file__).resolve().parents[1] / "assets"
background_path = assets_dir / "medical_bg.png"
doctor_path = assets_dir / "hero_doctor.png"
if background_path.exists():
    background_data = base64.b64encode(background_path.read_bytes()).decode("ascii")
    apply_auth_theme(background_data)

st.link_button("Back to Home", "/", type="secondary")

visual_col, form_col = st.columns([1, 1.12], gap="large")
with visual_col:
    st.markdown(
        """
        <section class="auth-info-panel">
            <h2>Medical Camp Management</h2>
            <h3>Your Health, Our Priority</h3>
            <p>Smart healthcare coordination for better medical camp management and community care.</p>
        </section>
        """,
        unsafe_allow_html=True,
    )
    if doctor_path.exists():
        st.image(str(doctor_path), use_container_width=True, caption=None)

with form_col:
    with st.container(key="auth_form_card"):
        st.title("Patient Registration")
        st.caption("Create your patient account to register for camps.")

        full_name = st.text_input(
            "Full Name",
            key="register_full_name",
            autocomplete="off",
        )
        email = st.text_input(
            "Email Address",
            key="register_email",
            autocomplete="off",
        )
        phone = st.text_input(
            "Phone Number",
            key="register_phone",
            autocomplete="off",
        )

        visible = st.session_state.get("registration_password_visible", False)
        password_col, password_toggle_col = st.columns([4, 1])
        with password_col:
            password = st.text_input(
                "Password",
                type="default" if visible else "password",
                key="register_password",
                autocomplete="off",
            )
        with password_toggle_col:
            st.button(
                "Hide" if visible else "Show",
                key="register_password_toggle",
                help="Show or hide the password fields",
                on_click=_toggle_registration_password,
            )

        confirm_col, confirm_toggle_col = st.columns([4, 1])
        with confirm_col:
            confirm_password = st.text_input(
                "Confirm Password",
                type="default" if visible else "password",
                key="register_confirm_password",
                autocomplete="off",
            )
        with confirm_toggle_col:
            st.button(
                "Hide" if visible else "Show",
                key="register_confirm_toggle",
                help="Show or hide the password fields",
                on_click=_toggle_registration_password,
            )

        if st.button("Create Patient Account", type="primary", use_container_width=True, key="register_submit"):
            normalized_email = email.strip().lower()
            normalized_phone = phone.strip()
            errors: list[str] = []
            missing_fields = [
                field_name
                for field_name, field_value in (
                    ("Full Name", full_name.strip()),
                    ("Email Address", normalized_email),
                    ("Phone Number", normalized_phone),
                    ("Password", password),
                    ("Confirm Password", confirm_password),
                )
                if not field_value
            ]
            if missing_fields:
                errors.append(
                    "Enter a value for: " + ", ".join(missing_fields) + "."
                )
            if normalized_email and not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", normalized_email):
                errors.append("Enter a valid email address.")
            phone_digits = re.sub(r"\D", "", normalized_phone)
            if normalized_phone and (not re.fullmatch(r"\+?[\d\s().-]{7,22}", normalized_phone) or len(phone_digits) < 7):
                errors.append("Enter a valid phone number.")
            if password and len(password) < 8:
                errors.append("Password must contain at least 8 characters.")
            if password and confirm_password and password != confirm_password:
                errors.append("Passwords do not match.")

            if not errors:
                db = get_session()
                try:
                    if email_is_registered(db, normalized_email):
                        errors.append("This email is already registered.")
                    else:
                        register_patient_account(
                            db,
                            full_name.strip(),
                            normalized_email,
                            normalized_phone,
                            password,
                        )
                except ValueError as exc:
                    errors.append(str(exc))
                finally:
                    db.close()

            if errors:
                for error in errors:
                    st.error(error)
            else:
                st.session_state["registration_successful"] = True

        if st.session_state.get("registration_successful", False):
            st.success("Registration successful. Please log in.")
            st.link_button("Go to Login", "/?auth=login", type="secondary")

        st.markdown(
            '<p class="auth-page-links">Already registered? <a href="/?auth=login">Log in</a></p>',
            unsafe_allow_html=True,
        )
