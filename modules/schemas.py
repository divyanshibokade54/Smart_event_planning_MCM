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


@dataclass(frozen=True)
class RegistrationIntakeData:
    """Current condition values collected during camp registration."""

    current_symptoms: str = ""
    symptom_duration_days: int = 0
    severity: int = 1
    temperature: str = ""
    blood_pressure: str = ""
    is_pregnant: bool | None = None
    emergency_contact_name: str = ""
    emergency_contact_phone: str = ""
    consent_to_notifications: bool = False
