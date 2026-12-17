"""Patient profile and reusable medical-history view."""

import streamlit as st

from modules.patient_management import (
    get_own_profile,
    update_medical_history,
    update_profile,
)
from utils.auth_guard import require_role
from utils.db_session import get_session


st.set_page_config(page_title="Medical Camp Management", page_icon="🏥", layout="wide")
st.markdown(
    """
    <style>
    .stApp {
        background-color: #f3f8fd;
    }

    .block-container {
        max-width: 100%;
        padding: 2rem 4% 3rem 4%;
    }

    h1, h2, h3 {
        color: #16365c;
    }

    .profile-header {
        background: linear-gradient(120deg, #16365c, #1976c9);
        padding: 28px 32px;
        border-radius: 16px;
        margin-bottom: 25px;
    }

    .profile-header h1 {
        color: white !important;
        font-size: 30px;
        margin-bottom: 8px;
    }

    .profile-header p {
        color: #e4f1ff !important;
        font-size: 15px;
        margin-bottom: 0;
    }

    div[data-testid="stForm"] {
        background: white;
        padding: 24px;
        border: 1px solid #dceafa;
        border-radius: 14px;
        box-shadow: 0 3px 12px rgba(22, 54, 92, 0.05);
    }

    div.stButton > button,
    div[data-testid="stFormSubmitButton"] > button {
        background-color: #1976c9;
        color: white;
        border: none;
        border-radius: 8px;
        font-weight: 600;
        padding: 8px 20px;
    }

    div.stButton > button:hover,
    div[data-testid="stFormSubmitButton"] > button:hover {
        background-color: #125b9c;
        color: white;
    }

    div[data-testid="stTextInput"] input,
    div[data-testid="stNumberInput"] input,
    div[data-testid="stTextArea"] textarea {
        border-radius: 8px;
        border-color: #dceafa;
    }
    </style>
    """,
    unsafe_allow_html=True,
)
require_role("PATIENT")
patient_id = st.session_state.get("patient_id")
if patient_id is None:
    st.error("No patient profile is linked to this account.")
    st.stop()

db = get_session()
try:
    try:
        patient = get_own_profile(db, patient_id, patient_id)
    except ValueError as exc:
        st.error(str(exc))
        st.stop()

    history = patient.medical_history
    st.markdown(
    """
    <div class="profile-header">
        <h1>👤 My Profile & Medical History</h1>
        <p>
            Manage your personal information and medical details.
            Your saved medical history can be reused for future camp registrations.
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)
    with st.form("profile_form"):
        st.markdown("### 👤 Personal Information")
        full_name = st.text_input("Full name", value=patient.full_name)
        phone = st.text_input("Phone", value=patient.phone)
        age = st.number_input("Age", min_value=0, max_value=120, value=patient.age or 0)
        address = st.text_input("Address", value=patient.address or "")
        save_profile_clicked = st.form_submit_button("Save profile")
    if save_profile_clicked:
        try:
            update_profile(
                db,
                patient_id,
                patient_id,
                full_name=full_name,
                phone=phone,
                age=age,
                address=address or None,
            )
            st.success("Profile updated.")
            st.rerun()
        except ValueError as exc:
            st.error(str(exc))

    with st.form("medical_history_form"):
        st.markdown("### 🩺 Medical Information")
        chronic_conditions = st.text_area("Chronic conditions", value=history.chronic_conditions if history else "")
        allergies = st.text_area("Allergies", value=history.allergies if history else "")
        current_medications = st.text_area("Current medications", value=history.current_medications if history else "")
        past_surgeries = st.text_area("Past surgeries", value=history.past_surgeries if history else "")
        family_history = st.text_area("Family history", value=history.family_history if history else "")
        blood_group = st.text_input(
            "Blood group",
            value=(history.blood_group if history and history.blood_group else patient.blood_group or ""),
        )
        save_history_clicked = st.form_submit_button("Save medical history")
    if save_history_clicked:
        try:
            update_medical_history(
                db,
                patient_id,
                patient_id,
                chronic_conditions=chronic_conditions or None,
                allergies=allergies or None,
                current_medications=current_medications or None,
                past_surgeries=past_surgeries or None,
                family_history=family_history or None,
                blood_group=blood_group or None,
            )
            st.success("Medical history saved.")
            st.rerun()
        except ValueError as exc:
            st.error(str(exc))
finally:
    db.close()
