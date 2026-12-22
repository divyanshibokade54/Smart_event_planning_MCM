"""Safely test configured Medical Camp Assistant providers.

Run with ``python -m chatbot.check_llm``. No application or patient data is
sent; only the fixed diagnostic prompt and tool are used.
"""

from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from dotenv import load_dotenv

from services.llm_assistant_service import (
    LLMSettings,
    ProviderConfig,
    SUPPORTED_PROVIDERS,
    _build_client,
    _exception_status_code,
    _function_calls,
    _item_value,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DIAGNOSTIC_TOOL = {
    "type": "function",
    "function": {
        "name": "diagnostic_echo",
        "description": "A no-data diagnostic tool used only to verify function calling.",
        "parameters": {
            "type": "object",
            "properties": {"value": {"type": "string"}},
            "required": ["value"],
            "additionalProperties": False,
        },
    },
}


def _provider_names(settings: LLMSettings) -> tuple[str, ...]:
    raw_order = os.getenv("LLM_PROVIDER_ORDER", "").strip()
    if not raw_order:
        raw_order = os.getenv("LLM_PROVIDER", "none").strip()
    names: list[str] = []
    for item in raw_order.split(","):
        name = item.strip().lower()
        if name and name not in names:
            names.append(name)
    if "none" not in names:
        names.append("none")
    return tuple(names or ["none"])


def _env_config(name: str) -> ProviderConfig:
    prefix = name.upper()
    api_key = os.getenv(f"{prefix}_API_KEY", "").strip()
    if not api_key and not os.getenv("LLM_PROVIDER_ORDER", "").strip():
        api_key = os.getenv("LLM_API_KEY", "").strip()
    base_url = os.getenv(f"{prefix}_BASE_URL", "").strip()
    model = os.getenv(f"{prefix}_MODEL", "").strip()
    if not os.getenv("LLM_PROVIDER_ORDER", "").strip():
        base_url = base_url or os.getenv("LLM_BASE_URL", "").strip()
        model = model or os.getenv("LLM_MODEL", "").strip()
    api_style = os.getenv(f"{prefix}_API_STYLE", "chat").strip().lower() or "chat"
    return ProviderConfig(name, api_key, base_url, model, api_style)


def _safe_base_url(value: str) -> str:
    if not value:
        return "(not set)"
    parsed = urlsplit(value)
    if not parsed.scheme and not parsed.netloc:
        return value
    return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, "", ""))


def _redact_error(error: Exception, secrets: tuple[str, ...]) -> str:
    message = f"{type(error).__name__}: {error}"
    for secret in secrets:
        if secret:
            message = message.replace(secret, "[REDACTED]")
    return message


def _http_status(response) -> str:
    status = _item_value(response, "status_code")
    if status is None:
        transport_response = _item_value(response, "_response")
        status = _item_value(transport_response, "status_code")
    return str(status) if status is not None else "success (2xx)"


def _test_provider(provider: ProviderConfig, settings: LLMSettings) -> tuple[str, str, str]:
    client = _build_client(provider, settings)
    if provider.name == "openai" and provider.api_style == "responses":
        response = client.responses.create(
            model=provider.model,
            instructions="Call diagnostic_echo exactly once with value 'ok'.",
            input=[{"role": "user", "content": "tool test"}],
            tools=[
                {
                    "type": "function",
                    "name": "diagnostic_echo",
                    "description": DIAGNOSTIC_TOOL["function"]["description"],
                    "parameters": DIAGNOSTIC_TOOL["function"]["parameters"],
                    "strict": True,
                }
            ],
            tool_choice={"type": "function", "name": "diagnostic_echo"},
            max_output_tokens=settings.max_output_tokens,
        )
    else:
        response = client.chat.completions.create(
            model=provider.model,
            messages=[
                {"role": "system", "content": "Call diagnostic_echo exactly once with value 'ok'."},
                {"role": "user", "content": "tool test"},
            ],
            tools=[DIAGNOSTIC_TOOL],
            tool_choice={"type": "function", "function": {"name": "diagnostic_echo"}},
            max_tokens=settings.max_output_tokens,
        )
    return "yes", "yes" if _function_calls(response) else "no (no tool call returned)", _http_status(response)


def main() -> int:
    load_dotenv(PROJECT_ROOT / ".env")
    settings = LLMSettings.from_env()
    providers = _provider_names(settings)
    print("Medical Camp Assistant LLM diagnostic")
    print(f"Provider order: {', '.join(providers)}")

    secrets = tuple(item.api_key for item in settings.provider_configs.values())
    for name in providers:
        config = _env_config(name)
        configured = settings.provider_configs.get(name)
        print(f"\nProvider: {name}")
        print(f"  key present: {'yes' if config.api_key else 'no'}")
        print(f"  base URL: {_safe_base_url(config.base_url)}")
        print(f"  model: {config.model or '(not set)'}")
        print(f"  API style: {config.api_style}")

        if name == "none":
            print("  success: local keyword fallback; no remote request")
            print("  tool-calling success: not applicable")
            continue
        if name not in SUPPORTED_PROVIDERS:
            print("  success: no (unsupported provider)")
            print("  tool-calling success: not tested")
            continue
        if configured is None:
            missing = "API key" if not config.api_key and name != "ollama" else "model or base URL"
            print(f"  success: no (skipped; {missing} missing)")
            print("  tool-calling success: not tested")
            continue

        try:
            success, tools_ok, status = _test_provider(configured, settings)
            print(f"  success: {success}")
            print(f"  tool-calling success: {tools_ok}")
            print(f"  HTTP status: {status}")
        except Exception as exc:
            status = _exception_status_code(exc)
            print("  success: no")
            print("  tool-calling success: no (request failed)")
            print(f"  HTTP status: {status if status is not None else 'unavailable'}")
            print(f"  error: {_redact_error(exc, secrets)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
