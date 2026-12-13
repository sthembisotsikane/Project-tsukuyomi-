
"""Multi-league data loading for Project Tsukuyomi V1.9."""
from __future__ import annotations

import pandas as pd

BASE_URL = (
    "https://raw.githubusercontent.com/"
    "oladeeayo/open-matchday/master/data"
)

SEASON = "2627"

LEAGUES = {
    "English Premier League": "ENG_1_premier-league",
    "English Championship": "ENG_2_championship",
    "Bundesliga": "GER_1_bundesliga",
    "Bundesliga 2": "GER_2_2-bundesliga",
    "Serie A": "ITA_1_serie-a",
    "La Liga": "ESP_1_la-liga",
    "French Ligue 1": "FRA_1_ligue-1",
    "Belgian Pro League": "BEL_1_pro-league",
    "Turkish Super Lig": "TUR_1_super-lig",
    "Primeira Liga": "POR_1_primeira-liga",
    "Eredivisie": "NED_1_eredivisie",
    "Saudi Pro League": "SAU_1_pro-league",
}

ALIASES = {
    "Spurs": "Tottenham",
    "Man Utd": "Man United",
}

CANONICAL = ["Date", "HomeTeam", "AwayTeam", "FTHG", "FTAG"]


def normalize_csv(df: pd.DataFrame) -> pd.DataFrame:
    """Convert supported result formats into V1.9 columns."""

    rename = {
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

    out = df.rename(columns=rename).copy()

    missing = [c for c in CANONICAL if c not in out.columns]

    if missing:
        raise ValueError(
            f"Missing required columns: {', '.join(missing)}"
        )

    out = out[CANONICAL].copy()

    out["Date"] = pd.to_datetime(
        out["Date"], errors="coerce", dayfirst=False
    )

    out["HomeTeam"] = (
        out["HomeTeam"].astype("string").str.strip().replace(ALIASES)
    )

    out["AwayTeam"] = (
        out["AwayTeam"].astype("string").str.strip().replace(ALIASES)
    )

    out["FTHG"] = pd.to_numeric(out["FTHG"], errors="coerce")
    out["FTAG"] = pd.to_numeric(out["FTAG"], errors="coerce")

    out = out.dropna(subset=CANONICAL)

    out = out[
        (out["HomeTeam"] != "")
        & (out["AwayTeam"] != "")
        & (out["FTHG"] >= 0)
        & (out["FTAG"] >= 0)
    ]

    out["FTHG"] = out["FTHG"].astype(int)
    out["FTAG"] = out["FTAG"].astype(int)

    return (
        out.drop_duplicates(
            ["Date", "HomeTeam", "AwayTeam"], keep="last"
        )
        .sort_values(["Date", "HomeTeam", "AwayTeam"])
        .reset_index(drop=True)
    )


def fetch_current_data(league: str) -> pd.DataFrame:
    """Fetch current-season completed results for a selected league."""

    if league not in LEAGUES:
        raise ValueError(f"Unknown league: {league}")

    folder = LEAGUES[league]

    if folder is None:
        raise ValueError(
            f"Automatic data source has not been verified for {league}. "
            "Please upload its results CSV manually."
        )

    url = f"{BASE_URL}/{folder}/results_{SEASON}.csv"

    try:
        raw = pd.read_csv(url)
    except Exception as exc:
        raise RuntimeError(
            f"Could not download {league} results: {exc}"
        ) from exc

    current = normalize_csv(raw)

    if current.empty:
        raise ValueError(
            f"No valid completed results were found for {league}."
        )

    return current


def fetch_automatic_data(league: str):
    """
    Return previous and current season datasets.

    Previous-season data remains manual until a reliable,
    verified historical source is configured.
    """

    current = fetch_current_data(league)

    previous = None

    return previous, current


def merge_uploaded(
    base: pd.DataFrame,
    uploaded: pd.DataFrame | None
) -> pd.DataFrame:
    """Uploaded results take precedence over duplicate fixtures."""

    if uploaded is None or uploaded.empty:
        return base.copy()

    combined = pd.concat(
        [base, normalize_csv(uploaded)],
        ignore_index=True
    )

    return (
        combined.drop_duplicates(
            ["Date", "HomeTeam", "AwayTeam"], keep="last"
        )
        .sort_values(["Date", "HomeTeam", "AwayTeam"])
        .reset_index(drop=True)
    )
