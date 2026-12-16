
"""Project Tsukuyomi - Backtesting and Diagnostics."""

from __future__ import annotations

import numpy as np
import pandas as pd

from tsukuyomi_engine import TsukuyomiV19


REQUIRED_COLUMNS = [
    "Date",
    "HomeTeam",
    "AwayTeam",
    "FTHG",
    "FTAG",
]


def prepare_data(df, label):

    if df is None or df.empty:
        raise ValueError(f"{label} data is empty.")

    data = df.copy()

    missing = [
        column for column in REQUIRED_COLUMNS
        if column not in data.columns
    ]

    if missing:
        raise ValueError(
            f"{label} is missing columns: {', '.join(missing)}"
        )

    data["Date"] = pd.to_datetime(data["Date"], errors="coerce")
    data["FTHG"] = pd.to_numeric(data["FTHG"], errors="coerce")
    data["FTAG"] = pd.to_numeric(data["FTAG"], errors="coerce")

    data = data.dropna(subset=REQUIRED_COLUMNS)

    data["HomeTeam"] = data["HomeTeam"].astype(str).str.strip()
    data["AwayTeam"] = data["AwayTeam"].astype(str).str.strip()

    data = data[
        (data["HomeTeam"] != "")
        & (data["AwayTeam"] != "")
        & (data["FTHG"] >= 0)
        & (data["FTAG"] >= 0)
    ]

    data = data.drop_duplicates(
        subset=["Date", "HomeTeam", "AwayTeam"]
    )

    return data.sort_values("Date").reset_index(drop=True)


def get_actual_result(home_goals, away_goals):

    if home_goals > away_goals:
        return "Home"

    if home_goals < away_goals:
        return "Away"

    return "Draw"


def run_backtest(previous, current, promoted_previous=None):

    previous = prepare_data(previous, "Previous season")
    current = prepare_data(current, "Current season")

    if promoted_previous is None:
        promoted_previous = pd.DataFrame(columns=REQUIRED_COLUMNS)
    else:
        promoted_previous = prepare_data(
            promoted_previous,
            "Promotion feeder history",
        )

    results = []
    skipped_fixtures = []

    match_dates = sorted(current["Date"].unique())

    for match_date in match_dates:

        # Only matches completed before this matchday are available.
        # This prevents future-result leakage.
        past_matches = current[
            current["Date"] < match_date
        ].copy()

        matchday = current[
            current["Date"] == match_date
        ].copy()

        # Include teams appearing on this matchday so promoted clubs
        # can receive feeder-league starting information before
        # playing their first destination-league fixture.
        matchday_teams = (
            set(matchday["HomeTeam"])
            | set(matchday["AwayTeam"])
        )

        try:
            engine = TsukuyomiV19(
                previous=previous,
                current=past_matches,
                promoted_previous=promoted_previous,
                promoted_teams=list(matchday_teams),
            )

        except Exception as error:

            for _, match in matchday.iterrows():
                skipped_fixtures.append({
                    "Date": match["Date"],
                    "HomeTeam": match["HomeTeam"],
                    "AwayTeam": match["AwayTeam"],
                    "Reason": str(error),
                })

            continue

        for _, match in matchday.iterrows():

            home_team = match["HomeTeam"]
            away_team = match["AwayTeam"]

            try:

                prediction = engine.predict(
                    home_team,
                    away_team,
                )

                prediction["Date"] = match["Date"]

                prediction["Actual_Home"] = int(match["FTHG"])
                prediction["Actual_Away"] = int(match["FTAG"])

                prediction["Actual_Result"] = get_actual_result(
                    match["FTHG"],
                    match["FTAG"],
                )

                results.append(prediction)

            except ValueError as error:

                skipped_fixtures.append({
                    "Date": match["Date"],
                    "HomeTeam": home_team,
                    "AwayTeam": away_team,
                    "Reason": str(error),
                })

    results_df = pd.DataFrame(results)

    if not results_df.empty:

        results_df = results_df.sort_values(
            "Date"
        ).reset_index(drop=True)

    results_df.attrs["skipped_fixtures"] = skipped_fixtures

    return results_df


def evaluate_backtest(results):

    if results is None or results.empty:

        return {
            "Matches tested": 0,
            "1X2 accuracy": 0.0,
            "1X2 Brier score": 0.0,
            "Over 2.5 Brier score": 0.0,
            "Under 3.5 Brier score": 0.0,
            "BTTS Brier score": 0.0,
        }

    data = results.copy()

    required = [
        "home_win",
        "draw",
        "away_win",
        "over_2_5",
        "under_3_5",
        "btts_yes",
        "Actual_Home",
        "Actual_Away",
        "Actual_Result",
    ]

    missing = [
        column for column in required
        if column not in data.columns
    ]

    if missing:
        raise ValueError(
            f"Backtest results are missing: {', '.join(missing)}"
        )

    data["Predicted_Result"] = data[
        ["home_win", "draw", "away_win"]
    ].idxmax(axis=1).map({
        "home_win": "Home",
        "draw": "Draw",
        "away_win": "Away",
    })

    data["Correct_1X2"] = (
        data["Predicted_Result"] == data["Actual_Result"]
    )

    actual_home = (
        data["Actual_Result"] == "Home"
    ).astype(float)

    actual_draw = (
        data["Actual_Result"] == "Draw"
    ).astype(float)

    actual_away = (
        data["Actual_Result"] == "Away"
    ).astype(float)

    brier_1x2 = (
        (data["home_win"] - actual_home) ** 2
        + (data["draw"] - actual_draw) ** 2
        + (data["away_win"] - actual_away) ** 2
    ).mean()

    actual_over_25 = (
        data["Actual_Home"] + data["Actual_Away"] > 2.5
    ).astype(float)

    actual_under_35 = (
        data["Actual_Home"] + data["Actual_Away"] < 3.5
    ).astype(float)

    actual_btts = (
        (data["Actual_Home"] > 0)
        & (data["Actual_Away"] > 0)
    ).astype(float)

    brier_over_25 = (
        (data["over_2_5"] - actual_over_25) ** 2
    ).mean()

    brier_under_35 = (
        (data["under_3_5"] - actual_under_35) ** 2
    ).mean()

    brier_btts = (
        (data["btts_yes"] - actual_btts) ** 2
    ).mean()

    return {
        "Matches tested": int(len(data)),
        "1X2 accuracy": round(
            float(data["Correct_1X2"].mean() * 100), 2
        ),
        "1X2 Brier score": round(float(brier_1x2), 4),
        "Over 2.5 Brier score": round(float(brier_over_25), 4),
        "Under 3.5 Brier score": round(float(brier_under_35), 4),
        "BTTS Brier score": round(float(brier_btts), 4),
    }


def generate_diagnostics(results):

    if results is None or results.empty:

        return {
            "outcomes": pd.DataFrame(),
            "confidence": pd.DataFrame(),
            "team_performance": pd.DataFrame(),
            "incorrect_predictions": pd.DataFrame(),
            "skipped_fixtures": pd.DataFrame(),
        }

    data = results.copy()

    data["Predicted_Result"] = data[
        ["home_win", "draw", "away_win"]
    ].idxmax(axis=1).map({
        "home_win": "Home",
        "draw": "Draw",
        "away_win": "Away",
    })

    data["Correct_1X2"] = (
        data["Predicted_Result"] == data["Actual_Result"]
    )

    # Outcome performance
    outcomes = data.groupby(
        "Predicted_Result"
    ).agg(
        Predictions=("Correct_1X2", "count"),
        Correct=("Correct_1X2", "sum"),
        Accuracy=("Correct_1X2", "mean"),
    ).reset_index()

    outcomes["Accuracy"] = (
        outcomes["Accuracy"] * 100
    ).round(2)

    # Confidence performance
    data["Confidence"] = data[
        ["home_win", "draw", "away_win"]
    ].max(axis=1)

    bins = [0, 0.40, 0.50, 0.60, 0.70, 1.01]

    labels = [
        "0-40%",
        "40-50%",
        "50-60%",
        "60-70%",
        "70-100%",
    ]

    data["Confidence_Band"] = pd.cut(
        data["Confidence"],
        bins=bins,
        labels=labels,
        include_lowest=True,
        right=False,
    )

    confidence = data.groupby(
        "Confidence_Band",
        observed=False,
    ).agg(
        Predictions=("Correct_1X2", "count"),
        Correct=("Correct_1X2", "sum"),
        Accuracy=("Correct_1X2", "mean"),
    ).reset_index()

    confidence["Accuracy"] = (
        confidence["Accuracy"] * 100
    ).round(2)

    # Team performance
    home_teams = data[[
        "HomeTeam",
        "Correct_1X2",
    ]].rename(columns={
        "HomeTeam": "Team",
    })

    away_teams = data[[
        "AwayTeam",
        "Correct_1X2",
    ]].rename(columns={
        "AwayTeam": "Team",
    })

    team_data = pd.concat(
        [home_teams, away_teams],
        ignore_index=True,
    )

    team_performance = team_data.groupby(
        "Team"
    ).agg(
        Predictions=("Correct_1X2", "count"),
        Correct=("Correct_1X2", "sum"),
        Accuracy=("Correct_1X2", "mean"),
    ).reset_index()

    team_performance["Accuracy"] = (
        team_performance["Accuracy"] * 100
    ).round(2)

    team_performance = team_performance.sort_values(
        ["Accuracy", "Predictions"],
        ascending=[False, False],
    ).reset_index(drop=True)

    # Incorrect predictions
    incorrect_predictions = data[
        ~data["Correct_1X2"]
    ].copy()

    # Fixtures skipped because team information was unavailable
    skipped_fixtures = pd.DataFrame(
        results.attrs.get("skipped_fixtures", [])
    )

    return {
        "outcomes": outcomes,
        "confidence": confidence,
        "team_performance": team_performance,
        "incorrect_predictions": incorrect_predictions,
        "skipped_fixtures": skipped_fixtures,
    }
    
