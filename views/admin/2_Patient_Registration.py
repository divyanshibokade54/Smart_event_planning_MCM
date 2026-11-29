"""Register patients for OPD or IPD care at a medical camp."""

import pandas as pd
import streamlit as st

from modules.patient_management import (
    get_all_camps,
    create_patient,
    delete_patient,
    delete_registration,
    get_all_patients,
    get_all_registrations,
    update_patient,
    update_registration,
    register_for_camp,
)
from database.models import Gender, PatientType, RegistrationStatus
from modules.schemas import RegistrationIntakeData
from services.settings_service import get_setting
from utils.auth_guard import require_role
from utils.db_session import get_session


st.set_page_config(page_title="Medical Camp Management", page_icon="🏥", layout="wide")
require_role("ADMIN")
st.title("Patient Registration")

db = get_session()
try:
    min_severity = get_setting(db, "triage.min_severity")
    max_severity = get_setting(db, "triage.max_severity")
    camps = get_all_camps(db)
    st.subheader("Register a patient")
    if not camps:
        st.warning("Create a medical camp before registering patients.")
    else:
        camp_options = {f"{camp.name} ({camp.camp_date})": camp.id for camp in camps}
        with st.form("patient_registration_form"):
            full_name = st.text_input("Patient full name")
            phone = st.text_input("Phone number")
            age = st.number_input("Age", min_value=0, max_value=120, value=30)
            gender = st.selectbox("Gender", list(Gender), format_func=lambda item: item.value)
            blood_group = st.text_input("Blood group", placeholder="Example: O+")
            address = st.text_input("Address")
            camp_label = st.selectbox("Medical camp", list(camp_options))
            patient_type = st.selectbox("Patient type", list(PatientType), format_func=lambda item: item.value)
            symptoms = st.text_area("Symptoms")
            symptom_duration_days = st.number_input("Symptom duration (days)", min_value=0, value=0)
            severity = st.slider("Triage severity", min_value=min_severity, max_value=max_severity, value=min_severity)
            is_pregnant = st.checkbox("Currently pregnant", value=False)
            register_clicked = st.form_submit_button("Register patient")
        if register_clicked:
            try:
                patient = create_patient(
                    db,
                    full_name=full_name,
                    phone=phone,
                    age=age,
                    gender=gender,
                    blood_group=blood_group or None,
                    address=address or None,
                )
                intake = RegistrationIntakeData(
                    current_symptoms=symptoms,
                    symptom_duration_days=symptom_duration_days,
                    severity=severity,
                    is_pregnant=is_pregnant,
                )
                registration, priority = register_for_camp(
                    db,
                    patient.id,
                    camp_options[camp_label],
                    patient_type,
                    intake,
                    raised_by=st.session_state.get("user_id"),
                )
                st.success(
                    f"Patient registered successfully. Registration ID: {registration.id}; "
                    f"token {registration.token.token_number}; priority {priority.value}."
                )
            except ValueError as exc:
                st.error(str(exc))

    patients = get_all_patients(db)
    registrations = get_all_registrations(db)
    st.subheader("Patients")
    st.dataframe(
        pd.DataFrame(
            [
                {"ID": patient.id, "Name": patient.full_name, "Phone": patient.phone, "Age": patient.age, "Gender": patient.gender.value if patient.gender else ""}
                for patient in patients
            ]
        ),
        use_container_width=True,
        hide_index=True,
    )
    if patients:
        patient_options = {f"{patient.full_name} ({patient.phone})": patient.id for patient in patients}
        selected_patient_label = st.selectbox("Edit or delete patient", list(patient_options))
        selected_patient_id = patient_options[selected_patient_label]
        selected_patient = next(patient for patient in patients if patient.id == selected_patient_id)
        with st.form("edit_patient_form"):
            edit_patient_name = st.text_input("Name", value=selected_patient.full_name)
            edit_patient_phone = st.text_input("Phone", value=selected_patient.phone)
            edit_patient_age = st.number_input("Age", min_value=0, max_value=120, value=selected_patient.age or 0)
            save_patient_clicked = st.form_submit_button("Save patient")
        if save_patient_clicked:
            try:
                update_patient(db, selected_patient_id, full_name=edit_patient_name, phone=edit_patient_phone, age=edit_patient_age)
                st.success("Patient updated successfully.")
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
        if st.button("Delete selected patient"):
            try:
                delete_patient(db, selected_patient_id)
                st.success("Patient deleted successfully.")
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))

    st.subheader("Registrations")
    st.dataframe(
        pd.DataFrame(
            [
                {"ID": item.id, "Camp ID": item.camp_id, "Patient ID": item.patient_id, "Type": item.patient_type.value, "Status": item.status.value}
                for item in registrations
            ]
        ),
        use_container_width=True,
        hide_index=True,
    )
    if registrations:
        registration_options = {f"Registration {item.id} (Patient {item.patient_id})": item.id for item in registrations}
        selected_registration = st.selectbox("Edit or delete registration", list(registration_options))
        selected_registration_id = registration_options[selected_registration]
        with st.form("edit_registration_form"):
            edit_type = st.selectbox("Patient type", list(PatientType), format_func=lambda item: item.value)
            edit_status = st.selectbox("Status", list(RegistrationStatus), format_func=lambda item: item.value)
            save_registration_clicked = st.form_submit_button("Save registration")
        if save_registration_clicked:
            try:
                update_registration(db, selected_registration_id, patient_type=edit_type, status=edit_status)
                st.success("Registration updated successfully.")
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
        if st.button("Delete selected registration"):
            try:
                delete_registration(db, selected_registration_id)
                st.success("Registration deleted successfully.")
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
finally:
    db.close()
