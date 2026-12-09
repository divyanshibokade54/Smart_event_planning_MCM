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
require_role("PATIENT")
patient_id = st.session_state.get("patient_id")
if patient_id is None:
    st.error("No patient profile is linked to this account.")
    st.stop()

st.title("Register for a Camp")
db = get_session()
try:
    min_severity = get_setting(db, "triage.min_severity")
    max_severity = get_setting(db, "triage.max_severity")
    patient = get_own_profile(db, patient_id, patient_id)
    camps = get_all_camps(db)
    available_camps = [camp for camp in camps if camp.status not in {CampStatus.CANCELLED, CampStatus.COMPLETED}]

    st.subheader("Available camps")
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
        with st.expander("Saved medical history used for this registration", expanded=True):
            if history:
                st.write(f"**Chronic conditions:** {history.chronic_conditions or 'None recorded'}")
                st.write(f"**Allergies:** {history.allergies or 'None recorded'}")
                st.write(f"**Current medications:** {history.current_medications or 'None recorded'}")
                st.write(f"**Past surgeries:** {history.past_surgeries or 'None recorded'}")
                st.write(f"**Blood group:** {history.blood_group or patient.blood_group or 'Not recorded'}")
            else:
                st.info("No saved history yet. Add it from My Profile and History.")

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
