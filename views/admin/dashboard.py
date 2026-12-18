"""Analytics dashboard for administrators."""

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from crud.camps import get_all_camps
from services.analytics_service import (
    bed_occupancy, camp_performance, doctor_utilization, emergency_response_time,
    live_emergencies, patient_stats, queue_health, registrations_over_time,
    resource_consumption,
)
from services.resource_service import get_expiry_warnings, get_low_stock
from utils.auth_guard import require_role
from utils.db_session import get_session


st.set_page_config(page_title="Admin Analytics", page_icon="MC", layout="wide")
st.markdown("""
<style>
/* Main dashboard background */
.stApp {
    background-color: #f3f8fd;
}

.block-container {
    max-width: 100%;
    padding-top: 2rem;
    padding-left: 3%;
    padding-right: 3%;
    padding-bottom: 2rem;
}

/* Dashboard heading */
h1, h2, h3 {
    color: #16365c;
}

.dashboard-heading {
    background: linear-gradient(120deg, #16365c, #1976c9);
    padding: 24px 30px;
    border-radius: 16px;
    margin-bottom: 22px;
    color: white;
}

.dashboard-heading h1 {
    color: white !important;
    margin: 0;
    font-size: 30px;
}

.dashboard-heading p {
    color: #e4f1ff;
    margin: 8px 0 0 0;
}

/* KPI metric cards */
div[data-testid="stMetric"] {
    background: white;
    border: 1px solid #dceafa;
    border-radius: 14px;
    padding: 18px 15px;
    box-shadow: 0 3px 12px rgba(30, 90, 150, 0.07);
}

div[data-testid="stMetricLabel"] {
    color: #64748b;
    font-weight: 600;
}

div[data-testid="stMetricValue"] {
    color: #1976c9;
    font-weight: 700;
}

/* Sections and charts */
div[data-testid="stPlotlyChart"] {
    background: white;
    border: 1px solid #dceafa;
    border-radius: 14px;
    padding: 10px;
    box-shadow: 0 3px 12px rgba(30, 90, 150, 0.05);
}

/* Tables */
div[data-testid="stDataFrame"] {
    border: 1px solid #dceafa;
    border-radius: 10px;
    overflow: hidden;
}

/* Buttons */
div.stDownloadButton > button {
    background-color: #1976c9;
    color: white;
    border: none;
    border-radius: 8px;
    font-weight: 600;
}

div.stDownloadButton > button:hover {
    background-color: #125b9c;
    color: white;
}

/* Filter */
div[data-testid="stSelectbox"] label {
    color: #16365c;
    font-weight: 600;
}
</style>
""", unsafe_allow_html=True)
require_role("ADMIN")
st.markdown("""
<div class="dashboard-heading">
    <h1> Admin Analytics Dashboard</h1>
    <p>
        Monitor medical camps, patient registrations,
        doctors, resources and emergency operations.
    </p>
</div>
""", unsafe_allow_html=True)

st.caption("Live operational analytics · Data refreshes every 30 seconds.")


@st.cache_data(ttl=30, show_spinner=False)
def _cached_analytics(_db, camp_id):
    return {
        "patients": patient_stats(_db, camp_id),
        "doctors": doctor_utilization(_db, camp_id),
        "resources": resource_consumption(_db, camp_id),
        "camps": camp_performance(_db, camp_id),
        "over_time": registrations_over_time(_db, camp_id),
        "beds": bed_occupancy(_db, camp_id),
        "queue": queue_health(_db, camp_id),
        "emergencies": live_emergencies(_db, camp_id),
        "response_time": emergency_response_time(_db, camp_id),
    }


def _csv_download(frame: pd.DataFrame, label: str, filename: str, key: str) -> None:
    st.download_button(label, frame.to_csv(index=False).encode("utf-8"), filename, "text/csv", key=key)


db = get_session()
try:
    camps = get_all_camps(db, limit=100000)
    options = {"All camps": None} | {f"{camp.name} ({camp.camp_date})": camp.id for camp in camps}
    selected = st.selectbox("Camp filter", list(options))
    data = _cached_analytics(db, options[selected])
    stats = data["patients"]

    kpis = st.columns(6)
    kpis[0].metric("Registrations", stats["total"])
    kpis[1].metric("OPD", stats["opd"])
    kpis[2].metric("IPD", stats["ipd"])
    kpis[3].metric("Open emergencies", len(data["emergencies"]))
    kpis[4].metric("Queue waiting", data["queue"]["waiting"])
    kpis[5].metric("Bed occupancy", f"{data['beds']['occupancy_rate']}%")

    left, right = st.columns(2)
    with left:
        pie = pd.DataFrame({"Type": ["OPD", "IPD"], "Patients": [stats["opd"], stats["ipd"]]})
        st.plotly_chart(px.pie(pie, names="Type", values="Patients", title="OPD vs IPD"), use_container_width=True)
    with right:
        doctors = data["doctors"]
        st.plotly_chart(px.bar(doctors, x="Doctor", y="Consultations", title="Doctor utilization") if not doctors.empty else go.Figure(), use_container_width=True)
        _csv_download(doctors, "Download doctor utilization CSV", "doctor_utilization.csv", "doctor_csv")

    left, right = st.columns(2)
    with left:
        resources = data["resources"]
        st.plotly_chart(px.bar(resources, x="Resource", y="Consumed", title="Resource consumption") if not resources.empty else go.Figure(), use_container_width=True)
        _csv_download(resources, "Download resource consumption CSV", "resource_consumption.csv", "resource_csv")
    with right:
        timeline = data["over_time"]
        st.plotly_chart(px.line(timeline, x="Date", y="Registrations", markers=True, title="Registrations over time") if not timeline.empty else go.Figure(), use_container_width=True)

    performance = data["camps"]
    gauge_value = float(performance["Capacity %"].iloc[0]) if len(performance) == 1 else (float(performance["Registrations"].sum() * 100 / performance["Capacity"].sum()) if not performance.empty else 0)
    gauge = go.Figure(go.Indicator(mode="gauge+number", value=gauge_value, title={"text": "Capacity utilization"}, gauge={"axis": {"range": [0, 100]}}))
    st.plotly_chart(gauge, use_container_width=True)

    st.subheader("Camp performance")
    st.dataframe(performance, use_container_width=True, hide_index=True)
    _csv_download(performance, "Download camp performance CSV", "camp_performance.csv", "camp_csv")

    st.subheader("Live emergency panel")
    if data["emergencies"]:
        emergency_frame = pd.DataFrame([{"ID": item.id, "Camp": item.camp.name, "Severity": item.severity.value,
                                         "Description": item.description, "Status": item.status.value} for item in data["emergencies"]])
        st.dataframe(emergency_frame, use_container_width=True, hide_index=True)
        _csv_download(emergency_frame, "Download emergency CSV", "emergencies.csv", "emergency_csv")
    else:
        st.success("No active emergencies.")
    st.caption(f"Average emergency response time: {data['response_time'] if data['response_time'] is not None else '—'} minutes")

    st.subheader("Queue health")
    queue = data["queue"]
    st.write(f"Waiting: {queue['waiting']} · In consultation: {queue['in_consultation']} · Allocated doctors: {queue['allocated_doctors']}")
    if queue["idle_doctors"]:
        st.warning("Idle allocated doctors: " + ", ".join(queue["idle_doctors"]))

    st.subheader("Inventory warnings")
    low_stock = get_low_stock(db)
    expiry = get_expiry_warnings(db)
    warning_frame = pd.DataFrame([{"Resource": item.name, "Available": item.quantity_available, "Reorder level": item.reorder_level, "Expiry": item.expiry_date} for item in low_stock + expiry])
    st.dataframe(warning_frame.drop_duplicates(subset=["Resource"]) if not warning_frame.empty else warning_frame, use_container_width=True, hide_index=True)
    _csv_download(warning_frame, "Download inventory warnings CSV", "inventory_warnings.csv", "inventory_csv")
finally:
    db.close()
