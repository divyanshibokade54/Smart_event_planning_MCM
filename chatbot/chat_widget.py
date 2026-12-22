"""Floating Medical Camp Assistant widget shared by the application pages."""

from __future__ import annotations

from typing import Any

import streamlit as st
import streamlit.components.v1 as components

from chatbot.chatbot_service import initialize_chat_history
from services.llm_assistant_service import (
    AssistantError,
    AssistantIdentity,
    AssistantResult,
    _language_for,
    _quick_replies,
    assistant_fallback_notice,
    assistant_provider_label,
    assistant_safety_notice,
    get_assistant_response,
)
from utils.db_session import get_session


def _apply_widget_theme() -> None:
    """Use Streamlit theme colors and keep the composer within the viewport."""

    st.markdown(
        """
        <style>
        :root {
            --mc-primary: #1976c9;
            --mc-text: var(--text-color, #17324d);
            --mc-surface: var(--secondary-background-color, #ffffff);
            --mc-border: color-mix(in srgb, var(--text-color, #17324d) 18%, transparent);
            --mc-muted: color-mix(in srgb, var(--text-color, #17324d) 68%, transparent);
        }
        .st-key-medical_camp_assistant_widget {
            position: fixed; right: 22px; bottom: 20px; z-index: 999999; width: auto;
        }
        .st-key-medical_camp_assistant_widget [data-testid="stPopover"] > button,
        div[data-testid="stPopover"] > button {
            width: 58px !important; min-width: 58px !important; height: 58px !important;
            border: 1px solid #125b9c !important; border-radius: 10px !important;
            background: #1976c9 !important; color: #ffffff !important;
            box-shadow: 0 8px 22px rgba(18, 91, 156, .26) !important;
        }
        div[data-testid="stPopoverBody"] {
            box-sizing: border-box; width: min(390px, calc(100vw - 24px)) !important;
            max-width: calc(100vw - 24px) !important;
            height: min(620px, calc(100dvh - 24px)) !important;
            max-height: calc(100dvh - 24px) !important; overflow: hidden !important;
            display: flex !important; flex-direction: column !important;
            border: 1px solid var(--mc-border) !important; border-radius: 10px !important;
            background: var(--mc-surface) !important;
        }
        div[data-testid="stPopoverBody"] > div[data-testid="stVerticalBlock"] {
            height: 100%; min-height: 0; display: flex; flex-direction: column;
        }
        .st-key-assistant_message_area {
            flex: 1 1 auto; min-height: 140px;
            height: clamp(140px, calc(100dvh - 455px), 330px) !important;
            overflow-y: auto !important; overscroll-behavior: contain;
        }
        .st-key-assistant_message_area [data-testid="stVerticalBlockBorderWrapper"] {
            min-height: 0 !important; height: 100% !important; max-height: 100% !important;
            overflow-y: auto !important;
        }
        .st-key-assistant_message_area [data-testid="stVerticalBlock"] { min-height: 0; }
        .st-key-assistant_composer { flex: 0 0 auto; }
        .st-key-assistant_composer input { border-radius: 8px !important; }
        .st-key-assistant_composer button {
            min-width: 76px !important; white-space: nowrap !important;
            border: 1px solid #1976c9 !important; border-radius: 8px !important;
            background: #1976c9 !important; color: #ffffff !important;
            font-weight: 600 !important;
            transition: background 180ms ease-out, box-shadow 180ms ease-out;
        }
        .st-key-assistant_composer button:hover {
            border-color: #125b9c !important; background: #125b9c !important;
            box-shadow: 0 6px 14px rgba(25, 118, 201, .2);
        }
        .st-key-assistant_quick_replies button {
            min-height: 34px !important; padding: 4px 6px !important;
            font-size: 11px !important; line-height: 1.15 !important;
        }
        .mc-assistant-heading { color: var(--mc-text); font-size: 19px; font-weight: 650; margin: 0; }
        .mc-assistant-notice { color: var(--mc-muted); font-size: 11px; line-height: 1.35; margin: 3px 0 6px; }
        .st-key-assistant_clear_link button {
            min-height: 24px !important; height: 24px !important; padding: 0 !important;
            border: 0 !important; background: transparent !important; color: var(--mc-muted) !important;
            font-size: 11px !important; justify-content: flex-start !important;
        }
        @media (max-width: 600px) {
            .st-key-medical_camp_assistant_widget { right: 12px; bottom: 12px; }
            div[data-testid="stPopoverBody"] { width: calc(100vw - 16px) !important; max-width: calc(100vw - 16px) !important; }
        }
        @media (max-height: 620px) {
            div[data-testid="stPopoverBody"] { height: calc(100dvh - 12px) !important; max-height: calc(100dvh - 12px) !important; }
            .st-key-assistant_message_area { height: clamp(60px, calc(100dvh - 500px), 180px) !important; min-height: 60px; }
            .st-key-assistant_quick_replies button { min-height: 30px !important; font-size: 10px !important; }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _identity() -> AssistantIdentity:
    if not st.session_state.get("logged_in", False):
        return AssistantIdentity()
    return AssistantIdentity(
        user_id=st.session_state.get("user_id"),
        role=st.session_state.get("role"),
        patient_id=st.session_state.get("patient_id"),
    )


def _store_answer(prompt: str, history: list[dict[str, Any]]) -> None:
    prior_history = list(history)
    history.append({"role": "user", "content": prompt})
    db = get_session()
    try:
        result = get_assistant_response(prompt, db, _identity(), history=prior_history)
    except AssistantError as exc:
        result = AssistantResult(text=str(exc), source="assistant_error")
    except Exception:
        result = AssistantResult(
            text="I could not reach the assistant right now. Please try again shortly.",
            source="assistant_error",
        )
    finally:
        db.close()
    history.append(
        {
            "role": "assistant",
            "content": result.text,
            "provider": assistant_provider_label(result),
            "fallback_notice": assistant_fallback_notice(result),
            "followups": list(result.followups),
            "language": result.language or _language_for(prompt),
        }
    )


def _scroll_messages_to_bottom() -> None:
    components.html(
        """
        <script>
        const scrollToLatest = () => {
          const doc = window.parent.document;
          doc.querySelectorAll('.st-key-assistant_message_area').forEach((root) => {
            const nodes = [root, ...root.querySelectorAll('*')];
            const scroller = nodes.find((node) => node.scrollHeight > node.clientHeight + 2);
            if (scroller) scroller.scrollTop = scroller.scrollHeight;
          });
        };
        setTimeout(scrollToLatest, 80);
        setTimeout(scrollToLatest, 260);
        </script>
        """,
        height=0,
        width=0,
    )


def render_chat_widget() -> None:
    """Render the floating assistant once for the current Streamlit run."""

    _apply_widget_theme()
    history = initialize_chat_history(st.session_state)
    role = st.session_state.get("role") if st.session_state.get("logged_in", False) else "PUBLIC"
    language = history[-1].get("language", "en") if history else "en"
    default_replies = list(_quick_replies(role, language))
    last_assistant = next((item for item in reversed(history) if item.get("role") == "assistant"), {})
    replies = last_assistant.get("followups") or default_replies

    with st.container(key="medical_camp_assistant_widget"):
        with st.popover("", icon=":material/smart_toy:"):
            st.markdown('<p class="mc-assistant-heading">Medical Camp Assistant</p>', unsafe_allow_html=True)
            st.markdown(
                f'<p class="mc-assistant-notice">{assistant_safety_notice()}</p>',
                unsafe_allow_html=True,
            )

            with st.container(height=300, border=False, key="assistant_message_area"):
                for item in history:
                    avatar = ":material/smart_toy:" if item["role"] == "assistant" else ":material/person:"
                    with st.chat_message(item["role"], avatar=avatar):
                        st.write(item["content"])
                        if item["role"] == "assistant":
                            st.caption(f"Answered by: {item.get('provider', 'keyword fallback')}")
                            if item.get("fallback_notice"):
                                st.caption(item["fallback_notice"])
            _scroll_messages_to_bottom()

            quick_prompt = None
            if replies:
                with st.container(key="assistant_quick_replies"):
                    columns = st.columns(len(replies[:3]))
                    for column, reply in zip(columns, replies[:3]):
                        with column:
                            if st.button(reply, key=f"assistant_quick_{role}_{reply}", use_container_width=True):
                                quick_prompt = reply

            submitted_prompt = None
            with st.form("assistant_composer", clear_on_submit=True, border=False):
                input_col, send_col = st.columns([4.4, 1.2], gap="small")
                with input_col:
                    typed_prompt = st.text_input(
                        "Ask your question",
                        placeholder="Ask a question...",
                        label_visibility="collapsed",
                        key="assistant_text_input",
                    )
                with send_col:
                    submitted = st.form_submit_button("Send", type="primary", use_container_width=True)
                if submitted and typed_prompt.strip():
                    submitted_prompt = typed_prompt.strip()

            if st.button("Clear conversation", key="assistant_clear_link", type="tertiary"):
                st.session_state.pop("chatbot_messages", None)
                st.rerun()

            prompt = quick_prompt or submitted_prompt
            if prompt:
                with st.spinner("Finding your answer..."):
                    _store_answer(prompt, history)
                st.rerun()


__all__ = ["render_chat_widget"]
