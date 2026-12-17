"""Modern camp and location management page."""

from datetime import date, time

import streamlit as st
import pandas as pd

from modules.camp_management import (
    create_camp,
    create_location,
    delete_camp,
    delete_location,
    get_all_camps,
    get_all_locations,
    update_camp,
    update_location,
    camp_loads,
)

from database.models import CampStatus, CampType
from utils.auth_guard import require_role
from utils.db_session import get_session


st.set_page_config(
    page_title="Camps | Medical Camp Management",
    page_icon="🏥",
    layout="wide",
)

require_role("ADMIN", "COORDINATOR")


# --------------------------------------------------
# PAGE STYLING
# --------------------------------------------------


st.markdown("""
<style>

/* Main page */
.stApp {
    background-color: #f3f8fd;
}

.block-container {
    max-width: 100%;
    padding: 2rem 3% 3rem 3%;
}

/* Camp page header */
.camp-hero {
    padding: 28px 32px;
    border-radius: 16px;
    background: linear-gradient(120deg, #16365c, #1976c9);
    color: white;
    margin-bottom: 26px;
    box-shadow: 0 5px 18px rgba(22, 54, 92, 0.12);
}

.camp-hero h1 {
    color: white !important;
    margin: 8px 0;
    font-size: 32px;
    font-weight: 750;
}

.camp-hero p {
    color: #e4f1ff;
    margin-top: 8px;
    font-size: 15px;
}

/* Section labels */
.section-kicker {
    font-size: 12px;
    font-weight: 750;
    letter-spacing: 0.12em;
    color: #1976c9;
    margin: 12px 0;
}

/* Headings */
h1, h2, h3, h4 {
    color: #16365c;
}

/* Overview metric cards */
.info-tile {
    border: 1px solid #dceafa;
    border-radius: 14px;
    padding: 20px;
    background: white;
    min-height: 105px;
    box-shadow: 0 3px 12px rgba(22, 54, 92, 0.06);
    transition: 0.2s ease;
}

.info-tile:hover {
    border-color: #1976c9;
    box-shadow: 0 5px 16px rgba(25, 118, 201, 0.12);
}

.info-tile .number {
    font-size: 30px;
    font-weight: 750;
    color: #1976c9;
    margin-top: 8px;
}

.info-tile .label {
    font-size: 14px;
    color: #64748b;
    font-weight: 600;
}

/* Location and camp cards */
.camp-card {
    border: 1px solid #dceafa;
    border-radius: 14px;
    padding: 18px 20px;
    margin: 10px 0;
    background: white;
    box-shadow: 0 3px 12px rgba(22, 54, 92, 0.05);
    transition: 0.2s ease;
}

.camp-card:hover {
    border-color: #1976c9;
    box-shadow: 0 5px 16px rgba(25, 118, 201, 0.10);
}

.camp-card h4 {
    margin: 0 0 10px;
    color: #16365c;
    font-size: 18px;
}

.camp-meta {
    font-size: 14px;
    color: #64748b;
    margin-top: 7px;
}

/* Forms and expanders */
div[data-testid="stForm"] {
    background: white;
    border: 1px solid #dceafa;
    border-radius: 14px;
    padding: 20px;
}

div[data-testid="stExpander"] {
    background: white;
    border: 1px solid #dceafa;
    border-radius: 12px;
    margin-bottom: 12px;
}

/* Buttons */
div.stButton > button,
div[data-testid="stFormSubmitButton"] > button {
    background-color: #1976c9;
    color: white;
    border: none;
    border-radius: 9px;
    font-weight: 600;
    padding: 9px 18px;
}

div.stButton > button:hover,
div[data-testid="stFormSubmitButton"] > button:hover {
    background-color: #125b9c;
    color: white;
    border: none;
}

/* Input fields */
div[data-testid="stTextInput"] input,
div[data-testid="stTextArea"] textarea,
div[data-testid="stNumberInput"] input {
    border-radius: 8px;
    border-color: #cbdced;
}

/* Select boxes and date/time controls */
div[data-testid="stSelectbox"] > div,
div[data-testid="stDateInput"] > div,
div[data-testid="stTimeInput"] > div {
    border-radius: 8px;
}

/* Data tables */
div[data-testid="stDataFrame"] {
    border: 1px solid #dceafa;
    border-radius: 10px;
    overflow: hidden;
}

/* Dividers */
hr {
    border-color: #dceafa;
}

</style>
""", unsafe_allow_html=True)


# --------------------------------------------------
# PAGE HEADER
# --------------------------------------------------

st.markdown("""
<div class="camp-hero">
    <div style="font-size:0.75rem;letter-spacing:0.12em;font-weight:700">
        OPERATIONS / LOCATIONS
    </div>
    <h1>Camp & Location Management</h1>
    <p>
        Create outreach locations, schedule medical camps
        and monitor capacity and status.
    </p>
</div>
""", unsafe_allow_html=True)


# --------------------------------------------------
# HELPER FUNCTIONS
# --------------------------------------------------

def camp_status_counts(camps):
    return {
        status.value: sum(
            1 for camp in camps
            if camp.status == status
        )
        for status in CampStatus
    }


# --------------------------------------------------
# DATABASE SESSION
# --------------------------------------------------

db = get_session()

try:

    locations = get_all_locations(db)
    camps = get_all_camps(db)

    counts = camp_status_counts(camps)

    # --------------------------------------------------
    # SUMMARY CARDS
    # --------------------------------------------------

    st.markdown(
        '<div class="section-kicker">OVERVIEW</div>',
        unsafe_allow_html=True
    )

    metric_cols = st.columns(4)

    metrics = [
        ("Total Camps", len(camps)),
        ("Locations", len(locations)),
        ("Planned Camps", counts.get("PLANNED", 0)),
        ("Completed Camps", counts.get("COMPLETED", 0)),
    ]

    for col, (label, value) in zip(metric_cols, metrics):

        with col:

            st.markdown(
                f"""
                <div class="info-tile">
                    <div class="label">{label}</div>
                    <div class="number">{value}</div>
                </div>
                """,
                unsafe_allow_html=True
            )

    # --------------------------------------------------
    # LOCATION MANAGEMENT
    # --------------------------------------------------

    st.divider()

    st.markdown(
        '<div class="section-kicker">LOCATION DIRECTORY</div>',
        unsafe_allow_html=True
    )

    st.subheader("📍 Locations")

    with st.expander("＋ Add a New Location", expanded=not locations):

        with st.form("create_location_form", clear_on_submit=True):

            col1, col2 = st.columns(2)

            with col1:

                location_name = st.text_input(
                    "Location Name",
                    placeholder="Community Health Centre"
                )

                city = st.text_input(
                    "City",
                    placeholder="Mangaluru"
                )

            with col2:

                address = st.text_input(
                    "Address",
                    placeholder="Street, area or landmark"
                )

                st.caption(
                    "Enter the venue details where the medical camp will be conducted."
                )

            create_location_clicked = st.form_submit_button(
                "Create Location",
                type="primary",
                use_container_width=True
            )

        if create_location_clicked:

            if not location_name.strip() or not address.strip():
                st.error("Location name and address are required.")

            else:

                try:

                    create_location(
                        db,
                        location_name.strip(),
                        address.strip(),
                        city.strip() or None
                    )

                    st.success("Location created successfully!")

                    st.rerun()

                except ValueError as exc:

                    st.error(str(exc))

    # --------------------------------------------------
    # DISPLAY LOCATIONS
    # --------------------------------------------------

    if locations:

        st.markdown("#### Available Locations")

        location_columns = st.columns(2)

        for index, location in enumerate(locations):

            with location_columns[index % 2]:

                st.markdown(
                    f"""
                    <div class="camp-card">
                        <h4>📍 {location.name}</h4>
                        <div class="camp-meta">
                            {location.address}
                        </div>
                        <div class="camp-meta">
                            🏙️ {location.city or "City not specified"}
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True
                )

        # EDIT LOCATION

        with st.expander("✏️ Edit or Remove a Location"):

            location_labels = {
                f"{loc.name} — {loc.city or 'No city'} (ID {loc.id})": loc.id
                for loc in locations
            }

            selected_location = st.selectbox(
                "Choose Location",
                list(location_labels),
                key="edit_location_choice"
            )

            location_id = location_labels[selected_location]

            location = next(
                loc for loc in locations
                if loc.id == location_id
            )

            with st.form("edit_location_form"):

                col1, col2 = st.columns(2)

                with col1:

                    edit_name = st.text_input(
                        "Location Name",
                        value=location.name
                    )

                    edit_city = st.text_input(
                        "City",
                        value=location.city or ""
                    )

                with col2:

                    edit_address = st.text_input(
                        "Address",
                        value=location.address
                    )

                save_location = st.form_submit_button(
                    "Save Location",
                    type="primary"
                )

            if save_location:

                if not edit_name.strip() or not edit_address.strip():

                    st.error("Location name and address are required.")

                else:

                    try:

                        update_location(
                            db,
                            location_id,
                            name=edit_name.strip(),
                            address=edit_address.strip(),
                            city=edit_city.strip() or None
                        )

                        st.success("Location updated successfully!")

                        st.rerun()

                    except ValueError as exc:

                        st.error(str(exc))

            if st.button(
                "Delete Selected Location",
                key="delete_location"
            ):

                try:

                    delete_location(db, location_id)

                    st.success("Location deleted successfully!")

                    st.rerun()

                except ValueError as exc:

                    st.error(str(exc))

    else:

        st.info(
            "No locations available. Create a location before scheduling a camp."
        )

    # --------------------------------------------------
    # CREATE MEDICAL CAMP
    # --------------------------------------------------

    st.divider()

    st.markdown(
        '<div class="section-kicker">CAMP SCHEDULING</div>',
        unsafe_allow_html=True
    )

    st.subheader("🏥 Create Medical Camp")

    if not locations:

        st.warning(
            "Please create at least one location before creating a medical camp."
        )

    else:

        location_options = {
            f"{loc.name} ({loc.city or 'City not set'})": loc.id
            for loc in locations
        }

        with st.form("create_camp_form", clear_on_submit=True):

            camp_name = st.text_input(
                "Camp Name",
                placeholder="Rural Health Outreach Camp"
            )

            description = st.text_area(
                "Description",
                placeholder="Describe the medical services provided."
            )

            col1, col2, col3 = st.columns(3)

            with col1:

                camp_date = st.date_input(
                    "Camp Date",
                    value=date.today()
                )

                start_time = st.time_input(
                    "Start Time",
                    value=time(9, 0)
                )

            with col2:

                capacity = st.number_input(
                    "Patient Capacity",
                    min_value=1,
                    max_value=100000,
                    value=100,
                    step=10
                )

                end_time = st.time_input(
                    "End Time",
                    value=time(16, 0)
                )

            with col3:

                camp_status = st.selectbox(
                    "Status",
                    list(CampStatus),
                    format_func=lambda x: x.value
                )

                camp_type = st.selectbox(
                    "Camp Type",
                    list(CampType),
                    format_func=lambda x: x.value
                )

            col4, col5 = st.columns(2)

            with col4:

                target_city = st.text_input(
                    "Target City",
                    placeholder="City served by this camp"
                )

            with col5:

                selected_location_label = st.selectbox(
                    "Location",
                    list(location_options)
                )

            create_camp_clicked = st.form_submit_button(
                "＋ Create Medical Camp",
                type="primary",
                use_container_width=True
            )

        if create_camp_clicked:

            if not camp_name.strip():

                st.error("Please enter a camp name.")

            elif end_time <= start_time:

                st.error("End time must be later than start time.")

            else:

                try:

                    create_camp(
                        db,
                        name=camp_name.strip(),
                        description=description.strip() or None,
                        camp_date=camp_date,
                        start_time=start_time,
                        end_time=end_time,
                        capacity=int(capacity),
                        status=camp_status,
                        camp_type=camp_type,
                        target_city=target_city.strip() or None,
                        location_id=location_options[
                            selected_location_label
                        ]
                    )

                    st.success("Medical camp created successfully!")

                    st.rerun()

                except ValueError as exc:

                    st.error(str(exc))

    # --------------------------------------------------
    # MEDICAL CAMP DIRECTORY
    # --------------------------------------------------

    st.divider()

    st.markdown(
        '<div class="section-kicker">CAMP DIRECTORY</div>',
        unsafe_allow_html=True
    )

    st.subheader("Medical Camps")

    if camps:

        col1, col2 = st.columns([1.5, 1])

        with col1:

            search = st.text_input(
                "Search Camps",
                placeholder="Search by camp name or city",
                key="camp_search"
            )

        with col2:

            status_filter = st.selectbox(
                "Filter by Status",
                ["ALL"] + [status.value for status in CampStatus]
            )

        filtered_camps = [

            camp for camp in camps

            if search.lower() in (
                camp.name + " " + (camp.target_city or "")
            ).lower()

            and (
                status_filter == "ALL"
                or camp.status.value == status_filter
            )
        ]

        st.caption(
            f"Showing {len(filtered_camps)} of {len(camps)} camps"
        )

        # DISPLAY CAMP CARDS

        for camp in filtered_camps:

            camp_date_text = (
                camp.camp_date.strftime("%d %b %Y")
                if camp.camp_date
                else "Date not set"
            )

            st.markdown(
                f"""
                <div class="camp-card">
                    <h4>🏥 {camp.name}</h4>

                    <div class="camp-meta">
                        📅 {camp_date_text}
                        &nbsp; · &nbsp;
                        📍 {camp.target_city or "City not set"}
                        &nbsp; · &nbsp;
                        👥 Capacity: {camp.capacity}
                    </div>

                    <div class="camp-meta">
                        Status: <b>{camp.status.value}</b>
                        &nbsp; · &nbsp;
                        Type: {camp.camp_type.value}
                    </div>
                </div>
                """,
                unsafe_allow_html=True
            )

        # --------------------------------------------------
        # EDIT OR DELETE CAMP
        # --------------------------------------------------

        with st.expander("✏️ Edit or Delete a Medical Camp"):

            camp_options = {
                f"{camp.name} (ID {camp.id})": camp.id
                for camp in camps
            }

            selected_camp_label = st.selectbox(
                "Choose Camp",
                list(camp_options),
                key="edit_camp_choice"
            )

            selected_id = camp_options[selected_camp_label]

            selected_camp = next(
                camp for camp in camps
                if camp.id == selected_id
            )

            with st.form("edit_camp_form"):

                edit_name = st.text_input(
                    "Camp Name",
                    value=selected_camp.name
                )

                edit_capacity = st.number_input(
                    "Patient Capacity",
                    min_value=1,
                    value=selected_camp.capacity
                )

                status_values = list(CampStatus)
                type_values = list(CampType)

                edit_status = st.selectbox(
                    "Status",
                    status_values,
                    index=status_values.index(selected_camp.status),
                    format_func=lambda x: x.value
                )

                edit_type = st.selectbox(
                    "Camp Type",
                    type_values,
                    index=type_values.index(selected_camp.camp_type),
                    format_func=lambda x: x.value
                )

                edit_target_city = st.text_input(
                    "Target City",
                    value=selected_camp.target_city or ""
                )

                save_camp = st.form_submit_button(
                    "Save Camp Changes",
                    type="primary"
                )

            if save_camp:

                if not edit_name.strip():

                    st.error("Camp name is required.")

                else:

                    try:

                        update_camp(
                            db,
                            selected_id,
                            name=edit_name.strip(),
                            capacity=int(edit_capacity),
                            status=edit_status,
                            camp_type=edit_type,
                            target_city=edit_target_city.strip() or None
                        )

                        st.success("Camp updated successfully!")

                        st.rerun()

                    except ValueError as exc:

                        st.error(str(exc))

            if st.button(
                "Delete Selected Camp",
                key="delete_camp"
            ):

                try:

                    delete_camp(db, selected_id)

                    st.success("Camp deleted successfully!")

                    st.rerun()

                except ValueError as exc:

                    st.error(str(exc))

    else:

        st.info("No medical camps have been created yet.")

    if camps:
        st.subheader("Camp load")
        st.dataframe(pd.DataFrame(camp_loads(db, camps)), use_container_width=True, hide_index=True)

finally:

    db.close()
