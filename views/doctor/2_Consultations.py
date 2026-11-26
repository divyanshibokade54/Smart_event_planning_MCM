"""Placeholder for doctor consultations."""

import streamlit as st

from utils.auth_guard import require_role


st.set_page_config(page_title="Medical Camp Management", page_icon="🏥", layout="wide")
require_role("DOCTOR")
st.title("Consultations")
st.info("Consultation operations will be added in Phase B3.")
