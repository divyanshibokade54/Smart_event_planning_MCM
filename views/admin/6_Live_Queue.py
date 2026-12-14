"""Live queue monitoring for administrators and coordinators."""

import pandas as pd
import streamlit as st

from database.models import TokenStatus
from modules.camp_management import get_all_camps
from modules.doctor_management import get_all_doctors
from modules.queue_management import find_idle_doctors_with_waiting_patients, get_queue, predict_waiting_time
from utils.auth_guard import require_role
from utils.db_session import get_session

st.set_page_config(page_title="Live Queue", page_icon="🔢", layout="wide")
require_role("ADMIN", "COORDINATOR")
st.title("Live Queue")

if st.button("Refresh"):
    st.rerun()

db = get_session()
try:
    camps = get_all_camps(db, limit=500)
    if not camps:
        st.info("No camps are available.")
        st.stop()
    camp_options = {f"{camp.name} ({camp.camp_date})": camp.id for camp in camps}
    selected_camp = st.selectbox("Select camp", list(camp_options))
    camp_id = camp_options[selected_camp]
    queue = get_queue(db, camp_id)
    idle_doctors = find_idle_doctors_with_waiting_patients(db, camp_id)
    if idle_doctors:
        st.warning("Idle doctors with waiting patients: " + "; ".join(item["message"] for item in idle_doctors))

    rows = []
    for token in queue:
        predicted_wait, _ = predict_waiting_time(db, token.id)
        rows.append({"Token": token.token_number, "Patient": token.registration.patient.full_name,
                     "Priority": token.priority.value, "Status": token.status.value,
                     "Predicted wait (minutes)": round(predicted_wait, 1)})
    st.subheader("Live queue")
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    st.subheader("Doctor workload")
    doctors = {doctor.id: doctor for doctor in get_all_doctors(db, is_active=True, limit=500)}
    doctor_rows = []
    for doctor in doctors.values():
        assigned = [token for token in queue if token.doctor_id == doctor.id]
        current = next((token for token in assigned if token.status == TokenStatus.IN_CONSULTATION), None)
        waiting_count = sum(token.status == TokenStatus.WAITING and token.doctor_id == doctor.id for token in queue)
        if assigned or any(item["doctor_id"] == doctor.id for item in idle_doctors):
            doctor_rows.append({"Doctor": doctor.full_name,
                                "Current patient": current.registration.patient.full_name if current else "—",
                                "Waiting count": waiting_count})
    st.dataframe(pd.DataFrame(doctor_rows), use_container_width=True, hide_index=True)
finally:
    db.close()
