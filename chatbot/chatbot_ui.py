"""Full-page Medical Camp Assistant sharing the floating widget's history."""

from __future__ import annotations

import streamlit as st

from chatbot.chat_widget import _store_answer
from chatbot.chatbot_service import initialize_chat_history
from services.llm_assistant_service import _quick_replies, assistant_safety_notice
from utils.auth_guard import require_login


st.set_page_config(page_title="Medical Camp Assistant", layout="wide")
require_login()

st.title("Medical Camp Assistant")
st.caption("Ask questions about medical camps, doctors, resources, registration, and queue status.")
st.info(assistant_safety_notice())

history = initialize_chat_history(st.session_state)
role = st.session_state.get("role")
for item in history:
    avatar = ":material/smart_toy:" if item["role"] == "assistant" else ":material/person:"
    with st.chat_message(item["role"], avatar=avatar):
        st.write(item["content"])
        if item["role"] == "assistant":
            st.caption(f"Answered by: {item.get('provider', 'keyword fallback')}")
            if item.get("fallback_notice"):
                st.caption(item["fallback_notice"])

latest = next((item for item in reversed(history) if item.get("role") == "assistant"), {})
replies = latest.get("followups") or _quick_replies(role, latest.get("language", "en"))
quick_prompt = None
if replies:
    columns = st.columns(min(3, len(replies)))
    for column, reply in zip(columns, replies[:3]):
        with column:
            if st.button(reply, key=f"full_assistant_quick_{reply}", use_container_width=True):
                quick_prompt = reply

prompt = st.chat_input("Ask your question here...", key="full_page_assistant_input")
prompt = quick_prompt or prompt
if prompt:
    _store_answer(prompt, history)
    st.rerun()

if st.button("Clear conversation", key="full_page_assistant_clear", type="tertiary"):
    st.session_state.pop("chatbot_messages", None)
    st.rerun()
