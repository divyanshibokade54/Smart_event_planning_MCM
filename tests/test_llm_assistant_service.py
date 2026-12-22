"""Unit tests for the provider-neutral Medical Camp Assistant backend."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

import services.llm_assistant_service as service
import chatbot.check_llm as check_llm
from database.connection import Base
from database.models import UserRole


@pytest.fixture
def db() -> Iterator[Session]:
    test_engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})

    @event.listens_for(test_engine, "connect")
    def enable_foreign_keys(dbapi_connection, connection_record) -> None:
        del connection_record
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(test_engine)
    test_session = sessionmaker(bind=test_engine, expire_on_commit=False)
    with test_session() as session:
        yield session
    Base.metadata.drop_all(test_engine)


@pytest.fixture(autouse=True)
def clear_rate_buckets() -> Iterator[None]:
    service._RATE_BUCKETS.clear()
    service._PROVIDER_COOLDOWNS.clear()
    yield
    service._RATE_BUCKETS.clear()
    service._PROVIDER_COOLDOWNS.clear()


class FakeResponse:
    def __init__(self, *, output=None, output_text: str = ""):
        self.output = output or []
        self.output_text = output_text
        tool_calls = []
        for item in self.output:
            if item.get("type") == "function_call":
                tool_calls.append(
                    {
                        "id": item.get("call_id"),
                        "type": "function",
                        "function": {
                            "name": item.get("name"),
                            "arguments": item.get("arguments", "{}"),
                        },
                    }
                )
        self.choices = [{
            "message": {
                "role": "assistant",
                "content": output_text or None,
                "tool_calls": tool_calls,
            }
        }]


class FakeCompletions:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return self.responses.pop(0)


class FakeClient:
    def __init__(self, responses):
        self.chat = type("Chat", (), {})()
        self.chat.completions = FakeCompletions(responses)
        self.responses = self.chat.completions


def test_public_mode_allows_public_tools_and_blocks_private_tools(db: Session):
    public = service.AssistantIdentity()

    assert {item["name"] for item in service.tools_for_identity(public)} == {
        "list_medical_camps",
        "get_camp_details",
        "list_active_doctors",
        "get_camp_doctor_allocations",
        "search_help_knowledge",
        "emergency_guidance",
    }

    result = service.execute_tool("search_help_knowledge", {"query": "registration"}, db, public)
    assert result["matches"]

    with pytest.raises(service.ToolAccessError):
        service.execute_tool("get_my_registrations", {}, db, public)


def test_provider_order_reads_per_provider_keys_skips_missing_keys_and_keeps_none_last(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER_ORDER", "none,gemini,groq")
    monkeypatch.setenv("GEMINI_API_KEY", "gemini-key")
    monkeypatch.setenv("GEMINI_BASE_URL", "https://gemini.test/v1")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-model")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setenv("GROQ_BASE_URL", "https://groq.test/v1")
    monkeypatch.setenv("GROQ_MODEL", "groq-model")

    settings = service.LLMSettings.from_env()

    assert settings.provider_order == ("gemini", "groq", "none")
    assert [item.name for item in settings.configured_providers()] == ["gemini", "none"]
    assert settings.provider_configs["gemini"].api_key == "gemini-key"


def test_api_style_defaults_to_chat_and_responses_is_openai_only(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER_ORDER", "gemini,openai,groq")
    for name in ("GEMINI", "OPENAI", "GROQ"):
        monkeypatch.setenv(f"{name}_API_KEY", f"{name.lower()}-key")
        monkeypatch.setenv(f"{name}_BASE_URL", f"https://{name.lower()}.test/v1")
        monkeypatch.setenv(f"{name}_MODEL", f"{name.lower()}-model")
    monkeypatch.setenv("OPENAI_API_STYLE", "responses")
    monkeypatch.setenv("GEMINI_API_STYLE", "responses")

    settings = service.LLMSettings.from_env()

    assert settings.provider_configs["gemini"].api_style == "chat"
    assert settings.provider_configs["openai"].api_style == "responses"
    assert settings.provider_configs["groq"].api_style == "chat"


def test_check_llm_uses_chat_completions_and_detects_tool_call(monkeypatch):
    client = FakeClient(
        [
            FakeResponse(
                output=[
                    {
                        "type": "function_call",
                        "name": "diagnostic_echo",
                        "call_id": "diagnostic_call",
                        "arguments": '{"value":"ok"}',
                    }
                ]
            )
        ]
    )
    monkeypatch.setattr(check_llm, "_build_client", lambda provider, settings: client)

    result = check_llm._test_provider(
        service.ProviderConfig("gemini", "test-key", "https://gemini.test/v1", "model"),
        service.LLMSettings(),
    )

    assert result[0:2] == ("yes", "yes")
    call = client.chat.completions.calls[0]
    assert call["messages"][0]["role"] == "system"
    assert call["tools"][0]["function"]["name"] == "diagnostic_echo"


def test_patient_cannot_supply_another_patient_id(db: Session):
    identity = service.AssistantIdentity(user_id=10, role=UserRole.PATIENT.value, patient_id=20)

    with pytest.raises(service.ToolValidationError):
        service.execute_tool("get_my_registrations", {"patient_id": 999}, db, identity)


def test_unknown_tool_and_bad_arguments_are_rejected(db: Session):
    with pytest.raises(service.ToolValidationError):
        service.execute_tool("show_all_patients", {}, db)

    with pytest.raises(service.ToolValidationError):
        service.execute_tool("list_medical_camps", {"unexpected": "value"}, db)


def test_emergency_message_returns_fixed_text_without_calling_provider(db: Session):
    client = FakeClient([FakeResponse(output_text="This should never be used")])
    settings = service.LLMSettings(
        provider_order=("openai", "none"),
        provider_configs={"openai": service.ProviderConfig("openai", "test-key", "", "test-model")},
    )

    result = service.get_assistant_response(
        "I have chest pain",
        db,
        settings=settings,
        client=client,
    )

    assert result.source == "emergency"
    assert "medical camp staff" in result.text.lower()
    assert client.responses.calls == []


def test_none_provider_uses_existing_keyword_chatbot_without_api_call(db: Session):
    client = FakeClient([FakeResponse(output_text="This should never be used")])
    settings = service.LLMSettings(provider_order=("none",))

    result = service.get_assistant_response("help", db, settings=settings, client=client)

    assert result.source == "keyword"
    assert "medical camps" in result.text.lower()
    assert client.responses.calls == []


def test_provider_tool_call_round_trip_uses_validated_application_tool(db: Session):
    client = FakeClient(
        [
            FakeResponse(
                output=[
                    {
                        "type": "function_call",
                        "name": "search_help_knowledge",
                        "call_id": "call_1",
                        "arguments": '{"query":"tokens"}',
                    }
                ]
            ),
            FakeResponse(output_text="Tokens are issued after a successful registration."),
        ]
    )
    settings = service.LLMSettings(
        provider_order=("groq", "none"),
        provider_configs={"groq": service.ProviderConfig("groq", "test-key", "https://example.test/v1", "test-model")},
    )

    result = service.get_assistant_response(
        "How do tokens work?",
        db,
        settings=settings,
        client=client,
    )

    assert result.source == "llm"
    assert result.tool_names == ("search_help_knowledge",)
    assert result.text.startswith("Tokens are issued")
    assert len(client.chat.completions.calls) == 2
    tool_function = client.chat.completions.calls[0]["tools"][0]["function"]
    assert tool_function["name"] == "list_medical_camps"
    assert "strict" not in tool_function
    follow_up_messages = client.chat.completions.calls[1]["messages"]
    assert follow_up_messages[-2]["role"] == "assistant"
    assert follow_up_messages[-2]["tool_calls"][0]["function"]["name"] == "search_help_knowledge"
    assert follow_up_messages[-1]["role"] == "tool"
    assert follow_up_messages[-1]["tool_call_id"] == "call_1"
    assert follow_up_messages[0]["role"] == "system"


def test_conversation_sends_only_configured_recent_turns(db: Session):
    client = FakeClient([FakeResponse(output_text="Follow-up response.")])
    settings = service.LLMSettings(
        provider_order=("groq", "none"),
        provider_configs={"groq": service.ProviderConfig("groq", "key", "https://groq.test/v1", "model")},
        history_turns=2,
    )
    history = [
        {"role": role, "content": f"turn-{index}-{role}"}
        for index in range(1, 5)
        for role in ("user", "assistant")
    ]

    service.get_assistant_response("new question", db, history=history, settings=settings, client=client)

    messages = client.chat.completions.calls[0]["messages"]
    assert messages[0]["role"] == "system"
    assert [item["content"] for item in messages[1:-1]] == [
        "turn-3-user", "turn-3-assistant", "turn-4-user", "turn-4-assistant"
    ]
    assert messages[-1] == {"role": "user", "content": "new question"}


def test_openai_responses_style_requires_explicit_provider_setting(db: Session):
    class ResponsesAPI:
        def __init__(self):
            self.calls = []

        def create(self, **kwargs):
            self.calls.append(kwargs)
            return {"output_text": "OpenAI Responses completed."}

    class OpenAIClient:
        def __init__(self):
            self.responses = ResponsesAPI()

    client = OpenAIClient()
    settings = service.LLMSettings(
        provider_order=("openai", "none"),
        provider_configs={
            "openai": service.ProviderConfig(
                "openai", "openai-key", "", "openai-model", "responses"
            )
        },
    )

    result = service.get_assistant_response("help", db, settings=settings, client=client)

    assert result.provider == "openai"
    assert result.text == "OpenAI Responses completed."
    assert client.responses.calls[0]["instructions"]


def test_provider_failure_falls_back_to_keyword_chatbot(db: Session):
    class BrokenClient:
        class chat:
            class completions:
                @staticmethod
                def create(**kwargs):
                    raise RuntimeError("provider unavailable")

    settings = service.LLMSettings(
        provider_order=("openrouter", "none"),
        provider_configs={"openrouter": service.ProviderConfig("openrouter", "test-key", "https://example.test/v1", "test-model")},
    )
    result = service.get_assistant_response("help", db, settings=settings, clients={"openrouter": BrokenClient()})

    assert result.source == "fallback"
    assert result.used_fallback is True
    assert "openrouter" in service.assistant_fallback_notice(result).lower()
    assert "medical camps" in result.text.lower()


def test_first_provider_failure_fails_over_to_second_provider(db: Session):
    class BrokenClient:
        class chat:
            class completions:
                @staticmethod
                def create(**kwargs):
                    raise RuntimeError("temporary provider failure")

    second = FakeClient([FakeResponse(output_text="The second provider answered.")])
    settings = service.LLMSettings(
        provider_order=("gemini", "groq", "none"),
        provider_configs={
            "gemini": service.ProviderConfig("gemini", "gemini-key", "https://gemini.test/v1", "gemini-model"),
            "groq": service.ProviderConfig("groq", "groq-key", "https://groq.test/v1", "groq-model"),
        },
    )

    result = service.get_assistant_response(
        "What is the help information?",
        db,
        settings=settings,
        clients={"gemini": BrokenClient(), "groq": second},
    )

    assert result.provider == "groq"
    assert result.text == "The second provider answered."
    assert len(second.chat.completions.calls) == 1


def test_gemini_404_fails_over_to_groq_and_logs_status(db: Session, caplog):
    class MissingResponsesEndpoint(Exception):
        status_code = 404

    class MissingEndpointClient:
        class chat:
            class completions:
                @staticmethod
                def create(**kwargs):
                    raise MissingResponsesEndpoint("endpoint not found")

    groq = FakeClient([FakeResponse(output_text="Groq answered after Gemini failed.")])
    settings = service.LLMSettings(
        provider_order=("gemini", "groq", "none"),
        provider_configs={
            "gemini": service.ProviderConfig("gemini", "gemini-key", "https://gemini.test/v1", "gemini-model"),
            "groq": service.ProviderConfig("groq", "groq-key", "https://groq.test/v1", "groq-model"),
        },
    )

    result = service.get_assistant_response(
        "What services are available?",
        db,
        settings=settings,
        clients={"gemini": MissingEndpointClient(), "groq": groq},
    )

    assert result.provider == "groq"
    assert result.text == "Groq answered after Gemini failed."
    assert "provider=gemini status_code=404 reason=not_found" in caplog.text


def test_all_providers_fail_then_keyword_fallback_is_used(db: Session):
    class BrokenClient:
        def __init__(self, label):
            self.label = label
            self.calls = 0

        class _Completions:
            def __init__(self, owner):
                self.owner = owner

            def create(self, **kwargs):
                self.owner.calls += 1
                raise RuntimeError(f"{self.owner.label} unavailable")

        @property
        def chat(self):
            return type("Chat", (), {"completions": self._Completions(self)})()

    first = BrokenClient("gemini")
    second = BrokenClient("groq")
    settings = service.LLMSettings(
        provider_order=("gemini", "groq", "none"),
        provider_configs={
            "gemini": service.ProviderConfig("gemini", "gemini-key", "https://gemini.test/v1", "gemini-model"),
            "groq": service.ProviderConfig("groq", "groq-key", "https://groq.test/v1", "groq-model"),
        },
    )

    result = service.get_assistant_response(
        "help",
        db,
        settings=settings,
        clients={"gemini": first, "groq": second},
    )

    assert result.provider == "none"
    assert result.used_fallback is True
    assert "medical camps" in result.text.lower()
    assert first.calls == 1
    assert second.calls == 1


def test_rate_limited_provider_enters_cooldown_before_next_request(db: Session):
    class RateLimitError(Exception):
        status_code = 429

    class RateLimitedClient:
        def __init__(self):
            self.calls = 0

        class _Completions:
            def __init__(self, owner):
                self.owner = owner

            def create(self, **kwargs):
                self.owner.calls += 1
                raise RateLimitError("rate limit")

        @property
        def chat(self):
            return type("Chat", (), {"completions": self._Completions(self)})()

    first = RateLimitedClient()
    second = FakeClient(
        [
            FakeResponse(output_text="Second provider response one."),
            FakeResponse(output_text="Second provider response two."),
        ]
    )
    settings = service.LLMSettings(
        provider_order=("gemini", "groq", "none"),
        provider_configs={
            "gemini": service.ProviderConfig("gemini", "gemini-key", "https://gemini.test/v1", "gemini-model"),
            "groq": service.ProviderConfig("groq", "groq-key", "https://groq.test/v1", "groq-model"),
        },
        provider_cooldown_seconds=120,
    )
    clients = {"gemini": first, "groq": second}

    first_result = service.get_assistant_response("help", db, settings=settings, clients=clients)
    second_result = service.get_assistant_response("help", db, settings=settings, clients=clients)

    assert first_result.provider == "groq"
    assert second_result.provider == "groq"
    assert first.calls == 1
