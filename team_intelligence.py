
from __future__ import annotations

import pandas as pd


REQUIRED_COLUMNS = [
    "Date",
    "HomeTeam",
    "AwayTeam",
    "FTHG",
    "FTAG",
]

MIN_HISTORICAL_MATCHES = 10
MIN_CURRENT_MATCHES = 5
MIN_FEEDER_MATCHES = 5
RECENT_HOME_TARGET = 5
RECENT_AWAY_TARGET = 5


def _prepare_data(df):
    """Prepare a safe copy without changing the original data."""

    if df is None or not isinstance(df, pd.DataFrame):
        return pd.DataFrame(columns=REQUIRED_COLUMNS)

    missing = [
        col for col in REQUIRED_COLUMNS
        if col not in df.columns
    ]

    if missing:
        return pd.DataFrame(columns=REQUIRED_COLUMNS)

    data = df[REQUIRED_COLUMNS].copy()

    data["Date"] = pd.to_datetime(
        data["Date"],
        errors="coerce",
        dayfirst=True,
    )

    data["HomeTeam"] = (
        data["HomeTeam"]
        .astype("string")
        .str.strip()
    )

    data["AwayTeam"] = (
        data["AwayTeam"]
        .astype("string")
        .str.strip()
    )

    data["FTHG"] = pd.to_numeric(
        data["FTHG"],
        errors="coerce",
    )

    data["FTAG"] = pd.to_numeric(
        data["FTAG"],
        errors="coerce",
    )

    data = data.dropna(
        subset=REQUIRED_COLUMNS
    )

    data = data[
        data["HomeTeam"].ne("")
        & data["AwayTeam"].ne("")
        & data["HomeTeam"].str.casefold().ne(
            data["AwayTeam"].str.casefold()
        )
        & data["FTHG"].ge(0)
        & data["FTAG"].ge(0)
        & data["FTHG"].mod(1).eq(0)
        & data["FTAG"].mod(1).eq(0)
    ].copy()

    data["FTHG"] = data["FTHG"].astype(int)
    data["FTAG"] = data["FTAG"].astype(int)

    return data.sort_values("Date").reset_index(drop=True)


def _team_matches(data, team):
    """Return all matches involving one team."""

    mask = (
        data["HomeTeam"].str.casefold().eq(team.casefold())
        | data["AwayTeam"].str.casefold().eq(team.casefold())
    )

    return data.loc[mask].copy()


def _recent_venue_report(data, team, venue, target=5):
    """Assess the latest matches at one specific venue."""

    if venue == "Home":
        matches = data[
            data["HomeTeam"].str.casefold().eq(
                team.casefold()
            )
        ].copy()

        matches["GoalsFor"] = matches["FTHG"]
        matches["GoalsAgainst"] = matches["FTAG"]

    else:
        matches = data[
            data["AwayTeam"].str.casefold().eq(
                team.casefold()
            )
        ].copy()

        matches["GoalsFor"] = matches["FTAG"]
        matches["GoalsAgainst"] = matches["FTHG"]

    matches = matches.sort_values(
        "Date",
        ascending=False,
    ).head(target)

    count = len(matches)

    if count == 0:
        return {
            "matches": 0,
            "coverage": f"0/{target}",
            "status": "NO EVIDENCE",
            "wins": 0,
            "draws": 0,
            "losses": 0,
            "goals_for": 0,
            "goals_against": 0,
            "average_for": None,
            "average_against": None,
            "clean_sheets": 0,
            "failed_to_score": 0,
            "match_history": "No matches available",
        }

    wins = int(
        (matches["GoalsFor"] > matches["GoalsAgainst"]).sum()
    )

    draws = int(
        (matches["GoalsFor"] == matches["GoalsAgainst"]).sum()
    )

    losses = int(
        (matches["GoalsFor"] < matches["GoalsAgainst"]).sum()
    )

    goals_for = int(matches["GoalsFor"].sum())
    goals_against = int(matches["GoalsAgainst"].sum())

    return {
        "matches": count,
        "coverage": f"{count}/{target}",
        "status": (
            "COMPLETE"
            if count == target
            else "INCOMPLETE"
        ),
        "wins": wins,
        "draws": draws,
        "losses": losses,
        "goals_for": goals_for,
        "goals_against": goals_against,
        "average_for": round(goals_for / count, 2),
        "average_against": round(goals_against / count, 2),
        "clean_sheets": int(
            (matches["GoalsAgainst"] == 0).sum()
        ),
        "failed_to_score": int(
            (matches["GoalsFor"] == 0).sum()
        ),
        "match_history": ", ".join(
            f"{int(row.GoalsFor)}-{int(row.GoalsAgainst)}"
            for row in matches.itertuples()
        ),
    }


def assess_teams(previous, current, feeder=None):
    """
    Independently assess every team in the current competition.

    This module does not calculate predictions or modify V1.9.
    Historical, current and feeder evidence remain separate.
    """

    previous_data = _prepare_data(previous)
    current_data = _prepare_data(current)
    feeder_data = _prepare_data(feeder)

    if current_data.empty:
        return pd.DataFrame()

    teams = sorted(
        set(current_data["HomeTeam"].dropna())
        | set(current_data["AwayTeam"].dropna())
    )

    previous_teams = (
        set(previous_data["HomeTeam"].dropna())
        | set(previous_data["AwayTeam"].dropna())
    )

    feeder_teams = (
        set(feeder_data["HomeTeam"].dropna())
        | set(feeder_data["AwayTeam"].dropna())
    )

    latest_league_date = current_data["Date"].max()

    reports = []

    for team in teams:

        historical = _team_matches(
            previous_data,
            team,
        )

        current_matches = _team_matches(
            current_data,
            team,
        )

        feeder_matches = _team_matches(
            feeder_data,
            team,
        )

        historical_count = len(historical)
        current_count = len(current_matches)
        feeder_count = len(feeder_matches)

        # ----------------------------------
        # TEAM CONTINUITY
        # ----------------------------------

        if team in previous_teams:

            team_status = "Established"

        elif team in feeder_teams:

            team_status = "Promoted - feeder history found"

        elif feeder is None or feeder_data.empty:

            team_status = "New/unknown - feeder unavailable"

        else:

            team_status = "New/unknown - no feeder history found"

        # ----------------------------------
        # HOME AND AWAY RECENT FORM
        # ----------------------------------

        home_form = _recent_venue_report(
            current_data,
            team,
            "Home",
            RECENT_HOME_TARGET,
        )

        away_form = _recent_venue_report(
            current_data,
            team,
            "Away",
            RECENT_AWAY_TARGET,
        )

        # ----------------------------------
        # DATA FRESHNESS
        # ----------------------------------

        latest_team_date = current_matches["Date"].max()

        if pd.isna(latest_team_date):
            days_since_last_match = None
        else:
            days_since_last_match = (
                latest_league_date - latest_team_date
            ).days

        if days_since_last_match is None:
            freshness = "UNKNOWN"
        elif days_since_last_match <= 14:
            freshness = "RECENT"
        elif days_since_last_match <= 30:
            freshness = "DELAYED"
        else:
            freshness = "STALE"

        # ----------------------------------
        # EVIDENCE ASSESSMENT
        # ----------------------------------

        if current_count == 0:

            current_status = "NO EVIDENCE"

        elif current_count >= MIN_CURRENT_MATCHES:

            current_status = "SUFFICIENT INITIAL SAMPLE"

        else:

            current_status = "LIMITED SAMPLE"

        if team_status == "Established":

            historical_status = (
                "SUFFICIENT"
                if historical_count >= MIN_HISTORICAL_MATCHES
                else "LIMITED"
            )

        elif team_status == "Promoted - feeder history found":

            historical_status = (
                "FEEDER HISTORY SUFFICIENT"
                if feeder_count >= MIN_FEEDER_MATCHES
                else "FEEDER HISTORY LIMITED"
            )

        else:

            historical_status = "UNAVAILABLE"

        limitations = []

        if current_count < MIN_CURRENT_MATCHES:
            limitations.append(
                "Insufficient current-season matches"
            )

        if team_status == "Established":
            if historical_count < MIN_HISTORICAL_MATCHES:
                limitations.append(
                    "Limited previous-season history"
                )

        elif team_status == "Promoted - feeder history found":
            if feeder_count < MIN_FEEDER_MATCHES:
                limitations.append(
                    "Limited feeder history"
                )

        else:
            limitations.append(
                "Previous-division history unavailable or unconfirmed"
            )

        if home_form["matches"] < RECENT_HOME_TARGET:
            limitations.append(
                "Incomplete recent home sample"
            )

        if away_form["matches"] < RECENT_AWAY_TARGET:
            limitations.append(
                "Incomplete recent away sample"
            )

        if freshness in ["DELAYED", "STALE", "UNKNOWN"]:
            limitations.append(
                "Data freshness requires review"
            )

        if current_count == 0:
            overall_status = "ABSTAIN - NO CURRENT EVIDENCE"

        elif limitations:
            overall_status = "EVIDENCE LIMITATIONS"

        else:
            overall_status = "INITIAL EVIDENCE REQUIREMENTS MET"

        # ----------------------------------
        # TEAM REPORT
        # ----------------------------------

        reports.append({

            "Team": team,

            "Team Status": team_status,

            "Historical Matches": historical_count,

            "Historical Assessment": historical_status,

            "Current Matches": current_count,

            "Current Assessment": current_status,

            "Feeder Matches": feeder_count,

            "Recent Home Matches": home_form["coverage"],

            "Home Form Status": home_form["status"],

            "Home W-D-L": (
                f'{home_form["wins"]}-'
                f'{home_form["draws"]}-'
                f'{home_form["losses"]}'
            ),

            "Home Goals For": home_form["goals_for"],

            "Home Goals Against": home_form["goals_against"],

            "Home Average For": home_form["average_for"],

            "Home Average Against": home_form["average_against"],

            "Home Clean Sheets": home_form["clean_sheets"],

            "Home Failed To Score": home_form["failed_to_score"],

            "Home Recent Scores": home_form["match_history"],

            "Recent Away Matches": away_form["coverage"],

            "Away Form Status": away_form["status"],

            "Away W-D-L": (
                f'{away_form["wins"]}-'
                f'{away_form["draws"]}-'
                f'{away_form["losses"]}'
            ),

            "Away Goals For": away_form["goals_for"],

            "Away Goals Against": away_form["goals_against"],

            "Away Average For": away_form["average_for"],

            "Away Average Against": away_form["average_against"],

            "Away Clean Sheets": away_form["clean_sheets"],

            "Away Failed To Score": away_form["failed_to_score"],

            "Away Recent Scores": away_form["match_history"],

            "Days Since Last Match": days_since_last_match,

            "Data Freshness": freshness,

            "Evidence Status": overall_status,

            "Limitations": (
                "; ".join(limitations)
                if limitations
                else "None detected"
            ),
        })

    return pd.DataFrame(reports)
    
