
"""Project Tsukuyomi - Backtesting and Diagnostics."""

from __future__ import annotations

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

    missing = [
        col for col in REQUIRED_COLUMNS
        if col not in df.columns
    ]

    if missing:
        raise ValueError(
            f"{label} data is missing: {', '.join(missing)}"
        )

    data = df[REQUIRED_COLUMNS].copy()

    data["Date"] = pd.to_datetime(
        data["Date"],
        errors="coerce"
    )

    data["FTHG"] = pd.to_numeric(
        data["FTHG"],
        errors="coerce"
    )

    data["FTAG"] = pd.to_numeric(
        data["FTAG"],
        errors="coerce"
    )

    data = data.dropna(subset=REQUIRED_COLUMNS)

    data = data[
        (data["FTHG"] >= 0) &
        (data["FTAG"] >= 0)
    ]

    data["FTHG"] = data["FTHG"].astype(int)
    data["FTAG"] = data["FTAG"].astype(int)

    data = data.drop_duplicates(
        ["Date", "HomeTeam", "AwayTeam"],
        keep="last"
    )

    return data.sort_values("Date").reset_index(drop=True)


def run_backtest(previous, current):

    previous = prepare_data(previous, "Previous-season")
    current = prepare_data(current, "Current-season")

    if previous.empty:
        raise ValueError("Previous-season data is empty.")

    if current.empty:
        raise ValueError("Current-season data is empty.")

    predictions = []
    skipped = []

    match_dates = sorted(
        current["Date"].drop_duplicates()
    )

    for match_date in match_dates:

        past_matches = current[
            current["Date"] < match_date
        ]

        matchday = current[
            current["Date"] == match_date
        ]

        engine = TsukuyomiV19(
            previous=previous,
            current=past_matches
        )

        for _, match in matchday.iterrows():

            try:

                result = engine.predict(
                    str(match["HomeTeam"]),
                    str(match["AwayTeam"])
                )

                actual_home = int(match["FTHG"])
                actual_away = int(match["FTAG"])

                if actual_home > actual_away:
                    actual_result = "Home win"
                elif actual_home == actual_away:
                    actual_result = "Draw"
                else:
                    actual_result = "Away win"

                result.update({
                    "Date": match_date,
                    "Actual_Home": actual_home,
                    "Actual_Away": actual_away,
                    "Actual_Result": actual_result,
                    "Actual_Over25": (
                        actual_home + actual_away > 2
                    ),
                    "Actual_Under35": (
                        actual_home + actual_away < 4
                    ),
                    "Actual_BTTS": (
                        actual_home > 0 and actual_away > 0
                    ),
                })

                predictions.append(result)

            except ValueError as error:

                skipped.append({
                    "Date": match_date,
                    "HomeTeam": match["HomeTeam"],
                    "AwayTeam": match["AwayTeam"],
                    "Reason": str(error),
                })

    results = pd.DataFrame(predictions)

    # Keep skipped fixture information attached
    # to this backtest result.
    results.attrs["skipped_fixtures"] = skipped

    return results


def evaluate_backtest(results):

    if results.empty:
        raise ValueError(
            "No valid predictions were generated."
        )

    results = results.copy()

    actual_home = (
        results["Actual_Result"] == "Home win"
    ).astype(float)

    actual_draw = (
        results["Actual_Result"] == "Draw"
    ).astype(float)

    actual_away = (
        results["Actual_Result"] == "Away win"
    ).astype(float)

    results["Correct_1X2"] = (
        results["Most_likely_1X2"]
        == results["Actual_Result"]
    )

    accuracy = results["Correct_1X2"].mean()

    brier_1x2 = (
        (results["P_Home"] - actual_home) ** 2
        +
        (results["P_Draw"] - actual_draw) ** 2
        +
        (results["P_Away"] - actual_away) ** 2
    ).mean()

    brier_over25 = (
        results["P_Over25"]
        - results["Actual_Over25"].astype(float)
    ).pow(2).mean()

    brier_under35 = (
        results["P_Under35"]
        - results["Actual_Under35"].astype(float)
    ).pow(2).mean()

    brier_btts = (
        results["P_BTTS"]
        - results["Actual_BTTS"].astype(float)
    ).pow(2).mean()

    return {
        "Matches tested": len(results),
        "1X2 accuracy (%)": round(accuracy * 100, 2),
        "1X2 Brier score": round(brier_1x2, 4),
        "Over 2.5 Brier score": round(brier_over25, 4),
        "Under 3.5 Brier score": round(brier_under35, 4),
        "BTTS Brier score": round(brier_btts, 4),
    }


def generate_diagnostics(results):

    if results.empty:
        raise ValueError(
            "No predictions available for diagnostics."
        )

    data = results.copy()

    data["Correct_1X2"] = (
        data["Most_likely_1X2"]
        == data["Actual_Result"]
    )

    # ----------------------------------------------
    # RESULT CATEGORY PERFORMANCE
    # ----------------------------------------------

    outcome_rows = []

    for outcome in ["Home win", "Draw", "Away win"]:

        subset = data[
            data["Most_likely_1X2"] == outcome
        ]

        outcome_rows.append({
            "Predicted outcome": outcome,
            "Predictions": len(subset),
            "Correct": int(subset["Correct_1X2"].sum()),
            "Accuracy (%)": (
                round(subset["Correct_1X2"].mean() * 100, 2)
                if len(subset) else 0
            ),
        })

    outcome_performance = pd.DataFrame(outcome_rows)

    # ----------------------------------------------
    # CONFIDENCE LEVEL PERFORMANCE
    # ----------------------------------------------

    data["Confidence"] = data[
        ["P_Home", "P_Draw", "P_Away"]
    ].max(axis=1) * 100

    def confidence_group(value):

        if value < 40:
            return "Below 40%"

        elif value < 50:
            return "40% - 49.9%"

        elif value < 60:
            return "50% - 59.9%"

        elif value < 70:
            return "60% - 69.9%"

        return "70% and above"

    data["Confidence group"] = data[
        "Confidence"
    ].apply(confidence_group)

    confidence_performance = (
        data.groupby("Confidence group", sort=False)
        .agg(
            Predictions=("Correct_1X2", "size"),
            Correct=("Correct_1X2", "sum"),
            Accuracy=("Correct_1X2", "mean"),
        )
        .reset_index()
    )

    confidence_performance["Accuracy (%)"] = (
        confidence_performance["Accuracy"] * 100
    ).round(2)

    confidence_performance = confidence_performance.drop(
        columns=["Accuracy"]
    )

    # ----------------------------------------------
    # TEAM PERFORMANCE
    # ----------------------------------------------

    team_rows = []

    all_teams = sorted(
        set(data["HomeTeam"])
        | set(data["AwayTeam"])
    )

    for team in all_teams:

        home_games = data[
            data["HomeTeam"] == team
        ]

        away_games = data[
            data["AwayTeam"] == team
        ]

        appearances = pd.concat(
            [home_games, away_games]
        )

        team_rows.append({
            "Team": team,
            "Matches": len(appearances),
            "Correct predictions": int(
                appearances["Correct_1X2"].sum()
            ),
            "Accuracy (%)": round(
                appearances["Correct_1X2"].mean() * 100,
                2
            ),
        })

    team_performance = pd.DataFrame(team_rows)

    team_performance = team_performance.sort_values(
        ["Accuracy (%)", "Matches"],
        ascending=[False, False]
    ).reset_index(drop=True)

    # ----------------------------------------------
    # INCORRECT PREDICTIONS
    # ----------------------------------------------

    incorrect_predictions = data[
        ~data["Correct_1X2"]
    ].copy()

    incorrect_predictions["Confidence"] = (
        incorrect_predictions["Confidence"].round(2)
    )

    incorrect_predictions = incorrect_predictions[
        [
            "Date",
            "HomeTeam",
            "AwayTeam",
            "Most_likely_1X2",
            "Actual_Result",
            "Confidence",
        ]
    ]

    # ----------------------------------------------
    # SKIPPED FIXTURES
    # ----------------------------------------------

    skipped = pd.DataFrame(
        results.attrs.get("skipped_fixtures", [])
    )

    if skipped.empty:
        skipped = pd.DataFrame(
            columns=[
                "Date",
                "HomeTeam",
                "AwayTeam",
                "Reason",
            ]
        )

    return {
        "Outcome performance": outcome_performance,
        "Confidence performance": confidence_performance,
        "Team performance": team_performance,
        "Incorrect predictions": incorrect_predictions,
        "Skipped fixtures": skipped,
    }
    
