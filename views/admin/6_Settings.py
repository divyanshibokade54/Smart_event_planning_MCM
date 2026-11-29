"""Administrator editor for database-backed business rules."""

import streamlit as st

from services.settings_service import get_all_settings, set_setting
from utils.auth_guard import require_role
from utils.db_session import get_session


st.set_page_config(page_title="Medical Camp Management", page_icon="⚙️", layout="wide")
require_role("ADMIN")
st.title("Application Settings")
st.caption("Changes are stored in the database and apply to new queue and emergency operations.")

db = get_session()
try:
    settings = get_all_settings(db)
    options = {f"{item.key} — {item.description or item.value_type.value}": item for item in settings}
    if not options:
        st.info("No settings are available yet. Initialize the database first.")
    else:
        selected = options[st.selectbox("Setting", list(options))]
        with st.form("setting_form"):
            st.caption(f"Storage type: {selected.value_type.value}")
            value = st.text_area("Value", value=selected.value, height=180)
            save_clicked = st.form_submit_button("Save setting")
        if save_clicked:
            try:
                set_setting(db, selected.key, value, updated_by=st.session_state.get("user_id"))
                st.success("Setting saved.")
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
finally:
    db.close()
