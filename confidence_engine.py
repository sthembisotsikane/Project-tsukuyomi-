
from __future__ import annotations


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

    result = {
        "Evidence Gate": "ABSTAIN",
        "Matchup Assessment": "NOT ASSESSED",
        "Probability Profile": "AVAILABLE",
        "Decision": "ABSTAIN",
        "Reasons": [],
        "Diagnostics": {},
        "Statistical Strength": {},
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

        home_scored = float(
            home_report["Home Average For"]
        )

        away_scored = float(
            away_report["Away Average For"]
        )

        home_conceded = float(
            home_report["Home Average Against"]
        )

        away_conceded = float(
            away_report["Away Average Against"]
        )

        result["Diagnostics"] = {
            "Home wins in recent home sample": home_wins,
            "Away wins in recent away sample": away_wins,
            "Home average goals scored": home_scored,
            "Away average goals scored": away_scored,
            "Home average goals conceded": home_conceded,
            "Away average goals conceded": away_conceded,
        }

        if (
            home_wins > away_wins
            and home_scored > away_conceded
        ):
            matchup = "HOME INDICATORS FAVOUR HOME TEAM"

        elif (
            away_wins > home_wins
            and away_scored > home_conceded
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
    # 3. PROBABILITY VALIDATION
    # ------------------------------------------

    probability_keys = (
        "home_win",
        "draw",
        "away_win",
        "over_2_5",
        "under_3_5",
        "btts_yes",
    )

    try:
        probabilities = {
            key: float(prediction[key])
            for key in probability_keys
        }

        valid_probabilities = all(
            0 <= value <= 1
            for value in probabilities.values()
        )

        outcome_total = sum(
            probabilities[key]
            for key in ("home_win", "draw", "away_win")
        )

        if (
            not valid_probabilities
            or abs(outcome_total - 1.0) > 0.01
        ):
            raise ValueError("Invalid probability values.")

    except (KeyError, TypeError, ValueError):
        result["Probability Profile"] = "INVALID OR INCOMPLETE"

        result["Reasons"].append(
            "V1.9 probability outputs failed validation."
        )

        result["Statistical Strength"] = {
            "Status": "UNAVAILABLE"
        }

    else:
        result["Probability Profile"] = "AVAILABLE"

        # --------------------------------------
        # 4. STATISTICAL STRENGTH
        # --------------------------------------

        outcomes = {
            "Home Win": probabilities["home_win"],
            "Draw": probabilities["draw"],
            "Away Win": probabilities["away_win"],
        }

        ranked = sorted(
            outcomes.items(),
            key=lambda item: item[1],
            reverse=True,
        )

        leading_name, leading_probability = ranked[0]
        second_name, second_probability = ranked[1]

        probability_gap = (
            leading_probability - second_probability
        )

        result["Statistical Strength"] = {
            "Status": "DESCRIPTIVE — NOT CALIBRATED",
            "Leading Outcome": leading_name,
            "Leading Probability": round(
                leading_probability * 100, 2
            ),
            "Second Outcome": second_name,
            "Second Probability": round(
                second_probability * 100, 2
            ),
            "Probability Gap": round(
                probability_gap * 100, 2
            ),
            "Home Win Probability": round(
                probabilities["home_win"] * 100, 2
            ),
            "Draw Probability": round(
                probabilities["draw"] * 100, 2
            ),
            "Away Win Probability": round(
                probabilities["away_win"] * 100, 2
            ),
        }

    # ------------------------------------------
    # 5. INITIAL DECISION
    # ------------------------------------------

    if (
        evidence_passed
        and result["Probability Profile"] == "AVAILABLE"
    ):
        result["Decision"] = (
            "ELIGIBLE FOR FURTHER ASSESSMENT"
        )
    else:
        result["Decision"] = "ABSTAIN"

    return result
