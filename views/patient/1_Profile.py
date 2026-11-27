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
    st.title("My Profile and History")
    st.caption("Your saved medical history is reused when you register for future camps.")

    with st.form("profile_form"):
        st.subheader("Basic profile")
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
        st.subheader("Medical history")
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
