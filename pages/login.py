"""Standalone login page for the public authentication flow."""

from __future__ import annotations

import base64
from pathlib import Path

import streamlit as st

from modules.authentication import (
    DEMO_ACCOUNT_EMAILS,
    clear_login_failures,
    login_cooldown_remaining,
    login_user,
    record_login_failure,
    set_login_session,
)
from theme import apply_auth_theme
from utils.db_session import get_session


def _set_demo_username(email: str) -> None:
    """Fill only the username field for the selected demo role."""
    st.session_state["login_email"] = email


def _toggle_password_visibility() -> None:
    """Toggle password visibility; fields start masked."""
    st.session_state["login_password_visible"] = not st.session_state.get(
        "login_password_visible", False
    )


def _demo_card(role: str, description: str, icon_svg: str, email: str, key: str) -> None:
    """Render a demo role card whose action fills the email only."""
    with st.container(key=f"demo_{key}_card"):
        st.markdown(
            f'<div class="demo-role-icon">{icon_svg}</div><p class="demo-role-title">{role}</p><p class="demo-role-copy">{description}</p>',
            unsafe_allow_html=True,
        )
        st.button(
            "Use this account",
            key=f"demo_use_{key}",
            use_container_width=True,
            on_click=_set_demo_username,
            args=(email,),
        )


assets_dir = Path(__file__).resolve().parents[1] / "assets"
background_path = assets_dir / "medical_bg.png"
doctor_path = assets_dir / "hero_doctor.png"
if background_path.exists():
    background_data = base64.b64encode(background_path.read_bytes()).decode("ascii")
    apply_auth_theme(background_data)

if st.button("Back to Home", key="login_back_home"):
    st.switch_page("pages/home.py")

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
        st.title("Welcome Back")
        st.caption("Sign in to access your healthcare workspace.")
        email = st.text_input(
            "Email or Username",
            placeholder="Enter your email or username",
            key="login_email",
        )
        password_col, visibility_col = st.columns([4, 1])
        with password_col:
            password = st.text_input(
                "Password",
                type="default" if st.session_state.get("login_password_visible", False) else "password",
                placeholder="Enter your password",
                key="login_password",
            )
        with visibility_col:
            st.button(
                "Hide" if st.session_state.get("login_password_visible", False) else "Show",
                key="login_password_toggle",
                help="Show or hide the password",
                on_click=_toggle_password_visibility,
            )

        cooldown = login_cooldown_remaining(email)
        if cooldown:
            st.warning(f"Too many attempts. Try again in {cooldown} seconds.")

        if st.button("Log In", type="primary", use_container_width=True, key="login_submit"):
            cooldown = login_cooldown_remaining(email)
            if cooldown:
                st.warning(f"Too many attempts. Try again in {cooldown} seconds.")
            else:
                db = get_session()
                try:
                    user = login_user(db, email, password)
                    if user is not None:
                        set_login_session(user)
                finally:
                    db.close()
                if user is None:
                    locked_for = record_login_failure(email)
                    if locked_for:
                        st.warning("Too many attempts. Try again in 60 seconds.")
                    else:
                        st.error("Invalid username or password.")
                else:
                    clear_login_failures(email)
                    # The public home route and each role's default dashboard
                    # share the default URL, so switching there lets the entrypoint
                    # rebuild navigation for the authenticated role.
                    st.switch_page("pages/home.py")

        st.markdown(
            '<p class="auth-page-links">New patient? <a href="/register">Register here</a></p>',
            unsafe_allow_html=True,
        )

    st.markdown('<p class="auth-demo-heading">Demo accounts</p>', unsafe_allow_html=True)
    demo_roles = [
        ("Administrator", "Manage camps, teams, and platform settings.", '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 21h18M5 21V7l7-4 7 4v14M9 21v-6h6v6M9 9h.01M15 9h.01"/></svg>', "admin"),
        ("Doctor", "Review your assigned queue and patient care.", '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 3v5a4 4 0 0 0 8 0V3M6 3h4m4 0h4M12 12v4a4 4 0 0 0 4 4h2m0-4v5m-2.5-2.5h5"/></svg>', "doctor"),
        ("Coordinator", "Coordinate camp operations and resources.", '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="9" cy="7" r="4"/><path d="M2 21a7 7 0 0 1 14 0m3-14v6m-3-3h6"/></svg>', "coordinator"),
        ("Patient", "Explore camps, registrations, and notifications.", '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/></svg>', "patient"),
    ]
    for row in (demo_roles[:2], demo_roles[2:]):
        role_columns = st.columns(2, gap="small")
        for column, (role, description, icon_svg, email_key) in zip(role_columns, row):
            with column:
                _demo_card(role, description, icon_svg, DEMO_ACCOUNT_EMAILS[role], email_key)
