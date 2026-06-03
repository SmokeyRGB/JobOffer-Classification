"""Streamlit dashboard application for Job Offer Tracker.

Thin UI layer — all data logic lives in analyzer.py.
"""

import sys
from pathlib import Path

# Add project root to sys.path so that 'src' module is importable
# when running from 'dashboard/' directory
project_root = Path(__file__).parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

import streamlit as st
import plotly.express as px
import pandas as pd

from src.analyzer import load_dataframe, offers_over_time, breakdown_by_category, breakdown_by_level
from src.pipeline import run_pipeline


# Configure the page
st.set_page_config(page_title="Job Offer Tracker", layout="wide")
st.title("Job Offer Tracker")


# --- Sidebar ---
with st.sidebar:
    st.header("Controls")

    # Refresh data button
    if st.button("🔄 Refresh data"):
        st.session_state["data_loaded"] = False

    # Fetch new emails button
    if st.button("📥 Fetch new emails"):
        with st.spinner("Fetching and classifying..."):
            run_pipeline()
        st.session_state["data_loaded"] = False

    # Load dataframe with caching
    if "data_loaded" not in st.session_state or not st.session_state.get("data_loaded"):
        st.session_state["data_loaded"] = True
        st.session_state["df"] = st.cache_data(ttl=300)(load_dataframe)()


df_raw = st.session_state["df"]

# Populate filter options from the loaded dataframe
level_options = sorted(df_raw["level"].unique().tolist())
category_options = sorted(df_raw["category"].unique().tolist())

# Multiselect filters
selected_levels = st.multiselect(
    "Filter by level",
    options=level_options,
    default=[],
    help="Select one or more levels to filter"
)
selected_categories = st.multiselect(
    "Filter by category",
    options=category_options,
    default=[],
    help="Select one or more categories to filter"
)

# Date range picker
if not df_raw.empty:
    min_date = df_raw["date"].min()
    max_date = df_raw["date"].max()
    date_range = st.date_input(
        "Date range",
        value=[min_date, max_date],
        min_value=min_date,
        max_value=max_date,
    )
else:
    date_range = []


# --- Apply filters ---
def apply_filters(df: pd.DataFrame, levels, categories, date_range) -> pd.DataFrame:
    """Apply level, category, and date range filters to the DataFrame."""
    filtered = df.copy()

    # Filter by level (if any selected)
    if levels:
        filtered = filtered[filtered["level"].isin(levels)]

    # Filter by category (if any selected)
    if categories:
        filtered = filtered[filtered["category"].isin(categories)]

    # Filter by date range
    if date_range:
        start_date = pd.Timestamp(date_range[0])
        end_date = pd.Timestamp(date_range[1])
        end_date = end_date.replace(hour=23, minute=59, second=59)
        filtered = filtered[(filtered["date"] >= start_date) & (filtered["date"] <= end_date)]

    return filtered


filtered_df = apply_filters(df_raw, selected_levels, selected_categories, date_range)


# --- Main area — four tabs ---
tabs = st.tabs(["📈 Over time", "📊 By category", "🎯 By level", "📋 Raw data"])

with tabs[0]:
    st.header("Offers over time")
    if not filtered_df.empty:
        # For offers_over_time, pass single filter values if exactly one is selected
        level_filter = selected_levels[0] if len(selected_levels) == 1 else None
        category_filter = selected_categories[0] if len(selected_categories) == 1 else None

        time_data = offers_over_time(filtered_df, level_filter, category_filter)

        if not time_data.empty:
            fig = px.line(
                time_data,
                x="year_month",
                y="count",
                title="Offer Count Over Time",
                labels={"year_month": "Month", "count": "Number of Offers"}
            )
            fig.update_layout(xaxis_title="Year-Month", yaxis_title="Count")
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No data available for the selected filters.")
    else:
        st.info("No data loaded. Click 'Refresh data' in the sidebar.")

with tabs[1]:
    st.header("Breakdown by category")
    if not filtered_df.empty:
        level_filter = selected_levels[0] if len(selected_levels) == 1 else None
        category_data = breakdown_by_category(filtered_df, level_filter)

        if not category_data.empty:
            fig = px.bar(
                category_data,
                y="category",
                x="count",
                orientation="h",
                title="Offers by Category",
                labels={"category": "Category", "count": "Number of Offers"}
            )
            fig.update_layout(yaxis_title="Category", xaxis_title="Count")
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No data available for the selected filters.")
    else:
        st.info("No data loaded. Click 'Refresh data' in the sidebar.")

with tabs[2]:
    st.header("Breakdown by level")
    if not filtered_df.empty:
        category_filter = selected_categories[0] if len(selected_categories) == 1 else None
        level_data = breakdown_by_level(filtered_df, category_filter)

        if not level_data.empty:
            fig = px.bar(
                level_data,
                x="level",
                y="count",
                title="Offers by Level",
                labels={"level": "Level", "count": "Number of Offers"}
            )
            fig.update_layout(xaxis_title="Level", yaxis_title="Count")
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No data available for the selected filters.")
    else:
        st.info("No data loaded. Click 'Refresh data' in the sidebar.")

with tabs[3]:
    st.header("Raw data")
    if not filtered_df.empty:
        # Display with specified columns
        display_cols = ["date", "sender", "subject", "level", "category", "confidence"]
        st.dataframe(filtered_df[display_cols], use_container_width=True)
    else:
        st.info("No data loaded. Click 'Refresh data' in the sidebar.")
