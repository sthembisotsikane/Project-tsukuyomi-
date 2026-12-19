
from __future__ import annotations

import pandas as pd


def _is_complete(value):
    text = str(value).strip().upper()

    return text in (
        "COMPLETE",
        "INITIAL EVIDENCE REQUIREMENTS MET",
    )


def _has_limitations(value):
    text = str(value).strip().lower()

    return text not in (
        "",
        "none",
        "none detected",
        "nan",
    )


def assess_fixture_confidence(
    home_report,
    away_report,
    prediction,
):
    """
    Phase 4 foundation.

    Evaluates evidence and matchup indicators separately
    from V1.9 probability calculations.

    This version does not assign validated confidence
    percentages or HIGH/MODERATE/LOW labels.
    """

    result = {
        "Evidence Gate": "ABSTAIN",
        "Matchup Assessment": "NOT ASSESSED",
        "Probability Profile": "AVAILABLE",
        "Decision": "ABSTAIN",
        "Reasons": [],
        "Diagnostics": {},
    }

    # ------------------------------------------
    # 1. EVIDENCE QUALITY
    # ------------------------------------------

    home_evidence = _is_complete(
        home_report.get("Evidence Status", "")
    )

    away_evidence = _is_complete(
        away_report.get("Evidence Status", "")
    )

    home_limitations = _has_limitations(
        home_report.get("Limitations", "")
    )

    away_limitations = _has_limitations(
        away_report.get("Limitations", "")
    )

    evidence_passed = (
        home_evidence
        and away_evidence
        and not home_limitations
        and not away_limitations
    )

    result["Evidence Gate"] = (
        "PASSED" if evidence_passed else "FAILED"
    )

    if not home_evidence:
        result["Reasons"].append(
            "Home team evidence requirements are incomplete."
        )

    if not away_evidence:
        result["Reasons"].append(
            "Away team evidence requirements are incomplete."
        )

    if home_limitations:
        result["Reasons"].append(
            "Home team has unresolved evidence limitations."
        )

    if away_limitations:
        result["Reasons"].append(
            "Away team has unresolved evidence limitations."
        )

    # ------------------------------------------
    # 2. HOME / AWAY MATCHUP INDICATORS
    # ------------------------------------------

    try:
        home_wins = int(
            str(home_report["Home W-D-L"]).split("-")[0]
        )

        away_wins = int(
            str(away_report["Away W-D-L"]).split("-")[0]
        )

        home_average_scored = float(
            home_report["Home Average For"]
        )

        away_average_scored = float(
            away_report["Away Average For"]
        )

        home_average_conceded = float(
            home_report["Home Average Against"]
        )

        away_average_conceded = float(
            away_report["Away Average Against"]
        )

        result["Diagnostics"] = {
            "Home wins in recent home sample": home_wins,
            "Away wins in recent away sample": away_wins,
            "Home average goals scored": home_average_scored,
            "Away average goals scored": away_average_scored,
            "Home average goals conceded": home_average_conceded,
            "Away average goals conceded": away_average_conceded,
        }

        if (
            home_wins > away_wins
            and home_average_scored > away_average_conceded
        ):
            matchup = "HOME INDICATORS FAVOUR HOME TEAM"

        elif (
            away_wins > home_wins
            and away_average_scored > home_average_conceded
        ):
            matchup = "AWAY INDICATORS FAVOUR AWAY TEAM"

        else:
            matchup = "MIXED OR INCONCLUSIVE INDICATORS"

        result["Matchup Assessment"] = matchup

    except (KeyError, TypeError, ValueError):
        result["Matchup Assessment"] = "INSUFFICIENT DATA"

        result["Reasons"].append(
            "Required home or away matchup statistics are unavailable."
        )

    # ------------------------------------------
    # 3. PROBABILITY PROFILE
    # ------------------------------------------

    probability_keys = (
        "home_win",
        "draw",
        "away_win",
        "over_2_5",
        "under_3_5",
        "btts_yes",
    )

    missing_probabilities = [
        key for key in probability_keys
        if key not in prediction
    ]

    if missing_probabilities:
        result["Probability Profile"] = "INCOMPLETE"

        result["Reasons"].append(
            "One or more V1.9 probability outputs are missing."
        )

    else:
        result["Probability Profile"] = "AVAILABLE"

    # ------------------------------------------
    # 4. INITIAL DECISION
    # ------------------------------------------

    if evidence_passed:
        result["Decision"] = "ELIGIBLE FOR FURTHER ASSESSMENT"
    else:
        result["Decision"] = "ABSTAIN"

    return result
    
