"""Patient notifications view."""

import pandas as pd
import streamlit as st

from modules.patient_management import get_own_notifications
from modules.emergency_management import mark_notification_read
from utils.auth_guard import require_role
from utils.db_session import get_session


st.set_page_config(page_title="Medical Camp Management", page_icon="🏥", layout="wide")
require_role("PATIENT")
st.title("My Notifications")
user_id = st.session_state.get("user_id")
db = get_session()
try:
    notifications = get_own_notifications(db, user_id, user_id)
    st.metric("Unread notifications", sum(not item.is_read for item in notifications))
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "Alert ID": item.alert_id,
                    "Severity": item.alert.severity.value,
                    "Message": item.alert.description,
                    "Read": item.is_read,
                    "Sent": item.sent_at,
                }
                for item in notifications
            ]
        ),
        use_container_width=True,
        hide_index=True,
    )
    for item in notifications:
        if not item.is_read and st.button(f"Mark alert {item.alert_id} as read", key=f"read_{item.id}"):
            mark_notification_read(db, item.id, user_id)
            st.rerun()
finally:
    db.close()
