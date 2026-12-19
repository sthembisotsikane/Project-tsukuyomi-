
from __future__ import annotations

import pandas as pd


# --------------------------------------------------
# PROJECT TSUKUYOMI
# PHASE 1: DATA INTELLIGENCE
# --------------------------------------------------

REQUIRED_COLUMNS = [
    "Date",
    "HomeTeam",
    "AwayTeam",
    "FTHG",
    "FTAG",
]


COLUMN_ALIASES = {
    "date": "Date",
    "home": "HomeTeam",
    "away": "AwayTeam",
    "ft_home": "FTHG",
    "ft_away": "FTAG",
    "Home": "HomeTeam",
    "Away": "AwayTeam",
    "HG": "FTHG",
    "AG": "FTAG",
}


# --------------------------------------------------
# RAW DATA AUDIT
# --------------------------------------------------

def audit_raw_data(
    df: pd.DataFrame | None,
    label: str = "Dataset",
) -> dict:
    """
    Inspect raw football results before normalization.

    This function does not modify the original dataset
    or change the V1.9 prediction mathematics.
    """

    report = {
        "label": label,
        "total_rows": 0,
        "valid_rows": 0,
        "invalid_rows": 0,
        "duplicate_rows": 0,
        "unique_valid_rows": 0,
        "missing_columns": [],
        "issues": [],
        "status": "NOT ASSESSED",
    }

    if df is None:
        report["issues"].append("Dataset is missing.")
        report["status"] = "FAILED"
        return report

    if not isinstance(df, pd.DataFrame):
        report["issues"].append(
            "Input is not a pandas DataFrame."
        )
        report["status"] = "FAILED"
        return report

    report["total_rows"] = len(df)

    if df.empty:
        report["issues"].append("Dataset is empty.")
        report["status"] = "FAILED"
        return report

    # Work on a copy. Never modify the original data.
    raw = df.copy()

    # Apply the same supported column aliases as
    # the existing data loader.
    raw = raw.rename(columns=COLUMN_ALIASES)

    missing = [
        col for col in REQUIRED_COLUMNS
        if col not in raw.columns
    ]

    report["missing_columns"] = missing

    if missing:
        report["issues"].append(
            "Missing required columns: "
            + ", ".join(missing)
        )
        report["invalid_rows"] = len(raw)
        report["status"] = "FAILED"
        return report

    raw = raw[REQUIRED_COLUMNS].copy()

    # --------------------------------------------------
    # DATE VALIDATION
    # --------------------------------------------------

    parsed_dates = pd.to_datetime(
        raw["Date"],
        errors="coerce",
        dayfirst=True,
    )

    valid_dates = parsed_dates.notna()

    # --------------------------------------------------
    # TEAM VALIDATION
    # --------------------------------------------------

    home = (
        raw["HomeTeam"]
        .astype("string")
        .str.strip()
    )

    away = (
        raw["AwayTeam"]
        .astype("string")
        .str.strip()
    )

    valid_teams = (
        home.notna()
        & away.notna()
        & home.ne("")
        & away.ne("")
    )

    same_team = (
        valid_teams
        & home.str.casefold().eq(
            away.str.casefold()
        )
    )

    valid_teams = valid_teams & ~same_team

    # --------------------------------------------------
    # SCORE VALIDATION
    # --------------------------------------------------

    home_goals = pd.to_numeric(
        raw["FTHG"],
        errors="coerce",
    )

    away_goals = pd.to_numeric(
        raw["FTAG"],
        errors="coerce",
    )

    valid_scores = (
        home_goals.notna()
        & away_goals.notna()
        & home_goals.ge(0)
        & away_goals.ge(0)
        & home_goals.mod(1).eq(0)
        & away_goals.mod(1).eq(0)
    )

    # --------------------------------------------------
    # VALID ROW DETECTION
    # --------------------------------------------------

    valid_mask = (
        valid_dates
        & valid_teams
        & valid_scores
    )

    invalid_mask = ~valid_mask

    report["valid_rows"] = int(valid_mask.sum())
    report["invalid_rows"] = int(invalid_mask.sum())

    # --------------------------------------------------
    # DUPLICATE FIXTURE DETECTION
    # --------------------------------------------------

    valid_data = pd.DataFrame({
        "Date": parsed_dates[valid_mask],
        "HomeTeam": home[valid_mask].str.casefold(),
        "AwayTeam": away[valid_mask].str.casefold(),
    })

    duplicate_mask = valid_data.duplicated(
        subset=[
            "Date",
            "HomeTeam",
            "AwayTeam",
        ],
        keep="first",
    )

    report["duplicate_rows"] = int(
        duplicate_mask.sum()
    )

    report["unique_valid_rows"] = (
        report["valid_rows"]
        - report["duplicate_rows"]
    )

    # --------------------------------------------------
    # ISSUE DIAGNOSTICS
    # --------------------------------------------------

    invalid_dates = int((~valid_dates).sum())

    invalid_teams = int((~valid_teams).sum())

    invalid_scores = int((~valid_scores).sum())

    if invalid_dates:
        report["issues"].append(
            f"{invalid_dates} row(s) have invalid dates."
        )

    if invalid_teams:
        report["issues"].append(
            f"{invalid_teams} row(s) have missing or invalid team names."
        )

    if same_team.any():
        report["issues"].append(
            f"{int(same_team.sum())} row(s) have the same home and away team."
        )

    if invalid_scores:
        report["issues"].append(
            f"{invalid_scores} row(s) have invalid scores."
        )

    if report["duplicate_rows"]:
        report["issues"].append(
            f"{report['duplicate_rows']} duplicate fixture row(s) detected."
        )

    # --------------------------------------------------
    # DATA STATUS
    # --------------------------------------------------

    if report["valid_rows"] == 0:
        report["status"] = "FAILED"

    elif report["invalid_rows"] > 0:
        report["status"] = "WARNING"

    elif report["duplicate_rows"] > 0:
        report["status"] = "WARNING"

    else:
        report["status"] = "CLEAN"

    return report


# --------------------------------------------------
# AUDIT REPORT DISPLAY DATA
# --------------------------------------------------

def format_audit_report(
    report: dict,
) -> pd.DataFrame:
    """
    Convert an audit report into a display-friendly
    table for Streamlit diagnostics.
    """

    return pd.DataFrame([
        {
            "Metric": "Dataset",
            "Value": report["label"],
        },
        {
            "Metric": "Total raw rows",
            "Value": report["total_rows"],
        },
        {
            "Metric": "Valid rows",
            "Value": report["valid_rows"],
        },
        {
            "Metric": "Invalid rows",
            "Value": report["invalid_rows"],
        },
        {
            "Metric": "Duplicate rows",
            "Value": report["duplicate_rows"],
        },
        {
            "Metric": "Unique valid rows",
            "Value": report["unique_valid_rows"],
        },
        {
            "Metric": "Data status",
            "Value": report["status"],
        },
    ])
    
