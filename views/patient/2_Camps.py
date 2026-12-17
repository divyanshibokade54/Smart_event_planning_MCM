"""Patient camp list and registration-intake form."""

import pandas as pd
import streamlit as st

from database.models import CampStatus, PatientType
from modules.patient_management import get_all_camps, get_own_profile, register_for_camp
from modules.schemas import RegistrationIntakeData
from services.settings_service import get_setting
from services.camp_distribution_service import suggest_camps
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

    .camp-header {
        background: linear-gradient(120deg, #16365c, #1976c9);
        padding: 28px 32px;
        border-radius: 16px;
        margin-bottom: 25px;
    }

    .camp-header h1 {
        color: white !important;
        font-size: 30px;
        margin-bottom: 8px;
    }

    .camp-header p {
        color: #e4f1ff !important;
        font-size: 15px;
        margin-bottom: 0;
    }

    div[data-testid="stForm"],
    div[data-testid="stExpander"] {
        background: white;
        border: 1px solid #dceafa;
        border-radius: 14px;
    }

    div[data-testid="stForm"] {
        padding: 24px;
    }

    div.stButton > button,
    div[data-testid="stFormSubmitButton"] > button {
        background-color: #1976c9;
        color: white;
        border: none;
        border-radius: 8px;
        font-weight: 600;
    }

    div.stButton > button:hover,
    div[data-testid="stFormSubmitButton"] > button:hover {
        background-color: #125b9c;
        color: white;
    }

    div[data-testid="stDataFrame"] {
        border: 1px solid #dceafa;
        border-radius: 10px;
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
st.markdown(
    """
    <div class="camp-header">
        <h1>🏥 Available Medical Camps</h1>
        <p>
            Explore upcoming medical camps, find suitable healthcare services,
            and register with your medical information.
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)
db = get_session()
try:
    min_severity = get_setting(db, "triage.min_severity")
    max_severity = get_setting(db, "triage.max_severity")
    patient = get_own_profile(db, patient_id, patient_id)
    camps = get_all_camps(db)
    available_camps = [camp for camp in camps if camp.status not in {CampStatus.CANCELLED, CampStatus.COMPLETED}]

    st.markdown("### 📅 Available Camps")
    st.caption("Explore camp schedules, locations and availability.")
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "Name": camp.name,
                    "Type": camp.camp_type.value,
                    "Date": camp.camp_date,
                    "Time": f"{camp.start_time or '-'} to {camp.end_time or '-'}",
                    "Place": f"{camp.location.name} ({camp.target_city or camp.location.city or '-'})",
                    "Status": camp.status.value,
                }
                for camp in available_camps
            ]
        ),
        use_container_width=True,
        hide_index=True,
    )

    if not available_camps:
        st.info("There are no camps currently accepting registrations.")
    else:
        st.caption("Full or cancelled camps are omitted. Use the matching suggestions below when available.")
        suggestion_city = st.text_input("Preferred city (optional)")
        suggestion_type = st.selectbox("Medical need (optional)", [None] + sorted({camp.camp_type for camp in available_camps}),
                                       format_func=lambda value: "Any" if value is None else value.value)
        if suggestion_city or suggestion_type:
            suggestions = suggest_camps(db, suggestion_city, suggestion_type, min(camp.camp_date for camp in available_camps))
            if suggestions:
                st.info("Suggested alternatives: " + ", ".join(f"{camp.name} ({camp.camp_date})" for camp in suggestions[:3]))
        camp_options = {f"{camp.name} - {camp.camp_date}": camp for camp in available_camps}
        selected_label = st.selectbox("Choose a camp", list(camp_options))
        selected_camp = camp_options[selected_label]
        st.info(
            f"{selected_camp.name} | {selected_camp.camp_date} | "
            f"{selected_camp.start_time or '-'} to {selected_camp.end_time or '-'} | "
            f"{selected_camp.location.name}, {selected_camp.target_city or selected_camp.location.city or '-'}"
        )

        history = patient.medical_history
        with st.expander("🩺 Saved Medical History", expanded=True):
            if history:
                st.write(f"**Chronic conditions:** {history.chronic_conditions or 'None recorded'}")
                st.write(f"**Allergies:** {history.allergies or 'None recorded'}")
                st.write(f"**Current medications:** {history.current_medications or 'None recorded'}")
                st.write(f"**Past surgeries:** {history.past_surgeries or 'None recorded'}")
                st.write(f"**Blood group:** {history.blood_group or patient.blood_group or 'Not recorded'}")
            else:
                st.info("No saved history yet. Add it from My Profile and History.")
        st.markdown("### 📝 Patient Registration & Health Assessment")
        st.caption("Provide your current health details for automatic triage.")
        with st.form("camp_registration_form"):
            patient_type = st.selectbox("Patient type", list(PatientType), format_func=lambda item: item.value)
            current_symptoms = st.text_area("Current condition and symptoms")
            symptom_duration_days = st.number_input("How many days?", min_value=0, value=0)
            severity = st.slider("Severity", min_value=min_severity, max_value=max_severity, value=min_severity)
            temperature = st.text_input("Temperature", placeholder="Example: 98.6 F")
            blood_pressure = st.text_input("Blood pressure", placeholder="Example: 120/80")
            is_pregnant = st.checkbox("Currently pregnant", value=False)
            emergency_contact_name = st.text_input("Emergency contact name")
            emergency_contact_phone = st.text_input("Emergency contact phone")
            consent_to_notifications = st.checkbox("I consent to camp notifications")
            register_clicked = st.form_submit_button("Register for this camp")

        if register_clicked:
            try:
                intake = RegistrationIntakeData(
                    current_symptoms=current_symptoms,
                    symptom_duration_days=symptom_duration_days,
                    severity=severity,
                    temperature=temperature,
                    blood_pressure=blood_pressure,
                    is_pregnant=is_pregnant,
                    emergency_contact_name=emergency_contact_name,
                    emergency_contact_phone=emergency_contact_phone,
                    consent_to_notifications=consent_to_notifications,
                )
                registration, priority = register_for_camp(
                    db,
                    patient_id,
                    selected_camp.id,
                    patient_type,
                    intake,
                )
                token = registration.token
                st.success(
                    f"Registration successful. Registration ID: {registration.id}. "
                    f"Token: {token.token_number if token else '-'} | Triage priority: {priority.value}."
                )
            except ValueError as exc:
                st.error(str(exc))
finally:
    db.close()
