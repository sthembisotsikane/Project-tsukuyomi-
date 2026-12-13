from __future__ import annotations

import pandas as pd
import streamlit as st

from data_sources import fetch_automatic_data, normalize_csv, merge_uploaded
from tsukuyomi_engine import TsukuyomiV19

st.set_page_config(
    page_title="Project Tsukuyomi",
    page_icon="⚽",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
    .block-container {padding-top: 1.4rem; padding-bottom: 2rem;}
    [data-testid="stMetric"] {background: rgba(120,130,150,.08); padding: 12px; border-radius: 12px;}
    .small-muted {color: #8a8f98; font-size: .85rem;}
</style>
""", unsafe_allow_html=True)

st.title("🌙 PROJECT TSUKUYOMI")
st.caption("Football prediction platform · V1.9 mathematics preserved · EPL data adapter")

with st.sidebar:
    st.header("Data centre")
    source_mode = st.radio(
        "Data input",
        ["Automatic + manual", "Automatic only", "Manual only"],
        help="Automatic sources are the same EPL sources referenced in the uploaded V1.9 notebook."
    )
    st.caption("Model: V1.9 control engine")
    st.caption("Markets: 1X2 · Over 2.5 · Under 3.5 · BTTS")
    st.divider()
    st.warning(
        "This app displays model probabilities, not guaranteed outcomes. "
        "Use results for analysis, not as a promise of profit."
    )

st.subheader("1. Load football data")
previous = current = None
load_error = None

if source_mode != "Manual only":
    with st.spinner("Fetching the V1.9 notebook's EPL data sources..."):
        try:
            previous, current = fetch_automatic_data()
            st.success(
                f"Automatic data loaded: {len(previous)} previous-season matches "
                f"and {len(current)} current-season matches."
            )
        except Exception as exc:
            load_error = str(exc)
            st.error(f"Automatic data could not be loaded: {exc}")

if source_mode == "Manual only" or (source_mode == "Automatic + manual" and previous is None):
    st.info("Upload both previous-season and current-season CSV files to continue.")
    up_prev = st.file_uploader("Previous-season results CSV", type=["csv"], key="prev_csv")
    up_curr = st.file_uploader("Current-season results CSV", type=["csv"], key="curr_csv")
    if up_prev is not None and up_curr is not None:
        try:
            previous = normalize_csv(pd.read_csv(up_prev))
            current = normalize_csv(pd.read_csv(up_curr))
        except Exception as exc:
            st.error(f"Could not read uploaded CSV files: {exc}")

elif source_mode == "Automatic + manual" and previous is not None:
    st.markdown("**Optional manual updates / corrections**")
    up_prev = st.file_uploader("Previous-season CSV supplement (optional)", type=["csv"], key="prev_supp")
    up_curr = st.file_uploader("Current-season CSV supplement (optional)", type=["csv"], key="curr_supp")
    try:
        if up_prev is not None:
            previous = merge_uploaded(previous, pd.read_csv(up_prev))
        if up_curr is not None:
            current = merge_uploaded(current, pd.read_csv(up_curr))
    except Exception as exc:
        st.error(f"Manual data could not be merged: {exc}")
        previous = current = None

if source_mode == "Manual only":
    pass
elif source_mode == "Automatic only":
    pass

if previous is not None and current is not None:
    # Exclude any unfinished/invalid results; V1.9 engine receives completed results only.
    previous = normalize_csv(previous)
    current = normalize_csv(current)
    st.divider()
    st.subheader("2. Data integrity")
    c1, c2, c3 = st.columns(3)
    c1.metric("Previous season", f"{len(previous):,} matches")
    c2.metric("Current season", f"{len(current):,} matches")
    c3.metric("Teams in data", len(set(previous.HomeTeam) | set(previous.AwayTeam) | set(current.HomeTeam) | set(current.AwayTeam)))
    st.caption(
        f"Previous season: {previous.Date.min().date()} to {previous.Date.max().date()} · "
        f"Current season: {current.Date.min().date() if len(current) else '—'} to "
        f"{current.Date.max().date() if len(current) else '—'}"
    )

    try:
        engine = TsukuyomiV19(previous, current)
        teams = sorted(engine.stats.keys())
        st.divider()
        st.subheader("3. Fixture prediction")
        left, right = st.columns(2)
        with left:
            home = st.selectbox("Home team", teams, index=teams.index("Arsenal") if "Arsenal" in teams else 0)
        with right:
            away_default = teams.index("Chelsea") if "Chelsea" in teams else min(1, len(teams)-1)
            away = st.selectbox("Away team", teams, index=away_default)
        if home == away:
            st.warning("Choose two different teams.")
        elif st.button("Analyse fixture", type="primary", use_container_width=True):
            try:
                result = engine.predict(home, away)
                st.session_state["last_prediction"] = result
            except Exception as exc:
                st.error(str(exc))

        result = st.session_state.get("last_prediction")
        if result:
            st.markdown(f"### {result['HomeTeam']} vs {result['AwayTeam']}")
            a, b, c = st.columns(3)
            a.metric("Home win", f"{result['P_Home']:.1%}")
            b.metric("Draw", f"{result['P_Draw']:.1%}")
            c.metric("Away win", f"{result['P_Away']:.1%}")
            d, e, f = st.columns(3)
            d.metric("Home xG", f"{result['Home_xG']:.2f}")
            e.metric("Away xG", f"{result['Away_xG']:.2f}")
            f.metric("Expected goals", f"{result['Expected_total_goals']:.2f}")
            st.markdown("#### Goal markets")
            m1, m2, m3 = st.columns(3)
            m1.metric("Over 2.5", f"{result['P_Over25']:.1%}")
            m2.metric("Under 3.5", f"{result['P_Under35']:.1%}")
            m3.metric("BTTS Yes", f"{result['P_BTTS']:.1%}")
            st.caption(f"Highest 1X2 probability: {result['Most_likely_1X2']}")
            with st.expander("Show full probability output"):
                st.json(result)

        st.divider()
        st.subheader("4. Team coverage")
        coverage = pd.DataFrame([
            {
                "Team": team,
                "Home matches": engine.stats[team]["home_played"],
                "Away matches": engine.stats[team]["away_played"],
            }
            for team in teams
        ])
        st.dataframe(coverage, use_container_width=True, hide_index=True)

        st.subheader("5. Data preview")
        with st.expander("Previous-season results"):
            st.dataframe(previous.tail(10), use_container_width=True, hide_index=True)
        with st.expander("Current-season results"):
            st.dataframe(current.tail(10), use_container_width=True, hide_index=True)

    except Exception as exc:
        st.error(f"Model could not be initialized: {exc}")
else:
    st.info("Load both datasets to activate the prediction engine.")

st.divider()
st.caption(
    "Build status: MVP starter. This first release implements fixture predictions "
    "using the V1.9 formula. The historical backtest and V2.x research audits are "
    "not yet exposed in the interface."
)
