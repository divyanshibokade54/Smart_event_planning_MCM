"""Streamlit access guards for role-based views."""

import streamlit as st


def require_login() -> None:
    """Stop the current view unless a user is logged in."""
    if not st.session_state.get("logged_in", False):
        st.error("Please log in to access this page.")
        st.stop()


def require_role(*roles: str) -> None:
    """Stop the current view unless the logged-in role is allowed."""
    require_login()
    current_role = str(st.session_state.get("role", ""))
    allowed_roles = {role.upper() for role in roles}
    if current_role.upper() not in allowed_roles:
        st.error("You do not have permission to access this page.")
        st.stop()
