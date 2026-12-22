
import re


CHATBOT_MESSAGES_KEY = "chatbot_messages"
DEFAULT_ASSISTANT_MESSAGE = {
    "role": "assistant",
    "content": (
        "Hello! Welcome to Medical Camp Assistant. "
        "You can ask me about camps, doctors, resources, registration and tokens."
    ),
}


def clear_chat_history(session_state) -> None:
    """Clear the current browser session's assistant conversation."""

    session_state.pop(CHATBOT_MESSAGES_KEY, None)


def initialize_chat_history(session_state) -> list[dict[str, str]]:
    """Return the current conversation, creating the welcome message once."""

    if CHATBOT_MESSAGES_KEY not in session_state:
        session_state[CHATBOT_MESSAGES_KEY] = [dict(DEFAULT_ASSISTANT_MESSAGE)]
    return session_state[CHATBOT_MESSAGES_KEY]

from crud.camps import get_all_camps
from crud.doctors import get_all_doctors
from crud.resources import get_all_resources


FAQS = {
    "hello": "Hello! Welcome to Medical Camp Assistant. How can I help you?",
    "hi": "Hi! How can I assist you?",
    "help": (
        "I can help you with:\n"
        "- Available medical camps\n"
        "- Doctors information\n"
        "- Available resources\n"
        "- Patient registration\n"
        "- Token and queue information"
    ),
    "register": (
    "To register, log in to your patient account, open the Camps section, "
    "select a camp, and complete the registration form."
),
    "token": (
        "After successful camp registration, check your patient account "
        "for your token details."
    ),
    "emergency": (
        "For a medical emergency, immediately contact the camp medical staff "
        "or local emergency services. This chatbot does not provide medical diagnosis."
    ),
}


def get_faq_answer(message: str):
    text = message.lower().strip()

    for keyword, answer in FAQS.items():
        if re.search(r"\b" + re.escape(keyword) + r"\b", text):
            return answer

    return None


def get_camps_answer(db):
    camps = get_all_camps(db, limit=20)

    if not camps:
        return "Currently, no medical camps are available."

    result = ["Available Medical Camps:"]

    for camp in camps:
        result.append(
            f"- {camp.name} | Date: {camp.camp_date} "
            f"| Status: {camp.status}"
        )

    return "\n".join(result)


def get_doctors_answer(db):
    doctors = get_all_doctors(db, is_active=True, limit=20)

    if not doctors:
        return "Currently, no active doctors are available."

    result = ["Available Doctors:"]

    for doctor in doctors:
        specialization = (
            doctor.specialization.name
            if doctor.specialization else "Not specified"
        )

        result.append(
            f"- {doctor.full_name} | Specialization: {specialization} "
            f"| Experience: {doctor.experience_years} years"
        )

    return "\n".join(result)


def get_resources_answer(db):
    resources = get_all_resources(db, limit=20)

    if not resources:
        return "Currently, no resource information is available."

    result = ["Available Resources:"]

    for resource in resources:
        result.append(
            f"- {resource.name}: {resource.quantity_available} "
            f"{resource.unit} | Category: {resource.category}"
        )

    return "\n".join(result)


def get_chatbot_response(message: str, db):
    text = message.lower().strip()

    faq_answer = get_faq_answer(text)

    if faq_answer:
        return faq_answer

    if "camp" in text:
        return get_camps_answer(db)

    if "doctor" in text:
        return get_doctors_answer(db)

    if any(word in text for word in ["resource", "stock", "medicine"]):
        return get_resources_answer(db)

    return (
        "Sorry, I couldn't understand your question. "
        "Ask me about camps, doctors, resources, registration, or tokens."
    )
