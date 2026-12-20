
from __future__ import annotations

import pandas as pd
import streamlit as st

from confidence_engine import assess_fixture_confidence

from data_sources import (
    LEAGUES,
    LEAGUE_FLAGS,
    fetch_feeder_data,
    fetch_automatic_raw_data,
    normalize_csv,
    merge_uploaded,
)

from data_intelligence import (
    audit_raw_data,
    format_audit_report,
)

from team_intelligence import assess_teams

from tsukuyomi_engine import TsukuyomiV19

from backtest import (
    run_backtest,
    evaluate_backtest,
    generate_diagnostics,
)

from calibration_engine import calculate_calibration


# --------------------------------------------------
# PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="Project Tsukuyomi",
    page_icon="🌙",
    layout="wide",
)


# --------------------------------------------------
# VISUAL DESIGN
# --------------------------------------------------

st.markdown(
    """
    <style>

    .stApp {
        background:
            linear-gradient(
                135deg,
                #080d1b 0%,
                #111a2e 50%,
                #080d1b 100%
            );
    }

    .main-title {
        text-align: center;
        font-size: 42px;
        font-weight: 900;
        letter-spacing: 4px;
        color: #e8edf7;
        margin-top: 10px;
        margin-bottom: 0px;
    }

    .main-subtitle {
        text-align: center;
        font-size: 13px;
        letter-spacing: 5px;
        color: #9baac5;
        margin-bottom: 30px;
    }

    .section-title {
        color: #dce6fa;
        font-weight: 800;
        letter-spacing: 1px;
    }

    div[data-testid="stMetric"] {
        background: rgba(255,255,255,0.035);
        border: 1px solid rgba(255,255,255,0.08);
        padding: 14px;
        border-radius: 12px;
    }

    </style>
    """,
    unsafe_allow_html=True,
)


# --------------------------------------------------
# PROJECT HEADER
# --------------------------------------------------

st.markdown(
    """
    <div class="main-title">
        ☾ PR◉JECT TSUKUY◉MI
    </div>

    <div class="main-subtitle">
        THE ART OF FOOTBALL FORESIGHT
    </div>
    """,
    unsafe_allow_html=True,
)


# --------------------------------------------------
# COMPETITION SELECTION
# --------------------------------------------------

st.subheader("⚽ Select Competition")

league_names = list(LEAGUES.keys())


def format_league(league):
    flag = LEAGUE_FLAGS.get(league, "⚽")
    return f"{flag}  {league}"


selected_league = st.selectbox(
    "Choose league",
    league_names,
    format_func=format_league,
)


# --------------------------------------------------
# SIDEBAR CONTROLS
# --------------------------------------------------

st.sidebar.title("🌙 Tsukuyomi Controls")

data_source_mode = st.sidebar.radio(
    "Data source",
    [
        "Automatic",
        "Automatic + Manual Supplement",
        "Manual Only",
    ],
)

st.sidebar.caption(
    "V1.9 prediction mathematics preserved."
)

st.sidebar.caption(
    "Promotion bridge: feeder history loaded."
)


# --------------------------------------------------
# AUDIT REPORT DISPLAY
# --------------------------------------------------

def show_audit_report(report):

    if report is None:
        st.info("No audit report available.")
        return

    formatted_report = format_audit_report(report)

    if isinstance(formatted_report, pd.DataFrame):

        if not formatted_report.empty:

            st.dataframe(
                formatted_report,
                use_container_width=True,
            )

        else:

            st.success("No raw-data issues detected.")

    elif isinstance(formatted_report, (list, tuple, dict)):

        if len(formatted_report) > 0:
            st.write(formatted_report)

        else:
            st.success("No raw-data issues detected.")

    elif formatted_report is not None and formatted_report != "":

        st.write(formatted_report)

    else:

        st.success("No raw-data issues detected.")


# --------------------------------------------------
# MAIN APPLICATION STARTS IN PART 2
# --------------------------------------------------

# --------------------------------------------------
# MAIN APPLICATION
# --------------------------------------------------

try:

    # --------------------------------------------------
    # PHASE 1 — DATA INTELLIGENCE
    # --------------------------------------------------

    st.divider()

    st.markdown(
        '<h3 class="section-title">'
        '🧠 Phase 1 — Data Intelligence'
        '</h3>',
        unsafe_allow_html=True,
    )

    # --------------------------------------------------
    # MANUAL DATA UPLOAD
    # --------------------------------------------------

    previous_file = None
    current_file = None

    if data_source_mode in [
        "Automatic + Manual Supplement",
        "Manual Only",
    ]:

        st.subheader("Manual Data Upload")

        previous_file = st.file_uploader(
            "Previous Season Results (CSV)",
            type=["csv"],
            key="previous_season_upload",
        )

        current_file = st.file_uploader(
            "Current Season Results (CSV)",
            type=["csv"],
            key="current_season_upload",
        )

    # --------------------------------------------------
    # AUTOMATIC DATA
    # --------------------------------------------------

    automatic_previous = pd.DataFrame()
    automatic_current = pd.DataFrame()

    feeder_previous = pd.DataFrame()

    if data_source_mode != "Manual Only":

        with st.spinner(
            "Loading competition data..."
        ):

            automatic_previous, automatic_current = (
                fetch_automatic_raw_data(
                    selected_league
                )
            )

            feeder_previous = fetch_feeder_data(
                selected_league
            )

    # --------------------------------------------------
    # MANUAL DATA NORMALIZATION
    # --------------------------------------------------

    manual_previous = pd.DataFrame()
    manual_current = pd.DataFrame()

    if previous_file is not None:

        manual_previous = normalize_csv(
            previous_file,
            selected_league,
        )

    if current_file is not None:

        manual_current = normalize_csv(
            current_file,
            selected_league,
        )

    # --------------------------------------------------
    # SELECT DATA SOURCE
    # --------------------------------------------------

    if data_source_mode == "Automatic":

        previous_data = automatic_previous.copy()
        current_data = automatic_current.copy()

    elif data_source_mode == "Automatic + Manual Supplement":

        previous_data = merge_uploaded(
            automatic_previous,
            manual_previous,
        )

        current_data = merge_uploaded(
            automatic_current,
            manual_current,
        )

    else:

        previous_data = manual_previous.copy()
        current_data = manual_current.copy()

    # --------------------------------------------------
    # DATA VALIDATION
    # --------------------------------------------------

    required_columns = [
        "Date",
        "HomeTeam",
        "AwayTeam",
        "FTHG",
        "FTAG",
    ]

    for label, dataset in [
        ("Previous Season", previous_data),
        ("Current Season", current_data),
    ]:

        missing_columns = [
            column
            for column in required_columns
            if column not in dataset.columns
        ]

        if missing_columns:

            raise ValueError(
                f"{label} is missing required columns: "
                f"{missing_columns}"
            )

    if previous_data.empty:

        st.warning(
            "Previous season data is empty."
        )

    if current_data.empty:

        st.warning(
            "Current season data is empty."
        )

    # --------------------------------------------------
    # RAW DATA INTELLIGENCE
    # --------------------------------------------------

    previous_audit = audit_raw_data(
        previous_data,
        "Previous Season",
    )

    current_audit = audit_raw_data(
        current_data,
        "Current Season",
    )

    st.subheader("Raw Data Inspection")

    with st.expander(
        "Previous Season Audit",
        expanded=True,
    ):

        show_audit_report(previous_audit)

    with st.expander(
        "Current Season Audit",
        expanded=True,
    ):

        show_audit_report(current_audit)

    # --------------------------------------------------
    # DATA INTEGRITY
    # --------------------------------------------------

    st.subheader("📊 Data Integrity")

    historical_matches = len(previous_data)
    current_matches = len(current_data)

    duplicate_previous = previous_data.duplicated(
        subset=[
            "Date",
            "HomeTeam",
            "AwayTeam",
        ]
    ).sum()

    duplicate_current = current_data.duplicated(
        subset=[
            "Date",
            "HomeTeam",
            "AwayTeam",
        ]
    ).sum()

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Historical matches",
        historical_matches,
    )

    col2.metric(
        "Current season matches",
        current_matches,
    )

    col3.metric(
        "Duplicate fixtures",
        int(
            duplicate_previous + duplicate_current
        ),
    )

    # --------------------------------------------------
    # TEAM COVERAGE
    # --------------------------------------------------

    st.subheader("🏟️ Team Coverage")

    if not current_data.empty:

        home_teams = set(
            current_data["HomeTeam"]
            .dropna()
            .unique()
        )

        away_teams = set(
            current_data["AwayTeam"]
            .dropna()
            .unique()
        )

        detected_teams = sorted(
            home_teams.union(away_teams)
        )

        st.metric(
            "Teams detected",
            len(detected_teams),
        )

        with st.expander(
            "View detected teams"
        ):

            st.write(detected_teams)

    else:

        st.warning(
            "Team coverage cannot be calculated "
            "without current-season matches."
        )

    # --------------------------------------------------
    # PROMOTION BRIDGE DATA
    # --------------------------------------------------

    st.subheader("🌉 Promotion Bridge")

    if (
        feeder_previous is not None
        and not feeder_previous.empty
    ):

        st.success(
            f"Feeder history loaded: "
            f"{len(feeder_previous)} matches."
        )

    else:

        st.info(
            "No feeder competition history loaded "
            "for this competition."
        )

    # --------------------------------------------------
    # PHASE 2 — TEAM INTELLIGENCE
    # --------------------------------------------------

    st.divider()

    st.markdown(
        '<h3 class="section-title">'
        '🧠 Phase 2 — Team Intelligence'
        '</h3>',
        unsafe_allow_html=True,
    )

    team_reports = pd.DataFrame()

    try:

        if not current_data.empty:

            team_reports = assess_teams(
                previous_data,
                current_data,
                feeder_previous,
            )

            if (
                team_reports is not None
                and not team_reports.empty
            ):

                st.success(
                    "Team intelligence assessment completed."
                )

                st.dataframe(
                    team_reports,
                    use_container_width=True,
                )

            else:

                st.warning(
                    "Team intelligence returned no reports."
                )

        else:

            st.warning(
                "Team intelligence requires current-season data."
            )

    except Exception as error:

        st.error(
            "Team Intelligence could not complete its assessment."
        )

        st.exception(error)

        team_reports = pd.DataFrame()

    # --------------------------------------------------
    # PHASE 3 — FIXTURE INTELLIGENCE
    # --------------------------------------------------

    st.divider()

    st.markdown(
        '<h3 class="section-title">'
        '🧠 Phase 3 — Fixture Intelligence'
        '</h3>',
        unsafe_allow_html=True,
    )

    if (
        team_reports.empty
        or "Team" not in team_reports.columns
    ):

        st.warning(
            "Fixture analysis requires valid "
            "Team Intelligence reports."
        )

    elif previous_data.empty or current_data.empty:

        st.warning(
            "Fixture analysis requires previous-season "
            "and current-season match data."
        )

    else:

        fixture_teams = sorted(
            team_reports["Team"]
            .dropna()
            .astype(str)
            .unique()
            .tolist()
        )

        if len(fixture_teams) < 2:

            st.warning(
                "At least two teams are required "
                "for fixture analysis."
            )

        else:

            st.subheader("Select Fixture")

            col1, col2 = st.columns(2)

            with col1:

                home_team = st.selectbox(
                    "Home Team",
                    fixture_teams,
                    key="home_team_selection",
                )

            available_away_teams = [
                team
                for team in fixture_teams
                if team != home_team
            ]

            with col2:

                away_team = st.selectbox(
                    "Away Team",
                    available_away_teams,
                    key="away_team_selection",
                )

            analyse_button = st.button(
                "🔍 Analyse Fixture",
                type="primary",
                use_container_width=True,
            )

            if analyse_button:

                # --------------------------------------
                # TEAM REPORT RETRIEVAL
                # --------------------------------------

                home_matches = team_reports[
                    team_reports["Team"] == home_team
                ]

                away_matches = team_reports[
                    team_reports["Team"] == away_team
                ]

                if (
                    home_matches.empty
                    or away_matches.empty
                ):

                    st.error(
                        "Team evidence reports "
                        "could not be retrieved."
                    )

                else:

                    home_report = (
                        home_matches.iloc[0].to_dict()
                    )

                    away_report = (
                        away_matches.iloc[0].to_dict()
                    )

                    # ----------------------------------
                    # V1.9 PREDICTION ENGINE
                    # ----------------------------------

                    fixture_engine = TsukuyomiV19(
                        previous=previous_data,
                        current=current_data,
                        promoted_previous=feeder_previous,
                    )

                    prediction = fixture_engine.predict(
                        home_team,
                        away_team,
                    )

                    # ----------------------------------
                    # PROMOTION TEAM SEEDING DIAGNOSTICS
                    # ----------------------------------

                    st.divider()

                    st.markdown(
                        "### 🌉 Promotion Team Seeding Diagnostics"
                    )

                    promotion_diagnostics = (
                        fixture_engine.get_promotion_diagnostics()
                    )

                    if not promotion_diagnostics.empty:

                        successful_seeds = (
                            promotion_diagnostics["Status"]
                            == "Successfully seeded"
                        ).sum()

                        total_candidates = len(
                            promotion_diagnostics
                        )

                        diagnostic_col1, diagnostic_col2 = (
                            st.columns(2)
                        )

                        diagnostic_col1.metric(
                            "Teams assessed",
                            total_candidates,
                        )

                        diagnostic_col2.metric(
                            "Successfully seeded",
                            int(successful_seeds),
                        )

                        st.markdown(
                            "#### Team Seeding Report"
                        )

                        display_columns = [
                            "Team",
                            "Status",
                            "Feeder home matches",
                            "Feeder away matches",
                            "Seeded home matches",
                            "Seeded away matches",
                        ]

                        available_columns = [
                            column
                            for column in display_columns
                            if column in promotion_diagnostics.columns
                        ]

                        st.dataframe(
                            promotion_diagnostics[
                                available_columns
                            ],
                            use_container_width=True,
                            hide_index=True,
                        )

                        st.caption(
                            "Five seeded home matches and five seeded "
                            "away matches represent the engine's "
                            "statistical prior, not additional real matches."
                        )

                        if successful_seeds == 0:

                            st.warning(
                                "No teams were successfully seeded. "
                                "Check feeder data and team-name matching."
                            )

                    else:

                        st.info(
                            "No promotion candidates were assessed "
                            "by the prediction engine."
                        )

                    # ----------------------------------
                    # FIXTURE REPORT
                    # ----------------------------------

                    st.divider()

                    st.subheader(
                        f"{home_team} vs {away_team}"
                    )


                    # ----------------------------------
                    # TEAM EVIDENCE COMPARISON
                    # ----------------------------------

                    st.markdown(
                        "### 🧠 Team Intelligence Profiles"
                    )

                    st.caption(
                        "Comparative assessment of historical "
                        "strength, current performance and "
                        "home/away form."
                    )

                    def render_team_profile(team_name, report):

                        with st.container(border=True):

                            st.markdown(
                                f"### ⚽ {team_name}"
                            )

                            team_status = report.get(
                                "Team Status",
                                "Unavailable",
                            )

                            evidence_status = report.get(
                                "Evidence Status",
                                "Unavailable",
                            )

                            if team_status == "Established":
                                st.success(team_status)
                            else:
                                st.info(team_status)

                            # DATA COVERAGE

                            st.markdown("#### 📊 Data Coverage")

                            coverage = st.columns(3)

                            coverage[0].metric(
                                "Historical Matches",
                                report.get(
                                    "Historical Matches", 0
                                ),
                            )

                            coverage[1].metric(
                                "Current Matches",
                                report.get(
                                    "Current Matches", 0
                                ),
                            )

                            coverage[2].metric(
                                "Feeder Matches",
                                report.get(
                                    "Feeder Matches", 0
                                ),
                            )

                            st.caption(
                                "Historical assessment: "
                                + str(
                                    report.get(
                                        "Historical Assessment",
                                        "Unavailable",
                                    )
                                )
                            )

                            st.caption(
                                "Current assessment: "
                                + str(
                                    report.get(
                                        "Current Assessment",
                                        "Unavailable",
                                    )
                                )
                            )

                            st.divider()

                            # HOME PERFORMANCE

                            st.markdown(
                                "#### 🏟️ Home Performance"
                            )

                            home = st.columns(3)

                            home[0].metric(
                                "W-D-L",
                                str(
                                    report.get(
                                        "Home W-D-L", "N/A"
                                    )
                                ),
                            )

                            home[1].metric(
                                "Goals For",
                                report.get(
                                    "Home Goals For", 0
                                ),
                            )

                            home[2].metric(
                                "Goals Against",
                                report.get(
                                    "Home Goals Against", 0
                                ),
                            )

                            home_detail = st.columns(3)

                            home_detail[0].metric(
                                "Avg Scored",
                                report.get(
                                    "Home Average For", 0
                                ),
                            )

                            home_detail[1].metric(
                                "Avg Conceded",
                                report.get(
                                    "Home Average Against", 0
                                ),
                            )

                            home_detail[2].metric(
                                "Clean Sheets",
                                report.get(
                                    "Home Clean Sheets", 0
                                ),
                            )

                            st.caption(
                                "Recent home matches: "
                                + str(
                                    report.get(
                                        "Recent Home Matches",
                                        "N/A",
                                    )
                                )
                            )

                            st.divider()

                            # AWAY PERFORMANCE

                            st.markdown(
                                "#### ✈️ Away Performance"
                            )

                            away = st.columns(3)

                            away[0].metric(
                                "W-D-L",
                                str(
                                    report.get(
                                        "Away W-D-L", "N/A"
                                    )
                                ),
                            )

                            away[1].metric(
                                "Goals For",
                                report.get(
                                    "Away Goals For", 0
                                ),
                            )

                            away[2].metric(
                                "Goals Against",
                                report.get(
                                    "Away Goals Against", 0
                                ),
                            )

                            away_detail = st.columns(3)

                            away_detail[0].metric(
                                "Avg Scored",
                                report.get(
                                    "Away Average For", 0
                                ),
                            )

                            away_detail[1].metric(
                                "Avg Conceded",
                                report.get(
                                    "Away Average Against", 0
                                ),
                            )

                            away_detail[2].metric(
                                "Clean Sheets",
                                report.get(
                                    "Away Clean Sheets", 0
                                ),
                            )

                            st.caption(
                                "Recent away matches: "
                                + str(
                                    report.get(
                                        "Recent Away Matches",
                                        "N/A",
                                    )
                                )
                            )

                            st.divider()

                            # EVIDENCE STATUS

                            st.markdown(
                                "#### 🧠 Intelligence Status"
                            )

                            st.write(evidence_status)

                            st.write(
                                "**Data Freshness:**",
                                report.get(
                                    "Data Freshness",
                                    "Unavailable",
                                ),
                            )

                            st.write(
                                "**Days Since Last Match:**",
                                report.get(
                                    "Days Since Last Match",
                                    "Unavailable",
                                ),
                            )

                            limitations = report.get(
                                "Limitations",
                                [],
                            )

                            if limitations:

                                st.warning(
                                    "Limitations: "
                                    + str(limitations)
                                )

                            else:

                                st.success(
                                    "No limitations detected."
                                )

                            # DETAILED EVIDENCE

                            with st.expander(
                                "View Complete Team Evidence"
                            ):

                                st.markdown(
                                    "**Recent Home Scores**"
                                )

                                st.write(
                                    report.get(
                                        "Home Recent Scores",
                                        "Unavailable",
                                    )
                                )

                                st.markdown(
                                    "**Recent Away Scores**"
                                )

                                st.write(
                                    report.get(
                                        "Away Recent Scores",
                                        "Unavailable",
                                    )
                                )

                                st.write(
                                    "**Home Failed To Score:**",
                                    report.get(
                                        "Home Failed To Score",
                                        "N/A",
                                    ),
                                )

                                st.write(
                                    "**Away Failed To Score:**",
                                    report.get(
                                        "Away Failed To Score",
                                        "N/A",
                                    ),
                                )

                    comparison_col1, comparison_col2 = (
                        st.columns(2)
                    )

                    with comparison_col1:

                        render_team_profile(
                            home_team,
                            home_report,
                        )

                    with comparison_col2:

                        render_team_profile(
                            away_team,
                            away_report,
                        )


                    
                    # ----------------------------------
                    # V1.9 PREDICTION PROBABILITIES
                    # ----------------------------------

                    st.divider()

                    st.markdown(
                        "### 📊 V1.9 Prediction Probabilities"
                    )

                    if isinstance(prediction, dict):

                        prediction_col1, prediction_col2, prediction_col3 = (
                            st.columns(3)
                        )

                        prediction_col1.metric(
                            "Home Win",
                            f"{prediction.get('home_win', 0) * 100:.1f}%",
                        )

                        prediction_col2.metric(
                            "Draw",
                            f"{prediction.get('draw', 0) * 100:.1f}%",
                        )

                        prediction_col3.metric(
                            "Away Win",
                            f"{prediction.get('away_win', 0) * 100:.1f}%",
                        )

                        st.write(
                            "**Over 2.5 Goals:**",
                            f"{prediction.get('over_2_5', 0) * 100:.1f}%",
                        )

                        st.write(
                            "**Under 3.5 Goals:**",
                            f"{prediction.get('under_3_5', 0) * 100:.1f}%",
                        )

                        btts_probability = prediction.get(
                            "btts_yes",
                            prediction.get("btts", 0),
                        )

                        st.write(
                            "**Both Teams to Score:**",
                            f"{btts_probability * 100:.1f}%",
                        )

                    else:

                        st.error(
                            "The V1.9 engine returned an unexpected "
                            "prediction format."
                        )


                    # ----------------------------------
                    # PHASE 4 — CONFIDENCE ENGINE
                    # ----------------------------------

                    st.divider()

                    st.markdown(
                        "### 🧠 Phase 4 — Confidence Engine"
                    )

                    if isinstance(prediction, dict):

                        confidence_result = assess_fixture_confidence(
                            home_report=home_report,
                            away_report=away_report,
                            prediction=prediction,
                        )

                        # ----------------------------------
                        # INTELLIGENCE ASSESSMENT
                        # ----------------------------------

                        st.markdown(
                            "#### Intelligence Assessment"
                        )

                        st.write(
                            "**Evidence Gate:**",
                            confidence_result.get(
                                "Evidence Gate",
                                "NOT ASSESSED",
                            ),
                        )

                        st.write(
                            "**Matchup Assessment:**",
                            confidence_result.get(
                                "Matchup Assessment",
                                "NOT ASSESSED",
                            ),
                        )

                        st.write(
                            "**Probability Profile:**",
                            confidence_result.get(
                                "Probability Profile",
                                "NOT ASSESSED",
                            ),
                        )

                        decision = confidence_result.get(
                            "Decision",
                            "ABSTAIN",
                        )

                        st.write(
                            "**Decision:**",
                            decision,
                        )

                        # ----------------------------------
                        # CONFIDENCE REASONS
                        # ----------------------------------

                        reasons = confidence_result.get(
                            "Reasons",
                            [],
                        )

                        st.markdown(
                            "#### Confidence Reasons"
                        )

                        if reasons:

                            for reason in reasons:

                                st.write(
                                    f"• {reason}"
                                )

                        else:

                            st.info(
                                "No additional confidence reasons provided."
                            )

                        # ----------------------------------
                        # CONFIDENCE DIAGNOSTICS
                        # ----------------------------------

                        diagnostics = confidence_result.get(
                            "Diagnostics",
                            {},
                        )

                        with st.expander(
                            "Confidence Diagnostics"
                        ):

                            st.json(diagnostics)

                        # ----------------------------------
                        # STATISTICAL STRENGTH
                        # ----------------------------------

                        statistical = confidence_result.get(
                            "Statistical Strength",
                            {},
                        )

                        if statistical:

                            st.markdown(
                                "#### 📊 Statistical Strength"
                            )

                            st.write(
                                "**Leading Outcome:**",
                                statistical.get(
                                    "Leading Outcome",
                                    "Unavailable",
                                ),
                            )

                            if statistical.get("Status") != "UNAVAILABLE":

                                strength_col1, strength_col2, strength_col3 = (
                                    st.columns(3)
                                )

                                strength_col1.metric(
                                    "Leading Probability",
                                    f"{statistical.get('Leading Probability', 0):.2f}%",
                                )

                                strength_col2.metric(
                                    "Second Probability",
                                    f"{statistical.get('Second Probability', 0):.2f}%",
                                )

                                strength_col3.metric(
                                    "Probability Gap",
                                    f"{statistical.get('Probability Gap', 0):.2f}%",
                                )

                                st.caption(
                                    "Descriptive probability analysis only. "
                                    "Historical calibration is still required."
                                )

                            else:

                                st.warning(
                                    "Statistical strength is unavailable."
                                )

                        else:

                            st.warning(
                                "Statistical strength is unavailable."
                            )

                    else:

                        st.warning(
                            "Confidence assessment requires valid "
                            "V1.9 prediction probabilities."
                        )

    # --------------------------------------------------
    # PROMOTION BRIDGE DIAGNOSTICS
    # --------------------------------------------------

    st.divider()

    st.subheader(
        "🌉 Promotion Bridge Diagnostics"
    )

    if (
        feeder_previous is not None
        and not feeder_previous.empty
    ):

        st.success(
            "Feeder competition history is available."
        )

        bridge_col1, bridge_col2 = st.columns(2)

        bridge_col1.metric(
            "Feeder matches",
            len(feeder_previous),
        )

        feeder_teams = set(
            feeder_previous["HomeTeam"]
            .dropna()
            .unique()
        ).union(
            set(
                feeder_previous["AwayTeam"]
                .dropna()
                .unique()
            )
        )

        bridge_col2.metric(
            "Feeder teams",
            len(feeder_teams),
        )

        with st.expander(
            "View feeder competition teams"
        ):

            st.write(
                sorted(feeder_teams)
            )

    else:

        st.info(
            "Promotion bridge diagnostics are unavailable "
            "because no feeder history was loaded."
        )

 
    # --------------------------------------------------
    # BACKTESTING LABORATORY
    # --------------------------------------------------

    st.divider()

    st.subheader(
        "🧪 Backtesting Laboratory"
    )

    st.write(
        "Evaluate historical predictions using chronological "
        "match data. Backtesting does not modify V1.9 mathematics."
    )

    if st.button(
        "Run Historical Backtest",
        type="primary",
        use_container_width=True,
    ):

        if previous_data.empty or current_data.empty:

            st.error(
                "Backtesting requires previous-season "
                "and current-season data."
            )

        else:

            try:

                with st.spinner(
                    "Running chronological backtest..."
                ):

                    backtest_results = run_backtest(
                        previous_data,
                        current_data,
                        promoted_previous=feeder_previous,
                    )

                    backtest_metrics = evaluate_backtest(
                        backtest_results
                    )

                    diagnostics = generate_diagnostics(
                        backtest_results
                    )

                    calibration = calculate_calibration(
                        backtest_results
                    )

                # --------------------------------------
                # BACKTEST RESULTS
                # --------------------------------------

                st.success(
                    "Historical backtest completed."
                )

                st.subheader(
                    "📊 Backtest Results"
                )

                if isinstance(backtest_metrics, dict):

                    metric_columns = st.columns(3)

                    metric_items = list(
                        backtest_metrics.items()
                    )

                    for index, (metric, value) in enumerate(
                        metric_items
                    ):

                        with metric_columns[
                            index % 3
                        ]:

                            if isinstance(value, (int, float)):

                                if "accuracy" in metric.lower():
                                    display_value = f"{value:.2f}%"

                                elif "brier" in metric.lower():
                                    display_value = f"{value:.4f}"

                                else:
                                    display_value = str(value)

                            else:
                                display_value = str(value)

                            st.metric(
                                label=metric,
                                value=display_value,
                            )

                else:

                    st.warning(
                        "Backtest metrics could not be displayed."
                    )

                # --------------------------------------
                # BACKTEST DIAGNOSTICS
                # --------------------------------------

                st.divider()

                st.subheader(
                    "🔬 Backtest Diagnostics"
                )

                if isinstance(diagnostics, dict):

                    outcomes = diagnostics.get(
                        "outcomes",
                        pd.DataFrame(),
                    )

                    confidence = diagnostics.get(
                        "confidence",
                        pd.DataFrame(),
                    )

                    team_performance = diagnostics.get(
                        "team_performance",
                        pd.DataFrame(),
                    )

                    incorrect_predictions = diagnostics.get(
                        "incorrect_predictions",
                        pd.DataFrame(),
                    )

                    skipped_fixtures = diagnostics.get(
                        "skipped_fixtures",
                        pd.DataFrame(),
                    )

                    # OUTCOME PERFORMANCE

                    st.markdown(
                        "### 🎯 Outcome Performance"
                    )

                    if not outcomes.empty:

                        st.dataframe(
                            outcomes,
                            use_container_width=True,
                            hide_index=True,
                        )

                    else:

                        st.info(
                            "No outcome diagnostics available."
                        )

                    # CONFIDENCE PERFORMANCE

                    st.markdown(
                        "### 🧠 Confidence Analysis"
                    )

                    if not confidence.empty:

                        st.dataframe(
                            confidence,
                            use_container_width=True,
                            hide_index=True,
                        )

                    else:

                        st.info(
                            "No confidence diagnostics available."
                        )

                    # TEAM PERFORMANCE

                    st.markdown(
                        "### 🏟️ Team Performance"
                    )

                    if not team_performance.empty:

                        st.dataframe(
                            team_performance,
                            use_container_width=True,
                            hide_index=True,
                        )

                    else:

                        st.info(
                            "No team performance data available."
                        )

                    # INCORRECT PREDICTIONS

                    with st.expander(
                        "❌ View Incorrect Predictions",
                        expanded=False,
                    ):

                        if not incorrect_predictions.empty:

                            st.write(
                                f"Incorrect predictions: "
                                f"{len(incorrect_predictions)}"
                            )

                            st.dataframe(
                                incorrect_predictions,
                                use_container_width=True,
                                hide_index=True,
                            )

                        else:

                            st.success(
                                "No incorrect predictions recorded."
                            )

                    # SKIPPED FIXTURES

                    with st.expander(
                        "⚠️ View Skipped Fixtures",
                        expanded=False,
                    ):

                        if not skipped_fixtures.empty:

                            st.warning(
                                f"Skipped fixtures: "
                                f"{len(skipped_fixtures)}"
                            )

                            st.dataframe(
                                skipped_fixtures,
                                use_container_width=True,
                                hide_index=True,
                            )

                        else:

                            st.success(
                                "All eligible fixtures were tested."
                            )

                else:

                    st.warning(
                        "Diagnostics data is unavailable."
                    )

                # --------------------------------------
                # HISTORICAL CALIBRATION
                # --------------------------------------

                st.divider()

                st.subheader(
                    "🎯 Historical Calibration"
                )

                if isinstance(calibration, dict):

                    summary = calibration.get(
                        "summary",
                        {},
                    )

                    bands = calibration.get(
                        "bands",
                        pd.DataFrame(),
                    )

                    reliability = calibration.get(
                        "reliability",
                        pd.DataFrame(),
                    )

                    # CALIBRATION SUMMARY

                    st.markdown(
                        "### 📊 Calibration Summary"
                    )

                    if isinstance(summary, dict) and summary:

                        summary_columns = st.columns(3)

                        summary_items = list(
                            summary.items()
                        )

                        for index, (metric, value) in enumerate(
                            summary_items
                        ):

                            with summary_columns[
                                index % 3
                            ]:

                                if "accuracy" in metric.lower():
                                    display_value = f"{value:.2f}%"

                                elif "brier" in metric.lower():
                                    display_value = f"{value:.4f}"

                                else:
                                    display_value = str(value)

                                st.metric(
                                    label=metric,
                                    value=display_value,
                                )

                    # PROBABILITY BANDS

                    st.markdown(
                        "### 📈 Probability Calibration Bands"
                    )

                    if isinstance(bands, pd.DataFrame):

                        if not bands.empty:

                            st.dataframe(
                                bands,
                                use_container_width=True,
                                hide_index=True,
                            )

                        else:

                            st.info(
                                "No probability band results available."
                            )

                    # RELIABILITY ANALYSIS

                    st.markdown(
                        "### 🔍 Reliability Analysis"
                    )

                    if isinstance(reliability, pd.DataFrame):

                        if not reliability.empty:

                            st.dataframe(
                                reliability,
                                use_container_width=True,
                                hide_index=True,
                            )

                        else:

                            st.info(
                                "No reliability results available."
                            )

                    else:

                        st.info(
                            "Reliability data is unavailable."
                        )

                else:

                    st.warning(
                        "Historical calibration data is unavailable."
                    )

            except Exception as error:

                st.error(
                    "Backtesting could not be completed."
                )

                st.exception(error)

 


# --------------------------------------------------
# GLOBAL ERROR HANDLING
# --------------------------------------------------

except Exception as error:

    st.error(
        "Project Tsukuyomi encountered a data "
        "or loading error."
    )

    st.exception(error)


# --------------------------------------------------
# APPLICATION FOOTER
# --------------------------------------------------

st.divider()

st.markdown(
    """
    <div style="text-align:center; padding:20px;">
        <h2>🌙 PROJECT TSUKUYOMI</h2>
        <p>THE ART OF FOOTBALL FORESIGHT</p>
        <small>
            V1.9 Prediction Engine |
            Statistical Intelligence |
            Historical Calibration
        </small>
    </div>
    """,
    unsafe_allow_html=True,
)

