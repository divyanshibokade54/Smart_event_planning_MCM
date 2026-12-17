"""Patient's own registrations and queue tokens."""

import pandas as pd
import streamlit as st

from modules.patient_management import get_own_registrations, get_own_tokens
from modules.queue_management import predict_waiting_time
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

    .token-header {
        background: linear-gradient(120deg, #16365c, #1976c9);
        padding: 28px 32px;
        border-radius: 16px;
        margin-bottom: 25px;
    }

    .token-header h1 {
        color: white !important;
        font-size: 30px;
        margin-bottom: 8px;
    }

    .token-header p {
        color: #e4f1ff !important;
        font-size: 15px;
        margin-bottom: 0;
    }

    div[data-testid="stDataFrame"] {
        border: 1px solid #dceafa;
        border-radius: 12px;
        background: white;
    }

    div.stButton > button {
        background-color: #1976c9;
        color: white;
        border: none;
        border-radius: 8px;
        font-weight: 600;
    }

    div.stButton > button:hover {
        background-color: #125b9c;
        color: white;
    }

    div[data-testid="stAlert"] {
        border-radius: 10px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)
require_role("PATIENT")
patient_id = st.session_state.get("patient_id")
st.markdown(
    """
    <div class="token-header">
        <h1>🎫 My Registrations & Tokens</h1>
        <p>
            Track your medical camp registrations, token numbers,
            queue status and estimated waiting time.
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)
if patient_id is None:
    st.warning("No patient profile is linked to this account.")
    st.stop()
db = get_session()
try:
    registrations = get_own_registrations(db, patient_id, patient_id)
    st.markdown("### 📋 My Camp Registrations")
    st.caption("View your registration details and medical assessment status.")
    if registrations:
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
    else:
     st.info("You have not registered for any medical camps yet.")
    tokens = get_own_tokens(db, patient_id, patient_id)
    st.markdown("### ⏳ My Live Queue Status")
    st.caption("Check your token status and estimated waiting time.")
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
        if token_rows:
          st.dataframe(
        pd.DataFrame(token_rows),
        use_container_width=True,
        hide_index=True,
    )
        else:
         st.info("No queue tokens are available yet. Register for a medical camp to receive a token.")
finally:
    db.close()
