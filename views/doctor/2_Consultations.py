"""Consultation workspace for the logged-in doctor."""

import streamlit as st

from utils.auth_guard import require_role
from utils.db_session import get_session
from database.models import PatientType
from services.consultation_service import (
    admit_current_patient, call_next_patient, complete_current_patient, discharge_current_patient,
    get_current_token, get_doctor_camps, get_doctor_for_user, get_free_beds, save_consultation,
)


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

    .consultation-header {
        background: linear-gradient(120deg, #16365c, #1976c9);
        padding: 28px 32px;
        border-radius: 16px;
        margin-bottom: 25px;
        box-shadow: 0 5px 16px rgba(22, 54, 92, 0.12);
    }

    .consultation-header h1 {
        color: white;
        font-size: 30px;
        margin: 0;
    }

    .consultation-header p {
        color: #e4f1ff;
        font-size: 15px;
        margin: 8px 0 0 0;
    }

    h2, h3, h4 {
        color: #16365c;
    }

    div[data-testid="stMetric"] {
        background: white;
        border: 1px solid #dceafa;
        border-radius: 12px;
        padding: 16px;
        box-shadow: 0 2px 8px rgba(22, 54, 92, 0.05);
    }

    div[data-testid="stExpander"] {
        background: white;
        border: 1px solid #dceafa;
        border-radius: 12px;
        margin-bottom: 12px;
    }

    div[data-testid="stForm"] {
        background: white;
        border: 1px solid #dceafa;
        border-radius: 14px;
        padding: 22px;
    }

    div[data-testid="stTextArea"] textarea {
        border-radius: 8px;
        border: 1px solid #dceafa;
    }

    div.stButton > button,
    div[data-testid="stFormSubmitButton"] > button {
        background-color: #1976c9;
        color: white;
        border: none;
        border-radius: 8px;
        font-weight: 600;
        padding: 8px 16px;
    }

    div.stButton > button:hover,
    div[data-testid="stFormSubmitButton"] > button:hover {
        background-color: #125b9c;
        color: white;
    }

    div[data-testid="stSelectbox"] {
        background: white;
        border-radius: 8px;
    }

    div[data-testid="stAlert"] {
        border-radius: 10px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

require_role("DOCTOR")
st.markdown(
    """
    <div class="consultation-header">
        <h1>🩺 Patient Consultation</h1>
        <p>
            Review patient health information, record diagnosis,
            prescribe treatment and manage patient care.
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)

db = get_session()
try:
    doctor = get_doctor_for_user(db, st.session_state.get("user_id"))
    if doctor is None:
        st.error("No active doctor profile is linked to this account.")
        st.stop()
    token = get_current_token(db, doctor.id)
    if token is None:
        camps = get_doctor_camps(db, doctor.id)
        if not camps:
            st.info("You are not allocated to a camp yet.")
        else:
            options = {f"{camp.name} ({camp.camp_date})": camp.id for camp in camps}
            selected = st.selectbox("Camp", list(options))
            if st.button("Call next patient", type="primary"):
                try:
                    call_next_patient(db, doctor.id, options[selected])
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))
        st.stop()

    registration = token.registration
    patient = registration.patient
    intake = registration.intake
    history = patient.medical_history
    st.markdown("### 👤 Current Patient Details")
    st.caption(f"Active consultation | Token Number: {token.token_number}")
    cols = st.columns(4)
    cols[0].metric("Name", patient.full_name)
    cols[1].metric("Age", patient.age if patient.age is not None else "—")
    cols[2].metric("Patient type", registration.patient_type.value)
    cols[3].metric("Severity", intake.severity if intake else "—")
    st.write(f"**Current symptoms:** {registration.symptoms or (intake.current_symptoms if intake else '—')}")
    st.markdown("### 📋 Patient Health Assessment")
    with st.expander("Registration Intake Details", expanded=True):
        st.write({"Symptoms": intake.current_symptoms if intake else None, "Duration": intake.symptom_duration_days if intake else None,
                  "Severity": intake.severity if intake else None, "Temperature": intake.temperature if intake else None,
                  "Blood pressure": intake.blood_pressure if intake else None})
    st.markdown("### 🩺 Medical History")
    with st.expander("Previous Medical Information", expanded=True):
        st.write({"Allergies": history.allergies if history else None, "Chronic conditions": history.chronic_conditions if history else None,
                  "Medications": history.current_medications if history else None})
    st.markdown("### 📝 Diagnosis & Treatment")
    st.caption("Enter the consultation findings and prescribed treatment.")

    with st.form("consultation_form"):
        diagnosis = st.text_area("Diagnosis")
        prescription = st.text_area("Prescription")
        notes = st.text_area("Notes")
        save_clicked = st.form_submit_button("Save consultation", type="primary")
    if save_clicked:
        try:
            save_consultation(db, doctor.id, token.id, diagnosis.strip() or None, prescription.strip() or None, notes.strip() or None)
            st.success("Consultation saved.")
        except ValueError as exc:
            st.error(str(exc))
    st.markdown("### ⚕️ Patient Care Actions")
    action_cols = st.columns(3)
    with action_cols[0]:
        if st.button("Complete consultation"):
            try:
                complete_current_patient(db, doctor.id, token.id)
                st.success("Consultation completed.")
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
    if registration.patient_type == PatientType.INPATIENT:
        admission = registration.admission
        if admission is None or admission.discharged_at is not None:
            beds = get_free_beds(db, doctor.id, token.id)
            if beds:
                with action_cols[1]:
                    bed_options = {f"Bed {bed.bed_number}": bed.id for bed in beds}
                    selected_bed = st.selectbox("Free bed", list(bed_options))
                    if st.button("Admit to bed"):
                        try:
                            admit_current_patient(db, doctor.id, token.id, bed_options[selected_bed])
                            st.success("Patient admitted.")
                            st.rerun()
                        except ValueError as exc:
                            st.error(str(exc))
            else:
                st.info("No free beds are available in this camp.")
        else:
            st.info(f"Admitted to bed {admission.bed.bed_number}.")
            with action_cols[2]:
                if st.button("Discharge"):
                    try:
                        discharge_current_patient(db, doctor.id, token.id)
                        st.success("Patient discharged.")
                        st.rerun()
                    except ValueError as exc:
                        st.error(str(exc))
finally:
    db.close()
