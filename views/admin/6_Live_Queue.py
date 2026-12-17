"""Live queue monitoring for administrators and coordinators."""

import pandas as pd
import streamlit as st

from database.models import TokenStatus
from modules.camp_management import get_all_camps
from modules.doctor_management import get_all_doctors
from modules.queue_management import find_idle_doctors_with_waiting_patients, get_queue, predict_waiting_time
from utils.auth_guard import require_role
from utils.db_session import get_session


st.set_page_config(
    page_title="Live Queue | Medical Camp",
    page_icon="🔢",
    layout="wide"
)

require_role("ADMIN", "COORDINATOR")

# Ocean Blue Theme
st.markdown("""
<style>
.stApp {
    background-color: #f3f8fd;
}

.block-container {
    max-width: 100%;
    padding: 2rem 3% 3rem 3%;
}

h1, h2, h3 {
    color: #16365c;
}

/* Page Header */
.queue-header {
    background: linear-gradient(120deg, #16365c, #1976c9);
    padding: 30px 34px;
    border-radius: 16px;
    margin-bottom: 25px;
    box-shadow: 0 5px 18px rgba(22, 54, 92, 0.12);
}

.queue-header h1 {
    color: white !important;
    font-size: 32px;
    font-weight: 750;
    margin-bottom: 8px;
}

.queue-header p {
    color: #e4f1ff;
    font-size: 15px;
    margin-bottom: 0;
}

/* Section Cards */
.queue-section {
    background: white;
    border: 1px solid #dceafa;
    border-radius: 14px;
    padding: 18px;
    margin: 12px 0;
    box-shadow: 0 3px 12px rgba(22, 54, 92, 0.04);
}

/* Tables */
div[data-testid="stDataFrame"] {
    border: 1px solid #dceafa;
    border-radius: 12px;
    overflow: hidden;
}

/* Buttons */
div.stButton > button {
    background-color: #1976c9;
    color: white;
    border: none;
    border-radius: 9px;
    font-weight: 600;
}

div.stButton > button:hover {
    background-color: #125b9c;
    color: white;
}

/* Select box */
div[data-testid="stSelectbox"] div[data-baseweb="select"] {
    border-radius: 8px;
}

/* Alerts */
div[data-testid="stAlert"] {
    border-radius: 10px;
}

</style>
""", unsafe_allow_html=True)

# Dashboard Header
st.markdown("""
<div class="queue-header">
    <h1>🔢 Live Queue Monitoring</h1>
    <p>Monitor patient waiting lists, predicted waiting times
    and doctor workload across medical camps.</p>
</div>
""", unsafe_allow_html=True)

refresh_col, info_col = st.columns([1, 5])

with refresh_col:
    if st.button("🔄 Refresh Queue", use_container_width=True):
        st.rerun()

with info_col:
    st.caption("Refresh the dashboard to retrieve the latest queue information.")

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
    st.markdown("### 📋 Patient Queue")
    st.caption("Patient tokens, priority levels, current status and estimated waiting time.")
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    st.markdown("### 👨‍⚕️ Doctor Workload")
    st.caption("Monitor assigned patients and the current workload of active doctors.")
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
