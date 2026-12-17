"""Live queue workspace for an authenticated doctor."""

import pandas as pd
import streamlit as st

from database.models import TokenStatus
from modules.camp_management import get_all_camps
from modules.doctor_management import get_all_doctor_allocations, get_all_doctors
from modules.queue_management import call_next, complete_token, get_queue, skip_token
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

    .queue-header {
        background: linear-gradient(120deg, #16365c, #1976c9);
        padding: 28px 32px;
        border-radius: 16px;
        margin-bottom: 25px;
        box-shadow: 0 5px 16px rgba(22, 54, 92, 0.12);
    }

    .queue-header h1 {
        color: white;
        font-size: 30px;
        margin: 0;
    }

    .queue-header p {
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
        padding: 16px;
        border-radius: 12px;
        box-shadow: 0 2px 8px rgba(22, 54, 92, 0.05);
    }

    div[data-testid="stDataFrame"] {
        background: white;
        border: 1px solid #dceafa;
        border-radius: 12px;
        padding: 8px;
    }

    div.stButton > button {
        background-color: #1976c9;
        color: white;
        border: none;
        border-radius: 8px;
        padding: 8px 18px;
        font-weight: 600;
    }

    div.stButton > button:hover {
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
    <div class="queue-header">
        <h1>🔢 My Patient Queue</h1>
        <p>
            Monitor patient tokens, manage waiting patients,
            and coordinate consultations efficiently.
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)

db = get_session()
try:
    doctors = get_all_doctors(db)
    doctor = next((item for item in doctors if item.user_id == st.session_state.get("user_id")), None)
    if doctor is None:
        st.error("No doctor profile is linked to this account.")
        st.stop()

    allocations = get_all_doctor_allocations(db, doctor_id=doctor.id)
    camps_by_id = {camp.id: camp for camp in get_all_camps(db)}
    camp_options = {
        f"{camps_by_id[item.camp_id].name} ({camps_by_id[item.camp_id].camp_date})": item.camp_id
        for item in allocations
        if item.camp_id in camps_by_id
    }
    if not camp_options:
        st.info("You are not allocated to a camp yet.")
        st.stop()

    st.markdown("### 🏥 Select Medical Camp")
    selected_label = st.selectbox("Choose your allocated camp", list(camp_options))
    camp_id = camp_options[selected_label]
    queue = get_queue(db, camp_id)

    if st.button("Call Next", type="primary"):
        try:
            token = call_next(db, camp_id, doctor.id)
            st.success(f"Now calling token {token.token_number}.")
            st.rerun()
        except ValueError as exc:
            st.warning(str(exc))

    st.dataframe(
        pd.DataFrame(
            [
                {
                    "Token": token.token_number,
                    "Patient": token.registration.patient.full_name,
                    "Priority": token.priority.value,
                    "Status": token.status.value,
                    "Called at": token.called_at or "-",
                    "Expected call": token.expected_call_time or "-",
                    "Doctor": token.doctor.full_name if token.doctor else "Unassigned",
                }
                for token in queue
            ]
        ),
        use_container_width=True,
        hide_index=True,
    )

    for token in queue:
        if token.status == TokenStatus.IN_CONSULTATION and token.doctor_id == doctor.id:
            left, middle, right = st.columns([3, 1, 1])
            left.write(f"Token {token.token_number} — {token.registration.patient.full_name}")
            if middle.button("Complete", key=f"complete_{token.id}"):
                complete_token(db, token.id)
                st.rerun()
            if right.button("Skip", key=f"skip_{token.id}"):
                skip_token(db, token.id)
                st.rerun()
finally:
    db.close()
