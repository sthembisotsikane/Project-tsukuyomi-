# Project Tsukuyomi — mobile web app starter

This is a Streamlit application built around the prediction mathematics in the
uploaded `TSUKUYOMI_V1.9_CONTROL` notebook.

## What is preserved

- Previous-season home and away goal averages.
- `PRIOR_MATCHES = 5`.
- V1.9 home/away attack and defence shrinkage formulas.
- Poisson probabilities for scores 0 through 10.
- Normalization of the truncated score matrix.
- V1.9 calculations for 1X2, Over 2.5, Under 3.5 and BTTS.

No recent-form weighting, calibration, parameter tuning, or V2.x changes are added.

## Data sources

The automatic mode uses the two English Premier League CSV endpoints present
in the uploaded notebook:
- 2025/26 previous season: DataHub `season-2526.csv`
- 2026/27 current season: `ENG_1_premier-league/results_2627.csv` from the
  `oladeeayo/open-matchday` GitHub repository.

The notebook itself is EPL-only. This starter is therefore EPL-only. Adding
other leagues requires separate verified data sources and team-name mappings;
it should not be done by silently reusing EPL parameters.

Manual CSV uploads are supported. Each file needs these columns:
`Date, HomeTeam, AwayTeam, FTHG, FTAG`

The current-season CSV may alternatively use the notebook source names:
`date, home, away, ft_home, ft_away`.

In `Automatic + manual` mode, uploaded rows take precedence for duplicate
fixtures, allowing a manually verified result to correct an automatic feed.

## Run locally

1. Install Python 3.10 or newer.
2. Extract this ZIP.
3. Open a terminal in the extracted folder.
4. Run:

   ```bash
   pip install -r requirements.txt
   streamlit run app.py
   ```

5. Open the local URL shown by Streamlit.

## Run from an Android phone

A phone can use the app once it is hosted online. For development, the simplest
path is to put this folder in a private GitHub repository and deploy it through
Streamlit Community Cloud (or another Streamlit host). The host provides a URL
that can be opened in Chrome and added to the Android home screen.

Do not publish private datasets or credentials in a public repository.

## Important validation limitation

The uploaded notebook contains code cells and external data URLs, but it does
not include the actual 2025/26 and 2026/27 CSV datasets as embedded files.
Therefore this starter has not been numerically verified against the notebook's
144-match backtest report yet. Before calling the app validated, load the same
two CSV snapshots and compare the V1.9 backtest outputs against the notebook:
144 matches, 2026-08-21 through 2026-12-12, 40.97% 1X2 accuracy, and the four
reported Brier scores.

The app's current first milestone is upcoming-fixture prediction. A separate
backtest screen should be added only after exact reproduction is confirmed.
