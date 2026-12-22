"""Routing helpers for auth scripts run by the unregistered app entrypoint."""

from __future__ import annotations

import streamlit as st


AUTH_PAGES = {"login": "login.py", "register": "register.py"}


def resolve_auth_page(requested_path: str, auth_route: str) -> str | None:
    """Resolve explicit query routes before the browser path fallback."""

    route = auth_route.strip().lower()
    if route == "home":
        return None
    if route in AUTH_PAGES:
        return AUTH_PAGES[route]
    path = requested_path.rstrip("/").lower()
    if path.endswith("/register"):
        return AUTH_PAGES["register"]
    if path.endswith("/login"):
        return AUTH_PAGES["login"]
    return None


def rerun_app() -> None:
    """Rerun the entrypoint after an auth action, clearing stale route query."""

    st.query_params.clear()
    st.rerun()
