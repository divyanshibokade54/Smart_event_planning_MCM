"""Patient notifications view."""

import pandas as pd
import streamlit as st

from modules.patient_management import get_own_notifications
from modules.emergency_management import mark_notification_read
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

    .notification-header {
        background: linear-gradient(120deg, #16365c, #1976c9);
        padding: 28px 32px;
        border-radius: 16px;
        margin-bottom: 25px;
    }

    .notification-header h1 {
        color: white !important;
        font-size: 30px;
        margin-bottom: 8px;
    }

    .notification-header p {
        color: #e4f1ff !important;
        font-size: 15px;
        margin-bottom: 0;
    }

    div[data-testid="stMetric"] {
        background: white;
        border: 1px solid #dceafa;
        border-radius: 12px;
        padding: 18px;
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
    </style>
    """,
    unsafe_allow_html=True,
)
require_role("PATIENT")
st.markdown(
    """
    <div class="notification-header">
        <h1>🔔 My Notifications</h1>
        <p>
            Stay informed about medical camp updates,
            emergency alerts and important healthcare notifications.
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)
user_id = st.session_state.get("user_id")
db = get_session()
try:
    notifications = get_own_notifications(db, user_id, user_id)
    unread_count = sum(not item.is_read for item in notifications)

    st.markdown("### 📬 Notification Summary")
    st.metric("Unread Notifications", unread_count)

    st.markdown("### 📋 All Notifications")
    if notifications:
     st.dataframe(
        pd.DataFrame(
            [
                {
                    "Alert ID": item.alert_id,
                    "Severity": item.alert.severity.value,
                    "Message": item.alert.description,
                    "Read": "Yes" if item.is_read else "No",
                    "Sent": item.sent_at,
                }
                for item in notifications
            ]
        ),
        use_container_width=True,
        hide_index=True,
    )
    else:
     st.info("You don't have any notifications yet.")
    for item in notifications:
        if not item.is_read and st.button(f"Mark alert {item.alert_id} as read", key=f"read_{item.id}"):
            mark_notification_read(db, item.id, user_id)
            st.rerun()
finally:
    db.close()
