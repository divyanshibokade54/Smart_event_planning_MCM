"""Patient profile view."""

import streamlit as st

from modules.patient_management import get_own_profile, update_own_profile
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
    st.title("My Profile")
    with st.form("profile_form"):
        full_name = st.text_input("Full name", value=patient.full_name)
        phone = st.text_input("Phone", value=patient.phone)
        address = st.text_input("Address", value=patient.address or "")
        save_clicked = st.form_submit_button("Save profile")
    if save_clicked:
        try:
            update_own_profile(db, patient_id, patient_id, full_name=full_name, phone=phone, address=address or None)
            st.success("Profile updated.")
            st.rerun()
        except ValueError as exc:
            st.error(str(exc))
finally:
    db.close()
