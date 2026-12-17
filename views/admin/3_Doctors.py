"""Doctor Management Dashboard."""

from datetime import date, time

import pandas as pd
import streamlit as st

from modules.doctor_management import (
    create_availability,
    create_doctor,
    create_doctor_allocation,
    create_specialization,
    delete_doctor,
    delete_specialization,
    get_all_camps,
    get_all_doctors,
    get_all_doctor_allocations,
    doctor_workload,
    get_all_specializations,
    update_doctor,
    update_specialization,
)

from utils.auth_guard import require_role
from utils.db_session import get_session


# ---------------------------------------------------------
# PAGE CONFIGURATION
# ---------------------------------------------------------

st.set_page_config(
    page_title="Doctor Management | Medical Camp",
    page_icon="🏥",
    layout="wide",
)


require_role("ADMIN")


# ---------------------------------------------------------
# CUSTOM CSS
# ---------------------------------------------------------


st.markdown(
    """
    <style>
    /* Main background */
    .stApp {
        background-color: #f3f8fd;
    }

    .block-container {
        max-width: 100%;
        padding: 2rem 3% 3rem 3%;
    }

    /* Page header */
    .page-header {
        background: linear-gradient(120deg, #16365c, #1976c9);
        padding: 28px 32px;
        border-radius: 16px;
        margin-bottom: 25px;
        box-shadow: 0 4px 15px rgba(30, 90, 150, 0.12);
    }

    .page-header h1 {
        color: white;
        font-size: 32px;
        margin-bottom: 8px;
    }

    .page-header p {
        color: #e4f1ff;
        margin-bottom: 0;
        font-size: 15px;
    }

    h1, h2, h3, h4 {
        color: #16365c;
    }

    /* Dashboard metric cards */
    .metric-card {
        background: white;
        border: 1px solid #dceafa;
        border-radius: 14px;
        padding: 22px;
        box-shadow: 0 4px 14px rgba(30, 90, 150, 0.07);
        min-height: 125px;
    }

    .metric-title {
        color: #64748b;
        font-size: 14px;
        font-weight: 600;
    }

    .metric-value {
        color: #1976c9;
        font-size: 30px;
        font-weight: 750;
        margin-top: 8px;
    }

    /* Content sections */
    .section-card {
        background: white;
        padding: 22px;
        border-radius: 14px;
        border: 1px solid #dceafa;
        margin-bottom: 18px;
        box-shadow: 0 3px 12px rgba(30, 90, 150, 0.05);
    }

    /* Forms */
    div[data-testid="stForm"] {
        background: white;
        padding: 24px;
        border: 1px solid #dceafa;
        border-radius: 14px;
        box-shadow: 0 3px 12px rgba(30, 90, 150, 0.05);
    }

    /* Tabs */
    div[data-testid="stTabs"] button {
        color: #16365c;
        font-weight: 600;
    }

    div[data-testid="stTabs"] button[aria-selected="true"] {
        color: #1976c9;
    }

    /* Buttons */
    div.stButton > button,
    div[data-testid="stFormSubmitButton"] > button {
        background-color: #1976c9;
        color: white;
        border-radius: 8px;
        border: none;
        font-weight: 600;
    }

    div.stButton > button:hover,
    div[data-testid="stFormSubmitButton"] > button:hover {
        background-color: #125b9c;
        color: white;
    }

    /* Tables */
    div[data-testid="stDataFrame"] {
        border: 1px solid #dceafa;
        border-radius: 10px;
        overflow: hidden;
    }

    /* Input fields */
    div[data-testid="stTextInput"] input,
    div[data-testid="stNumberInput"] input {
        border-radius: 8px;
    }

    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------
# PAGE HEADER
# ---------------------------------------------------------

st.markdown(
    """
    <div class="page-header">
        <h1>👨‍⚕️ Doctor Management</h1>
        <p>Manage doctor profiles, specializations, availability
        and medical camp allocations.</p>
    </div>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------
# DATABASE
# ---------------------------------------------------------

db = get_session()


try:

    # Fetch existing records
    specializations = get_all_specializations(db)
    doctors = get_all_doctors(db)
    camps = get_all_camps(db)
    allocations = get_all_doctor_allocations(db)

    specialization_map = {
        item.id: item.name
        for item in specializations
    }

    doctor_map = {
        doctor.id: doctor.full_name
        for doctor in doctors
    }

    camp_map = {
        camp.id: camp.name
        for camp in camps
    }

    # -----------------------------------------------------
    # OVERVIEW METRICS
    # -----------------------------------------------------

    total_doctors = len(doctors)

    active_doctors = sum(
        1 for doctor in doctors if doctor.is_active
    )
    inactive_doctors = total_doctors - active_doctors

    total_specializations = len(specializations)

    total_allocations = len(allocations)

    col1, col2, col3, col4 = st.columns(4)

    metrics = [
        (col1, "👨‍⚕️", "Total Doctors", total_doctors),
        (col2, "✅", "Active Doctors", active_doctors),
        (col3, "🩺", "Specializations", total_specializations),
        (col4, "🏥", "Camp Allocations", total_allocations),
    ]

    for column, icon, title, value in metrics:

        with column:

            st.markdown(
                f"""
                <div class="metric-card">
                    <div class="metric-title">
                        {icon} {title}
                    </div>
                    <div class="metric-value">
                        {value}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.write("")

    st.caption(
        f"{active_doctors} active doctors · "
        f"{inactive_doctors} inactive doctors · "
        f"{len(camps)} medical camps"
    )

    st.divider()

    # -----------------------------------------------------
    # TABS
    # -----------------------------------------------------

    tab1, tab2, tab3, tab4, tab5 = st.tabs(
        [
            "📊 Overview",
            "👨‍⚕️ Doctors",
            "🩺 Specializations",
            "🕒 Availability",
            "🏥 Camp Allocations",
        ]
    )

    # =====================================================
    # TAB 1: OVERVIEW
    # =====================================================

    with tab1:

        st.subheader("Doctor Management Overview")

        left, right = st.columns(2)

        with left:

            st.markdown("#### Doctor Status")

            if doctors:

                status_data = pd.DataFrame(
                    {
                        "Status": ["Active", "Inactive"],
                        "Doctors": [
                            active_doctors,
                            inactive_doctors,
                        ],
                    }
                )

                st.bar_chart(
                    status_data.set_index("Status")
                )

            else:

                st.info("No doctor records available.")

        with right:

            st.markdown("#### Doctors by Specialization")

            if doctors:

                specialization_counts = {}

                for doctor in doctors:

                    name = specialization_map.get(
                        doctor.specialization_id,
                        "Unknown",
                    )

                    specialization_counts[name] = (
                        specialization_counts.get(name, 0) + 1
                    )

                chart_data = pd.DataFrame(
                    {
                        "Specialization": list(
                            specialization_counts.keys()
                        ),
                        "Doctors": list(
                            specialization_counts.values()
                        ),
                    }
                )

                st.bar_chart(
                    chart_data.set_index("Specialization")
                )

            else:

                st.info("No specialization data available.")

        st.divider()

        st.markdown("#### Recently Listed Doctors")

        if doctors:

            recent_data = []

            for doctor in doctors[:5]:

                recent_data.append(
                    {
                        "Doctor ID": doctor.id,
                        "Doctor Name": doctor.full_name,
                        "Specialization": specialization_map.get(
                            doctor.specialization_id,
                            "Unknown",
                        ),
                        "Qualification": doctor.qualification or "-",
                        "Status": (
                            "Active"
                            if doctor.is_active
                            else "Inactive"
                        ),
                    }
                )

            st.dataframe(
                pd.DataFrame(recent_data),
                use_container_width=True,
                hide_index=True,
            )

        else:

            st.info("No doctors have been added yet.")

    # =====================================================
    # TAB 2: DOCTOR MANAGEMENT
    # =====================================================

    with tab2:

        st.subheader("Doctor Profiles")

        # Add doctor
        with st.expander("➕ Add New Doctor", expanded=False):

            if not specializations:

                st.warning(
                    "Please add a specialization before adding a doctor."
                )

            else:

                specialization_options = {
                    f"{item.name} (ID: {item.id})": item.id
                    for item in specializations
                }

                with st.form("add_doctor_form"):

                    st.markdown("#### Doctor Information")

                    col1, col2 = st.columns(2)

                    with col1:

                        doctor_name = st.text_input(
                            "Full Name *"
                        )

                        qualification = st.text_input(
                            "Qualification",
                            placeholder="MBBS, MD, MS...",
                        )

                        phone = st.text_input(
                            "Phone Number"
                        )

                    with col2:

                        license_number = st.text_input(
                            "Medical License Number"
                        )

                        experience_years = st.number_input(
                            "Experience (Years)",
                            min_value=0,
                            max_value=70,
                            value=1,
                        )

                        consultation_minutes = st.number_input(
                            "Average Consultation Time (Minutes)",
                            min_value=1,
                            value=10,
                        )

                    selected_specialization = st.selectbox(
                        "Specialization *",
                        list(specialization_options.keys()),
                    )

                    add_doctor = st.form_submit_button(
                        "➕ Add Doctor",
                        use_container_width=True,
                    )

                if add_doctor:

                    if not doctor_name.strip():

                        st.error("Doctor name is required.")

                    else:

                        try:

                            create_doctor(
                                db,
                                full_name=doctor_name.strip(),
                                specialization_id=specialization_options[
                                    selected_specialization
                                ],
                                qualification=qualification.strip() or None,
                                experience_years=int(experience_years),
                                phone=phone.strip() or None,
                                license_number=license_number.strip() or None,
                                avg_consultation_minutes=int(
                                    consultation_minutes
                                ),
                            )

                            st.success(
                                "Doctor added successfully!"
                            )

                            st.rerun()

                        except ValueError as exc:

                            st.error(str(exc))

        st.divider()

        # Search and filters
        st.markdown("#### Search and Filter Doctors")

        filter1, filter2, filter3 = st.columns(3)

        with filter1:

            search_name = st.text_input(
                "Search by Doctor Name",
                placeholder="Enter doctor name...",
            )

        with filter2:

            specialization_filter = st.selectbox(
                "Specialization",
                ["All"] + [
                    item.name
                    for item in specializations
                ],
            )

        with filter3:

            status_filter = st.selectbox(
                "Doctor Status",
                ["All", "Active", "Inactive"],
            )

        filtered_doctors = doctors

        if search_name:

            filtered_doctors = [
                doctor
                for doctor in filtered_doctors
                if search_name.lower()
                in doctor.full_name.lower()
            ]

        if specialization_filter != "All":

            filtered_doctors = [
                doctor
                for doctor in filtered_doctors
                if specialization_map.get(
                    doctor.specialization_id
                ) == specialization_filter
            ]

        if status_filter == "Active":

            filtered_doctors = [
                doctor
                for doctor in filtered_doctors
                if doctor.is_active
            ]

        elif status_filter == "Inactive":

            filtered_doctors = [
                doctor
                for doctor in filtered_doctors
                if not doctor.is_active
            ]

        st.caption(
            f"Showing {len(filtered_doctors)} doctor(s)"
        )

        if filtered_doctors:

            doctor_table = []

            for doctor in filtered_doctors:

                doctor_table.append(
                    {
                        "ID": doctor.id,
                        "Doctor Name": doctor.full_name,
                        "Specialization": specialization_map.get(
                            doctor.specialization_id,
                            "Unknown",
                        ),
                        "Qualification": doctor.qualification or "-",
                        "Experience": doctor.experience_years,
                        "Phone": doctor.phone or "-",
                        "Status": (
                            "Active"
                            if doctor.is_active
                            else "Inactive"
                        ),
                    }
                )

            st.dataframe(
                pd.DataFrame(doctor_table),
                use_container_width=True,
                hide_index=True,
            )

        else:

            st.info("No doctors match your search.")

        # Edit doctor
        st.divider()

        st.markdown("#### Edit Doctor Profile")

        if doctors:

            doctor_options = {
                f"{doctor.full_name} (ID: {doctor.id})": doctor.id
                for doctor in doctors
            }

            selected_doctor_label = st.selectbox(
                "Select Doctor to Edit",
                list(doctor_options.keys()),
                key="edit_doctor_select",
            )

            selected_doctor_id = doctor_options[
                selected_doctor_label
            ]

            selected_doctor = next(
                doctor
                for doctor in doctors
                if doctor.id == selected_doctor_id
            )

            with st.form("edit_doctor_form"):

                col1, col2 = st.columns(2)

                with col1:

                    edit_name = st.text_input(
                        "Full Name",
                        value=selected_doctor.full_name,
                    )

                    edit_phone = st.text_input(
                        "Phone",
                        value=selected_doctor.phone or "",
                    )

                    edit_qualification = st.text_input(
                        "Qualification",
                        value=selected_doctor.qualification or "",
                    )

                    edit_license = st.text_input(
                        "License Number",
                        value=selected_doctor.license_number or "",
                    )

                with col2:

                    edit_experience = st.number_input(
                        "Experience Years",
                        min_value=0,
                        max_value=70,
                        value=int(
                            selected_doctor.experience_years or 0
                        ),
                    )

                    edit_consultation = st.number_input(
                        "Consultation Minutes",
                        min_value=1,
                        value=int(
                            selected_doctor.avg_consultation_minutes or 10
                        ),
                    )

                    current_specialization = specialization_map.get(
                        selected_doctor.specialization_id
                    )

                    specialization_names = [
                        item.name
                        for item in specializations
                    ]

                    current_index = (
                        specialization_names.index(current_specialization)
                        if current_specialization in specialization_names
                        else 0
                    )

                    edit_specialization = st.selectbox(
                        "Specialization",
                        specialization_names,
                        index=current_index,
                    )

                    edit_active = st.checkbox(
                        "Doctor is Active",
                        value=selected_doctor.is_active,
                    )

                save_doctor = st.form_submit_button(
                    "💾 Save Changes",
                    use_container_width=True,
                )

            if save_doctor:

                try:

                    selected_specialization_id = next(
                        item.id
                        for item in specializations
                        if item.name == edit_specialization
                    )

                    update_doctor(
                        db,
                        selected_doctor_id,
                        full_name=edit_name.strip(),
                        phone=edit_phone.strip() or None,
                        qualification=edit_qualification.strip() or None,
                        license_number=edit_license.strip() or None,
                        experience_years=int(edit_experience),
                        avg_consultation_minutes=int(edit_consultation),
                        specialization_id=selected_specialization_id,
                        is_active=edit_active,
                    )

                    st.success("Doctor profile updated.")

                    st.rerun()

                except ValueError as exc:

                    st.error(str(exc))

            # Delete doctor
            with st.expander("🗑️ Delete Doctor"):

                st.warning(
                    "Deleting a doctor may fail if related records "
                    "prevent deletion."
                )

                confirm_delete = st.checkbox(
                    "I confirm that I want to delete this doctor.",
                    key="confirm_doctor_delete",
                )

                if st.button(
                    "Delete Selected Doctor",
                    type="primary",
                ):

                    if not confirm_delete:

                        st.error(
                            "Please confirm before deleting."
                        )

                    else:

                        try:

                            delete_doctor(
                                db,
                                selected_doctor_id,
                            )

                            st.success(
                                "Doctor deleted successfully."
                            )

                            st.rerun()

                        except ValueError as exc:

                            st.error(str(exc))

        else:

            st.info("No doctors available to edit.")

    # =====================================================
    # TAB 3: SPECIALIZATIONS
    # =====================================================

    with tab3:

        st.subheader("Medical Specializations")

        st.write(
            "Manage the medical departments and specialties "
            "available in your medical camp system."
        )

        with st.expander(
            "➕ Add New Specialization",
            expanded=False,
        ):

            with st.form("add_specialization_form"):

                specialization_name = st.text_input(
                    "Specialization Name",
                    placeholder="Example: Cardiology",
                )

                add_specialization = st.form_submit_button(
                    "Add Specialization",
                    use_container_width=True,
                )

            if add_specialization:

                if not specialization_name.strip():

                    st.error(
                        "Please enter a specialization name."
                    )

                else:

                    try:

                        create_specialization(
                            db,
                            specialization_name.strip(),
                        )

                        st.success(
                            "Specialization added successfully."
                        )

                        st.rerun()

                    except ValueError as exc:

                        st.error(str(exc))

        st.divider()

        st.markdown("#### Available Specializations")

        if specializations:

            specialization_table = pd.DataFrame(
                [
                    {
                        "ID": item.id,
                        "Specialization": item.name,
                        "Doctors Assigned": sum(
                            1
                            for doctor in doctors
                            if doctor.specialization_id == item.id
                        ),
                    }
                    for item in specializations
                ]
            )

            st.dataframe(
                specialization_table,
                use_container_width=True,
                hide_index=True,
            )

            st.divider()

            st.markdown("#### Edit Specialization")

            specialization_options = {
                f"{item.name} (ID: {item.id})": item.id
                for item in specializations
            }

            selected_specialization = st.selectbox(
                "Select Specialization",
                list(specialization_options.keys()),
            )

            selected_specialization_id = (
                specialization_options[selected_specialization]
            )

            selected_specialization_object = next(
                item
                for item in specializations
                if item.id == selected_specialization_id
            )

            with st.form("edit_specialization_form"):

                edited_name = st.text_input(
                    "Specialization Name",
                    value=selected_specialization_object.name,
                )

                save_specialization = st.form_submit_button(
                    "Save Specialization",
                    use_container_width=True,
                )

            if save_specialization:

                if not edited_name.strip():

                    st.error(
                        "Specialization name cannot be empty."
                    )

                else:

                    try:

                        update_specialization(
                            db,
                            selected_specialization_id,
                            name=edited_name.strip(),
                        )

                        st.success(
                            "Specialization updated successfully."
                        )

                        st.rerun()

                    except ValueError as exc:

                        st.error(str(exc))

            with st.expander("🗑️ Delete Specialization"):

                st.warning(
                    "A specialization cannot be deleted "
                    "while doctors are assigned to it."
                )

                confirm_specialization_delete = st.checkbox(
                    "Confirm specialization deletion.",
                    key="confirm_specialization_delete",
                )

                if st.button("Delete Specialization"):

                    if not confirm_specialization_delete:

                        st.error(
                            "Please confirm before deleting."
                        )

                    else:

                        try:

                            delete_specialization(
                                db,
                                selected_specialization_id,
                            )

                            st.success(
                                "Specialization deleted."
                            )

                            st.rerun()

                        except ValueError as exc:

                            st.error(str(exc))

        else:

            st.info(
                "No specializations found. Add your first specialization."
            )

    # =====================================================
    # TAB 4: DOCTOR AVAILABILITY
    # =====================================================

    with tab4:

        st.subheader("Doctor Availability")

        st.write(
            "Schedule the dates and working hours "
            "during which doctors are available."
        )

        if not doctors:

            st.warning(
                "Add a doctor before creating availability."
            )

        else:

            doctor_options = {
                f"{doctor.full_name} (ID: {doctor.id})": doctor.id
                for doctor in doctors
                if doctor.is_active
            }

            if not doctor_options:

                st.warning(
                    "There are no active doctors available for scheduling."
                )

            else:

                with st.form("availability_form"):

                    st.markdown("#### Add Availability Schedule")

                    selected_doctor = st.selectbox(
                        "Select Doctor",
                        list(doctor_options.keys()),
                    )

                    availability_date = st.date_input(
                        "Available Date",
                        value=date.today(),
                        min_value=date.today(),
                    )

                    col1, col2 = st.columns(2)

                    with col1:

                        start_time = st.time_input(
                            "Start Time",
                            value=time(9, 0),
                        )

                    with col2:

                        end_time = st.time_input(
                            "End Time",
                            value=time(13, 0),
                        )

                    add_availability = st.form_submit_button(
                        "➕ Add Availability",
                        use_container_width=True,
                    )

                if add_availability:

                    try:

                        create_availability(
                            db,
                            doctor_options[selected_doctor],
                            availability_date,
                            start_time,
                            end_time,
                        )

                        st.success(
                            "Doctor availability added successfully."
                        )

                        st.rerun()

                    except ValueError as exc:

                        st.error(str(exc))

        st.info(
            "Availability schedules are saved in the database. "
            "The current service layer supports adding schedules; "
            "viewing and editing existing schedules can be added "
            "after exposing the corresponding CRUD functions."
        )

    # =====================================================
    # TAB 5: CAMP ALLOCATIONS
    # =====================================================

    with tab5:

        st.subheader("Doctor Camp Allocations")

        st.write(
            "Assign doctors to medical camps and manage "
            "their consultation room assignments."
        )

        if not doctors:

            st.warning(
                "Add doctors before creating camp allocations."
            )

        elif not camps:

            st.warning(
                "Create a medical camp before allocating doctors."
            )

        else:

            active_doctor_options = {
                f"{doctor.full_name} (ID: {doctor.id})": doctor.id
                for doctor in doctors
                if doctor.is_active
            }

            if not active_doctor_options:

                st.warning(
                    "No active doctors are available for allocation."
                )

            else:

                camp_options = {
                    f"{camp.name} (ID: {camp.id})": camp.id
                    for camp in camps
                }

                with st.form("doctor_allocation_form"):

                    st.markdown("#### Allocate Doctor to Camp")

                    selected_allocation_doctor = st.selectbox(
                        "Select Doctor",
                        list(active_doctor_options.keys()),
                    )

                    selected_allocation_camp = st.selectbox(
                        "Select Medical Camp",
                        list(camp_options.keys()),
                    )

                    room_label = st.text_input(
                        "Consultation Room",
                        placeholder="Example: Room 101",
                    )

                    allocate_doctor = st.form_submit_button(
                        "🏥 Allocate Doctor",
                        use_container_width=True,
                    )

                if allocate_doctor:

                    try:

                        create_doctor_allocation(
                            db,
                            active_doctor_options[
                                selected_allocation_doctor
                            ],
                            camp_options[
                                selected_allocation_camp
                            ],
                            room_label.strip() or None,
                        )

                        st.success(
                            "Doctor allocated to camp successfully."
                        )

                        st.rerun()

                    except ValueError as exc:

                        st.error(str(exc))

        st.divider()

        st.markdown("#### Existing Allocations")

        if allocations:

            allocation_data = []

            for allocation in allocations:

                allocation_data.append(
                    {
                        "Allocation ID": allocation.id,
                        "Doctor": doctor_map.get(
                            allocation.doctor_id,
                            f"Doctor ID {allocation.doctor_id}",
                        ),
                        "Medical Camp": camp_map.get(
                            allocation.camp_id,
                            f"Camp ID {allocation.camp_id}",
                        ),
                        "Room": allocation.room_label or "Not Assigned",
                    }
                )

            st.dataframe(
                pd.DataFrame(allocation_data),
                use_container_width=True,
                hide_index=True,
            )

        else:

            st.info(
                "No doctor allocations have been created yet."
            )

        st.subheader("Doctor workload")
        st.dataframe(
            pd.DataFrame([
                {"Doctor": row["doctor_name"], "Camp count": row["camp_count"]}
                for row in doctor_workload(db)
            ]),
            use_container_width=True,
            hide_index=True,
        )

finally:

    db.close()
