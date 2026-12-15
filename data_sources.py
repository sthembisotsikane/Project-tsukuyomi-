
"""Multi-league data loading for Project Tsukuyomi V1.9."""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st


BASE_URL = (
    "https://raw.githubusercontent.com/"
    "oladeeayo/open-matchday/master/data"
)

SEASON = "2627"
PREVIOUS_SEASON = "2526"

ROOT = Path(__file__).resolve().parent
HISTORY_DIR = ROOT / "data" / "history"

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

CANONICAL = [
    "Date", "HomeTeam", "AwayTeam", "FTHG", "FTAG"
]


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

    for col in ["HomeTeam", "AwayTeam"]:
        out[col] = (
            out[col]
            .astype("string")
            .str.strip()
            .replace(ALIASES)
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


@st.cache_data(ttl=21600, show_spinner=False)
def _download_current(url: str) -> pd.DataFrame:
    """Cache current-season downloads for six hours."""

    return pd.read_csv(url)


def fetch_current_data(league: str) -> pd.DataFrame:
    """Fetch completed current-season results."""

    if league not in LEAGUES:
        raise ValueError(f"Unknown league: {league}")

    folder = LEAGUES[league]

    url = (
        f"{BASE_URL}/{folder}/"
        f"results_{SEASON}.csv"
    )

    try:
        raw = _download_current(url)
        current = normalize_csv(raw)

    except Exception as exc:
        raise RuntimeError(
            f"Could not download {league} results: {exc}"
        ) from exc

    if current.empty:
        raise ValueError(
            f"No valid completed results found for {league}."
        )

    return current


if not path.exists():
    available = (
        sorted(p.name for p in HISTORY_DIR.glob("*.csv"))
        if HISTORY_DIR.exists()
        else "History folder not found"
    )

    raise FileNotFoundError(
        f"Expected file: {path} | "
        f"Files found: {available}"
    )
    """
    Load permanently stored historical results.

    Expected location:
    data/history/LEAGUE_CODE_2526.csv
    """

    if league not in LEAGUES:
        raise ValueError(f"Unknown league: {league}")

    folder = LEAGUES[league]

    path = (
        HISTORY_DIR
        / f"{folder}_{PREVIOUS_SEASON}.csv"
    )

    if not path.exists():
    available = (
        sorted(p.name for p in HISTORY_DIR.glob("*.csv"))
        if HISTORY_DIR.exists()
        else "History folder not found"
    )

    raise FileNotFoundError(
        f"Expected file: {path} | "
        f"Files found: {available}"
    )

    try:
        previous = normalize_csv(pd.read_csv(path))

    except Exception as exc:
        raise RuntimeError(
            f"Historical data error for {league}: {exc}"
        ) from exc

    if previous.empty:
        raise ValueError(
            f"Historical data for {league} is empty."
        )

    return previous


def fetch_automatic_data(league: str):
    """
    Return historical and current-season datasets.
    Historical data is loaded from permanent local storage.
    """

    previous = load_previous_data(league)
    current = fetch_current_data(league)

    return previous, current


def merge_uploaded(
    base: pd.DataFrame,
    uploaded: pd.DataFrame | None,
) -> pd.DataFrame:
    """Uploaded corrections take precedence over duplicates."""

    if uploaded is None or uploaded.empty:
        return base.copy()

    combined = pd.concat(
        [base, normalize_csv(uploaded)],
        ignore_index=True,
    )

    return (
        combined.drop_duplicates(
            ["Date", "HomeTeam", "AwayTeam"], keep="last"
        )
        .sort_values(["Date", "HomeTeam", "AwayTeam"])
        .reset_index(drop=True)
    )
    
