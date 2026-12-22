"""Provider-neutral LLM service for the Medical Camp Assistant.

This module deliberately has no Streamlit imports. The caller supplies the
authenticated identity and a database session, while this service owns the
provider call, tool validation, safety routing, and local fallback behavior.
"""

from __future__ import annotations

import json
import hashlib
import logging
import os
import re
import threading
import time
from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import date, datetime, time as time_type
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from crud.doctors import get_all_doctors
from crud.emergency import get_all_alerts
from crud.resources import get_all_resource_allocations, get_all_resources
from database.models import (
    CampStatus,
    CampType,
    Doctor,
    DoctorAllocation,
    EmergencyStatus,
    MedicalCamp,
    UserRole,
)
from services.dashboard_service import get_dashboard_metrics
from services.patient_service import (
    get_own_notifications,
    get_own_registrations,
    get_own_tokens,
)
from services.queue_service import get_queue, predict_waiting_time
from services.settings_service import get_setting

try:  # The dependency is optional until the project owner approves adding it.
    from openai import OpenAI
except ImportError:  # pragma: no cover - exercised only in minimal installs.
    OpenAI = None  # type: ignore[assignment,misc]


LOGGER = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parents[1]
KNOWLEDGE_DIR = PROJECT_ROOT / "chatbot" / "knowledge"
SUPPORTED_PROVIDERS = frozenset({"gemini", "groq", "openrouter", "ollama", "openai", "none"})
STAFF_ROLES = frozenset({UserRole.ADMIN.value, UserRole.COORDINATOR.value, UserRole.DOCTOR.value})


class AssistantError(Exception):
    """Base error for controlled assistant failures."""


class ToolValidationError(AssistantError):
    """Raised when a model-requested tool or argument is not allowed."""


class ToolAccessError(AssistantError):
    """Raised when the caller's role cannot use a tool."""


class ProviderConfigurationError(AssistantError):
    """Raised when an LLM provider cannot be initialized safely."""


@dataclass(frozen=True)
class ProviderConfig:
    """Credentials and endpoint settings for one provider."""

    name: str
    api_key: str = ""
    base_url: str = ""
    model: str = ""
    api_style: str = "chat"


@dataclass(frozen=True)
class LLMSettings:
    """Runtime settings loaded from environment variables."""

    provider_order: tuple[str, ...] = ("none",)
    provider_configs: Mapping[str, ProviderConfig] = field(default_factory=dict)
    timeout_seconds: float = 20.0
    max_output_tokens: int = 600
    max_tool_rounds: int = 3
    max_messages_per_minute: int = 20
    max_message_length: int = 1200
    provider_cooldown_seconds: float = 60.0
    history_turns: int = 6

    def configured_providers(self) -> tuple[ProviderConfig, ...]:
        """Return configured providers in strict sequential failover order."""

        providers: list[ProviderConfig] = []
        for name in self.provider_order:
            if name == "none":
                providers.append(ProviderConfig(name="none"))
            elif name in self.provider_configs:
                providers.append(self.provider_configs[name])
        return tuple(providers)

    @classmethod
    def from_env(cls) -> "LLMSettings":
        """Load settings without importing Streamlit or exposing secrets."""

        def integer(name: str, default: int, minimum: int = 1) -> int:
            try:
                return max(minimum, int(os.getenv(name, str(default))))
            except (TypeError, ValueError):
                return default

        try:
            timeout = max(1.0, float(os.getenv("LLM_TIMEOUT_SECONDS", "20")))
        except (TypeError, ValueError):
            timeout = 20.0

        raw_order = os.getenv("LLM_PROVIDER_ORDER", "").strip()
        if not raw_order:
            # Read the old key only as a migration bridge for existing local .env files.
            raw_order = os.getenv("LLM_PROVIDER", "none").strip()
        requested_order = [item.strip().lower() for item in raw_order.split(",") if item.strip()]
        requested_order = [item for item in requested_order if item != "none"] + ["none"]

        provider_order: list[str] = []
        provider_configs: dict[str, ProviderConfig] = {}
        for provider in requested_order:
            if provider in provider_order:
                continue
            if provider not in SUPPORTED_PROVIDERS:
                LOGGER.warning("Unsupported LLM provider=%s; skipping", provider)
                continue
            provider_order.append(provider)
            if provider == "none":
                provider_configs[provider] = ProviderConfig(name=provider)
                continue

            prefix = provider.upper()
            api_key = os.getenv(f"{prefix}_API_KEY", "").strip()
            if not api_key and not os.getenv("LLM_PROVIDER_ORDER", "").strip():
                api_key = os.getenv("LLM_API_KEY", "").strip()
            if provider != "ollama" and not api_key:
                LOGGER.info("Skipping provider=%s because its API key is missing", provider)
                continue
            base_url = os.getenv(f"{prefix}_BASE_URL", "").strip()
            model = os.getenv(f"{prefix}_MODEL", "").strip()
            api_style = os.getenv(f"{prefix}_API_STYLE", "chat").strip().lower() or "chat"
            if not os.getenv("LLM_PROVIDER_ORDER", "").strip():
                base_url = base_url or os.getenv("LLM_BASE_URL", "").strip()
                model = model or os.getenv("LLM_MODEL", "").strip()
            if api_style not in {"chat", "responses"} or (api_style == "responses" and provider != "openai"):
                LOGGER.warning("Unsupported API style for provider=%s; using chat", provider)
                api_style = "chat"
            if not model or (provider != "openai" and not base_url):
                LOGGER.info("Skipping provider=%s because its model or base URL is missing", provider)
                continue
            provider_configs[provider] = ProviderConfig(
                name=provider,
                api_key=api_key,
                base_url=base_url,
                model=model,
                api_style=api_style,
            )

        if "none" not in provider_configs:
            provider_order.append("none")
            provider_configs["none"] = ProviderConfig(name="none")

        try:
            cooldown = max(1.0, float(os.getenv("LLM_PROVIDER_COOLDOWN_SECONDS", "60")))
        except (TypeError, ValueError):
            cooldown = 60.0

        return cls(
            provider_order=tuple(provider_order),
            provider_configs=provider_configs,
            timeout_seconds=timeout,
            max_output_tokens=integer("LLM_MAX_OUTPUT_TOKENS", 600),
            max_tool_rounds=integer("LLM_MAX_TOOL_ROUNDS", 3),
            max_messages_per_minute=integer("LLM_MAX_MESSAGES_PER_MINUTE", 20),
            max_message_length=integer("LLM_MAX_MESSAGE_LENGTH", 1200),
            provider_cooldown_seconds=cooldown,
            history_turns=integer("LLM_HISTORY_TURNS", 6),
        )


@dataclass(frozen=True)
class AssistantIdentity:
    """Authenticated identity supplied by the application layer."""

    user_id: int | None = None
    role: str | None = None
    patient_id: int | None = None

    @property
    def normalized_role(self) -> str | None:
        return self.role.strip().upper() if self.role else None

    @property
    def rate_key(self) -> str:
        return f"user:{self.user_id}" if self.user_id is not None else "public"

    @classmethod
    def from_value(cls, value: "AssistantIdentity | Mapping[str, Any] | None") -> "AssistantIdentity":
        if value is None:
            return cls()
        if isinstance(value, cls):
            return value
        if not isinstance(value, Mapping):
            raise ToolValidationError("Assistant identity must be a mapping")
        return cls(
            user_id=_optional_positive_int(value.get("user_id"), "user_id"),
            role=str(value.get("role") or "").strip().upper() or None,
            patient_id=_optional_positive_int(value.get("patient_id"), "patient_id"),
        )


@dataclass(frozen=True)
class AssistantResult:
    """A response plus non-sensitive execution metadata for the UI/logging layer."""

    text: str
    source: str
    tool_names: tuple[str, ...] = ()
    used_fallback: bool = False
    provider: str | None = None
    fallback_reason: str | None = None
    followups: tuple[str, ...] = ()
    language: str = "en"


def _optional_positive_int(value: Any, field_name: str) -> int | None:
    if value in (None, ""):
        return None
    if isinstance(value, bool):
        raise ToolValidationError(f"{field_name} must be a positive integer")
    try:
        parsed = int(value)
    except (TypeError, ValueError) as exc:
        raise ToolValidationError(f"{field_name} must be a positive integer") from exc
    if parsed <= 0:
        raise ToolValidationError(f"{field_name} must be a positive integer")
    return parsed


def _bounded_string(value: Any, field_name: str, *, max_length: int = 120) -> str | None:
    if value in (None, ""):
        return None
    if not isinstance(value, str) or len(value.strip()) > max_length:
        raise ToolValidationError(f"{field_name} must be a short string")
    return value.strip()


def _enum_value(enum_type: type, value: Any, field_name: str) -> Any:
    text = _bounded_string(value, field_name, max_length=50)
    if text is None:
        return None
    try:
        return enum_type(text.upper())
    except ValueError as exc:
        allowed = ", ".join(item.value for item in enum_type)
        raise ToolValidationError(f"{field_name} must be one of: {allowed}") from exc


def _iso_date(value: Any, field_name: str) -> date | None:
    text = _bounded_string(value, field_name, max_length=10)
    if text is None:
        return None
    try:
        return date.fromisoformat(text)
    except ValueError as exc:
        raise ToolValidationError(f"{field_name} must use YYYY-MM-DD format") from exc


def _checked_args(args: Mapping[str, Any], allowed: set[str]) -> dict[str, Any]:
    if not isinstance(args, Mapping):
        raise ToolValidationError("Tool arguments must be a JSON object")
    unknown = set(args) - allowed
    if unknown:
        raise ToolValidationError(f"Unknown tool argument: {sorted(unknown)[0]}")
    return dict(args)


def _value(value: Any) -> Any:
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    if isinstance(value, (date, datetime, time_type)):
        return value.isoformat()
    if hasattr(value, "value"):
        return value.value
    return str(value)


def _camp_data(camp: MedicalCamp, *, include_description: bool = True) -> dict[str, Any]:
    location = camp.location
    data: dict[str, Any] = {
        "name": camp.name,
        "date": _human_date(camp.camp_date),
        "start_time": _human_time(camp.start_time),
        "end_time": _human_time(camp.end_time),
        "status": _human_enum(camp.status),
        "camp_type": _human_enum(camp.camp_type),
        "target_city": camp.target_city,
        "capacity": camp.capacity,
        "location": {
            "name": location.name if location else None,
            "address": location.address if location else None,
            "city": location.city if location else None,
        },
    }
    if include_description:
        data["description"] = camp.description
    return data


def _read_text(filename: str, fallback: str) -> str:
    path = KNOWLEDGE_DIR / filename
    try:
        return path.read_text(encoding="utf-8").strip()
    except OSError:
        LOGGER.warning("Knowledge file unavailable: %s", filename)
        return fallback.strip()


def _read_json(filename: str, fallback: Any) -> Any:
    try:
        return json.loads((KNOWLEDGE_DIR / filename).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        LOGGER.warning("Knowledge file unavailable or invalid: %s", filename)
        return fallback


def _language_for(message: str) -> str:
    knowledge = _read_json("assistant_intents.json", {})
    markers = knowledge.get("hinglish_markers", []) if isinstance(knowledge, Mapping) else []
    normalized = re.sub(r"[^a-z0-9 ]+", " ", message.casefold())
    words = set(normalized.split())
    return "hinglish" if any(str(marker).casefold() in words for marker in markers) else "en"


def _intent_matches(message: str, intent: str) -> bool:
    knowledge = _read_json("assistant_intents.json", {})
    patterns = knowledge.get(intent, []) if isinstance(knowledge, Mapping) else []
    for pattern in patterns:
        try:
            if re.search(str(pattern), message, flags=re.IGNORECASE):
                return True
        except re.error:
            LOGGER.warning("Invalid assistant intent pattern: %s", intent)
    return False


def _quick_replies(role: str | None, language: str) -> tuple[str, ...]:
    knowledge = _read_json("quick_replies.json", {})
    if not isinstance(knowledge, Mapping):
        return ()
    role_values = knowledge.get((role or "PUBLIC").upper(), knowledge.get("PUBLIC", []))
    if isinstance(role_values, Mapping):
        values = role_values.get(language, role_values.get("en", []))
    else:
        values = role_values
    if not isinstance(values, list):
        return ()
    return tuple(str(item) for item in values if isinstance(item, str) and item.strip())[:3]


def _knowledge_response(
    key: str,
    language: str,
    message: str,
    *,
    avoid: Sequence[str] = (),
    **values: Any,
) -> str:
    knowledge = _read_json("assistant_responses.json", {})
    entry = knowledge.get(key, {}) if isinstance(knowledge, Mapping) else {}
    variants = entry.get(language, entry.get("en", [])) if isinstance(entry, Mapping) else []
    if not isinstance(variants, list) or not variants:
        return ""
    rendered = []
    for variant in variants:
        try:
            rendered.append(str(variant).format(**values))
        except (KeyError, ValueError):
            rendered.append(str(variant))
    previous_starts = {item.splitlines()[0].strip() for item in avoid if item.strip()}
    different = [item for item in rendered if item.splitlines()[0].strip() not in previous_starts]
    choices = different or rendered
    digest = hashlib.blake2s(message.casefold().encode("utf-8"), digest_size=4).digest()
    return choices[int.from_bytes(digest, "big") % len(choices)]


def _human_enum(value: Any) -> str | None:
    if value is None:
        return None
    raw = value.value if hasattr(value, "value") else str(value)
    raw = raw.rsplit(".", 1)[-1]
    return raw.replace("_", " ").strip().title()


def _human_date(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        value = value.date()
    if isinstance(value, date):
        return value.strftime("%d %b %Y")
    try:
        return date.fromisoformat(str(value)[:10]).strftime("%d %b %Y")
    except ValueError:
        return str(value)


def _human_time(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        value = value.time()
    if isinstance(value, time_type):
        return value.strftime("%I:%M %p").lstrip("0")
    try:
        parsed = time_type.fromisoformat(str(value))
        return parsed.strftime("%I:%M %p").lstrip("0")
    except ValueError:
        return str(value)


def _emergency_words() -> tuple[str, ...]:
    path = KNOWLEDGE_DIR / "emergency_words.json"
    try:
        values = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(values, list) and all(isinstance(item, str) for item in values):
            return tuple(item.strip().lower() for item in values if item.strip())
    except (OSError, json.JSONDecodeError):
        LOGGER.warning("Emergency word list unavailable; using the safe built-in minimum")
    return ("chest pain", "cannot breathe", "unconscious", "severe bleeding")


def emergency_guidance_text() -> str:
    """Return fixed application text; this is never generated by a model."""

    return _read_text(
        "emergency_guidance.md",
        "This may be an emergency. Contact the medical camp staff or local emergency services now. "
        "Do not wait for chatbot guidance. This assistant cannot diagnose or treat medical conditions.",
    )


def assistant_safety_notice() -> str:
    """Return the UI notice from the approved assistant knowledge file."""

    value = _read_json("assistant_responses.json", {}).get("safety_notice")
    return value if isinstance(value, str) and value.strip() else "AI-generated information, not medical advice."


def is_emergency_message(message: str) -> bool:
    """Detect configured urgent phrases before any provider call."""

    normalized = re.sub(r"\s+", " ", message.casefold()).strip()
    return any(phrase in normalized for phrase in _emergency_words())


def _identity_required(identity: AssistantIdentity, *, patient: bool = False) -> None:
    if identity.user_id is None or not identity.normalized_role:
        raise ToolAccessError("This tool requires a logged-in user")
    if patient and (identity.normalized_role != UserRole.PATIENT.value or identity.patient_id is None):
        raise ToolAccessError("This tool requires the logged-in patient profile")


def _list_medical_camps(db: Session, args: Mapping[str, Any], identity: AssistantIdentity) -> dict[str, Any]:
    del identity
    values = _checked_args(args, {"status", "city", "date", "camp_type"})
    status = _enum_value(CampStatus, values.get("status"), "status")
    camp_date = _iso_date(values.get("date"), "date")
    camp_type = _enum_value(CampType, values.get("camp_type"), "camp_type")
    city = _bounded_string(values.get("city"), "city", max_length=80)
    statement = select(MedicalCamp).options(selectinload(MedicalCamp.location)).order_by(
        MedicalCamp.camp_date, MedicalCamp.name
    )
    if status is None:
        available_statuses = get_setting(db, "camp.public_available_statuses")
        status_values = [CampStatus(str(value).upper()) for value in available_statuses]
        statement = statement.where(MedicalCamp.status.in_(status_values))
    else:
        statement = statement.where(MedicalCamp.status == status)
    if camp_date is not None:
        statement = statement.where(MedicalCamp.camp_date == camp_date)
    camps = list(db.scalars(statement.limit(100)).all())
    if city:
        city_key = city.casefold()
        camps = [item for item in camps if (item.target_city or "").casefold() == city_key or (item.location and (item.location.city or "").casefold() == city_key)]
    if camp_type is not None:
        camps = [item for item in camps if item.camp_type == camp_type]
    return {"count": len(camps), "camps": [_camp_data(item) for item in camps[:10]]}


def _get_camp_details(db: Session, args: Mapping[str, Any], identity: AssistantIdentity) -> dict[str, Any]:
    del identity
    values = _checked_args(args, {"camp_name"})
    camp_name = _bounded_string(values.get("camp_name"), "camp_name", max_length=150)
    if not camp_name:
        raise ToolValidationError("camp_name is required")
    camps = list(
        db.scalars(
            select(MedicalCamp)
            .options(selectinload(MedicalCamp.location))
            .where(MedicalCamp.name.ilike(f"%{camp_name}%"))
            .order_by(MedicalCamp.name)
            .limit(5)
        ).all()
    )
    if not camps:
        return {"found": False, "message": "Camp not found"}
    exact = [camp for camp in camps if camp.name.casefold() == camp_name.casefold()]
    if len(exact) == 1:
        camps = exact
    if len(camps) > 1:
        return {"found": False, "ambiguous": True, "camp_names": [camp.name for camp in camps]}
    return {"found": True, "camp": _camp_data(camps[0])}


def _list_active_doctors(db: Session, args: Mapping[str, Any], identity: AssistantIdentity) -> dict[str, Any]:
    del identity
    values = _checked_args(args, {"specialization"})
    specialization = _bounded_string(values.get("specialization"), "specialization", max_length=100)
    doctors = get_all_doctors(db, is_active=True, limit=50)
    if specialization:
        key = specialization.casefold()
        doctors = [item for item in doctors if item.specialization and item.specialization.name.casefold() == key]
    return {
        "count": min(len(doctors), 10),
        "doctors": [
            {
                "name": item.full_name,
                "specialization": _human_enum(item.specialization.name) if item.specialization else None,
                "experience_years": item.experience_years,
            }
            for item in doctors[:10]
        ],
    }


def _get_camp_doctor_allocations(
    db: Session,
    args: Mapping[str, Any],
    identity: AssistantIdentity,
) -> dict[str, Any]:
    del identity
    values = _checked_args(args, {"camp_name"})
    camp_name = _bounded_string(values.get("camp_name"), "camp_name", max_length=150)
    if not camp_name:
        raise ToolValidationError("camp_name is required")
    camps = list(
        db.scalars(
            select(MedicalCamp)
            .where(MedicalCamp.name.ilike(f"%{camp_name}%"))
            .order_by(MedicalCamp.name)
            .limit(5)
        ).all()
    )
    if not camps:
        return {"found": False, "camp_name": camp_name}
    exact = [camp for camp in camps if camp.name.casefold() == camp_name.casefold()]
    if exact:
        camps = exact
    if len(camps) > 1:
        return {"found": False, "ambiguous": True, "camp_names": [camp.name for camp in camps]}
    camp = camps[0]
    allocations = list(
        db.scalars(
            select(DoctorAllocation)
            .options(selectinload(DoctorAllocation.doctor).selectinload(Doctor.specialization))
            .where(DoctorAllocation.camp_id == camp.id)
            .order_by(DoctorAllocation.id)
        ).all()
    )
    return {
        "found": True,
        "camp_name": camp.name,
        "doctors": [
            {
                "name": item.doctor.full_name,
                "specialization": _human_enum(item.doctor.specialization.name) if item.doctor.specialization else None,
                "room": item.room_label,
            }
            for item in allocations
            if item.doctor.is_active
        ],
    }


def _get_camp_resources_summary(db: Session, args: Mapping[str, Any], identity: AssistantIdentity) -> dict[str, Any]:
    _identity_required(identity)
    if identity.normalized_role not in STAFF_ROLES:
        raise ToolAccessError("Only staff roles can view camp resource summaries")
    values = _checked_args(args, {"camp_name"})
    camp_name = _bounded_string(values.get("camp_name"), "camp_name", max_length=150)
    if not camp_name:
        raise ToolValidationError("camp_name is required")
    camp = db.scalar(select(MedicalCamp).where(MedicalCamp.name.ilike(camp_name)))
    if camp is None:
        return {"found": False, "camp_name": camp_name, "resources": []}
    allocations = get_all_resource_allocations(db, camp_id=camp.id, limit=20)
    return {
        "found": True,
        "camp_name": camp.name,
        "resources": [
            {
                "name": allocation.resource.name,
                "category": _human_enum(allocation.resource.category),
                "allocated_quantity": allocation.quantity,
                "unit": allocation.resource.unit,
                "remaining_quantity": allocation.resource.quantity_available,
            }
            for allocation in allocations
        ],
    }


def _registration_data(db: Session, registration: Any) -> dict[str, Any]:
    token = registration.token
    token_data = None
    if token:
        wait_minutes, _ = predict_waiting_time(db, token.id)
        queue = get_queue(db, token.camp_id)
        queue_position = next((index for index, queued in enumerate(queue, start=1) if queued.id == token.id), None)
        token_data = {
            "number": token.token_number,
            "priority": _human_enum(token.priority),
            "status": _human_enum(token.status),
            "queue_position": queue_position,
            "predicted_wait_minutes": wait_minutes,
        }
    return {
        "camp": _camp_data(registration.camp, include_description=False),
        "status": _human_enum(registration.status),
        "patient_type": _human_enum(registration.patient_type),
        "registered_at": _human_date(registration.registered_at),
        "token": token_data,
    }


def _get_my_registrations(db: Session, args: Mapping[str, Any], identity: AssistantIdentity) -> dict[str, Any]:
    if args:
        raise ToolValidationError("get_my_registrations accepts no arguments")
    _identity_required(identity, patient=True)
    registrations = get_own_registrations(db, identity.patient_id, identity.patient_id)  # type: ignore[arg-type]
    return {"count": len(registrations), "registrations": [_registration_data(db, item) for item in registrations[:10]]}


def _get_my_token_status(db: Session, args: Mapping[str, Any], identity: AssistantIdentity) -> dict[str, Any]:
    if args:
        raise ToolValidationError("get_my_token_status accepts no arguments")
    _identity_required(identity, patient=True)
    tokens = get_own_tokens(db, identity.patient_id, identity.patient_id)  # type: ignore[arg-type]
    rows = []
    for token in tokens[:10]:
        wait_minutes, _ = predict_waiting_time(db, token.id)
        queue = get_queue(db, token.camp_id)
        queue_position = next((index for index, queued in enumerate(queue, start=1) if queued.id == token.id), None)
        rows.append(
            {
                "token_number": token.token_number,
                "camp": token.camp.name,
                "status": _human_enum(token.status),
                "priority": _human_enum(token.priority),
                "queue_position": queue_position,
                "predicted_wait_minutes": wait_minutes,
            }
        )
    return {"count": len(rows), "tokens": rows}


def _get_my_notifications(db: Session, args: Mapping[str, Any], identity: AssistantIdentity) -> dict[str, Any]:
    if args:
        raise ToolValidationError("get_my_notifications accepts no arguments")
    _identity_required(identity, patient=True)
    notifications = get_own_notifications(db, identity.user_id, identity.user_id)  # type: ignore[arg-type]
    return {
        "count": min(len(notifications), 10),
        "notifications": [
            {
                "camp": item.alert.camp.name if item.alert and item.alert.camp else None,
                "severity": _human_enum(item.alert.severity) if item.alert else None,
                "status": _human_enum(item.alert.status) if item.alert else None,
                "message": item.alert.description if item.alert else None,
                "sent_at": _human_date(item.sent_at),
                "is_read": item.is_read,
            }
            for item in notifications[:10]
        ],
    }


def _get_my_queue(db: Session, args: Mapping[str, Any], identity: AssistantIdentity) -> dict[str, Any]:
    if args:
        raise ToolValidationError("get_my_queue accepts no arguments")
    _identity_required(identity)
    if identity.normalized_role != UserRole.DOCTOR.value:
        raise ToolAccessError("Only doctors can view their queue")
    doctor = db.scalar(select(Doctor).where(Doctor.user_id == identity.user_id))
    if doctor is None:
        return {"doctor_found": False, "queues": []}
    allocations = list(db.scalars(select(DoctorAllocation).where(DoctorAllocation.doctor_id == doctor.id)).all())
    queues = []
    for allocation in allocations[:10]:
        queues.append(
            {
                "camp": allocation.camp.name,
                "tokens": [
                    {
                        "token_number": token.token_number,
                        "status": _human_enum(token.status),
                        "priority": _human_enum(token.priority),
                    }
                    for token in get_queue(db, allocation.camp_id)[:20]
                ],
            }
        )
    return {"doctor_found": True, "doctor": doctor.full_name, "queues": queues}


def _get_dashboard_summary(db: Session, args: Mapping[str, Any], identity: AssistantIdentity) -> dict[str, Any]:
    if args:
        raise ToolValidationError("get_dashboard_summary accepts no arguments")
    _identity_required(identity)
    if identity.normalized_role not in {UserRole.ADMIN.value, UserRole.COORDINATOR.value}:
        raise ToolAccessError("Only administrators and coordinators can view this summary")
    return {"role": _human_enum(identity.normalized_role), "summary": get_dashboard_metrics(db)}


def _get_open_alerts(db: Session, args: Mapping[str, Any], identity: AssistantIdentity) -> dict[str, Any]:
    if args:
        raise ToolValidationError("get_open_alerts accepts no arguments")
    _identity_required(identity)
    if identity.normalized_role not in {UserRole.ADMIN.value, UserRole.COORDINATOR.value}:
        raise ToolAccessError("Only administrators and coordinators can view open alerts")
    alerts = get_all_alerts(db, status=EmergencyStatus.OPEN, limit=20)
    return {
        "count": len(alerts),
        "alerts": [
            {
                "camp": item.camp.name if item.camp else None,
                "severity": _human_enum(item.severity),
                "status": _human_enum(item.status),
                "description": item.description,
                "created_at": f"{_human_date(item.created_at)} {_human_time(item.created_at)}" if item.created_at else None,
            }
            for item in alerts
        ],
    }


def _search_help_knowledge(db: Session, args: Mapping[str, Any], identity: AssistantIdentity) -> dict[str, Any]:
    del db, identity
    values = _checked_args(args, {"query"})
    query = _bounded_string(values.get("query"), "query", max_length=240)
    if not query:
        raise ToolValidationError("query is required")
    document = _read_text("help.md", "No help content is configured.")
    sections = [section.strip() for section in re.split(r"\n(?=##? )", document) if section.strip()]
    terms = set(re.findall(r"[a-z0-9]+", query.casefold()))
    ranked = sorted(
        sections,
        key=lambda section: sum(term in section.casefold() for term in terms),
        reverse=True,
    )
    matches = [section[:900] for section in ranked[:3] if any(term in section.casefold() for term in terms)]
    if not matches:
        matches = [document[:900]]
    return {"matches": matches}


def _emergency_guidance(db: Session, args: Mapping[str, Any], identity: AssistantIdentity) -> dict[str, Any]:
    del db, args, identity
    return {"guidance": emergency_guidance_text()}


TOOL_HANDLERS: dict[str, Callable[[Session, Mapping[str, Any], AssistantIdentity], dict[str, Any]]] = {
    "list_medical_camps": _list_medical_camps,
    "get_camp_details": _get_camp_details,
    "list_active_doctors": _list_active_doctors,
    "get_camp_doctor_allocations": _get_camp_doctor_allocations,
    "get_camp_resources_summary": _get_camp_resources_summary,
    "get_my_registrations": _get_my_registrations,
    "get_my_token_status": _get_my_token_status,
    "get_my_notifications": _get_my_notifications,
    "get_my_queue": _get_my_queue,
    "get_dashboard_summary": _get_dashboard_summary,
    "get_open_alerts": _get_open_alerts,
    "search_help_knowledge": _search_help_knowledge,
    "emergency_guidance": _emergency_guidance,
}

PUBLIC_TOOLS = frozenset({
    "list_medical_camps", "get_camp_details", "list_active_doctors",
    "get_camp_doctor_allocations", "search_help_knowledge", "emergency_guidance",
})
TOOL_ROLES = {
    "get_camp_resources_summary": STAFF_ROLES,
    "get_my_registrations": frozenset({UserRole.PATIENT.value}),
    "get_my_token_status": frozenset({UserRole.PATIENT.value}),
    "get_my_notifications": frozenset({UserRole.PATIENT.value}),
    "get_my_queue": frozenset({UserRole.DOCTOR.value}),
    "get_dashboard_summary": frozenset({UserRole.ADMIN.value, UserRole.COORDINATOR.value}),
    "get_open_alerts": frozenset({UserRole.ADMIN.value, UserRole.COORDINATOR.value}),
}


def _tool_schema(name: str, description: str, properties: Mapping[str, Any], required: Sequence[str]) -> dict[str, Any]:
    return {
        "type": "function",
        "name": name,
        "description": description,
        "strict": True,
        "parameters": {
            "type": "object",
            "properties": dict(properties),
            "required": list(required),
            "additionalProperties": False,
        },
    }


NULLABLE_STRING = {"type": ["string", "null"]}
NULLABLE_INTEGER = {"type": ["integer", "null"]}
ASSISTANT_TOOLS = [
    _tool_schema(
        "list_medical_camps",
        "List public medical camps. Use null for filters the user did not provide.",
        {"status": NULLABLE_STRING, "city": NULLABLE_STRING, "date": NULLABLE_STRING, "camp_type": NULLABLE_STRING},
        ("status", "city", "date", "camp_type"),
    ),
    _tool_schema("get_camp_details", "Get public details for one medical camp by its name.", {"camp_name": {"type": "string"}}, ("camp_name",)),
    _tool_schema("list_active_doctors", "List active doctors without private contact details.", {"specialization": NULLABLE_STRING}, ("specialization",)),
    _tool_schema("get_camp_doctor_allocations", "List assigned doctors for a named camp. If the user has not named a camp, ask which camp first.", {"camp_name": {"type": "string"}}, ("camp_name",)),
    _tool_schema("get_camp_resources_summary", "Get resource allocations for a named camp; staff only.", {"camp_name": {"type": "string"}}, ("camp_name",)),
    _tool_schema("get_my_registrations", "Get only the logged-in patient's camp registrations.", {}, ()),
    _tool_schema("get_my_token_status", "Get only the logged-in patient's tokens and predicted waiting time.", {}, ()),
    _tool_schema("get_my_notifications", "Get only the logged-in patient's notifications.", {}, ()),
    _tool_schema("get_my_queue", "Get the logged-in doctor's assigned queue without patient details.", {}, ()),
    _tool_schema("get_dashboard_summary", "Get a high-level operational summary for an admin or coordinator.", {}, ()),
    _tool_schema("get_open_alerts", "Get active emergency alerts for an admin or coordinator.", {}, ()),
    _tool_schema("search_help_knowledge", "Search the approved Medical Camp Assistant help content.", {"query": {"type": "string"}}, ("query",)),
    _tool_schema("emergency_guidance", "Return fixed emergency guidance. Never generate medical advice.", {}, ()),
]


_RATE_BUCKETS: dict[str, deque[float]] = defaultdict(deque)
_RATE_LOCK = threading.Lock()
_PROVIDER_COOLDOWNS: dict[str, float] = {}
_PROVIDER_COOLDOWN_LOCK = threading.Lock()


def _enforce_rate_limit(identity: AssistantIdentity, settings: LLMSettings) -> None:
    now = time.monotonic()
    cutoff = now - 60.0
    with _RATE_LOCK:
        bucket = _RATE_BUCKETS[identity.rate_key]
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        if len(bucket) >= settings.max_messages_per_minute:
            raise AssistantError("The assistant is receiving too many messages. Please try again shortly.")
        bucket.append(now)


def _validate_message(message: str, settings: LLMSettings) -> str:
    if not isinstance(message, str):
        raise AssistantError("Message must be text")
    message = message.strip()
    if not message:
        raise AssistantError("Message cannot be empty")
    if len(message) > settings.max_message_length:
        raise AssistantError(f"Message is limited to {settings.max_message_length} characters")
    return message


def _provider_is_on_cooldown(provider: str) -> bool:
    with _PROVIDER_COOLDOWN_LOCK:
        return _PROVIDER_COOLDOWNS.get(provider, 0.0) > time.monotonic()


def _cooldown_provider(provider: str, seconds: float) -> None:
    with _PROVIDER_COOLDOWN_LOCK:
        _PROVIDER_COOLDOWNS[provider] = time.monotonic() + seconds


def _exception_status_code(error: Exception) -> int | None:
    status_code = getattr(error, "status_code", None)
    if status_code is None:
        response = getattr(error, "response", None)
        status_code = getattr(response, "status_code", None)
    try:
        return int(status_code) if status_code is not None else None
    except (TypeError, ValueError):
        return None


def _classify_provider_error(error: Exception) -> str:
    """Classify common provider failures without depending on SDK exception classes."""

    error_name = type(error).__name__.casefold()
    error_text = str(error).casefold()
    status_code = _exception_status_code(error)
    if status_code == 429 or "rate" in error_name or "rate limit" in error_text or "too many requests" in error_text:
        return "rate_limit"
    if status_code in {401, 403} or "auth" in error_name or "api key" in error_text or "unauthorized" in error_text:
        return "authentication"
    if "timeout" in error_name or "timed out" in error_text or "timeout" in error_text:
        return "timeout"
    if status_code == 404 or "notfound" in error_name or "not found" in error_text:
        return "not_found"
    tool_words = ("tool", "function calling", "function_call")
    support_words = ("unsupported", "not support", "not allowed", "unknown parameter", "invalid")
    if any(word in error_text for word in tool_words) and any(word in error_text for word in support_words):
        return "tool_calling_unsupported"
    return "provider_error"


def _allowed_tools(identity: AssistantIdentity) -> set[str]:
    allowed = set(PUBLIC_TOOLS)
    if identity.normalized_role:
        for tool_name, roles in TOOL_ROLES.items():
            if identity.normalized_role in roles:
                allowed.add(tool_name)
    return allowed


def tools_for_identity(identity: AssistantIdentity | Mapping[str, Any] | None = None) -> list[dict[str, Any]]:
    """Return only the tool schemas available to this caller."""

    resolved_identity = AssistantIdentity.from_value(identity)
    allowed = _allowed_tools(resolved_identity)
    return [tool for tool in ASSISTANT_TOOLS if tool["name"] in allowed]


def execute_tool(name: str, arguments: Mapping[str, Any], db: Session, identity: AssistantIdentity | Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Validate access and execute one narrow, read-only tool."""

    resolved_identity = AssistantIdentity.from_value(identity)
    if name not in TOOL_HANDLERS:
        LOGGER.warning("assistant_tool_rejected name=%s reason=unknown", name)
        raise ToolValidationError("Unknown assistant tool")
    if name not in _allowed_tools(resolved_identity):
        LOGGER.warning("assistant_tool_rejected name=%s reason=access role=%s", name, resolved_identity.normalized_role or "PUBLIC")
        raise ToolAccessError("You do not have access to that assistant tool")
    LOGGER.info("assistant_tool_started name=%s role=%s", name, resolved_identity.normalized_role or "PUBLIC")
    try:
        result = TOOL_HANDLERS[name](db, arguments, resolved_identity)
        json.dumps(result)
        return result
    except (AssistantError, ValueError):
        LOGGER.warning("assistant_tool_failed name=%s reason=validation_or_access", name)
        raise
    except Exception:
        LOGGER.exception("assistant_tool_failed name=%s reason=internal", name)
        raise AssistantError("The assistant tool could not complete")


def _item_value(item: Any, key: str, default: Any = None) -> Any:
    if isinstance(item, Mapping):
        return item.get(key, default)
    return getattr(item, key, default)


def _response_output(response: Any) -> list[Any]:
    output = _item_value(response, "output", [])
    return list(output or [])


def _function_calls(response: Any) -> list[Any]:
    output = _response_output(response)
    if output:
        return [item for item in output if _item_value(item, "type") == "function_call"]
    choices = _item_value(response, "choices", []) or []
    if not choices:
        return []
    message = _item_value(choices[0], "message")
    return list(_item_value(message, "tool_calls", []) or [])


def _response_text(response: Any) -> str:
    text = _item_value(response, "output_text", "")
    if callable(text):
        text = text()
    if text:
        return str(text).strip()
    choices = _item_value(response, "choices", []) or []
    if not choices:
        return ""
    message = _item_value(choices[0], "message")
    return str(_item_value(message, "content", "") or "").strip()


def _build_client(provider: ProviderConfig, settings: LLMSettings) -> Any:
    if OpenAI is None:
        raise ProviderConfigurationError("The optional OpenAI SDK is not installed")
    kwargs: dict[str, Any] = {"timeout": settings.timeout_seconds}
    if provider.api_key:
        kwargs["api_key"] = provider.api_key
    elif provider.name == "ollama":
        kwargs["api_key"] = "ollama"
    if provider.base_url:
        kwargs["base_url"] = provider.base_url
    return OpenAI(**kwargs)


def _conversation_messages(
    message: str,
    history: Sequence[Mapping[str, Any]] | None,
    settings: LLMSettings,
    prompt: str,
) -> list[dict[str, str]]:
    prior_messages: list[dict[str, str]] = []
    for item in list(history or []):
        if not isinstance(item, Mapping):
            continue
        role = str(item.get("role", "")).strip().lower()
        content = item.get("content")
        if role in {"user", "assistant"} and isinstance(content, str) and content.strip():
            prior_messages.append({"role": role, "content": content.strip()[:2000]})
    prior_messages = prior_messages[-(settings.history_turns * 2):]
    return [
        {"role": "system", "content": prompt},
        *prior_messages,
        {"role": "user", "content": message},
    ]


def _chat_tools(identity: AssistantIdentity) -> list[dict[str, Any]]:
    """Convert the shared tool schemas to Chat Completions format."""

    return [
        {
            "type": "function",
            "function": {
                "name": tool["name"],
                "description": tool["description"],
                "parameters": tool["parameters"],
            },
        }
        for tool in tools_for_identity(identity)
    ]


def _chat_tool_call_parts(call: Any) -> tuple[str, str, str]:
    function = _item_value(call, "function")
    name = _item_value(function, "name")
    call_id = _item_value(call, "id")
    raw_arguments = _item_value(function, "arguments", "{}")
    if not isinstance(name, str) or not isinstance(call_id, str):
        raise ToolValidationError("Malformed assistant tool call")
    if not isinstance(raw_arguments, (str, Mapping)):
        raise ToolValidationError("Assistant tool arguments must be JSON")
    return name, call_id, raw_arguments


def _assistant_tool_call_message(message: Any, calls: Sequence[Any]) -> dict[str, Any]:
    content = _item_value(message, "content")
    assistant_message: dict[str, Any] = {"role": "assistant", "content": content}
    assistant_message["tool_calls"] = []
    for call in calls:
        name, call_id, raw_arguments = _chat_tool_call_parts(call)
        if not isinstance(raw_arguments, str):
            raw_arguments = json.dumps(raw_arguments)
        assistant_message["tool_calls"].append(
            {
                "id": call_id,
                "type": "function",
                "function": {"name": name, "arguments": raw_arguments},
            }
        )
    return assistant_message


def _responses_provider_response(
    message: str,
    db: Session,
    identity: AssistantIdentity,
    provider: ProviderConfig,
    settings: LLMSettings,
    history: Sequence[Mapping[str, Any]] | None,
    client: Any,
    prompt: str,
) -> AssistantResult:
    messages = _conversation_messages(message, history, settings, prompt)
    input_items = messages[1:]
    used_tools: list[str] = []
    for _round in range(settings.max_tool_rounds + 1):
        response = client.responses.create(
            model=provider.model,
            instructions=prompt,
            input=input_items,
            tools=tools_for_identity(identity),
            max_output_tokens=settings.max_output_tokens,
        )
        calls = [item for item in _response_output(response) if _item_value(item, "type") == "function_call"]
        if not calls:
            text = _response_text(response)
            if not text:
                raise AssistantError("The LLM returned no text")
            return AssistantResult(text=text, source="llm", tool_names=tuple(used_tools), provider=provider.name)
        if len(used_tools) + len(calls) > settings.max_tool_rounds:
            raise AssistantError("The assistant reached its tool-call limit")
        input_items.extend(_response_output(response))
        for call in calls:
            name = _item_value(call, "name")
            call_id = _item_value(call, "call_id")
            raw_arguments = _item_value(call, "arguments", "{}")
            if not isinstance(name, str) or not isinstance(call_id, str):
                raise ToolValidationError("Malformed assistant tool call")
            try:
                arguments = json.loads(raw_arguments) if isinstance(raw_arguments, str) else raw_arguments
            except json.JSONDecodeError as exc:
                raise ToolValidationError("Assistant tool arguments are not valid JSON") from exc
            result = execute_tool(name, arguments, db, identity)
            used_tools.append(name)
            input_items.append({"type": "function_call_output", "call_id": call_id, "output": json.dumps(result)})
    raise AssistantError("The assistant could not complete the request")


def _chat_provider_response(
    message: str,
    db: Session,
    identity: AssistantIdentity,
    provider: ProviderConfig,
    settings: LLMSettings,
    history: Sequence[Mapping[str, Any]] | None,
    client: Any,
    prompt: str,
) -> AssistantResult:
    messages: list[dict[str, Any]] = _conversation_messages(message, history, settings, prompt)
    used_tools: list[str] = []
    for _round in range(settings.max_tool_rounds + 1):
        response = client.chat.completions.create(
            model=provider.model,
            messages=messages,
            tools=_chat_tools(identity),
            max_tokens=settings.max_output_tokens,
        )
        choices = _item_value(response, "choices", []) or []
        if not choices:
            raise AssistantError("The LLM returned no choices")
        assistant_message = _item_value(choices[0], "message")
        calls = list(_item_value(assistant_message, "tool_calls", []) or [])
        if not calls:
            text = str(_item_value(assistant_message, "content", "") or "").strip()
            if not text:
                raise AssistantError("The LLM returned no text")
            return AssistantResult(text=text, source="llm", tool_names=tuple(used_tools), provider=provider.name)
        if len(used_tools) + len(calls) > settings.max_tool_rounds:
            raise AssistantError("The assistant reached its tool-call limit")
        messages.append(_assistant_tool_call_message(assistant_message, calls))
        for call in calls:
            name, call_id, raw_arguments = _chat_tool_call_parts(call)
            try:
                arguments = json.loads(raw_arguments) if isinstance(raw_arguments, str) else raw_arguments
            except json.JSONDecodeError as exc:
                raise ToolValidationError("Assistant tool arguments are not valid JSON") from exc
            result = execute_tool(name, arguments, db, identity)
            used_tools.append(name)
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call_id,
                    "content": json.dumps(result, ensure_ascii=True),
                }
            )
    raise AssistantError("The assistant could not complete the request")


def _provider_response(
    message: str,
    db: Session,
    identity: AssistantIdentity,
    provider: ProviderConfig,
    settings: LLMSettings,
    history: Sequence[Mapping[str, Any]] | None,
    client: Any | None,
) -> AssistantResult:
    provider_client = client or _build_client(provider, settings)
    prompt = _read_text("system_prompt.md", "Answer only from approved tools. Do not diagnose or invent data.")
    if provider.name == "openai" and provider.api_style == "responses":
        return _responses_provider_response(message, db, identity, provider, settings, history, provider_client, prompt)
    return _chat_provider_response(message, db, identity, provider, settings, history, provider_client, prompt)


def assistant_provider_label(result: AssistantResult) -> str:
    """Return the short, non-sensitive attribution shown beneath an answer."""

    if result.source == "emergency":
        return "safety guidance"
    if result.source == "assistant_error":
        return "assistant error"
    if result.source == "tool":
        return "application tools"
    if result.provider and result.provider != "none" and result.source == "llm":
        return result.provider
    return "keyword fallback"


def _format_patient_answer(
    tool_name: str,
    data: Mapping[str, Any],
    message: str,
    language: str,
    avoid: Sequence[str] = (),
) -> str:
    if tool_name == "get_my_token_status":
        tokens = data.get("tokens", [])
        if not tokens:
            return _knowledge_response("patient_no_token", language, message, avoid=avoid)
        row_templates = _read_json("assistant_responses.json", {}).get("patient_token_row", {})
        variants = row_templates.get(language, row_templates.get("en", [])) if isinstance(row_templates, Mapping) else []
        rows = []
        for token in tokens[:4]:
            row = variants[0].format(
                number=token.get("token_number"),
                camp=token.get("camp"),
                status=token.get("status"),
                position=token.get("queue_position") if token.get("queue_position") is not None else _knowledge_response("patient_not_queued", language, message),
                wait=token.get("predicted_wait_minutes") if token.get("predicted_wait_minutes") is not None else _knowledge_response("patient_wait_unavailable", language, message),
            ) if variants else str(token)
            rows.append(f"- {row}")
        return _knowledge_response("patient_tokens", language, message, avoid=avoid, rows="\n".join(rows))

    if tool_name == "get_my_registrations":
        registrations = data.get("registrations", [])
        if not registrations:
            return _knowledge_response("patient_no_registrations", language, message, avoid=avoid)
        variants = _read_json("assistant_responses.json", {}).get("patient_registration_row", {})
        variants = variants.get(language, variants.get("en", [])) if isinstance(variants, Mapping) else []
        rows = [
            "- " + variants[0].format(
                camp=item["camp"]["name"],
                status=item["status"],
                token=(item.get("token") or {}).get("number") or _knowledge_response("patient_token_unissued", language, message),
                position=(item.get("token") or {}).get("queue_position") or _knowledge_response("patient_not_queued", language, message),
                wait=(item.get("token") or {}).get("predicted_wait_minutes") if (item.get("token") or {}).get("predicted_wait_minutes") is not None else _knowledge_response("patient_wait_unavailable", language, message),
            )
            for item in registrations[:4]
        ] if variants else []
        return _knowledge_response("patient_registrations", language, message, avoid=avoid, rows="\n".join(rows))

    notifications = data.get("notifications", [])
    if not notifications:
        return _knowledge_response("patient_no_notifications", language, message, avoid=avoid)
    variants = _read_json("assistant_responses.json", {}).get("patient_notification_row", {})
    variants = variants.get(language, variants.get("en", [])) if isinstance(variants, Mapping) else []
    rows = [
        "- " + variants[0].format(camp=item.get("camp") or "camp update", date=item.get("sent_at") or "date unavailable", message=item.get("message") or "Update available")
        for item in notifications[:4]
    ] if variants else []
    unread = sum(1 for item in notifications if not item.get("is_read"))
    return _knowledge_response("patient_notifications", language, message, avoid=avoid, rows="\n".join(rows), unread=unread)


def _camp_names_for_message(db: Session, message: str, history: Sequence[Mapping[str, Any]] | None) -> tuple[str | None, tuple[str, ...]]:
    lowered = message.casefold()
    requested_status = None
    if re.search(r"\bcompleted\b", lowered):
        requested_status = "COMPLETED"
    elif re.search(r"\bcancelled|canceled\b", lowered):
        requested_status = "CANCELLED"
    args = {"status": requested_status, "city": None, "date": None, "camp_type": None}
    camps = execute_tool("list_medical_camps", args, db)
    names = tuple(str(item["name"]) for item in camps.get("camps", []))
    contexts = [message]
    contexts.extend(str(item.get("content", "")) for item in reversed(list(history or [])) if item.get("role") == "user")
    for context in contexts:
        matches = [name for name in names if name.casefold() in context.casefold()]
        if matches:
            return max(matches, key=len), names
    return None, names


def _camp_allocation_answer(
    db: Session,
    message: str,
    identity: AssistantIdentity,
    history: Sequence[Mapping[str, Any]] | None,
    language: str,
    avoid: Sequence[str] = (),
) -> tuple[str, tuple[str, ...], tuple[str, ...]]:
    camp_name, names = _camp_names_for_message(db, message, history)
    if not camp_name:
        quick_replies = list(names[:3])
        if len(quick_replies) < 2:
            quick_replies.extend(reply for reply in _quick_replies(identity.normalized_role, language) if reply not in quick_replies)
        quick_replies = tuple(quick_replies[:3])
        list_text = ", ".join(quick_replies) if quick_replies else ""
        return _knowledge_response("camp_allocation_clarify", language, message, avoid=avoid, camp_names=list_text), ("list_medical_camps",), quick_replies
    data = execute_tool("get_camp_doctor_allocations", {"camp_name": camp_name}, db, identity)
    if not data.get("found"):
        return _knowledge_response("camp_allocation_not_found", language, message, avoid=avoid), ("get_camp_doctor_allocations",), names[:3]
    doctors = data.get("doctors", [])
    if not doctors:
        answer = _knowledge_response("camp_allocation_empty", language, message, avoid=avoid, camp=camp_name)
    else:
        row_templates = _read_json("assistant_responses.json", {}).get("camp_doctor_row", {})
        variants = row_templates.get(language, row_templates.get("en", [])) if isinstance(row_templates, Mapping) else []
        rows = [
            "- " + variants[0].format(
                name=item.get("name"),
                specialization=item.get("specialization") or _knowledge_response("doctor_specialization_unspecified", language, message),
                room=item.get("room") or _knowledge_response("doctor_room_unlisted", language, message),
            )
            for item in doctors[:4]
        ] if variants else []
        answer = _knowledge_response("camp_allocation_result", language, message, avoid=avoid, camp=camp_name, rows="\n".join(rows))
    return answer, ("get_camp_doctor_allocations",), _quick_replies(identity.normalized_role, language)


def _application_answer(
    message: str,
    db: Session,
    identity: AssistantIdentity,
    history: Sequence[Mapping[str, Any]] | None,
) -> AssistantResult | None:
    language = _language_for(message)
    role = identity.normalized_role
    followups = _quick_replies(role, language)
    avoid = tuple(
        str(item.get("content", ""))
        for item in reversed(list(history or []))
        if item.get("role") == "assistant" and isinstance(item.get("content"), str)
    )[:1]
    if role == UserRole.PATIENT.value and identity.user_id is not None and identity.patient_id is not None:
        patient_intents = (
            ("patient_notifications", "get_my_notifications"),
            ("patient_registrations", "get_my_registrations"),
            ("patient_tokens", "get_my_token_status"),
        )
        for intent, tool_name in patient_intents:
            if _intent_matches(message, intent):
                data = execute_tool(tool_name, {}, db, identity)
                answer = _format_patient_answer(tool_name, data, message, language, avoid)
                return AssistantResult(answer, "tool", (tool_name,), followups=followups, language=language)

    allocation_asked = _intent_matches(message, "doctor_camp_allocations")
    selected_camp_reply = any(
        str(reply).casefold() == message.casefold()
        for item in reversed(list(history or []))
        if item.get("role") == "assistant"
        for reply in item.get("followups", [])
    )
    if selected_camp_reply and history:
        latest_assistant = next((item for item in reversed(history) if item.get("role") == "assistant"), {})
        allocation_asked = allocation_asked or _intent_matches(str(latest_assistant.get("content", "")), "doctor_camp_allocations")
    if not allocation_asked and history:
        allocation_asked = bool(re.search(r"\bthere\b|\bthose doctors\b|\baur doctors\b", message.casefold())) and any(
            _intent_matches(str(item.get("content", "")), "doctor_camp_allocations") for item in history if item.get("role") == "user"
        )
    if allocation_asked:
        answer, tool_names, camp_replies = _camp_allocation_answer(db, message, identity, history, language, avoid)
        return AssistantResult(answer, "tool", tool_names, followups=camp_replies or followups, language=language)
    return None


def _unknown_answer(
    message: str,
    role: str | None,
    language: str,
    avoid: Sequence[str] = (),
) -> AssistantResult:
    followups = _quick_replies(role, language)
    capabilities = "; ".join(followups)
    answer = _knowledge_response("unknown", language, message, avoid=avoid, capabilities=capabilities)
    return AssistantResult(answer, "keyword", provider="none", followups=followups, language=language)


def assistant_fallback_notice(result: AssistantResult) -> str:
    """Return a short explanation when the local keyword assistant answered."""

    if result.source not in {"keyword", "fallback"} and not result.used_fallback:
        return ""
    reason = result.fallback_reason or "the configured local assistant was selected"
    return f"Using the local assistant because {reason}."


def get_assistant_response(
    message: str,
    db: Session,
    identity: AssistantIdentity | Mapping[str, Any] | None = None,
    *,
    history: Sequence[Mapping[str, Any]] | None = None,
    settings: LLMSettings | None = None,
    client: Any | None = None,
    clients: Mapping[str, Any] | None = None,
) -> AssistantResult:
    """Return an emergency, sequential provider, or safe local-fallback response."""

    resolved_settings = settings or LLMSettings.from_env()
    resolved_identity = AssistantIdentity.from_value(identity)
    clean_message = _validate_message(message, resolved_settings)
    _enforce_rate_limit(resolved_identity, resolved_settings)

    if is_emergency_message(clean_message):
        return AssistantResult(text=emergency_guidance_text(), source="emergency")

    application_result = _application_answer(clean_message, db, resolved_identity, history)
    if application_result is not None:
        return application_result

    provider_failed = False
    fallback_reasons: list[str] = []
    for provider in resolved_settings.configured_providers():
        if provider.name == "none":
            reason = "; ".join(fallback_reasons) or "no remote LLM provider is configured"
            language = _language_for(clean_message)
            previous = tuple(
                str(item.get("content", ""))
                for item in reversed(list(history or []))
                if item.get("role") == "assistant" and isinstance(item.get("content"), str)
            )[:1]
            fallback = _unknown_answer(clean_message, resolved_identity.normalized_role, language, previous)
            return AssistantResult(
                text=fallback.text,
                source="fallback" if provider_failed else "keyword",
                used_fallback=provider_failed,
                provider="none",
                fallback_reason=reason,
                followups=fallback.followups,
                language=language,
            )
        if _provider_is_on_cooldown(provider.name):
            LOGGER.info("assistant_provider_skipped provider=%s reason=cooldown", provider.name)
            provider_failed = True
            fallback_reasons.append(f"{provider.name} is on cooldown")
            continue

        provider_client = (clients or {}).get(provider.name) if clients is not None else client
        try:
            result = _provider_response(
                clean_message,
                db,
                resolved_identity,
                provider,
                resolved_settings,
                history,
                provider_client,
            )
            LOGGER.info("assistant_provider_answered provider=%s", provider.name)
            return result
        except Exception as exc:
            provider_failed = True
            reason = _classify_provider_error(exc)
            status_code = _exception_status_code(exc)
            if status_code is None:
                fallback_reasons.append(f"{provider.name}: {reason}")
            else:
                fallback_reasons.append(f"{provider.name}: HTTP {status_code} ({reason})")
            if reason == "rate_limit":
                _cooldown_provider(provider.name, resolved_settings.provider_cooldown_seconds)
            LOGGER.warning(
                "assistant_provider_failed provider=%s status_code=%s reason=%s",
                provider.name,
                status_code,
                reason,
            )

    reason = "; ".join(fallback_reasons) or "no provider completed the request"
    previous = tuple(
        str(item.get("content", ""))
        for item in reversed(list(history or []))
        if item.get("role") == "assistant" and isinstance(item.get("content"), str)
    )[:1]
    fallback = _unknown_answer(clean_message, resolved_identity.normalized_role, _language_for(clean_message), previous)
    LOGGER.info("assistant_provider_answered provider=none")
    return AssistantResult(
        text=fallback.text,
        source="fallback",
        used_fallback=True,
        provider="none",
        fallback_reason=reason,
        followups=fallback.followups,
        language=fallback.language,
    )


__all__ = [
    "ASSISTANT_TOOLS",
    "AssistantError",
    "AssistantIdentity",
    "AssistantResult",
    "LLMSettings",
    "ProviderConfig",
    "ToolAccessError",
    "ToolValidationError",
    "assistant_fallback_notice",
    "assistant_provider_label",
    "assistant_safety_notice",
    "emergency_guidance_text",
    "execute_tool",
    "get_assistant_response",
    "is_emergency_message",
    "tools_for_identity",
]
