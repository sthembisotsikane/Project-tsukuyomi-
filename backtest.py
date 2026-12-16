
"""Project Tsukuyomi - Historical Backtesting Laboratory.

Tests V1.9 chronologically:
- Uses previous-season data as the fixed baseline.
- Uses only earlier current-season results for each matchday.
- Predicts all matches on a date before adding that date's results.
- Evaluates 1X2 accuracy and Brier score.
"""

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

    previous = prepare_data(
        previous,
        "Previous-season"
    )

    current = prepare_data(
        current,
        "Current-season"
    )

    if previous.empty:
        raise ValueError(
            "Previous-season data contains no valid matches."
        )

    if current.empty:
        raise ValueError(
            "Current-season data contains no valid matches."
        )

    predictions = []

    match_dates = sorted(
        current["Date"].drop_duplicates()
    )

    for match_date in match_dates:

        # Only matches completed before this matchday
        past_matches = current[
            current["Date"] < match_date
        ]

        # All matches on the same date are predicted
        # before any results from that date are used.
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

            except ValueError:
                # Skip fixtures where the engine cannot
                # calculate a prediction.
                continue

    return pd.DataFrame(predictions)


def evaluate_backtest(results):

    if results.empty:
        raise ValueError(
            "No valid predictions were generated."
        )

    results = results.copy()

    actual_home_win = (
        results["Actual_Result"] == "Home win"
    ).astype(float)

    actual_draw = (
        results["Actual_Result"] == "Draw"
    ).astype(float)

    actual_away_win = (
        results["Actual_Result"] == "Away win"
    ).astype(float)

    # 1X2 accuracy
    results["Correct_1X2"] = (
        results["Most_likely_1X2"]
        == results["Actual_Result"]
    )

    accuracy = results["Correct_1X2"].mean()

    # 1X2 Brier score
    brier_1x2 = (

        (results["P_Home"] - actual_home_win) ** 2

        +

        (results["P_Draw"] - actual_draw) ** 2

        +

        (results["P_Away"] - actual_away_win) ** 2

    ).mean()

    # Over 2.5 Brier score
    actual_over25 = (
        results["Actual_Over25"]
    ).astype(float)

    brier_over25 = (
        results["P_Over25"] - actual_over25
    ).pow(2).mean()

    # Under 3.5 Brier score
    actual_under35 = (
        results["Actual_Under35"]
    ).astype(float)

    brier_under35 = (
        results["P_Under35"] - actual_under35
    ).pow(2).mean()

    # BTTS Brier score
    actual_btts = (
        results["Actual_BTTS"]
    ).astype(float)

    brier_btts = (
        results["P_BTTS"] - actual_btts
    ).pow(2).mean()

    return {

        "Matches tested": len(results),

        "1X2 accuracy (%)": round(
            accuracy * 100, 2
        ),

        "1X2 Brier score": round(
            brier_1x2, 4
        ),

        "Over 2.5 Brier score": round(
            brier_over25, 4
        ),

        "Under 3.5 Brier score": round(
            brier_under35, 4
        ),

        "BTTS Brier score": round(
            brier_btts, 4
        ),

    }
    
