
"""HTTP client for communicating with the FastAPI backend."""

import os
import requests


API_BASE_URL = os.getenv(
    "API_BASE_URL",
    "http://127.0.0.1:8000"
)


class APIError(Exception):
    """Raised when an API request fails."""


def _request(method, endpoint, **kwargs):
    try:
        response = requests.request(
            method,
            f"{API_BASE_URL}{endpoint}",
            timeout=10,
            **kwargs,
        )

        response.raise_for_status()

        if response.status_code == 204:
            return None

        return response.json()

    except requests.exceptions.ConnectionError as exc:
        raise APIError(
            "Cannot connect to FastAPI. Check whether the API server is running."
        ) from exc

    except requests.exceptions.Timeout as exc:
        raise APIError("API request timed out.") from exc

    except requests.exceptions.HTTPError as exc:
        try:
            detail = response.json().get("detail", response.text)
        except ValueError:
            detail = response.text

        raise APIError(
            f"API error ({response.status_code}): {detail}"
        ) from exc

    except requests.exceptions.RequestException as exc:
        raise APIError(f"Request failed: {exc}") from exc


def get_users():
    return _request("GET", "/users")


def create_user(details):
    return _request("POST", "/users", json=details)


def update_user(user_id, details):
    return _request("PUT", f"/users/{user_id}", json=details)


def patch_user(user_id, changes):
    return _request("PATCH", f"/users/{user_id}", json=changes)


def reset_user_password(user_id, new_password):
    return _request(
        "PATCH",
        f"/users/{user_id}/password",
        json={"new_password": new_password},
    )


def delete_user(user_id):
    return _request("DELETE", f"/users/{user_id}")
