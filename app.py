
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
# MAIN APPLICATION
# --------------------------------------------------

try:
    # --------------------------------------------------
    # DATA LOADING
    # --------------------------------------------------

    st.divider()

    st.markdown(
        '<h3 class="section-title">🧠 Phase 1 — Data Intelligence</h3>',
        unsafe_allow_html=True,
    )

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

        with st.spinner("Loading competition data..."):

            automatic_previous, automatic_current = (
                fetch_automatic_raw_data(selected_league)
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
        st.warning("Previous season data is empty.")

    if current_data.empty:
        st.warning("Current season data is empty.")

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

    with st.expander("Previous Season Audit", expanded=True):

        show_audit_report(previous_audit)

    with st.expander("Current Season Audit", expanded=True):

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
        int(duplicate_previous + duplicate_current),
    )

    # --------------------------------------------------
    # TEAM COVERAGE
    # --------------------------------------------------

    st.subheader("🏟️ Team Coverage")

    if not current_data.empty:

        home_teams = set(
            current_data["HomeTeam"].dropna().unique()
        )

        away_teams = set(
            current_data["AwayTeam"].dropna().unique()
        )

        detected_teams = sorted(
            home_teams.union(away_teams)
        )

        st.metric(
            "Teams detected",
            len(detected_teams),
        )

        with st.expander("View detected teams"):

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

    if feeder_previous is not None and not feeder_previous.empty:

        st.success(
            f"Feeder history loaded: {len(feeder_previous)} matches."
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
        '<h3 class="section-title">🧠 Phase 2 — Team Intelligence</h3>',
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

            if team_reports is not None and not team_reports.empty:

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
        '<h3 class="section-title">🧠 Phase 3 — Fixture Intelligence</h3>',
        unsafe_allow_html=True,
    )

    if (
        team_reports.empty
        or "Team" not in team_reports.columns
    ):

        st.warning(
            "Fixture analysis requires valid Team Intelligence reports."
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
                "At least two teams are required for fixture analysis."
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

                if home_matches.empty or away_matches.empty:

                    st.error(
                        "Team evidence reports could not be retrieved."
                    )

                else:

                    home_report = home_matches.iloc[0].to_dict()
                    away_report = away_matches.iloc[0].to_dict()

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
                        "### 🧠 Team Evidence Comparison"
                    )

                    comparison_col1, comparison_col2 = (
                        st.columns(2)
                    )

                    with comparison_col1:

                        st.markdown(f"**{home_team}**")

                        for key, value in home_report.items():

                            if key != "Team":
                                st.write(f"{key}: {value}")

                    with comparison_col2:

                        st.markdown(f"**{away_team}**")

                        for key, value in away_report.items():

                            if key != "Team":
                                st.write(f"{key}: {value}")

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

                        st.write(
                            "**Both Teams to Score:**",
                            f"{prediction.get('btts', 0) * 100:.1f}%",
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

                        st.write("**Decision:**", decision)

                        # ----------------------------------
                        # CONFIDENCE REASONS
                        # ----------------------------------

                        reasons = confidence_result.get(
                            "Reasons",
                            [],
                        )

                        if reasons:

                            st.markdown("#### Assessment Reasons")

                            for reason in reasons:

                                st.warning(str(reason))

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
                        
                        # PHASE 4.1 — STATISTICAL STRENGTH
                        # ----------------------------------

                        st.divider()

                        st.markdown(
                            "### 📊 Phase 4.1 — Statistical Strength"
                        )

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
 --------------------------------------------------
    # PROMOTION BRIDGE DIAGNOSTICS
    # --------------------------------------------------

    st.divider()

    st.markdown(
        "### 🌉 Promotion Bridge Diagnostics"
    )

    if feeder_previous is not None and not feeder_previous.empty:

        st.success(
            "Feeder competition history is available."
        )

        bridge_col1, bridge_col2 = st.columns(2)

        bridge_col1.metric(
            "Feeder matches",
            len(feeder_previous),
        )

        feeder_teams = set(
            feeder_previous["HomeTeam"].dropna().unique()
        ).union(
            set(
                feeder_previous["AwayTeam"].dropna().unique()
            )
        )

        bridge_col2.metric(
            "Feeder teams",
            len(feeder_teams),
        )

        with st.expander("View feeder competition teams"):

            st.write(sorted(feeder_teams))

    else:

        st.info(
            "Promotion bridge diagnostics are unavailable "
            "because no feeder history was loaded."
        )

    # --------------------------------------------------
    # BACKTESTING LABORATORY
    # --------------------------------------------------

    st.divider()

    st.subheader("🧪 Backtesting Laboratory")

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
                # BACKTEST PERFORMANCE
                # --------------------------------------

                st.success(
                    "Historical backtest completed."
                )

                st.markdown(
                    "#### 📊 Backtest Performance"
                )

                if isinstance(backtest_metrics, dict):

                    metric_columns = st.columns(
                        min(len(backtest_metrics), 4)
                    )

                    for index, (name, value) in enumerate(
                        backtest_metrics.items()
                    ):

                        with metric_columns[
                            index % len(metric_columns)
                        ]:

                            st.metric(
                                str(name),
                                str(value),
                            )

                else:

                    st.write(backtest_metrics)

                # --------------------------------------
                # BACKTEST RESULTS
                # --------------------------------------

                if isinstance(backtest_results, pd.DataFrame):

                    st.metric(
                        "Matches evaluated",
                        len(backtest_results),
                    )

                    with st.expander(
                        "View individual backtest results"
                    ):

                        st.dataframe(
                            backtest_results,
                            use_container_width=True,
                        )

                # --------------------------------------
                # PREDICTION DIAGNOSTICS
                # --------------------------------------

                st.markdown(
                    "#### 🔬 Prediction Diagnostics"
                )

                if isinstance(diagnostics, dict):

                    diagnostic_sections = [
                        ("outcomes", "Outcome Analysis"),
                        ("confidence_bands", "Confidence Bands"),
                        ("team_performance", "Team Performance"),
                        ("incorrect_predictions", "Incorrect Predictions"),
                        ("skipped_fixtures", "Skipped Fixtures"),
                    ]

                    for key, title in diagnostic_sections:

                        section_data = diagnostics.get(
                            key,
                            None,
                        )

                        if section_data is not None:

                            with st.expander(title):

                                if isinstance(
                                    section_data,
                                    pd.DataFrame,
                                ):

                                    if not section_data.empty:

                                        st.dataframe(
                                            section_data,
                                            use_container_width=True,
                                        )

                                    else:

                                        st.info(
                                            "No records available."
                                        )

                                else:

                                    st.write(section_data)

                else:

                    st.write(diagnostics)

                # --------------------------------------
                # PHASE 4.2 — PROBABILITY CALIBRATION
                # --------------------------------------

                st.divider()

                st.markdown(
                    "### 📈 Phase 4.2 — Probability Calibration"
                )

                st.caption(
                    "Calibration evaluates how closely predicted "
                    "probabilities correspond to observed outcomes. "
                    "It does not change prediction probabilities."
                )

                calibration_summary = calibration.get(
                    "summary",
                    {},
                )

                calibration_col1, calibration_col2, calibration_col3 = (
                    st.columns(3)
                )

                calibration_col1.metric(
                    "Matches evaluated",
                    str(
                        calibration_summary.get(
                            "Matches evaluated",
                            0,
                        )
                    ),
                )

                calibration_col2.metric(
                    "1X2 accuracy",
                    str(
                        calibration_summary.get(
                            "1X2 accuracy",
                            "Unavailable",
                        )
                    ),
                )

                calibration_col3.metric(
                    "1X2 Brier score",
                    str(
                        calibration_summary.get(
                            "1X2 Brier score",
                            "Unavailable",
                        )
                    ),
                )

                # --------------------------------------
                # RELIABILITY TABLE
                # --------------------------------------

                st.markdown(
                    "#### Reliability Analysis"
                )

                reliability = calibration.get(
                    "reliability",
                    pd.DataFrame(),
                )

                if (
                    isinstance(reliability, pd.DataFrame)
                    and not reliability.empty
                ):

                    st.dataframe(
                        reliability,
                        use_container_width=True,
                    )

                else:

                    st.info(
                        "There are not enough calibration "
                        "records to display reliability results."
                    )

                # --------------------------------------
                # COMPLETE PROBABILITY BANDS
                # --------------------------------------

                with st.expander(
                    "View All Probability Bands"
                ):

                    bands = calibration.get(
                        "bands",
                        pd.DataFrame(),
                    )

                    if (
                        isinstance(bands, pd.DataFrame)
                        and not bands.empty
                    ):

                        st.dataframe(
                            bands,
                            use_container_width=True,
                        )

                    else:

                        st.info(
                            "No probability-band records available."
                        )

                st.info(
                    "Calibration is currently descriptive and "
                    "covers 1X2 outcomes. No model weights or "
                    "confidence thresholds have been updated."
                )

            except Exception as error:

                st.error(
                    "Backtesting or calibration encountered an error."
                )

                st.exception(error)


# --------------------------------------------------
# APPLICATION ERROR HANDLER
# --------------------------------------------------

except Exception as error:

    st.error(
        "Project Tsukuyomi encountered a data or loading error."
    )

    st.exception(error)


# --------------------------------------------------
# FOOTER
# --------------------------------------------------

st.divider()

st.caption(
    "🌙 PROJECT TSUKUYOMI | "
    "V1.9 Prediction Engine | "
    "The Art of Football Foresight"
)

