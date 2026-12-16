
from __future__ import annotations

import pandas as pd

from tsukuyomi_engine import TsukuyomiV19


def run_backtest(previous, current):

    previous = previous.copy()
    current = current.copy()

    previous["Date"] = pd.to_datetime(previous["Date"])
    current["Date"] = pd.to_datetime(current["Date"])

    current = current.sort_values("Date").reset_index(drop=True)

    predictions = []

    for match_date in current["Date"].drop_duplicates():

        # Only results available before this matchday
        past_matches = current[
            current["Date"] < match_date
        ]

        matchday = current[
            current["Date"] == match_date
        ]

        historical = pd.concat(
            [previous, past_matches],
            ignore_index=True
        )

        engine = TsukuyomiV19(
            previous=historical,
            current=pd.DataFrame(
                columns=historical.columns
            )
        )

        for _, match in matchday.iterrows():

            try:
                result = engine.predict(
                    match["HomeTeam"],
                    match["AwayTeam"]
                )

                result["Date"] = match_date
                result["Actual_Home"] = match["FTHG"]
                result["Actual_Away"] = match["FTAG"]

                result["Actual_Result"] = (
                    "Home win"
                    if match["FTHG"] > match["FTAG"]
                    else "Draw"
                    if match["FTHG"] == match["FTAG"]
                    else "Away win"
                )

                predictions.append(result)

            except ValueError:
                continue

    return pd.DataFrame(predictions)


def evaluate_backtest(results):

    if results.empty:
        raise ValueError("No valid predictions were generated.")

    results = results.copy()

    results["Correct_1X2"] = (
        results["Most_likely_1X2"]
        == results["Actual_Result"]
    )

    accuracy = results["Correct_1X2"].mean()

    brier_1x2 = (
        (results["P_Home"] -
         (results["Actual_Result"] == "Home win")) ** 2
        +
        (results["P_Draw"] -
         (results["Actual_Result"] == "Draw")) ** 2
        +
        (results["P_Away"] -
         (results["Actual_Result"] == "Away win")) ** 2
    ).mean()

    return {
        "Matches tested": len(results),
        "1X2 accuracy": round(accuracy * 100, 2),
        "1X2 Brier score": round(brier_1x2, 4),
              }
  
