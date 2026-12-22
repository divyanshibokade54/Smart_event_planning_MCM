"""Auth reruns return through app.py without switching to unregistered pages."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

import utils.auth_navigation as auth_navigation


def test_explicit_auth_route_overrides_the_current_browser_path():
    assert auth_navigation.resolve_auth_page("/register", "login") == "login.py"
    assert auth_navigation.resolve_auth_page("/login", "home") is None
    assert auth_navigation.resolve_auth_page("/", "login") == "login.py"
    assert auth_navigation.resolve_auth_page("/", "register") == "register.py"
    assert auth_navigation.resolve_auth_page("/login", "") == "login.py"
    assert auth_navigation.resolve_auth_page("/", "") is None


def test_successful_auth_clears_route_query_and_reruns_entrypoint(monkeypatch):
    params = {"auth": "login", "old": "stale"}

    class RerunRequested(Exception):
        pass

    monkeypatch.setattr(
        auth_navigation,
        "st",
        SimpleNamespace(query_params=params, rerun=lambda: (_ for _ in ()).throw(RerunRequested())),
    )
    with pytest.raises(RerunRequested):
        auth_navigation.rerun_app()

    assert params == {}
