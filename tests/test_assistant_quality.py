"""Role question samples exercising real read tools with a mocked chat model."""

from __future__ import annotations

import json
from datetime import date, time

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

import services.llm_assistant_service as service
from database.connection import Base
from database.models import (
    AlertNotification,
    CampStatus,
    CampType,
    Doctor,
    DoctorAllocation,
    EmergencyAlert,
    EmergencySeverity,
    EmergencyStatus,
    Location,
    MedicalCamp,
    Patient,
    PatientRegistration,
    PatientType,
    RegistrationStatus,
    Resource,
    ResourceAllocation,
    ResourceCategory,
    Specialization,
    Token,
    TokenPriority,
    TokenStatus,
    User,
    UserRole,
)
from services.settings_service import ensure_default_settings


ROLE_QUESTIONS = {
    "PATIENT": [
        "my token?", "What is my token number?", "Show my queue position", "How long is my wait?",
        "Mera token status batao", "meri baari kab hai", "Meri queue position kya hai",
        "show my registrations", "Which camps am I registered for?", "meri registrations dikhao",
        "Where am I registered?", "Maine kin camps mein register kiya?", "my registration status please",
        "show my notifications", "Any alerts from the camp?", "Meri notifications batao",
        "Do I have any messages from camp staff?", "notifications dikhao", "What camp updates did I get?",
        "mere alerts bataiye",
    ],
    "DOCTOR": [
        "doctor allocation for Sunrise Health Camp", "Which doctors are assigned to Sunrise Health Camp?",
        "Show doctor allocation at Sunrise Health Camp", "Which doctor is at Sunrise Health Camp?",
        "Sunrise Health Camp ke doctors kaun hain?", "doctors there at Sunrise Health Camp?",
        "Doctor assignments for Sunrise Health Camp", "which doctor is at Sunrise Health Camp",
        "list doctors allocated to Sunrise Health Camp", "Sunrise Health Camp doctor allocation please",
        "Which doctors work in Sunrise Health Camp?", "tell me the doctor team at Sunrise Health Camp",
        "doctor allocation Sunrise Health Camp", "doctors assigned at Sunrise Health Camp",
        "Sunrise Health Camp mein kaun se doctors hain?", "camp Sunrise Health Camp ke doctor batao",
        "doctors for the Sunrise Health Camp", "doctor roster at Sunrise Health Camp",
        "who is the doctor for Sunrise Health Camp?", "Sunrise Health Camp ke doctor allocation dikhao",
    ],
    "ADMIN": [
        "resources for Sunrise Health Camp", "Show camp resources at Sunrise Health Camp", "How much mask stock is allocated to Sunrise Health Camp?",
        "Sunrise Health Camp resource allocation", "list supplies for Sunrise Health Camp", "camp inventory Sunrise Health Camp",
        "Any equipment at Sunrise Health Camp?", "show medicine allocation for Sunrise Health Camp", "resource details for Sunrise Health Camp",
        "What stock is assigned to Sunrise Health Camp?", "Sunrise Health Camp mein resources kya hain?", "camp ke supplies dikhao Sunrise Health Camp",
        "show available stock at Sunrise Health Camp", "how many surgical masks for Sunrise Health Camp?", "resource summary Sunrise Health Camp",
        "Sunrise Health Camp equipment allocation", "medicine quantities at Sunrise Health Camp", "camp logistics Sunrise Health Camp",
        "which resources are assigned to Sunrise Health Camp", "Sunrise Health Camp resources batao",
    ],
    "PUBLIC": [
        "upcoming camps", "Which camps are available?", "show planned medical camps", "Any upcoming medical camps?",
        "list camps near me", "What camps are next?", "Aane wale camps batao", "available camps dikhao",
        "Show ongoing camps", "Which medical camps can I attend?", "upcoming health camps", "tell me about available camps",
        "medical camp schedule", "planned camps list", "camp dates please", "Are there any camps open?",
        "List public camps", "where are upcoming camps held?", "aaj ke ya aane wale camp", "camps ki list dikhao",
    ],
}


@pytest.fixture
def db() -> Session:
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(dbapi_connection, connection_record) -> None:
        del connection_record
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    session = factory()
    ensure_default_settings(session, commit=True)

    patient_user = User(full_name="Seed Patient", email="seed-patient@example.test", password_hash="x", role=UserRole.PATIENT)
    doctor_user = User(full_name="Seed Doctor", email="seed-doctor@example.test", password_hash="x", role=UserRole.DOCTOR)
    admin_user = User(full_name="Seed Admin", email="seed-admin@example.test", password_hash="x", role=UserRole.ADMIN)
    session.add_all([patient_user, doctor_user, admin_user])
    session.flush()

    place = Location(name="Community Health Hall", address="42 Green Road", city="Pune")
    specialization = Specialization(name="Cardiology")
    session.add_all([place, specialization])
    session.flush()
    camp = MedicalCamp(
        name="Sunrise Health Camp",
        description="Community screening camp",
        camp_date=date(2026, 12, 28),
        start_time=time(9, 0),
        end_time=time(15, 0),
        capacity=100,
        status=CampStatus.PLANNED,
        camp_type=CampType.GENERAL,
        target_city="Pune",
        location_id=place.id,
        created_by=admin_user.id,
    )
    patient = Patient(full_name="Seed Patient", phone="9000000000", email=patient_user.email, user_id=patient_user.id)
    doctor = Doctor(full_name="Dr Asha Rao", specialization_id=specialization.id, experience_years=8, is_active=True, avg_consultation_minutes=10)
    session.add_all([camp, patient, doctor])
    session.flush()

    registration = PatientRegistration(
        camp_id=camp.id, patient_id=patient.id, patient_type=PatientType.OUTPATIENT, status=RegistrationStatus.REGISTERED
    )
    session.add(registration)
    session.flush()
    token = Token(
        registration_id=registration.id,
        camp_id=camp.id,
        token_number=17,
        priority=TokenPriority.NORMAL,
        status=TokenStatus.WAITING,
    )
    allocation = DoctorAllocation(doctor_id=doctor.id, camp_id=camp.id, room_label="Room A")
    alert = EmergencyAlert(
        camp_id=camp.id,
        severity=EmergencySeverity.MEDIUM,
        description="Flu vaccine drive update",
        status=EmergencyStatus.OPEN,
    )
    resource = Resource(name="Surgical masks", category=ResourceCategory.EQUIPMENT, unit="boxes", quantity_available=40, reorder_level=5)
    session.add_all([token, allocation, alert, resource])
    session.flush()
    session.add_all([
        AlertNotification(alert_id=alert.id, recipient_user_id=patient_user.id, is_read=False),
        ResourceAllocation(camp_id=camp.id, resource_id=resource.id, quantity=12),
    ])
    session.commit()
    session.info["sample_ids"] = {
        "patient_id": patient.id,
        "patient_user_id": patient_user.id,
        "doctor_user_id": doctor_user.id,
        "admin_user_id": admin_user.id,
    }
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(engine)
        engine.dispose()


@pytest.fixture(autouse=True)
def clear_rate_limiters():
    service._RATE_BUCKETS.clear()
    service._PROVIDER_COOLDOWNS.clear()
    yield
    service._RATE_BUCKETS.clear()
    service._PROVIDER_COOLDOWNS.clear()


class ToolCallingMock:
    """Fake model requests the configured tool, then echoes its safe result."""

    def __init__(self, tool_name: str, arguments: dict):
        self.tool_name = tool_name
        self.arguments = arguments
        self.calls = []
        self.chat = type("Chat", (), {})()
        self.chat.completions = self

    def create(self, **kwargs):
        self.calls.append(kwargs)
        if len(self.calls) == 1:
            response = {
                "choices": [{"message": {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [{
                        "id": "mock-tool-call",
                        "type": "function",
                        "function": {"name": self.tool_name, "arguments": json.dumps(self.arguments)},
                    }],
                }}]
            }
        else:
            tool_data = json.loads(kwargs["messages"][-1]["content"])
            response = {"choices": [{"message": {"role": "assistant", "content": json.dumps(tool_data), "tool_calls": []}}]}
        return response


@pytest.mark.parametrize("role", ["PATIENT", "DOCTOR", "ADMIN", "PUBLIC"])
def test_twenty_role_questions_use_seeded_read_tools(db: Session, role: str):
    questions = ROLE_QUESTIONS[role]
    assert len(questions) == 20
    ids = db.info["sample_ids"]
    if role == "PATIENT":
        identity = service.AssistantIdentity(user_id=ids["patient_user_id"], role=role, patient_id=ids["patient_id"])
    elif role == "DOCTOR":
        identity = service.AssistantIdentity(user_id=ids["doctor_user_id"], role=role)
    elif role == "ADMIN":
        identity = service.AssistantIdentity(user_id=ids["admin_user_id"], role=role)
    else:
        identity = service.AssistantIdentity()

    settings = service.LLMSettings(
        provider_order=("groq", "none"),
        provider_configs={"groq": service.ProviderConfig("groq", "mock-key", "https://mock.test/v1", "mock-model")},
        max_messages_per_minute=20,
    )
    for index, question in enumerate(questions):
        fake_model = None
        if role == "PATIENT":
            if index < 7:
                expected_tool = "get_my_token_status"
            elif index < 13:
                expected_tool = "get_my_registrations"
            else:
                expected_tool = "get_my_notifications"
            fake_model = ToolCallingMock(expected_tool, {})
        elif role == "DOCTOR":
            expected_tool = "get_camp_doctor_allocations"
            fake_model = ToolCallingMock(expected_tool, {"camp_name": "Sunrise Health Camp"})
        elif role == "ADMIN":
            expected_tool = "get_camp_resources_summary"
            fake_model = ToolCallingMock(expected_tool, {"camp_name": "Sunrise Health Camp"})
        else:
            expected_tool = "list_medical_camps"
            fake_model = ToolCallingMock(expected_tool, {"status": None, "city": None, "date": None, "camp_type": None})

        result = service.get_assistant_response(
            question,
            db,
            identity,
            settings=settings,
            client=fake_model,
        )

        if role == "PATIENT":
            assert fake_model is not None and fake_model.calls == []
            assert result.source == "tool"
            assert result.tool_names == (expected_tool,)
            if expected_tool == "get_my_token_status":
                assert "token 17" in result.text.lower()
                assert "wait" in result.text.lower() and "0.0" in result.text
            elif expected_tool == "get_my_registrations":
                assert "Sunrise Health Camp" in result.text
                assert "token 17" in result.text.lower()
                assert "wait" in result.text.lower()
            else:
                assert "Flu vaccine drive update" in result.text
        elif role == "DOCTOR":
            assert fake_model is not None and fake_model.calls == []
            assert "Dr Asha Rao" in result.text
            assert "Cardiology" in result.text
            assert "Room A" in result.text
        else:
            assert fake_model is not None and len(fake_model.calls) == 2
            assert expected_tool in result.tool_names
            assert "Sunrise Health Camp" in result.text
            if role == "ADMIN":
                assert "Surgical masks" in result.text
            else:
                assert "Community Health Hall" in result.text


def test_patient_without_token_gets_next_step_and_allocation_without_camp_asks(db: Session):
    patient_user = User(full_name="No Token Patient", email="no-token@example.test", password_hash="x", role=UserRole.PATIENT)
    db.add(patient_user)
    db.flush()
    patient = Patient(full_name="No Token Patient", phone="9000000001", email=patient_user.email, user_id=patient_user.id)
    db.add(patient)
    db.commit()

    no_token = service.get_assistant_response(
        "my token?", db,
        service.AssistantIdentity(user_id=patient_user.id, role="PATIENT", patient_id=patient.id),
        settings=service.LLMSettings(provider_order=("none",)),
    )
    ask_camp = service.get_assistant_response(
        "Doctor allocation for a camp?", db,
        service.AssistantIdentity(),
        settings=service.LLMSettings(provider_order=("none",)),
    )

    assert "token" in no_token.text.lower() and "register" in no_token.text.lower()
    assert ask_camp.followups[0] == "Sunrise Health Camp"
    assert 2 <= len(ask_camp.followups) <= 3
    assert "which camp" in ask_camp.text.lower()


def test_patient_followup_uses_a_different_answer_sentence(db: Session):
    ids = db.info["sample_ids"]
    identity = service.AssistantIdentity(user_id=ids["patient_user_id"], role="PATIENT", patient_id=ids["patient_id"])
    settings = service.LLMSettings(provider_order=("none",))
    first = service.get_assistant_response("my token?", db, identity, settings=settings)
    history = [{"role": "assistant", "content": first.text}]
    second = service.get_assistant_response("What is my token number?", db, identity, history=history, settings=settings)

    assert first.text.splitlines()[0] != second.text.splitlines()[0]


def test_camp_allocation_followup_uses_the_recent_camp_name(db: Session):
    history = [{"role": "user", "content": "doctor allocation for Sunrise Health Camp"}]
    result = service.get_assistant_response(
        "and the doctors there?",
        db,
        service.AssistantIdentity(),
        history=history,
        settings=service.LLMSettings(provider_order=("none",)),
    )

    assert "Dr Asha Rao" in result.text
    assert "Sunrise Health Camp" in result.text
