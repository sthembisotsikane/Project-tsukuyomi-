
"""Project Tsukuyomi - Historical Probability Calibration."""

from __future__ import annotations

import numpy as np
import pandas as pd


REQUIRED_COLUMNS = [
    "home_win",
    "draw",
    "away_win",
    "Actual_Result",
]


CONFIDENCE_BINS = [
    0.0,
    0.40,
    0.50,
    0.60,
    0.70,
    0.80,
    0.90,
    1.000001,
]


CONFIDENCE_LABELS = [
    "0-40%",
    "40-50%",
    "50-60%",
    "60-70%",
    "70-80%",
    "80-90%",
    "90-100%",
]


def prepare_calibration_data(results):

    if results is None or results.empty:
        return pd.DataFrame()

    data = results.copy()

    missing = [
        column for column in REQUIRED_COLUMNS
        if column not in data.columns
    ]

    if missing:
        raise ValueError(
            "Calibration data missing columns: "
            + ", ".join(missing)
        )

    probability_columns = [
        "home_win",
        "draw",
        "away_win",
    ]

    for column in probability_columns:
        data[column] = pd.to_numeric(
            data[column],
            errors="coerce",
        )

    data = data.dropna(
        subset=probability_columns + ["Actual_Result"]
    )

    valid_probabilities = (
        (data[probability_columns] >= 0).all(axis=1)
        & (data[probability_columns] <= 1).all(axis=1)
    )

    probability_total = data[probability_columns].sum(axis=1)

    valid_total = np.isclose(
        probability_total,
        1.0,
        atol=0.01,
    )

    valid_results = data["Actual_Result"].isin(
        ["Home", "Draw", "Away"]
    )

    data = data[
        valid_probabilities
        & valid_total
        & valid_results
    ].copy()

    return data.reset_index(drop=True)


def calculate_calibration(results):

    data = prepare_calibration_data(results)

    if data.empty:
        return {
            "summary": {},
            "bands": pd.DataFrame(),
            "reliability": pd.DataFrame(),
        }

    outcomes = {
        "Home": "home_win",
        "Draw": "draw",
        "Away": "away_win",
    }

    probability_rows = []

    for outcome, column in outcomes.items():

        section = pd.DataFrame({
            "Outcome": outcome,
            "Predicted_Probability": data[column],
            "Actual_Outcome": (
                data["Actual_Result"] == outcome
            ).astype(int),
        })

        probability_rows.append(section)

    probability_data = pd.concat(
        probability_rows,
        ignore_index=True,
    )

    probability_data["Probability_Band"] = pd.cut(
        probability_data["Predicted_Probability"],
        bins=CONFIDENCE_BINS,
        labels=CONFIDENCE_LABELS,
        include_lowest=True,
        right=False,
    )

    bands = probability_data.groupby(
        ["Outcome", "Probability_Band"],
        observed=False,
    ).agg(
        Predictions=("Actual_Outcome", "count"),
        Mean_Predicted=("Predicted_Probability", "mean"),
        Actual_Frequency=("Actual_Outcome", "mean"),
    ).reset_index()

    bands["Mean_Predicted"] = (
        bands["Mean_Predicted"] * 100
    ).round(2)

    bands["Actual_Frequency"] = (
        bands["Actual_Frequency"] * 100
    ).round(2)

    bands["Calibration_Error"] = (
        bands["Actual_Frequency"]
        - bands["Mean_Predicted"]
    ).round(2)

    # ------------------------------------------
    # MULTICLASS BRIER SCORE
    # ------------------------------------------

    actual_home = (
        data["Actual_Result"] == "Home"
    ).astype(float)

    actual_draw = (
        data["Actual_Result"] == "Draw"
    ).astype(float)

    actual_away = (
        data["Actual_Result"] == "Away"
    ).astype(float)

    brier = (
        (data["home_win"] - actual_home) ** 2
        + (data["draw"] - actual_draw) ** 2
        + (data["away_win"] - actual_away) ** 2
    ).mean()

    predicted_result = data[
        ["home_win", "draw", "away_win"]
    ].idxmax(axis=1).map({
        "home_win": "Home",
        "draw": "Draw",
        "away_win": "Away",
    })

    accuracy = (
        predicted_result == data["Actual_Result"]
    ).mean() * 100

    summary = {
        "Matches evaluated": int(len(data)),
        "1X2 accuracy": round(float(accuracy), 2),
        "1X2 Brier score": round(float(brier), 4),
    }

    # ------------------------------------------
    # RELIABILITY TABLE
    # ------------------------------------------

    reliability = bands[
        bands["Predictions"] > 0
    ].copy()

    return {
        "summary": summary,
        "bands": bands,
        "reliability": reliability,
    }


def calculate_league_calibration(results):

    data = prepare_calibration_data(results)

    if data.empty:
        return pd.DataFrame()

    if "League" not in data.columns:
        return pd.DataFrame()

    league_rows = []

    for league, group in data.groupby("League"):

        metrics = calculate_calibration(group)

        summary = metrics["summary"].copy()

        summary["League"] = league

        league_rows.append(summary)

    return pd.DataFrame(league_rows)
    
