"""Admin page for patient records and medical camp registrations."""

import streamlit as st
import pandas as pd

from modules.patient_management import (
    create_patient,
    update_patient,
    delete_patient,
    get_all_patients,
    update_registration,
    delete_registration,
    get_all_registrations,
    get_all_camps,
)
from services.patient_service import register_for_camp

from database.models import (
    Gender,
    PatientType,
    RegistrationStatus,
)

from utils.db_session import get_session


# ---------------------------------------------------------
# PAGE CONFIGURATION
# ---------------------------------------------------------

st.set_page_config(
    page_title="Patient Registration",
    page_icon="🏥",
    layout="wide",
)


# ---------------------------------------------------------
# CUSTOM CSS
# ---------------------------------------------------------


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

    .page-title {
        font-size: 30px;
        font-weight: 750;
        color: #16365c;
        margin-bottom: 5px;
    }

    .page-subtitle {
        color: #64748b;
        font-size: 15px;
        margin-bottom: 25px;
    }

    .metric-card {
        background: white;
        padding: 22px;
        border-radius: 14px;
        border: 1px solid #dceafa;
        box-shadow: 0 3px 12px rgba(20, 50, 90, 0.05);
    }

    .metric-label {
        color: #64748b;
        font-size: 14px;
        font-weight: 500;
    }

    .metric-value {
        color: #16365c;
        font-size: 29px;
        font-weight: 750;
        margin-top: 5px;
    }

    .section-heading {
        color: #16365c;
        font-size: 21px;
        font-weight: 700;
        margin-top: 15px;
        margin-bottom: 12px;
    }

    .info-box {
        background: #eaf3ff;
        border-left: 4px solid #1976c9;
        padding: 14px;
        border-radius: 7px;
        color: #24466d;
        margin-bottom: 15px;
    }

    div[data-testid="stForm"] {
        background: white;
        padding: 22px;
        border-radius: 12px;
        border: 1px solid #dceafa;
    }

    div[data-testid="stTabs"] button {
        font-weight: 600;
    }

    div[data-testid="stMetric"] {
        background: white;
        border: 1px solid #dceafa;
        border-radius: 12px;
        padding: 14px;
    }

    div.stButton > button,
    div[data-testid="stFormSubmitButton"] > button {
        background-color: #1976c9;
        color: white;
        border: none;
        border-radius: 8px;
        font-weight: 600;
    }

    div.stButton > button:hover,
    div[data-testid="stFormSubmitButton"] > button:hover {
        background-color: #125b9c;
        color: white;
    }

    div[data-testid="stDataFrame"] {
        border: 1px solid #dceafa;
        border-radius: 10px;
        overflow: hidden;
    }

    div[data-testid="stExpander"] {
        background: white;
        border: 1px solid #dceafa;
        border-radius: 10px;
    }

    div[data-testid="stAlert"] {
        border-radius: 10px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)



# ---------------------------------------------------------
# HELPER FUNCTIONS
# ---------------------------------------------------------

def show_metric(label, value, icon):
    st.markdown(
        f"""
        <div class="metric-card">
            <div class="metric-label">{icon} {label}</div>
            <div class="metric-value">{value}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def display_error(error):
    st.error(str(error))


def enum_label(value):
    if value is None:
        return "-"

    return value.value.replace("_", " ").title()


# ---------------------------------------------------------
# PAGE HEADER
# ---------------------------------------------------------


st.markdown(
    """
    <div style="
        background: linear-gradient(120deg, #16365c, #1976c9);
        padding: 28px 32px;
        border-radius: 16px;
        margin-bottom: 22px;
        box-shadow: 0 5px 16px rgba(22,54,92,0.12);
    ">
        <h1 style="color:white; margin:0; font-size:30px;">
            👥 Patient Registration
        </h1>
        <p style="color:#e4f1ff; margin:8px 0 0 0; font-size:15px;">
            Register patients, manage medical camp registrations,
            and maintain patient records.
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)

st.divider()

# ---------------------------------------------------------
# DATABASE SESSION
# ---------------------------------------------------------

db = get_session()

try:

    # -----------------------------------------------------
    # FETCH DATA
    # -----------------------------------------------------

    patients = get_all_patients(db, limit=500)

    registrations = get_all_registrations(db, limit=500)

    camps = get_all_camps(db)

    # -----------------------------------------------------
    # DASHBOARD METRICS
    # -----------------------------------------------------

    total_patients = len(patients)
    total_registrations = len(registrations)

    active_registrations = sum(
        1 for registration in registrations
        if registration.status != RegistrationStatus.CANCELLED
    )

    completed_registrations = sum(
        1 for registration in registrations
        if registration.status == RegistrationStatus.COMPLETED
    )

    metric1, metric2, metric3, metric4 = st.columns(4)

    with metric1:
        show_metric(
            "Total Patients",
            total_patients,
            "👥",
        )

    with metric2:
        show_metric(
            "Total Registrations",
            total_registrations,
            "📋",
        )

    with metric3:
        show_metric(
            "Active Registrations",
            active_registrations,
            "🟢",
        )

    with metric4:
        show_metric(
            "Completed",
            completed_registrations,
            "✅",
        )

    st.write("")

    # -----------------------------------------------------
    # MAIN TABS
    # -----------------------------------------------------

    tab1, tab2, tab3 = st.tabs(
        [
            "👤 Patient Management",
            "📝 New Camp Registration",
            "📊 Registration Records",
        ]
    )

    # =====================================================
    # TAB 1: PATIENT MANAGEMENT
    # =====================================================

    with tab1:

        st.markdown("### 👤 Patient Management")

        st.write(
            "Create new patient records, search existing patients "
            "and update patient information."
        )

        create_tab, view_tab, edit_tab = st.tabs(
            [
                "➕ Add Patient",
                "🔍 View Patients",
                "✏️ Edit Patient",
            ]
        )

        # -------------------------------------------------
        # ADD PATIENT
        # -------------------------------------------------

        with create_tab:

            st.subheader("Register a New Patient")

            with st.form("create_patient_form"):

                col1, col2 = st.columns(2)

                with col1:

                    full_name = st.text_input(
                        "Full Name *",
                        placeholder="Enter patient's full name",
                    )

                    phone = st.text_input(
                        "Phone Number *",
                        placeholder="Enter phone number",
                    )

                    age = st.number_input(
                        "Age",
                        min_value=0,
                        max_value=120,
                        value=0,
                    )

                with col2:

                    gender = st.selectbox(
                        "Gender",
                        options=list(Gender),
                        format_func=enum_label,
                    )

                    blood_group = st.selectbox(
                        "Blood Group",
                        options=[
                            "Not specified",
                            "A+",
                            "A-",
                            "B+",
                            "B-",
                            "AB+",
                            "AB-",
                            "O+",
                            "O-",
                        ],
                    )

                    address = st.text_input(
                        "Address",
                        placeholder="Enter patient address",
                    )

                st.caption("* Required fields")

                submitted = st.form_submit_button(
                    "➕ Create Patient",
                    use_container_width=True,
                    type="primary",
                )

                if submitted:

                    if not full_name.strip():
                        st.error("Please enter the patient's name.")

                    elif not phone.strip():
                        st.error("Please enter the patient's phone number.")

                    else:

                        try:

                            create_patient(
                                db,
                                full_name=full_name.strip(),
                                phone=phone.strip(),
                                age=int(age) if age > 0 else None,
                                gender=gender,
                                blood_group=(
                                    blood_group
                                    if blood_group != "Not specified"
                                    else None
                                ),
                                address=address.strip() or None,
                            )

                            st.success(
                                f"Patient {full_name} created successfully!"
                            )

                            st.rerun()

                        except Exception as error:
                            display_error(error)

        # -------------------------------------------------
        # VIEW PATIENTS
        # -------------------------------------------------

        with view_tab:

            st.subheader("Patient Directory")

            search_name = st.text_input(
                "Search patients by name",
                placeholder="Enter patient name...",
                key="patient_search_name",
            )

            search_phone = st.text_input(
                "Search by phone number",
                placeholder="Enter phone number...",
                key="patient_search_phone",
            )

            filtered_patients = get_all_patients(
                db,
                name=search_name.strip() or None,
                phone=search_phone.strip() or None,
                limit=500,
            )

            if filtered_patients:

                patient_data = []

                for patient in filtered_patients:

                    patient_data.append(
                        {
                            "ID": patient.id,
                            "Name": patient.full_name,
                            "Phone": patient.phone,
                            "Age": patient.age if patient.age is not None else "-",
                            "Gender": enum_label(patient.gender),
                            "Blood Group": patient.blood_group or "-",
                            "Address": patient.address or "-",
                        }
                    )

                df = pd.DataFrame(patient_data)

                st.dataframe(
                    df,
                    use_container_width=True,
                    hide_index=True,
                )

                st.caption(
                    f"Showing {len(filtered_patients)} patient record(s)."
                )

            else:

                st.info("No patient records found.")

        # -------------------------------------------------
        # EDIT PATIENT
        # -------------------------------------------------

        with edit_tab:

            st.subheader("Update Patient Information")

            if patients:

                patient_options = {
                    f"{patient.id} - {patient.full_name} ({patient.phone})":
                    patient.id
                    for patient in patients
                }

                selected_patient_label = st.selectbox(
                    "Select Patient",
                    options=list(patient_options.keys()),
                )

                selected_patient_id = patient_options[
                    selected_patient_label
                ]

                selected_patient = next(
                    patient
                    for patient in patients
                    if patient.id == selected_patient_id
                )

                with st.form("edit_patient_form"):

                    col1, col2 = st.columns(2)

                    with col1:

                        edit_name = st.text_input(
                            "Full Name",
                            value=selected_patient.full_name,
                        )

                        edit_phone = st.text_input(
                            "Phone Number",
                            value=selected_patient.phone,
                        )

                        edit_age = st.number_input(
                            "Age",
                            min_value=0,
                            max_value=120,
                            value=(
                                selected_patient.age
                                if selected_patient.age is not None
                                else 0
                            ),
                        )

                    with col2:

                        gender_options = list(Gender)

                        current_gender_index = (
                            gender_options.index(selected_patient.gender)
                            if selected_patient.gender in gender_options
                            else 0
                        )

                        edit_gender = st.selectbox(
                            "Gender",
                            options=gender_options,
                            index=current_gender_index,
                            format_func=enum_label,
                        )

                        edit_blood_group = st.text_input(
                            "Blood Group",
                            value=selected_patient.blood_group or "",
                        )

                        edit_address = st.text_input(
                            "Address",
                            value=selected_patient.address or "",
                        )

                    update_submitted = st.form_submit_button(
                        "💾 Save Changes",
                        use_container_width=True,
                        type="primary",
                    )

                    if update_submitted:

                        if not edit_name.strip() or not edit_phone.strip():

                            st.error(
                                "Patient name and phone number are required."
                            )

                        else:

                            try:

                                update_patient(
                                    db,
                                    selected_patient_id,
                                    full_name=edit_name.strip(),
                                    phone=edit_phone.strip(),
                                    age=int(edit_age) if edit_age > 0 else None,
                                    gender=edit_gender,
                                    blood_group=edit_blood_group.strip() or None,
                                    address=edit_address.strip() or None,
                                )

                                st.success(
                                    "Patient information updated successfully!"
                                )

                                st.rerun()

                            except Exception as error:
                                display_error(error)

                st.divider()

                with st.expander("🗑️ Delete Patient"):

                    st.warning(
                        "A patient cannot be deleted while camp registrations exist."
                    )

                    confirm_delete = st.checkbox(
                        "I confirm that I want to delete this patient.",
                        key="confirm_patient_delete",
                    )

                    if st.button(
                        "Delete Selected Patient",
                        disabled=not confirm_delete,
                        type="primary",
                    ):

                        try:

                            delete_patient(
                                db,
                                selected_patient_id,
                            )

                            st.success("Patient deleted successfully.")

                            st.rerun()

                        except Exception as error:
                            display_error(error)

            else:

                st.info("No patients available to edit.")

    # =====================================================
    # TAB 2: NEW CAMP REGISTRATION
    # =====================================================

    with tab2:

        st.markdown("### 📝 New Camp Registration")

        st.write(
            "Register an existing patient for a medical camp."
        )

        if not patients:

            st.warning(
                "No patients are available. Create a patient record first."
            )

        elif not camps:

            st.warning(
                "No medical camps are available. Create a camp first."
            )

        else:

            patient_options = {
                f"{patient.id} - {patient.full_name} ({patient.phone})":
                patient.id
                for patient in patients
            }

            camp_options = {
                f"{camp.id} - {camp.name} ({camp.camp_date})":
                camp.id
                for camp in camps
            }

            with st.form("new_camp_registration_form"):

                st.subheader("Registration Details")

                selected_patient = st.selectbox(
                    "Select Patient *",
                    options=list(patient_options.keys()),
                )

                selected_camp = st.selectbox(
                    "Select Medical Camp *",
                    options=list(camp_options.keys()),
                )

                patient_type = st.selectbox(
                    "Patient Type",
                    options=list(PatientType),
                    format_func=enum_label,
                )

                current_symptoms = st.text_area(
                    "Current Symptoms / Reason for Visit",
                    placeholder="Describe the patient's symptoms...",
                    height=120,
                )

                symptom_duration_days = st.number_input(
                    "Symptom Duration (days)",
                    min_value=0,
                    value=0,
                    step=1,
                )

                severity = st.slider(
                    "Severity",
                    min_value=1,
                    max_value=5,
                    value=1,
                    help="1 is mild and 5 is severe.",
                )

                st.caption("* Required fields")

                registration_submitted = st.form_submit_button(
                    "📝 Register Patient",
                    use_container_width=True,
                    type="primary",
                )

                if registration_submitted:

                    try:

                        registration, priority = register_for_camp(
                            db,
                            patient_id=patient_options[selected_patient],
                            camp_id=camp_options[selected_camp],
                            patient_type=patient_type,
                            intake={
                                "current_symptoms": current_symptoms.strip(),
                                "symptom_duration_days": int(symptom_duration_days),
                                "severity": int(severity),
                            },
                        )

                        st.success(
                            f"Patient successfully registered. Token: "
                            f"{registration.token.token_number if registration.token else '-'} "
                            f"| Priority: {priority.value}."
                        )

                        st.rerun()

                    except ValueError as error:
                        st.error(str(error))

        st.divider()

        st.subheader("Available Medical Camps")

        if camps:

            camp_data = []

            for camp in camps:

                camp_data.append(
                    {
                        "Camp ID": camp.id,
                        "Camp Name": camp.name,
                        "Date": str(camp.camp_date),
                        "Type": enum_label(camp.camp_type),
                        "Status": enum_label(camp.status),
                        "Capacity": camp.capacity,
                    }
                )

            st.dataframe(
                pd.DataFrame(camp_data),
                use_container_width=True,
                hide_index=True,
            )

        else:

            st.info("No medical camps available.")

    # =====================================================
    # TAB 3: REGISTRATION RECORDS
    # =====================================================

    with tab3:

        st.markdown("### 📊 Registration Records")

        st.write(
            "View, filter and manage patient registrations."
        )

        # -------------------------------------------------
        # FILTERS
        # -------------------------------------------------

        filter1, filter2 = st.columns(2)

        with filter1:

            status_filter = st.selectbox(
                "Filter by Status",
                options=["All"] + list(RegistrationStatus),
                format_func=lambda value: (
                    value if value == "All" else enum_label(value)
                ),
            )

        with filter2:

            camp_filter_options = {
                "All Camps": None
            }

            for camp in camps:

                camp_filter_options[
                    f"{camp.id} - {camp.name}"
                ] = camp.id

            selected_camp_filter = st.selectbox(
                "Filter by Camp",
                options=list(camp_filter_options.keys()),
            )

        # -------------------------------------------------
        # FETCH FILTERED REGISTRATIONS
        # -------------------------------------------------

        filtered_registrations = get_all_registrations(
            db,
            camp_id=camp_filter_options[selected_camp_filter],
            status=(
                status_filter
                if status_filter != "All"
                else None
            ),
            limit=500,
        )

        # -------------------------------------------------
        # DISPLAY REGISTRATIONS
        # -------------------------------------------------

        if filtered_registrations:

            registration_data = []

            for registration in filtered_registrations:

                registration_data.append(
                    {
                        "Registration ID": registration.id,
                        "Patient": registration.patient.full_name,
                        "Phone": registration.patient.phone,
                        "Camp": registration.camp.name,
                        "Patient Type": enum_label(
                            registration.patient_type
                        ),
                        "Status": enum_label(registration.status),
                        "Symptoms": registration.symptoms or "-",
                        "Registered At": str(
                            registration.registered_at
                        ),
                    }
                )

            st.dataframe(
                pd.DataFrame(registration_data),
                use_container_width=True,
                hide_index=True,
            )

            st.caption(
                f"{len(filtered_registrations)} registration(s) found."
            )

        else:

            st.info("No registrations match the selected filters.")

        # -------------------------------------------------
        # EDIT REGISTRATION
        # -------------------------------------------------

        st.divider()

        st.subheader("Manage Registration")

        if registrations:

            registration_options = {
                (
                    f"{registration.id} - "
                    f"{registration.patient.full_name} - "
                    f"{registration.camp.name}"
                ): registration.id
                for registration in registrations
            }

            selected_registration_label = st.selectbox(
                "Select Registration",
                options=list(registration_options.keys()),
            )

            selected_registration_id = registration_options[
                selected_registration_label
            ]

            selected_registration = next(
                registration
                for registration in registrations
                if registration.id == selected_registration_id
            )

            with st.form("edit_registration_form"):

                edit_patient_type = st.selectbox(
                    "Patient Type",
                    options=list(PatientType),
                    index=list(PatientType).index(
                        selected_registration.patient_type
                    ),
                    format_func=enum_label,
                )

                edit_status = st.selectbox(
                    "Registration Status",
                    options=list(RegistrationStatus),
                    index=list(RegistrationStatus).index(
                        selected_registration.status
                    ),
                    format_func=enum_label,
                )

                edit_symptoms = st.text_area(
                    "Symptoms",
                    value=selected_registration.symptoms or "",
                )

                registration_update = st.form_submit_button(
                    "💾 Update Registration",
                    use_container_width=True,
                    type="primary",
                )

                if registration_update:

                    try:

                        update_registration(
                            db,
                            selected_registration_id,
                            patient_type=edit_patient_type,
                            status=edit_status,
                            symptoms=edit_symptoms.strip() or None,
                        )

                        st.success(
                            "Registration updated successfully!"
                        )

                        st.rerun()

                    except Exception as error:
                        display_error(error)

            # -------------------------------------------------
            # DELETE REGISTRATION
            # -------------------------------------------------

            with st.expander("🗑️ Delete Registration"):

                st.warning(
                    "This permanently removes the selected registration."
                )

                confirm_registration_delete = st.checkbox(
                    "I confirm that I want to delete this registration.",
                    key="confirm_registration_delete",
                )

                if st.button(
                    "Delete Registration",
                    disabled=not confirm_registration_delete,
                ):

                    try:

                        delete_registration(
                            db,
                            selected_registration_id,
                        )

                        st.success(
                            "Registration deleted successfully."
                        )

                        st.rerun()

                    except Exception as error:
                        display_error(error)

        else:

            st.info("There are no registrations to manage.")

finally:

    db.close()
