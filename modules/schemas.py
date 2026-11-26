"""Small standard-library data objects for authentication forms."""

from dataclasses import dataclass


@dataclass(frozen=True)
class LoginData:
    """Values submitted by the login form."""

    email: str
    password: str


@dataclass(frozen=True)
class PatientRegistrationData:
    """Values submitted by patient self-registration."""

    full_name: str
    email: str
    phone: str
    password: str
