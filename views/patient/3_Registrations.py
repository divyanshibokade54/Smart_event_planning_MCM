"""Patient's own registrations and queue tokens."""

import pandas as pd
import streamlit as st

from modules.patient_management import get_own_registrations, get_own_tokens
from modules.queue_management import predict_waiting_time
from utils.auth_guard import require_role
from utils.db_session import get_session


st.set_page_config(page_title="Medical Camp Management", page_icon="🏥", layout="wide")
require_role("PATIENT")
patient_id = st.session_state.get("patient_id")
st.title("My Token")
if patient_id is None:
    st.warning("No patient profile is linked to this account.")
    st.stop()
db = get_session()
try:
    registrations = get_own_registrations(db, patient_id, patient_id)
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "ID": item.id,
                    "Camp ID": item.camp_id,
                    "Type": item.patient_type.value,
                    "Status": item.status.value,
                    "Symptoms": item.intake.current_symptoms if item.intake else item.symptoms,
                    "Severity": item.intake.severity if item.intake else "-",
                    "Registered": item.registered_at,
                }
                for item in registrations
            ]
        ),
        use_container_width=True,
        hide_index=True,
    )
    tokens = get_own_tokens(db, patient_id, patient_id)
    st.subheader("Live queue status")
    token_rows = []
    for item in tokens:
        estimated_wait, explanation = predict_waiting_time(db, item.id)
        camp = item.camp
        token_rows.append(
            {
                "Token": item.token_number,
                "Camp": camp.name,
                "Status": item.status.value,
                "Estimated wait (min)": estimated_wait,
                "Expected call": item.expected_call_time or "-",
                "Camp time": f"{camp.start_time or '-'} to {camp.end_time or '-'}",
                "Place": f"{camp.location.name} ({camp.target_city or camp.location.city or '-'})",
                "Explanation": explanation,
            }
        )
    st.dataframe(
        pd.DataFrame(
            token_rows
        ),
        use_container_width=True,
        hide_index=True,
    )
finally:
    db.close()
