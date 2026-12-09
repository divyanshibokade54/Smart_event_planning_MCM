"""Modern camp and location management page."""

from datetime import date, time

import streamlit as st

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

.camp-hero {
    padding: 1.5rem;
    border-radius: 16px;
    background: linear-gradient(110deg, #102b50, #176b87);
    color: white;
    margin-bottom: 1.5rem;
}

.camp-hero h1 {
    color: white !important;
    margin: 0;
    font-size: 2rem;
}

.camp-hero p {
    color: #e4f2fa;
    margin-top: 0.4rem;
}

.section-kicker {
    font-size: 0.75rem;
    font-weight: 700;
    letter-spacing: 0.11em;
    color: #4d7b91;
    margin: 0.5rem 0;
}

.info-tile {
    border: 1px solid #dce6ee;
    border-radius: 13px;
    padding: 1rem;
    background: #f5f9fc;
    min-height: 95px;
}

.info-tile .number {
    font-size: 1.65rem;
    font-weight: 750;
    color: #153c5a;
}

.info-tile .label {
    font-size: 0.85rem;
    color: #617487;
}

.camp-card {
    border: 1px solid #dce6ee;
    border-radius: 13px;
    padding: 1rem 1.1rem;
    margin: 0.5rem 0;
    background: white;
}

.camp-card h4 {
    margin: 0 0 0.35rem;
    color: #173d5b;
}

.camp-meta {
    font-size: 0.88rem;
    color: #617487;
    margin-top: 5px;
}

div[data-testid="stForm"] {
    border: 1px solid #dce6ee;
    border-radius: 12px;
    padding: 1rem;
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

<<<<<<< HEAD
    st.subheader("Medical camps")
    st.dataframe(pd.DataFrame(camp_rows(camps)), use_container_width=True, hide_index=True)
    st.subheader("Camp load")
    st.dataframe(pd.DataFrame(camp_loads(db, camps)), use_container_width=True, hide_index=True)
    if camps:
        camp_options = {f"{x.name} (ID {x.id})": x.id for x in camps}
        selected_camp_label = st.selectbox("Edit or delete camp", list(camp_options))
        selected_camp_id = camp_options[selected_camp_label]
        selected_camp = next(x for x in camps if x.id == selected_camp_id)
        with st.form("edit_camp_form"):
            edit_camp_name = st.text_input("Camp name", value=selected_camp.name)
            edit_capacity = st.number_input("Capacity", min_value=1, value=selected_camp.capacity)
            edit_status = st.selectbox(
                "Status",
                list(CampStatus),
                index=list(CampStatus).index(selected_camp.status),
                format_func=lambda item: item.value,
            )
            edit_camp_type = st.selectbox(
                "Camp type",
                list(CampType),
                index=list(CampType).index(selected_camp.camp_type),
                format_func=lambda item: item.value,
            )
            edit_target_city = st.text_input("Target city", value=selected_camp.target_city or "")
            save_camp_clicked = st.form_submit_button("Save camp")
        if save_camp_clicked:
            try:
                update_camp(
                    db,
                    selected_camp_id,
                    name=edit_camp_name,
                    capacity=edit_capacity,
                    status=edit_status,
                    camp_type=edit_camp_type,
                    target_city=edit_target_city or None,
=======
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
>>>>>>> ba2d31226f13b0dbdc2e103041c6e3ac626ce20f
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

finally:

    db.close()