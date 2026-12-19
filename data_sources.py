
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


# --------------------------------------------------
# PROMOTION FEEDERS
# --------------------------------------------------

PROMOTION_FEEDERS = {
    "Premier League": "Championship",
    "Bundesliga": "Bundesliga 2",
}


# --------------------------------------------------
# LEAGUE NAMES AND FLAGS
# --------------------------------------------------

def load_league_names():
    """Load league names and flags from names.csv."""

    if not NAMES_FILE.exists():
        raise FileNotFoundError("data/names.csv not found.")

    df = pd.read_csv(NAMES_FILE)

    required = [
        "league_code",
        "league_name",
        "flag",
    ]

    if not all(col in df.columns for col in required):
        raise ValueError(
            "names.csv has incorrect columns."
        )

    if df["league_code"].duplicated().any():
        raise ValueError(
            "Duplicate league codes in names.csv."
        )

    if df["league_name"].duplicated().any():
        raise ValueError(
            "Duplicate league names in names.csv."
        )

    return df


LEAGUE_TABLE = load_league_names()

LEAGUES = dict(
    zip(
        LEAGUE_TABLE["league_name"],
        LEAGUE_TABLE["league_code"],
    )
)

LEAGUE_FLAGS = dict(
    zip(
        LEAGUE_TABLE["league_name"],
        LEAGUE_TABLE["flag"],
    )
)


# --------------------------------------------------
# TEAM ALIASES
# --------------------------------------------------

ALIASES = {
    "Spurs": "Tottenham",
    "Man Utd": "Man United",
}


# --------------------------------------------------
# CANONICAL DATA STRUCTURE
# --------------------------------------------------

CANONICAL = [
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
# RAW CSV LOADING
# --------------------------------------------------

def read_raw_csv(path: Path) -> pd.DataFrame:
    """
    Read a CSV without normalizing or deleting rows.

    Used by Data Intelligence to inspect original records.
    """

    if not path.exists():
        raise FileNotFoundError(
            f"Data file not found: {path.name}"
        )

    return pd.read_csv(path)


def find_league_file(
    league: str,
    season: str,
    folder: Path,
) -> Path | None:
    """Find a league CSV using its code and season."""

    if league not in LEAGUES:
        raise ValueError(
            f"Unknown league: {league}"
        )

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


def read_raw_league_file(
    league: str,
    season: str,
    folder: Path,
) -> pd.DataFrame | None:
    """Read original league CSV without normalization."""

    path = find_league_file(
        league,
        season,
        folder,
    )

    if path is None:
        return None

    try:
        return read_raw_csv(path)

    except Exception as exc:
        raise RuntimeError(
            f"Raw data error for {league}: {exc}"
        ) from exc


# --------------------------------------------------
# CSV NORMALIZATION
# --------------------------------------------------

def normalize_csv(df: pd.DataFrame) -> pd.DataFrame:
    """Convert supported result formats into V1.9 columns."""

    out = df.rename(
        columns=COLUMN_ALIASES
    ).copy()

    missing = [
        col for col in CANONICAL
        if col not in out.columns
    ]

    if missing:
        raise ValueError(
            "Missing required columns: "
            + ", ".join(missing)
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

    out["FTHG"] = pd.to_numeric(
        out["FTHG"],
        errors="coerce",
    )

    out["FTAG"] = pd.to_numeric(
        out["FTAG"],
        errors="coerce",
    )

    out = out.dropna(
        subset=CANONICAL
    )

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
            [
                "Date",
                "HomeTeam",
                "AwayTeam",
            ],
            keep="last",
        )
        .sort_values(
            [
                "Date",
                "HomeTeam",
                "AwayTeam",
            ]
        )
        .reset_index(drop=True)
    )


# --------------------------------------------------
# PREVIOUS-SEASON DATA
# --------------------------------------------------

def load_previous_data(
    league: str,
) -> pd.DataFrame | None:
    """Load normalized previous-season results."""

    raw = read_raw_league_file(
        league,
        PREVIOUS_SEASON,
        HISTORY_DIR,
    )

    if raw is None:
        return None

    return normalize_csv(raw)


def load_previous_raw_data(
    league: str,
) -> pd.DataFrame | None:
    """Load original previous-season results."""

    return read_raw_league_file(
        league,
        PREVIOUS_SEASON,
        HISTORY_DIR,
    )


# --------------------------------------------------
# CURRENT-SEASON DATA
# --------------------------------------------------

def fetch_current_data(
    league: str,
) -> pd.DataFrame:
    """Load normalized current-season results."""

    raw = read_raw_league_file(
        league,
        SEASON,
        CURRENT_DIR,
    )

    if raw is None:
        raise FileNotFoundError(
            f"Current-season file missing for {league}."
        )

    return normalize_csv(raw)


def fetch_current_raw_data(
    league: str,
) -> pd.DataFrame:
    """Load original current-season results."""

    raw = read_raw_league_file(
        league,
        SEASON,
        CURRENT_DIR,
    )

    if raw is None:
        raise FileNotFoundError(
            f"Current-season file missing for {league}."
        )

    return raw


# --------------------------------------------------
# AUTOMATIC DATA
# --------------------------------------------------

def fetch_automatic_data(
    league: str,
):
    """Return normalized historical and current data."""

    previous = load_previous_data(league)
    current = fetch_current_data(league)

    return previous, current


def fetch_automatic_raw_data(
    league: str,
):
    """Return original historical and current CSV data."""

    previous_raw = load_previous_raw_data(league)
    current_raw = fetch_current_raw_data(league)

    return previous_raw, current_raw


# --------------------------------------------------
# PROMOTION FEEDER DATA
# --------------------------------------------------

def fetch_feeder_data(
    league: str,
) -> pd.DataFrame | None:
    """Load previous-season history of a promotion feeder."""

    feeder_league = PROMOTION_FEEDERS.get(league)

    if feeder_league is None:
        return None

    return load_previous_data(feeder_league)


# --------------------------------------------------
# MANUAL DATA MERGING
# --------------------------------------------------

def merge_uploaded(
    base: pd.DataFrame,
    uploaded: pd.DataFrame | None,
) -> pd.DataFrame:
    """Merge uploaded corrections with existing results."""

    if uploaded is None or uploaded.empty:
        return base.copy()

    combined = pd.concat(
        [
            base,
            normalize_csv(uploaded),
        ],
        ignore_index=True,
    )

    return (
        combined.drop_duplicates(
            [
                "Date",
                "HomeTeam",
                "AwayTeam",
            ],
            keep="last",
        )
        .sort_values(
            [
                "Date",
                "HomeTeam",
                "AwayTeam",
            ]
        )
        .reset_index(drop=True)
    )
    
