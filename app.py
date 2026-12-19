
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
# THEME AND ANIMATED HEADER
# --------------------------------------------------

st.markdown("""
<style>

.stApp,
[data-testid="stAppViewContainer"] {
    background-color: #050505;
    color: #F5F5F5;
}

[data-testid="stHeader"] {
    background: #050505;
}

[data-testid="stSidebar"] {
    background-color: #111111;
}

[data-testid="stSidebar"] * {
    color: #F5F5F5;
}

.block-container {
    padding-top: 1.4rem;
    padding-bottom: 2rem;
}

[data-testid="stMetric"] {
    background: #151515;
    border: 1px solid #303030;
    padding: 12px;
    border-radius: 12px;
}

[data-baseweb="select"] > div {
    background-color: #171717;
    color: white;
    border-color: #444444;
}

[data-testid="stExpander"] {
    background-color: #111111;
    border: 1px solid #303030;
    border-radius: 10px;
}

.stButton > button {
    background-color: #242424;
    color: white;
    border: 1px solid #666666;
    border-radius: 8px;
}

.stButton > button:hover {
    border-color: white;
    color: white;
}

hr {
    border-color: #333333;
}

.tsukuyomi-header {
    text-align: center;
    padding: 22px 5px 25px;
}

.moon {
    font-size: 48px;
    display: inline-block;
    animation: moonPulse 3s ease-in-out infinite;
    filter: drop-shadow(0 0 10px silver);
}

.tsukuyomi-title {
    font-size: clamp(25px, 5vw, 48px);
    font-weight: 900;
    letter-spacing: 3px;
    color: #eeeeee;
    text-shadow: 0 0 12px #777777;
    animation: silverShimmer 5s ease-in-out infinite;
    margin: 8px 0;
}

.eye {
    display: inline-block;
    color: #ff1717;
    font-size: 0.85em;
    text-shadow: 0 0 8px red;
    animation: eyePulse 2s ease-in-out infinite;
}

.subtitle {
    color: #999999;
    font-size: 11px;
    letter-spacing: 4px;
    margin-top: 12px;
}

@keyframes moonPulse {
    0%, 100% {
        transform: scale(1);
        filter: drop-shadow(0 0 5px #888888);
    }
    50% {
        transform: scale(1.12);
        filter: drop-shadow(0 0 18px white);
    }
}

@keyframes silverShimmer {
    0%, 100% {
        text-shadow: 0 0 8px #777777;
    }
    50% {
        text-shadow: 0 0 22px white;
    }
}

@keyframes eyePulse {
    0%, 100% {
        color: #aa0000;
        text-shadow: 0 0 5px red;
    }
    50% {
        color: #ff7777;
        text-shadow: 0 0 18px red;
    }
}

</style>

<div class="tsukuyomi-header">
    <div class="moon">☾</div>
    <div class="tsukuyomi-title">
        PR<span class="eye">◉</span>JECT
        TSUKUY<span class="eye">◉</span>MI
    </div>
    <div class="subtitle">
        THE ART OF FOOTBALL FORESIGHT
    </div>
</div>
""", unsafe_allow_html=True)


# --------------------------------------------------
# LEAGUE SELECTION
# --------------------------------------------------

st.subheader("⚽ Select Competition")

league_names = (
    list(LEAGUES.keys())
    if isinstance(LEAGUES, dict)
    else list(LEAGUES)
)


def league_flag(league):
    if isinstance(LEAGUE_FLAGS, dict):
        return LEAGUE_FLAGS.get(league, "🌍")
    return "🌍"


selected_league = st.selectbox(
    "Choose league",
    league_names,
    format_func=lambda name: (
        f"{league_flag(name)}  {name}"
    ),
)


# --------------------------------------------------
# DATA SOURCE SETTINGS
# --------------------------------------------------

st.sidebar.title("🌙 Tsukuyomi Controls")

data_mode = st.sidebar.radio(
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


# --------------------------------------------------
# DATA INTELLIGENCE DISPLAY
# --------------------------------------------------

def show_audit_report(report):

    st.markdown(
        f"#### {report['label']}"
    )

    summary = format_audit_report(report)

    st.dataframe(
        summary,
        use_container_width=True,
        hide_index=True,
    )

    if report["status"] == "CLEAN":

        st.success(
            f"{report['label']}: No raw-data issues detected."
        )

    elif report["status"] == "WARNING":

        st.warning(
            f"{report['label']}: Data-quality issues detected."
        )

    else:

        st.error(
            f"{report['label']}: Audit failed."
        )

    if report["issues"]:

        with st.expander(
            f"View {report['label']} audit findings"
        ):

            for issue in report["issues"]:
                st.write(f"• {issue}")

    if report["missing_columns"]:

        st.error(
            "Missing columns: "
            + ", ".join(report["missing_columns"])
        )


# --------------------------------------------------
# MAIN APPLICATION
# --------------------------------------------------

try:

    # ----------------------------------------------
    # PROMOTION FEEDER DATA
    # ----------------------------------------------

    promoted_previous = None

    try:

        promoted_previous = fetch_feeder_data(
            selected_league
        )

    except Exception as error:

        st.warning(
            f"Promotion feeder data could not be loaded: {error}"
        )

    if (
        promoted_previous is not None
        and not promoted_previous.empty
    ):

        st.sidebar.success(
            "Promotion bridge: feeder history loaded."
        )

    else:

        st.sidebar.info(
            "Promotion bridge: no feeder history assigned "
            "to this competition."
        )

    # ----------------------------------------------
    # RAW DATA VARIABLES
    # ----------------------------------------------

    previous_raw = None
    current_raw = None
    supplement_raw = None

    # ----------------------------------------------
    # DATA LOADING
    # ----------------------------------------------

    if data_mode == "Automatic":

        with st.spinner("Loading league data..."):

            previous_raw, current_raw = (
                fetch_automatic_raw_data(
                    selected_league
                )
            )

    elif data_mode == "Automatic + Manual Supplement":

        with st.spinner("Loading automatic league data..."):

            previous_raw, current_raw = (
                fetch_automatic_raw_data(
                    selected_league
                )
            )

        st.subheader(
            "Upload Current Season Supplement"
        )

        supplement_file = st.file_uploader(
            "Upload additional current-season CSV",
            type=["csv"],
            key=f"supplement_{selected_league}",
        )

        if supplement_file is not None:

            supplement_raw = pd.read_csv(
                supplement_file
            )

    elif data_mode == "Manual Only":

        st.subheader("Upload League Data")

        previous_file = st.file_uploader(
            "Previous season results CSV",
            type=["csv"],
            key=f"previous_{selected_league}",
        )

        current_file = st.file_uploader(
            "Current season results CSV",
            type=["csv"],
            key=f"current_{selected_league}",
        )

        if (
            previous_file is not None
            and current_file is not None
        ):

            previous_raw = pd.read_csv(
                previous_file
            )

            current_raw = pd.read_csv(
                current_file
            )

    # ----------------------------------------------
    # DATA AVAILABILITY
    # ----------------------------------------------

    if previous_raw is None or current_raw is None:

        st.info(
            "Upload or load both previous-season and "
            "current-season data to continue."
        )

        st.stop()

    # ----------------------------------------------
    # PHASE 1: RAW DATA INTELLIGENCE
    # ----------------------------------------------

    st.divider()

    st.subheader(
        "🧠 Phase 1 — Data Intelligence"
    )

    st.caption(
        "Raw records are inspected before normalization. "
        "This audit does not modify V1.9 calculations."
    )

    previous_audit = audit_raw_data(
        previous_raw,
        "Previous Season",
    )

    current_audit = audit_raw_data(
        current_raw,
        "Current Season",
    )

    show_audit_report(previous_audit)

    show_audit_report(current_audit)

    if supplement_raw is not None:

        supplement_audit = audit_raw_data(
            supplement_raw,
            "Manual Supplement",
        )

        show_audit_report(supplement_audit)

    # ----------------------------------------------
    # DATA NORMALIZATION
    # ----------------------------------------------

    previous = normalize_csv(
        previous_raw
    )

    current = normalize_csv(
        current_raw
    )

    if supplement_raw is not None:

        current = merge_uploaded(
            current,
            supplement_raw,
        )

    # ----------------------------------------------
    # DATA VALIDATION
    # ----------------------------------------------

    if previous.empty or current.empty:

        st.error(
            "One of the datasets contains no usable matches."
        )

        st.stop()

    required_columns = [
        "Date",
        "HomeTeam",
        "AwayTeam",
        "FTHG",
        "FTAG",
    ]

    missing_previous = [
        col for col in required_columns
        if col not in previous.columns
    ]

    missing_current = [
        col for col in required_columns
        if col not in current.columns
    ]

    if missing_previous or missing_current:

        st.error(
            "Required columns are missing. "
            "Check the uploaded CSV files."
        )

        st.stop()

    # ----------------------------------------------
    # DATA INTEGRITY
    # ----------------------------------------------

    st.divider()

    st.subheader("📊 Data Integrity")

    col1, col2, col3 = st.columns(3)

    with col1:

        st.metric(
            "Historical matches",
            len(previous),
        )

    with col2:

        st.metric(
            "Current season matches",
            len(current),
        )

    with col3:

        combined = pd.concat(
            [previous, current],
            ignore_index=True,
        )

        duplicate_count = combined.duplicated(
            subset=[
                "Date",
                "HomeTeam",
                "AwayTeam",
            ]
        ).sum()

        st.metric(
            "Duplicate fixtures",
            int(duplicate_count),
        )

    # ----------------------------------------------
    # TEAM COVERAGE
    # ----------------------------------------------

    teams = sorted(
        set(current["HomeTeam"].dropna())
        | set(current["AwayTeam"].dropna())
    )

    st.subheader("🏟️ Team Coverage")

    st.write(
        f"**{len(teams)} teams detected** "
        "in the current-season dataset."
    )

    # ----------------------------------------------
    # PHASE 2: TEAM INTELLIGENCE
    # ----------------------------------------------

    st.divider()

    st.subheader("🧠 Phase 2 — Team Intelligence")

    st.caption(
        "Each team is assessed independently before "
        "the evidence is combined at fixture level. "
        "V1.9 prediction mathematics remain unchanged."
    )

    try:

        team_reports = assess_teams(
            previous=previous,
            current=current,
            feeder=promoted_previous,
        )

        if team_reports.empty:

            st.warning(
                "Team Intelligence could not find "
                "usable team records."
            )

        else:

            sufficient = team_reports[
                team_reports["Evidence Status"]
                == "INITIAL EVIDENCE REQUIREMENTS MET"
            ]

            limited = team_reports[
                team_reports["Evidence Status"]
                == "EVIDENCE LIMITATIONS"
            ]

            abstained = team_reports[
                team_reports["Evidence Status"]
                .str.startswith("ABSTAIN")
            ]

            c1, c2, c3 = st.columns(3)

            with c1:

                st.metric(
                    "Evidence requirements met",
                    len(sufficient),
                )

            with c2:

                st.metric(
                    "Evidence limitations",
                    len(limited),
                )

            with c3:

                st.metric(
                    "Abstentions",
                    len(abstained),
                )

            st.markdown(
                "### Independent Team Assessments"
            )

            st.dataframe(
                team_reports,
                use_container_width=True,
                hide_index=True,
            )

            st.markdown(
                "### Inspect Individual Team"
            )

            selected_team = st.selectbox(
                "Choose a team to inspect",
                team_reports["Team"].tolist(),
                key="team_intelligence_selection",
            )

            selected_report = team_reports[
                team_reports["Team"] == selected_team
            ]

            if not selected_report.empty:

                report = selected_report.iloc[0]

                st.markdown(
                    f"#### {selected_team}"
                )

                c1, c2, c3 = st.columns(3)

                with c1:

                    st.metric(
                        "Historical matches",
                        int(report["Historical Matches"]),
                    )

                with c2:

                    st.metric(
                        "Current matches",
                        int(report["Current Matches"]),
                    )

                with c3:

                    st.metric(
                        "Feeder matches",
                        int(report["Feeder Matches"]),
                    )

                st.markdown(
                    "**Home evidence — last five home matches**"
                )

                st.write(
                    f'Coverage: {report["Recent Home Matches"]}'
                )

                st.write(
                    f'W-D-L: {report["Home W-D-L"]}'
                )

                st.write(
                    f'Goals scored: {report["Home Goals For"]}'
                )

                st.write(
                    f'Goals conceded: {report["Home Goals Against"]}'
                )

                st.write(
                    f'Average scored: {report["Home Average For"]}'
                )

                st.write(
                    f'Average conceded: {report["Home Average Against"]}'
                )

                st.write(
                    f'Recent scores: {report["Home Recent Scores"]}'
                )

                st.markdown(
                    "**Away evidence — last five away matches**"
                )

                st.write(
                    f'Coverage: {report["Recent Away Matches"]}'
                )

                st.write(
                    f'W-D-L: {report["Away W-D-L"]}'
                )

                st.write(
                    f'Goals scored: {report["Away Goals For"]}'
                )

                st.write(
                    f'Goals conceded: {report["Away Goals Against"]}'
                )

                st.write(
                    f'Average scored: {report["Away Average For"]}'
                )

                st.write(
                    f'Average conceded: {report["Away Average Against"]}'
                )

                st.write(
                    f'Recent scores: {report["Away Recent Scores"]}'
                )

                st.markdown("**Evidence conclusion**")

                st.write(
                    report["Evidence Status"]
                )

                st.write(
                    "Limitations: "
                    + report["Limitations"]
                )

    except Exception as error:

        st.error(
            "Team Intelligence assessment failed."
        )

        st.exception(error)

    # --------------------------------------------------
    # PHASE 3 — FIXTURE INTELLIGENCE
    # --------------------------------------------------

    st.divider()
    st.header("⚽ Phase 3 — Fixture Intelligence")

    st.caption(
        "Combined Intelligence: calculate probabilities, "
        "inspect evidence, and abstain when evidence is insufficient."
    )

    fixture_teams = sorted(
        team_reports["Team"].dropna().astype(str).unique().tolist()
    )

    if len(fixture_teams) < 2:
        st.warning("At least two teams are required for fixture analysis.")

    else:
        home_col, away_col = st.columns(2)

        with home_col:
            home_team = st.selectbox(
                "🏠 Home Team",
                fixture_teams,
                key="phase3_home_team",
            )

        away_options = [
            team for team in fixture_teams
            if team != home_team
        ]

        with away_col:
            away_team = st.selectbox(
                "✈️ Away Team",
                away_options,
                key="phase3_away_team",
            )

        analyse_fixture = st.button(
            "🧠 Analyse Fixture",
            key="phase3_analyse_fixture",
            type="primary",
            use_container_width=True,
        )

        if analyse_fixture:

            try:
                home_report = team_reports[
                    team_reports["Team"] == home_team
                ].iloc[0]

                away_report = team_reports[
                    team_reports["Team"] == away_team
                ].iloc[0]

                fixture_engine = TsukuyomiV19(
                    previous=previous,
                    current=current,
                    promoted_previous=promoted_previous,
                )

                
                prediction = fixture_engine.predict(
                    home_team,
                    away_team,
                )

                confidence_result = assess_fixture_confidence(
                    home_report=home_report,
                    away_report=away_report,
                    prediction=prediction,
                )

                st.subheader(
                    f"{home_team} vs {away_team}"
                )

                # ------------------------------------------
                # TEAM EVIDENCE COMPARISON
                # ------------------------------------------

                st.markdown("### Team Evidence Comparison")

                evidence_col1, evidence_col2 = st.columns(2)

                with evidence_col1:
                    st.markdown(f"**🏠 {home_team}**")
                    st.write(
                        "Evidence:",
                        home_report.get("Evidence Status", "Unknown"),
                    )
                    st.write(
                        "Home form:",
                        home_report.get("Home Form Status", "Unknown"),
                    )
                    st.write(
                        "Limitations:",
                        home_report.get("Limitations", "Unknown"),
                    )

                with evidence_col2:
                    st.markdown(f"**✈️ {away_team}**")
                    st.write(
                        "Evidence:",
                        away_report.get("Evidence Status", "Unknown"),
                    )
                    st.write(
                        "Away form:",
                        away_report.get("Away Form Status", "Unknown"),
                    )
                    st.write(
                        "Limitations:",
                        away_report.get("Limitations", "Unknown"),
                    )

                # ------------------------------------------
                # V1.9 PROBABILITY OUTPUT
                # ------------------------------------------

                st.markdown("### V1.9 Prediction Probabilities")

                probability_col1, probability_col2 = st.columns(2)

                with probability_col1:
                    st.metric(
                        f"{home_team} Win",
                        f"{prediction['home_win'] * 100:.1f}%",
                    )
                    st.metric(
                        "Draw",
                        f"{prediction['draw'] * 100:.1f}%",
                    )
                    st.metric(
                        f"{away_team} Win",
                        f"{prediction['away_win'] * 100:.1f}%",
                    )

                with probability_col2:
                    st.metric(
                        f"{home_team} Expected Goals",
                        prediction["home_xg"],
                    )
                    st.metric(
                        f"{away_team} Expected Goals",
                        prediction["away_xg"],
                    )
                    st.metric(
                        "Most Likely Outcome",
                        prediction["most_likely"],
                    )

                market_col1, market_col2, market_col3 = st.columns(3)

                with market_col1:
                    st.metric(
                        "Over 2.5 Goals",
                        f"{prediction['over_2_5'] * 100:.1f}%",
                    )

                with market_col2:
                    st.metric(
                        "Under 3.5 Goals",
                        f"{prediction['under_3_5'] * 100:.1f}%",
                    )

                with market_col3:
                    st.metric(
                        "BTTS — Yes",
                        f"{prediction['btts_yes'] * 100:.1f}%",
                    )

                # ------------------------------------------
                # INITIAL INTELLIGENCE FILTER
                # ------------------------------------------

                def evidence_is_sufficient(report):

                    status = str(
                        report.get("Evidence Status", "")
                    ).upper()

                    limitations = str(
                        report.get("Limitations", "")
                    ).strip().lower()

                    no_limitations = limitations in (
                        "",
                        "none",
                        "none detected",
                        "nan",
                    )

                    return (
                        "MET" in status
                        and no_limitations
                    )

                home_ready = evidence_is_sufficient(home_report)
                away_ready = evidence_is_sufficient(away_report)

                st.markdown("### Intelligence Assessment")

                # ------------------------------------------
                # PHASE 4 — CONFIDENCE ENGINE
                # ------------------------------------------

                st.markdown("### 🌙 Phase 4 — Confidence Engine")

                # ------------------------------------------
                # PHASE 4.1 — STATISTICAL STRENGTH
                # ------------------------------------------

                statistical = confidence_result["Statistical Strength"]

                st.markdown("#### 📊 Statistical Strength")

                if statistical.get("Status") == "DESCRIPTIVE — NOT CALIBRATED":

                    st.write(
                        "Leading outcome:",
                        statistical["Leading Outcome"],
                    )

                    st.metric(
                        "Leading probability",
                        f'{statistical["Leading Probability"]:.2f}%',
                    )

                    st.metric(
                        "Second probability",
                        f'{statistical["Second Probability"]:.2f}%',
                    )

                    st.metric(
                        "Probability gap",
                        f'{statistical["Probability Gap"]:.2f} percentage points',
                    )

                    st.caption(
                        "Descriptive probability analysis only. "
                        "Historical calibration is still required."
                    )

                else:
                    st.warning(
                        "Statistical strength is unavailable."
                    )

                st.write(
                    "Evidence Gate:",
                    confidence_result["Evidence Gate"],
                )

                st.write(
                    "Matchup Assessment:",
                    confidence_result["Matchup Assessment"],
                )

                st.write(
                    "Probability Profile:",
                    confidence_result["Probability Profile"],
                )

                st.write(
                    "Decision:",
                    confidence_result["Decision"],
                )

                if confidence_result["Reasons"]:
                    st.warning("Assessment limitations")

                    for reason in confidence_result["Reasons"]:
                        st.write(f"• {reason}")

                if confidence_result["Diagnostics"]:
                    with st.expander("Confidence Diagnostics"):
                        st.json(confidence_result["Diagnostics"])

                if home_ready and away_ready:

                    st.success(
                        "INITIAL EVIDENCE REQUIREMENTS MET"
                    )

                    st.write(
                        "Both teams meet the current initial "
                        "evidence requirements. The fixture can "
                        "proceed to further confidence assessment."
                    )

                else:

                    st.warning(
                        "ABSTAIN — INSUFFICIENT EVIDENCE"
                    )

                    if not home_ready:
                        st.write(
                            f"• {home_team}: evidence requirements "
                            "not fully met."
                        )

                    if not away_ready:
                        st.write(
                            f"• {away_team}: evidence requirements "
                            "not fully met."
                        )

                st.caption(
                    "Important: V1.9 probabilities are model outputs, "
                    "not confidence ratings or guarantees."
                )

            except Exception as error:

                st.error("Fixture analysis encountered an error.")
                st.exception(error)

    # ----------------------------------------------
    # PROMOTION BRIDGE DIAGNOSTICS
    # ----------------------------------------------

    st.divider()

    st.subheader(
        "🌉 Promotion Bridge Diagnostics"
    )

    try:

        diagnostic_engine = TsukuyomiV19(
            previous=previous,
            current=current,
            promoted_previous=promoted_previous,
        )

        promotion_report = (
            diagnostic_engine.get_promotion_diagnostics()
        )

        if promotion_report.empty:

            st.info(
                "No promoted teams require feeder diagnostics "
                "for this competition."
            )

        else:

            st.dataframe(
                promotion_report,
                use_container_width=True,
                hide_index=True,
            )

            status = (
                promotion_report["Status"]
                .astype("string")
                .str.strip()
            )

            successful = status.eq(
                "Successfully seeded"
            ).sum()

            established = status.eq(
                "Already in destination league"
            ).sum()

            needs_attention = ~status.isin([
                "Successfully seeded",
                "Already in destination league",
            ])

            attention_count = int(
                needs_attention.sum()
            )

            c1, c2, c3 = st.columns(3)

            with c1:

                st.metric(
                    "Successfully seeded",
                    int(successful),
                )

            with c2:

                st.metric(
                    "Already in league",
                    int(established),
                )

            with c3:

                st.metric(
                    "Requiring attention",
                    attention_count,
                )

            if attention_count == 0:

                st.success(
                    "All teams passed promotion bridge classification."
                )

            else:

                st.warning(
                    f"{attention_count} team(s) require investigation."
                )

                st.dataframe(
                    promotion_report.loc[
                        needs_attention
                    ],
                    use_container_width=True,
                    hide_index=True,
                )

    except Exception as error:

        st.error(
            "Promotion diagnostics could not be generated."
        )

        st.exception(error)

    # ----------------------------------------------
    # BACKTESTING LABORATORY
    # ----------------------------------------------

    
    # ----------------------------------------------
    # BACKTESTING LABORATORY
    # ----------------------------------------------

    st.divider()

    st.subheader("🧪 Backtesting Laboratory")

    st.write(
        "Test Tsukuyomi against completed historical "
        "matches using chronological predictions."
    )

    st.caption(
        "Each matchday is tested using only results "
        "available before that matchday."
    )

    if st.button(
        "🧪 RUN HISTORICAL BACKTEST",
        use_container_width=True,
    ):

        try:

            with st.spinner(
                "Running historical simulations..."
            ):

                backtest_results = run_backtest(
                    previous,
                    current,
                    promoted_previous=promoted_previous,
                )

                metrics = evaluate_backtest(
                    backtest_results
                )

                diagnostics = generate_diagnostics(
                    backtest_results
                )

            st.success(
                "Historical backtest and diagnostics completed."
            )

            st.markdown(
                "### Backtest Performance"
            )

            c1, c2, c3 = st.columns(3)

            with c1:

                st.metric(
                    "Matches Tested",
                    metrics["Matches tested"],
                )

            with c2:

                st.metric(
                    "1X2 Accuracy",
                    f'{metrics["1X2 accuracy"]:.2f}%',
                )

            with c3:

                st.metric(
                    "1X2 Brier Score",
                    metrics["1X2 Brier score"],
                )

            st.markdown(
                "### Market Performance"
            )

            c1, c2, c3 = st.columns(3)

            with c1:

                st.metric(
                    "Over 2.5 Brier",
                    metrics["Over 2.5 Brier score"],
                )

            with c2:

                st.metric(
                    "Under 3.5 Brier",
                    metrics["Under 3.5 Brier score"],
                )

            with c3:

                st.metric(
                    "BTTS Brier",
                    metrics["BTTS Brier score"],
                )

            st.caption(
                "For Brier scores, lower is better. "
                "Zero represents perfect predictions."
            )

            st.divider()

            st.markdown(
                "## 🔬 Prediction Diagnostics"
            )

            st.markdown(
                "### 1. Home / Draw / Away Performance"
            )

            st.dataframe(
                diagnostics["outcomes"],
                use_container_width=True,
                hide_index=True,
            )

            st.markdown(
                "### 2. Confidence-Level Performance"
            )

            st.caption(
                "Shows whether stronger probability estimates "
                "are translating into more correct predictions."
            )

            st.dataframe(
                diagnostics["confidence"],
                use_container_width=True,
                hide_index=True,
            )

            st.markdown(
                "### 3. Team Prediction Performance"
            )

            st.dataframe(
                diagnostics["team_performance"],
                use_container_width=True,
                hide_index=True,
            )

            st.markdown(
                "### 4. Incorrect Predictions"
            )

            incorrect = diagnostics[
                "incorrect_predictions"
            ]

            st.metric(
                "Incorrect predictions",
                len(incorrect),
            )

            with st.expander(
                "View Incorrect Predictions"
            ):

                if incorrect.empty:

                    st.success(
                        "No incorrect predictions."
                    )

                else:

                    st.dataframe(
                        incorrect,
                        use_container_width=True,
                        hide_index=True,
                    )

            st.markdown(
                "### 5. Skipped Fixtures"
            )

            skipped = diagnostics[
                "skipped_fixtures"
            ]

            st.metric(
                "Skipped fixtures",
                len(skipped),
            )

            with st.expander(
                "View Skipped Fixtures and Reasons"
            ):

                if skipped.empty:

                    st.success(
                        "No fixtures were skipped."
                    )

                else:

                    st.dataframe(
                        skipped,
                        use_container_width=True,
                        hide_index=True,
                    )

            with st.expander(
                "View All Historical Backtest Predictions"
            ):

                st.dataframe(
                    backtest_results,
                    use_container_width=True,
                    hide_index=True,
                )

        except Exception as error:

            st.error(
                "The historical backtest encountered an error."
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
