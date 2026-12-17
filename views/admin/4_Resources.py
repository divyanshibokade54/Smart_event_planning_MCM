"""Resource Inventory and Camp Coordination Dashboard."""

from datetime import date

import pandas as pd
import streamlit as st
from datetime import date, timedelta

from modules.resource_management import (
    get_all_camps,
    create_resource,
    create_resource_allocation,
    delete_resource,
    get_all_resource_allocations,
    get_all_resources,
    update_resource,
)

from database.models import ResourceCategory
from utils.auth_guard import require_role
from utils.db_session import get_session
from services.settings_service import get_setting


# ---------------------------------------------------------
# PAGE CONFIGURATION
# ---------------------------------------------------------

st.set_page_config(
    page_title="Resource Management | Medical Camp",
    page_icon="🏥",
    layout="wide",
)

require_role("ADMIN", "COORDINATOR")


# ---------------------------------------------------------
# CUSTOM CSS
# ---------------------------------------------------------


st.markdown("""
<style>
.stApp {
    background-color: #f3f8fd;
}

.block-container {
    max-width: 100%;
    padding: 2rem 3% 3rem 3%;
}

h1, h2, h3, h4 {
    color: #16365c;
}

/* Header */
.page-header {
    background: linear-gradient(120deg, #16365c, #1976c9);
    padding: 30px 34px;
    border-radius: 16px;
    color: white;
    margin-bottom: 28px;
    box-shadow: 0 5px 18px rgba(22, 54, 92, 0.12);
}

.page-header h1 {
    color: white !important;
    font-size: 32px;
    font-weight: 750;
    margin-bottom: 8px;
}

.page-header p {
    color: #e4f1ff;
    margin-bottom: 0;
    font-size: 15px;
}

/* Metric cards */
.metric-card {
    background: white;
    border: 1px solid #dceafa;
    border-radius: 14px;
    padding: 22px;
    min-height: 125px;
    box-shadow: 0 3px 12px rgba(22, 54, 92, 0.05);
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
    margin-top: 10px;
}

/* Forms */
div[data-testid="stForm"] {
    background: white;
    padding: 22px;
    border: 1px solid #dceafa;
    border-radius: 14px;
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
    border-radius: 9px;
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
    border-radius: 12px;
    overflow: hidden;
}

/* Inputs */
div[data-testid="stTextInput"] input,
div[data-testid="stNumberInput"] input,
div[data-testid="stTextArea"] textarea {
    border-radius: 8px;
}

/* Expanders */
div[data-testid="stExpander"] {
    background: white;
    border: 1px solid #dceafa;
    border-radius: 12px;
}

</style>
""", unsafe_allow_html=True)



# ---------------------------------------------------------
# PAGE HEADER
# ---------------------------------------------------------

st.markdown(
    """
    <div class="page-header">
        <h1>📦 Resource Management</h1>
        <p>Monitor medical inventory, manage stock levels
        and coordinate resource allocation across medical camps.</p>
    </div>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------
# DATABASE SESSION
# ---------------------------------------------------------

db = get_session()

try:

    resources = get_all_resources(db)
    camps = get_all_camps(db)
    allocations = get_all_resource_allocations(db)

    # Lookup dictionaries
    resource_map = {
        resource.id: resource.name
        for resource in resources
    }

    camp_map = {
        camp.id: camp.name
        for camp in camps
    }

    # -----------------------------------------------------
    # INVENTORY CALCULATIONS
    # -----------------------------------------------------

    total_resources = len(resources)

    total_quantity = sum(
        resource.quantity_available
        for resource in resources
    )

    low_stock_resources = [
        resource
        for resource in resources
        if resource.quantity_available < resource.reorder_level
    ]

    healthy_stock = total_resources - len(low_stock_resources)

    total_allocations = len(allocations)

    # -----------------------------------------------------
    # DASHBOARD METRICS
    # -----------------------------------------------------

    col1, col2, col3, col4 = st.columns(4)

    metrics = [
        (col1, "📦", "Resource Types", total_resources),
        (col2, "🔢", "Available Quantity", total_quantity),
        (col3, "⚠️", "Low Stock Items", len(low_stock_resources)),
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
        f"{healthy_stock} resource types have sufficient stock · "
        f"{len(low_stock_resources)} require attention"
    )

    st.divider()

    # -----------------------------------------------------
    # LOW STOCK ALERTS
    # -----------------------------------------------------

    if low_stock_resources:

        st.warning(
            f"⚠️ Low Stock Alert: "
            f"{len(low_stock_resources)} resource type(s) "
            "are below their reorder level."
        )

        with st.expander("View low-stock resources"):

            for resource in low_stock_resources:

                st.markdown(
                    f"""
                    **{resource.name}**

                    Available: {resource.quantity_available}
                    {resource.unit} ·
                    Reorder level: {resource.reorder_level}
                    {resource.unit}
                    """
                )

                st.divider()

    else:

        st.success(
            "All resources are currently at or above their reorder levels."
        )

    # -----------------------------------------------------
    # TABS
    # -----------------------------------------------------

    tab1, tab2, tab3, tab4 = st.tabs(
        [
            "📊 Overview",
            "📦 Inventory",
            "➕ Add Resource",
            "🏥 Camp Allocations",
        ]
    )

    # =====================================================
    # TAB 1: OVERVIEW
    # =====================================================

    with tab1:

        st.subheader("Inventory Overview")

        left, right = st.columns(2)

        with left:

            st.markdown("#### Stock Status")

            if resources:

                stock_data = pd.DataFrame(
                    {
                        "Status": [
                            "Sufficient Stock",
                            "Low Stock",
                        ],
                        "Resources": [
                            healthy_stock,
                            len(low_stock_resources),
                        ],
                    }
                )

                st.bar_chart(
                    stock_data.set_index("Status")
                )

            else:

                st.info("No inventory records available.")

        with right:

            st.markdown("#### Resources by Category")

            if resources:

                category_counts = {}

                for resource in resources:

                    category = resource.category.value

                    category_counts[category] = (
                        category_counts.get(category, 0) + 1
                    )

                category_data = pd.DataFrame(
                    {
                        "Category": list(category_counts.keys()),
                        "Resources": list(category_counts.values()),
                    }
                )

                st.bar_chart(
                    category_data.set_index("Category")
                )

            else:

                st.info("No category data available.")

        st.divider()

        st.markdown("#### Inventory Summary")

        if resources:

            summary_data = []

            for resource in resources:

                is_low = (
                    resource.quantity_available
                    < resource.reorder_level
                )

                summary_data.append(
                    {
                        "Resource": resource.name,
                        "Category": resource.category.value,
                        "Available": (
                            f"{resource.quantity_available} "
                            f"{resource.unit}"
                        ),
                        "Reorder Level": resource.reorder_level,
                        "Status": (
                            "⚠️ Low Stock"
                            if is_low
                            else "✅ Sufficient"
                        ),
                    }
                )

            st.dataframe(
                pd.DataFrame(summary_data),
                use_container_width=True,
                hide_index=True,
            )

        else:

            st.info("Add resources to see the inventory summary.")

    # =====================================================
    # TAB 2: INVENTORY
    # =====================================================

    with tab2:

        st.subheader("Medical Resource Inventory")

        st.write(
            "Search, filter, update and manage all available resources."
        )

        # Search and filters
        col1, col2, col3 = st.columns(3)

        with col1:

            search_name = st.text_input(
                "Search Resource",
                placeholder="Enter resource name...",
            )

        with col2:

            category_filter = st.selectbox(
                "Category",
                ["All"] + list(ResourceCategory),
                format_func=lambda item: (
                    item if item == "All" else item.value
                ),
            )

        with col3:

            stock_filter = st.selectbox(
                "Stock Status",
                [
                    "All",
                    "Low Stock",
                    "Sufficient Stock",
                ],
            )

        filtered_resources = resources

        if search_name:

            filtered_resources = [
                resource
                for resource in filtered_resources
                if search_name.lower()
                in resource.name.lower()
            ]

        if category_filter != "All":

            filtered_resources = [
                resource
                for resource in filtered_resources
                if resource.category == category_filter
            ]

        if stock_filter == "Low Stock":

            filtered_resources = [
                resource
                for resource in filtered_resources
                if resource.quantity_available
                < resource.reorder_level
            ]

        elif stock_filter == "Sufficient Stock":

            filtered_resources = [
                resource
                for resource in filtered_resources
                if resource.quantity_available
                >= resource.reorder_level
            ]

        st.caption(
            f"Showing {len(filtered_resources)} resource(s)"
        )

        # Inventory table
        if filtered_resources:

            inventory_rows = []

            for resource in filtered_resources:

                is_low = (
                    resource.quantity_available
                    < resource.reorder_level
                )

                inventory_rows.append(
                    {
                        "ID": resource.id,
                        "Resource": resource.name,
                        "Category": resource.category.value,
                        "Available": resource.quantity_available,
                        "Unit": resource.unit,
                        "Reorder Level": resource.reorder_level,
                        "Expiry Date": (
                            resource.expiry_date.strftime("%Y-%m-%d")
                            if resource.expiry_date
                            else "-"
                        ),
                        "Status": (
                            "⚠️ Low Stock"
                            if is_low
                            else "✅ Sufficient"
                        ),
                    }
                )

            st.dataframe(
                pd.DataFrame(inventory_rows),
                use_container_width=True,
                hide_index=True,
            )

        else:

            st.info("No resources match your filters.")

        # -------------------------------------------------
        # EDIT RESOURCE
        # -------------------------------------------------

        st.divider()

        st.markdown("#### Edit Resource")

        if resources:

            resource_options = {
                f"{resource.name} (ID: {resource.id})": resource.id
                for resource in resources
            }

            selected_resource_label = st.selectbox(
                "Select Resource",
                list(resource_options.keys()),
            )

            selected_resource_id = resource_options[
                selected_resource_label
            ]

            selected_resource = next(
                resource
                for resource in resources
                if resource.id == selected_resource_id
            )

            category_names = list(ResourceCategory)

            current_category_index = category_names.index(
                selected_resource.category
            )

            with st.form("edit_resource_form"):

                col1, col2 = st.columns(2)

                with col1:

                    edited_name = st.text_input(
                        "Resource Name",
                        value=selected_resource.name,
                    )

                    edited_category = st.selectbox(
                        "Category",
                        category_names,
                        index=current_category_index,
                        format_func=lambda item: item.value,
                    )

                    edited_unit = st.text_input(
                        "Unit",
                        value=selected_resource.unit,
                    )

                    edited_quantity = st.number_input(
                        "Available Quantity",
                        min_value=0,
                        value=int(
                            selected_resource.quantity_available
                        ),
                    )

                with col2:

                    edited_reorder = st.number_input(
                        "Reorder Level",
                        min_value=0,
                        value=int(
                            selected_resource.reorder_level
                        ),
                    )

                    has_expiry = st.checkbox(
                        "Resource has an expiry date",
                        value=(
                            selected_resource.expiry_date is not None
                        ),
                    )

                    edited_expiry = None

                    if has_expiry:

                        edited_expiry = st.date_input(
                            "Expiry Date",
                            value=(
                                selected_resource.expiry_date
                                or date.today()
                            ),
                        )

                save_resource = st.form_submit_button(
                    "💾 Save Changes",
                    use_container_width=True,
                )

            if save_resource:

                if not edited_name.strip():

                    st.error("Resource name is required.")

                elif not edited_unit.strip():

                    st.error("Please enter a unit.")

                else:

                    try:

                        update_resource(
                            db,
                            selected_resource_id,
                            name=edited_name.strip(),
                            category=edited_category,
                            unit=edited_unit.strip(),
                            quantity_available=int(edited_quantity),
                            reorder_level=int(edited_reorder),
                            expiry_date=edited_expiry,
                        )

                        st.success(
                            "Resource updated successfully."
                        )

                        st.rerun()

                    except ValueError as exc:

                        st.error(str(exc))

            # -------------------------------------------------
            # DELETE RESOURCE
            # -------------------------------------------------

            with st.expander("🗑️ Delete Resource"):

                st.warning(
                    "Resources with existing camp allocations "
                    "cannot be deleted."
                )

                confirm_delete = st.checkbox(
                    "I confirm that I want to delete this resource.",
                    key="confirm_resource_delete",
                )

                if st.button("Delete Selected Resource"):

                    if not confirm_delete:

                        st.error(
                            "Please confirm before deleting."
                        )

                    else:

                        try:

                            delete_resource(
                                db,
                                selected_resource_id,
                            )

                            st.success(
                                "Resource deleted successfully."
                            )

                            st.rerun()

                        except ValueError as exc:

                            st.error(str(exc))

        else:

            st.info("No resources available to edit.")

    # =====================================================
    # TAB 3: ADD RESOURCE
    # =====================================================

    with tab3:

        st.subheader("Add New Medical Resource")

        st.write(
            "Enter the details of a new resource to add it "
            "to the medical inventory."
        )

        with st.form("add_resource_form"):

            col1, col2 = st.columns(2)

            with col1:

                resource_name = st.text_input(
                    "Resource Name *",
                    placeholder="Example: Surgical Gloves",
                )

                resource_category = st.selectbox(
                    "Resource Category *",
                    list(ResourceCategory),
                    format_func=lambda item: item.value,
                )

                resource_unit = st.text_input(
                    "Unit",
                    value="units",
                )

            with col2:

                quantity_available = st.number_input(
                    "Available Quantity",
                    min_value=0,
                    value=10,
                )

                reorder_level = st.number_input(
                    "Reorder Level",
                    min_value=0,
                    value=2,
                )

                has_expiry_date = st.checkbox(
                    "Resource has an expiry date"
                )

                expiry_date = None

                if has_expiry_date:

                    expiry_date = st.date_input(
                        "Expiry Date",
                        value=date.today(),
                    )

            add_resource_clicked = st.form_submit_button(
                "➕ Add Resource",
                use_container_width=True,
            )

        if add_resource_clicked:

            if not resource_name.strip():

                st.error("Resource name is required.")

            elif not resource_unit.strip():

                st.error("Please enter a unit.")

            else:

                try:

                    create_resource(
                        db,
                        name=resource_name.strip(),
                        category=resource_category,
                        unit=resource_unit.strip(),
                        quantity_available=int(
                            quantity_available
                        ),
                        reorder_level=int(reorder_level),
                        expiry_date=expiry_date,
                    )

                    st.success(
                        "Resource added successfully!"
                    )

                    st.rerun()

                except ValueError as exc:

                    st.error(str(exc))

    # =====================================================
    # TAB 4: CAMP ALLOCATIONS
    # =====================================================

    with tab4:

        st.subheader("Medical Camp Resource Allocation")

        st.write(
            "Allocate available inventory to different medical camps."
        )

        if not camps:

            st.warning(
                "Create a medical camp before allocating resources."
            )

        elif not resources:

            st.warning(
                "Add resources before creating an allocation."
            )

        else:

            camp_options = {
                f"{camp.name} (ID: {camp.id})": camp.id
                for camp in camps
            }

            resource_options = {
                f"{resource.name} "
                f"({resource.quantity_available} {resource.unit} available)": resource.id
                for resource in resources
                if resource.quantity_available > 0
            }

            if not resource_options:

                st.warning(
                    "There is no available stock to allocate."
                )

            else:

                with st.form("resource_allocation_form"):

                    st.markdown("#### Allocate Resources")

                    selected_camp = st.selectbox(
                        "Select Medical Camp",
                        list(camp_options.keys()),
                    )

                    selected_resource = st.selectbox(
                        "Select Resource",
                        list(resource_options.keys()),
                    )

                    selected_resource_id = resource_options[
                        selected_resource
                    ]

                    available_resource = next(
                        resource
                        for resource in resources
                        if resource.id == selected_resource_id
                    )

                    st.info(
                        f"Available stock: "
                        f"{available_resource.quantity_available} "
                        f"{available_resource.unit}"
                    )

                    allocation_quantity = st.number_input(
                        "Allocation Quantity",
                        min_value=1,
                        max_value=int(
                            available_resource.quantity_available
                        ),
                        value=1,
                    )

                    allocation_notes = st.text_area(
                        "Allocation Notes",
                        placeholder="Enter additional information...",
                    )

                    allocate_clicked = st.form_submit_button(
                        "🏥 Allocate Resource",
                        use_container_width=True,
                    )

                if allocate_clicked:

                    try:

                        create_resource_allocation(
                            db,
                            camp_id=camp_options[selected_camp],
                            resource_id=selected_resource_id,
                            quantity=int(allocation_quantity),
                            notes=allocation_notes.strip() or None,
                        )

                        st.success(
                            "Resource allocated successfully!"
                        )

                        st.rerun()

                    except ValueError as exc:

                        st.error(str(exc))

        st.divider()

        # -------------------------------------------------
        # ALLOCATION HISTORY
        # -------------------------------------------------

        st.markdown("#### Resource Allocation History")

        if allocations:

            allocation_rows = []

            for allocation in allocations:

                allocation_rows.append(
                    {
                        "Allocation ID": allocation.id,
                        "Medical Camp": camp_map.get(
                            allocation.camp_id,
                            f"Camp ID {allocation.camp_id}",
                        ),
                        "Resource": resource_map.get(
                            allocation.resource_id,
                            f"Resource ID {allocation.resource_id}",
                        ),
                        "Quantity Allocated": allocation.quantity,
                        "Notes": allocation.notes or "-",
                    }
                )

            st.dataframe(
                pd.DataFrame(allocation_rows),
                use_container_width=True,
                hide_index=True,
            )

        else:

            st.info(
                "No resource allocations have been recorded yet."
            )

        st.caption(
            "Allocation automatically decreases the available "
            "inventory quantity."
        )

finally:

    db.close()