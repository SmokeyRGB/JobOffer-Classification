"""Pure data transformation layer between the DB and the dashboard.

Returns DataFrames ready for plotting. No Streamlit or Plotly imports here.
"""

import pandas as pd

from . import storage


def load_dataframe() -> pd.DataFrame:
    """Load all classified rows from storage into a DataFrame.

    - Parses the `date` column as datetime.
    - Adds a `year_month` column in the form "YYYY-MM" (e.g. "2024-11").
    """
    rows = storage.get_all_classified()
    df = pd.DataFrame(rows)
    df["date"] = pd.to_datetime(df["date"])
    df["year_month"] = df["date"].dt.to_period("M").astype(str)
    return df


def offers_over_time(
    df: pd.DataFrame,
    level_filter: str | None = None,
    category_filter: str | None = None,
) -> pd.DataFrame:
    """Return a time series of offer counts grouped by `year_month`.

    Optionally filter by ``level_filter`` and/or ``category_filter`` before
    grouping.  Returns columns ``["year_month", "count"]`` sorted by month.
    """
    filtered = df.copy()
    if level_filter is not None:
        filtered = filtered[filtered["level"] == level_filter]
    if category_filter is not None:
        filtered = filtered[filtered["category"] == category_filter]

    grouped = (
        filtered.groupby("year_month", observed=True)
        .size()
        .reset_index(name="count")
    )
    return grouped.sort_values("year_month").reset_index(drop=True)


def breakdown_by_category(
    df: pd.DataFrame,
    level_filter: str | None = None,
) -> pd.DataFrame:
    """Count offers per category, optionally filtered by ``level_filter``.

    Returns columns ``["category", "count"]`` sorted descending by count.
    """
    filtered = df.copy()
    if level_filter is not None:
        filtered = filtered[filtered["level"] == level_filter]

    grouped = (
        filtered.groupby("category", observed=True)
        .size()
        .reset_index(name="count")
        .sort_values("count", ascending=False)
        .reset_index(drop=True)
    )
    return grouped[["category", "count"]]


def breakdown_by_level(
    df: pd.DataFrame,
    category_filter: str | None = None,
) -> pd.DataFrame:
    """Count offers per level, optionally filtered by ``category_filter``.

    Returns columns ``["level", "count"]`` sorted descending by count.
    """
    filtered = df.copy()
    if category_filter is not None:
        filtered = filtered[filtered["category"] == category_filter]

    grouped = (
        filtered.groupby("level", observed=True)
        .size()
        .reset_index(name="count")
        .sort_values("count", ascending=False)
        .reset_index(drop=True)
    )
    return grouped[["level", "count"]]


def top_senders(df: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    """Return the top ``n`` senders by offer count.

    Returns columns ``["sender", "count"]``.
    """
    grouped = (
        df.groupby("sender", observed=True)
        .size()
        .reset_index(name="count")
        .sort_values("count", ascending=False)
        .head(n)
        .reset_index(drop=True)
    )
    return grouped[["sender", "count"]]
