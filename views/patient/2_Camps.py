"""Patient view of available camps."""

import pandas as pd
import streamlit as st

from modules.patient_management import get_all_camps
from utils.auth_guard import require_role
from utils.db_session import get_session


st.set_page_config(page_title="Medical Camp Management", page_icon="🏥", layout="wide")
require_role("PATIENT")
st.title("Available Medical Camps")
db = get_session()
try:
    camps = get_all_camps(db)
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "Name": camp.name,
                    "Date": camp.camp_date,
                    "Status": camp.status.value,
                    "Capacity": camp.capacity,
                    "Location": camp.location.name if camp.location else "",
                }
                for camp in camps
            ]
        ),
        use_container_width=True,
        hide_index=True,
    )
finally:
    db.close()
