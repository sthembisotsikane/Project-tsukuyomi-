
"""Multi-league data loading for Project Tsukuyomi V1.9."""

from __future__ import annotations

from pathlib import Path

import pandas as pd


SEASON = "2627"
PREVIOUS_SEASON = "2526"

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
HISTORY_DIR = DATA_DIR / "history"
CURRENT_DIR = DATA_DIR / "current"
NAMES_FILE = DATA_DIR / "names.csv"


# Destination league -> previous league used for promotion history.
PROMOTION_FEEDERS = {
    "Premier League": "Championship",
    "Bundesliga": "Bundesliga 2",
}


def load_league_names():
    """Load league names and flags from names.csv."""

    if not NAMES_FILE.exists():
        raise FileNotFoundError("data/names.csv not found.")

    df = pd.read_csv(NAMES_FILE)

    required = ["league_code", "league_name", "flag"]

    if not all(col in df.columns for col in required):
        raise ValueError("names.csv has incorrect columns.")

    if df["league_code"].duplicated().any():
        raise ValueError("Duplicate league codes in names.csv.")

    if df["league_name"].duplicated().any():
        raise ValueError("Duplicate league names in names.csv.")

    return df


LEAGUE_TABLE = load_league_names()

LEAGUES = dict(zip(
    LEAGUE_TABLE["league_name"],
    LEAGUE_TABLE["league_code"],
))

LEAGUE_FLAGS = dict(zip(
    LEAGUE_TABLE["league_name"],
    LEAGUE_TABLE["flag"],
))


ALIASES = {
    "Spurs": "Tottenham",
    "Man Utd": "Man United",
}


CANONICAL = [
    "Date",
    "HomeTeam",
    "AwayTeam",
    "FTHG",
    "FTAG",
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
        out["Date"],
        errors="coerce",
        dayfirst=True,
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
            ["Date", "HomeTeam", "AwayTeam"],
            keep="last",
        )
        .sort_values(["Date", "HomeTeam", "AwayTeam"])
        .reset_index(drop=True)
    )


def find_league_file(
    league: str,
    season: str,
    folder: Path,
) -> Path | None:
    """Find a league CSV using its code and season."""

    if league not in LEAGUES:
        raise ValueError(f"Unknown league: {league}")

    code = LEAGUES[league]

    matches = list(
        folder.glob(f"{code}*_{season}.csv")
    )

    if len(matches) > 1:
        raise ValueError(
            f"Multiple {season} files found for {league}."
        )

    if not matches:
        return None

    return matches[0]


def read_league_file(
    league: str,
    season: str,
    folder: Path,
) -> pd.DataFrame | None:
    """Read and normalize a league CSV."""

    path = find_league_file(league, season, folder)

    if path is None:
        return None

    try:
        df = normalize_csv(pd.read_csv(path))
    except Exception as exc:
        raise RuntimeError(
            f"Data error for {league}: {exc}"
        ) from exc

    if df.empty:
        raise ValueError(
            f"No valid results found in {path.name}."
        )

    return df


def load_previous_data(league: str) -> pd.DataFrame | None:
    """Load previous-season results."""

    return read_league_file(
        league,
        PREVIOUS_SEASON,
        HISTORY_DIR,
    )


def fetch_current_data(league: str) -> pd.DataFrame:
    """Load current-season results."""

    current = read_league_file(
        league,
        SEASON,
        CURRENT_DIR,
    )

    if current is None:
        raise FileNotFoundError(
            f"Current-season file missing for {league}."
        )

    return current


def fetch_automatic_data(league: str):
    """Return historical and current-season datasets."""

    previous = load_previous_data(league)
    current = fetch_current_data(league)

    return previous, current


def fetch_feeder_data(league: str) -> pd.DataFrame | None:
    """Load the previous-season history of a promotion feeder."""

    feeder_league = PROMOTION_FEEDERS.get(league)

    if feeder_league is None:
        return None

    return load_previous_data(feeder_league)


def merge_uploaded(
    base: pd.DataFrame,
    uploaded: pd.DataFrame | None,
) -> pd.DataFrame:
    """Merge uploaded corrections with existing results."""

    if uploaded is None or uploaded.empty:
        return base.copy()

    combined = pd.concat(
        [base, normalize_csv(uploaded)],
        ignore_index=True,
    )

    return (
        combined.drop_duplicates(
            ["Date", "HomeTeam", "AwayTeam"],
            keep="last",
        )
        .sort_values(["Date", "HomeTeam", "AwayTeam"])
        .reset_index(drop=True)
)
    
