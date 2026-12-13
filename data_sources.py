"""Data loading and normalization for the Tsukuyomi app."""
from __future__ import annotations

import pandas as pd

PREVIOUS_SEASON_URL = (
    "https://datahub.io/football/english-premier-league/_r/-/season-2526.csv"
)
CURRENT_SEASON_URL = (
    "https://raw.githubusercontent.com/"
    "oladeeayo/open-matchday/master/data/"
    "ENG_1_premier-league/results_2627.csv"
)

ALIASES = {
    "Spurs": "Tottenham",
    "Man Utd": "Man United",
}

CANONICAL = ["Date", "HomeTeam", "AwayTeam", "FTHG", "FTAG"]


def normalize_csv(df: pd.DataFrame) -> pd.DataFrame:
    """Accepts the two column conventions used in the V1.9 notebook."""
    rename = {
        "date": "Date", "home": "HomeTeam", "away": "AwayTeam",
        "ft_home": "FTHG", "ft_away": "FTAG",
        "Home": "HomeTeam", "Away": "AwayTeam",
        "HG": "FTHG", "AG": "FTAG",
    }
    out = df.rename(columns=rename).copy()
    missing = [c for c in CANONICAL if c not in out.columns]
    if missing:
        raise ValueError(
            "CSV must contain Date, HomeTeam, AwayTeam, FTHG, FTAG "
            "(or the V1.9 source's lowercase date/home/away/ft_home/ft_away columns). "
            f"Missing: {', '.join(missing)}"
        )
    out = out[CANONICAL].copy()
    out["Date"] = pd.to_datetime(out["Date"], errors="coerce", dayfirst=False)
    out["HomeTeam"] = out["HomeTeam"].astype("string").str.strip().replace(ALIASES)
    out["AwayTeam"] = out["AwayTeam"].astype("string").str.strip().replace(ALIASES)
    out["FTHG"] = pd.to_numeric(out["FTHG"], errors="coerce")
    out["FTAG"] = pd.to_numeric(out["FTAG"], errors="coerce")
    out = out.dropna(subset=CANONICAL)
    out = out[(out["FTHG"] >= 0) & (out["FTAG"] >= 0)]
    out["FTHG"] = out["FTHG"].astype(int)
    out["FTAG"] = out["FTAG"].astype(int)
    return out.drop_duplicates(["Date", "HomeTeam", "AwayTeam"], keep="last").sort_values(
        ["Date", "HomeTeam", "AwayTeam"]
    ).reset_index(drop=True)


def fetch_automatic_data():
    """Fetches the exact EPL data sources referenced by the uploaded V1.9 notebook."""
    previous_raw = pd.read_csv(PREVIOUS_SEASON_URL)
    current_raw = pd.read_csv(CURRENT_SEASON_URL)
    previous = normalize_csv(previous_raw)
    current = normalize_csv(current_raw)
    return previous, current


def merge_uploaded(base: pd.DataFrame, uploaded: pd.DataFrame | None) -> pd.DataFrame:
    """Uploaded rows take precedence for duplicate fixtures, enabling corrections."""
    if uploaded is None or uploaded.empty:
        return base.copy()
    combined = pd.concat([base, normalize_csv(uploaded)], ignore_index=True)
    return combined.drop_duplicates(["Date", "HomeTeam", "AwayTeam"], keep="last").sort_values(
        ["Date", "HomeTeam", "AwayTeam"]
    ).reset_index(drop=True)
