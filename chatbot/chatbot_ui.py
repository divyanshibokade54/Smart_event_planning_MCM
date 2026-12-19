
import streamlit as st

from chatbot.chatbot_service import get_chatbot_response
from utils.db_session import get_session


st.set_page_config(
    page_title="Medical Camp Assistant",
    page_icon="🤖",
    layout="wide"
)

st.title("🤖 Medical Camp Assistant")
st.caption("Ask questions about medical camps, doctors, resources and registration.")

# Store chat history in the current browser session
if "chatbot_messages" not in st.session_state:
    st.session_state.chatbot_messages = [
        {
            "role": "assistant",
            "content": (
                "Hello! Welcome to Medical Camp Assistant. "
                "You can ask me about camps, doctors, resources, "
                "registration and tokens."
            )
        }
    ]

# Display previous messages
for message in st.session_state.chatbot_messages:
    with st.chat_message(message["role"]):
        st.write(message["content"])

# User input
prompt = st.chat_input("Ask your question here...")

if prompt:
    st.session_state.chatbot_messages.append(
        {"role": "user", "content": prompt}
    )

    with st.chat_message("user"):
        st.write(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Finding your answer..."):
            db = get_session()

            try:
                answer = get_chatbot_response(prompt, db)
            except Exception:
                answer = (
                    "Sorry, I couldn't retrieve the information "
                    "right now. Please try again."
                )
            finally:
                db.close()

            st.write(answer)

    st.session_state.chatbot_messages.append(
        {"role": "assistant", "content": answer}
    )
