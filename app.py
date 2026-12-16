
from __future__ import annotations

import pandas as pd
import streamlit as st

from data_sources import (
    LEAGUES,
    fetch_automatic_data,
    normalize_csv,
    merge_uploaded,
)
from tsukuyomi_engine import TsukuyomiV19


# --------------------------------------------------
# 1. PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="Project Tsukuyomi",
    page_icon="⚽",
    layout="wide",
    initial_sidebar_state="expanded",
)


# --------------------------------------------------
# 2. BLACK AND CHARCOAL THEME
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

</style>
""", unsafe_allow_html=True)


# --------------------------------------------------
# 3. APPLICATION HEADER
# --------------------------------------------------

st.title("🌙 PROJECT TSUKUYOMI")

st.caption(
    "Multi-League Football Prediction Platform | V1.9 Engine"
)


# --------------------------------------------------
# 4. COUNTRY FLAGS
# --------------------------------------------------

def league_flag(name):

    name = name.lower()

    if (
        "eng" in name
        or "premier league" in name
        or "championship" in name
    ):
        return "🇬🇧"

    elif "ger" in name or "bundesliga" in name:
        return "🇩🇪"

    elif "ita" in name or "serie a" in name:
        return "🇮🇹"

    elif "esp" in name or "la liga" in name:
        return "🇪🇸"

    elif "fra" in name or "ligue 1" in name:
        return "🇫🇷"

    elif "bel" in name or "pro league" in name:
        return "🇧🇪"

    elif "tur" in name or "super lig" in name:
        return "🇹🇷"

    elif "por" in name or "primeira" in name:
        return "🇵🇹"

    elif "ned" in name or "eredivisie" in name:
        return "🇳🇱"

    elif (
        "sau" in name
        or "ksa" in name
        or "saudi" in name
    ):
        return "🇸🇦"

    return "🌍"


# --------------------------------------------------
# 5. MAIN PAGE LEAGUE SELECTION
# --------------------------------------------------

st.subheader("Select Competition")

league = st.selectbox(
    "Choose your league",
    list(LEAGUES.keys()),
    index=0,
    format_func=lambda name: f"{league_flag(name)}  {name}",
)


# --------------------------------------------------
# 6. SIDEBAR DATA CENTRE
# --------------------------------------------------

with st.sidebar:

    st.header("Data Centre")

    st.divider()

    source_mode = st.radio(
        "Data input",
        [
            "Automatic current + manual history",
            "Manual only",
        ],
    )

    st.divider()

    st.caption(
        "Prediction engine: Tsukuyomi V1.9"
    )

    st.caption(
        "Markets: 1X2 | Over 2.5 | Under 3.5 | BTTS"
    )

    st.warning(
        "Probabilities are model estimates, "
        "not guaranteed match outcomes."
    )


# --------------------------------------------------
# 7. LOAD CURRENT-SEASON DATA
# --------------------------------------------------

st.subheader("1. Football data")

current = None
previous = None

if source_mode == "Automatic current + manual history":

    with st.spinner(
        f"Loading {league} current-season data..."
    ):

        try:

            previous, current = fetch_automatic_data(
                league
            )

            st.success(
                f"Current-season data loaded: "
                f"{len(current)} completed matches."
            )

        except Exception as exc:

            st.error(
                f"Automatic data unavailable: {exc}"
            )

            st.info(
                "You can upload current-season results manually."
            )


# --------------------------------------------------
# 8. HISTORICAL DATA
# --------------------------------------------------

st.subheader("2. Historical dataset")

if previous is not None:

    st.success(
        f"Saved historical data loaded automatically: "
        f"{len(previous)} matches."
    )

    with st.expander(
        "Optional: replace historical data manually"
    ):

        up_prev = st.file_uploader(
            "Upload replacement historical CSV",
            type=["csv"],
            key=f"previous_{league}",
        )

        if up_prev is not None:

            try:

                previous = normalize_csv(
                    pd.read_csv(up_prev)
                )

                st.success(
                    f"Replacement loaded: {len(previous)} matches."
                )

            except Exception as exc:

                st.error(
                    f"Historical CSV error: {exc}"
                )

else:

    st.warning(
        f"No saved historical file found for {league}."
    )

    up_prev = st.file_uploader(
        "Upload previous-season results CSV",
        type=["csv"],
        key=f"previous_{league}",
    )

    if up_prev is not None:

        try:

            previous = normalize_csv(
                pd.read_csv(up_prev)
            )

            st.success(
                f"Historical data loaded: {len(previous)} matches."
            )

        except Exception as exc:

            previous = None

            st.error(
                f"Historical CSV error: {exc}"
            )


# --------------------------------------------------
# 9. MANUAL CURRENT-SEASON DATA
# --------------------------------------------------

if source_mode == "Manual only" or current is None:

    up_curr = st.file_uploader(
        "Upload current-season results CSV",
        type=["csv"],
        key=f"current_{league}",
    )

    if up_curr is not None:

        try:

            current = normalize_csv(
                pd.read_csv(up_curr)
            )

            st.success(
                f"Current-season data loaded: "
                f"{len(current)} matches."
            )

        except Exception as exc:

            current = None

            st.error(
                f"Current-season CSV error: {exc}"
            )

else:

    st.markdown(
        "**Optional current-season corrections**"
    )

    up_curr = st.file_uploader(
        "Upload current-season supplement CSV",
        type=["csv"],
        key=f"supplement_{league}",
    )

    if up_curr is not None:

        try:

            current = merge_uploaded(
                current,
                pd.read_csv(up_curr),
            )

            st.success(
                "Manual corrections merged."
            )

        except Exception as exc:

            st.error(
                f"Could not merge corrections: {exc}"
            )


# --------------------------------------------------
# 10. DATA VALIDATION
# --------------------------------------------------

if previous is not None and current is not None:

    previous = normalize_csv(previous)
    current = normalize_csv(current)

    st.divider()

    st.subheader("3. Data integrity")

    c1, c2, c3 = st.columns(3)

    c1.metric(
        "Previous season",
        f"{len(previous):,}",
    )

    c2.metric(
        "Current season",
        f"{len(current):,}",
    )

    all_teams = (
        set(previous["HomeTeam"])
        | set(previous["AwayTeam"])
        | set(current["HomeTeam"])
        | set(current["AwayTeam"])
    )

    c3.metric(
        "Teams identified",
        len(all_teams),
    )

    st.caption(
        f"Historical period: "
        f"{previous['Date'].min().date()} to "
        f"{previous['Date'].max().date()}"
    )

    if not current.empty:

        st.caption(
            f"Current period: "
            f"{current['Date'].min().date()} to "
            f"{current['Date'].max().date()}"
        )

    if previous.empty:

        st.error(
            "Historical dataset is empty. "
            "The prediction engine cannot initialize."
        )

    elif current.empty:

        st.warning(
            "No current-season results found. "
            "Predictions will use historical team statistics only."
        )


# --------------------------------------------------
# 11. INITIALIZE V1.9 ENGINE
# --------------------------------------------------

if previous is not None and current is not None:

    try:

        engine = TsukuyomiV19(
            previous=previous,
            current=current,
        )

        teams = sorted(engine.stats.keys())

        if len(teams) < 2:

            st.error(
                "At least two teams are required."
            )

        else:

            st.divider()

            st.subheader("4. Fixture prediction")

            # HOME AND AWAY TEAM SELECTION

            left, right = st.columns(2)

            with left:

                home = st.selectbox(
                    "Home team",
                    teams,
                    key=f"home_{league}",
                )

            with right:

                away_options = [
                    team for team in teams
                    if team != home
                ]

                away = st.selectbox(
                    "Away team",
                    away_options,
                    key=f"away_{league}",
                )

            # RUN PREDICTION

            if st.button(
                "Analyse fixture",
                type="primary",
                use_container_width=True,
            ):

                try:

                    result = engine.predict(
                        home,
                        away,
                    )

                    st.session_state["last_prediction"] = {
                        "league": league,
                        "result": result,
                    }

                except Exception as exc:

                    st.error(
                        f"Prediction failed: {exc}"
                    )

            # DISPLAY RESULTS

            saved = st.session_state.get(
                "last_prediction"
            )

            if saved and saved["league"] == league:

                result = saved["result"]

                st.markdown(
                    f"### {result['HomeTeam']} vs "
                    f"{result['AwayTeam']}"
                )

                a, b, c = st.columns(3)

                a.metric(
                    "Home win",
                    f"{result['P_Home']:.1%}",
                )

                b.metric(
                    "Draw",
                    f"{result['P_Draw']:.1%}",
                )

                c.metric(
                    "Away win",
                    f"{result['P_Away']:.1%}",
                )

                d, e, f = st.columns(3)

                d.metric(
                    "Home xG",
                    f"{result['Home_xG']:.2f}",
                )

                e.metric(
                    "Away xG",
                    f"{result['Away_xG']:.2f}",
                )

                f.metric(
                    "Expected goals",
                    f"{result['Expected_total_goals']:.2f}",
                )

                st.markdown("#### Goal markets")

                m1, m2, m3 = st.columns(3)

                m1.metric(
                    "Over 2.5",
                    f"{result['P_Over25']:.1%}",
                )

                m2.metric(
                    "Under 3.5",
                    f"{result['P_Under35']:.1%}",
                )

                m3.metric(
                    "BTTS Yes",
                    f"{result['P_BTTS']:.1%}",
                )

                st.caption(
                    f"Most likely 1X2 outcome: "
                    f"{result['Most_likely_1X2']}"
                )

                with st.expander(
                    "Full probability output"
                ):

                    st.json(result)

            # --------------------------------------
            # 12. TEAM COVERAGE
            # --------------------------------------

            st.divider()

            st.subheader("5. Team coverage")

            coverage = pd.DataFrame([
                {
                    "Team": team,
                    "Home matches": engine.stats[team]["home_played"],
                    "Away matches": engine.stats[team]["away_played"],
                }
                for team in teams
            ])

            st.dataframe(
                coverage,
                use_container_width=True,
                hide_index=True,
            )

            # --------------------------------------
            # 13. DATA PREVIEW
            # --------------------------------------

            st.subheader("6. Data preview")

            with st.expander(
                "Previous-season results"
            ):

                st.dataframe(
                    previous.tail(10),
                    use_container_width=True,
                    hide_index=True,
                )

            with st.expander(
                "Current-season results"
            ):

                st.dataframe(
                    current.tail(10),
                    use_container_width=True,
                    hide_index=True,
                )

    except Exception as exc:

        st.error(
            f"V1.9 engine initialization failed: {exc}"
        )

else:

    st.info(
        "Upload valid previous-season and current-season "
        "datasets to activate predictions."
    )


# --------------------------------------------------
# 14. APPLICATION FOOTER
# --------------------------------------------------

st.divider()

st.caption(
    "PROJECT TSUKUYOMI | V1.9 CONTROL ENGINE | "
    "Multi-League MVP"
                )
            
