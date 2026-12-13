"""Tsukuyomi V1.9 prediction engine.

The calculations in this module preserve the V1.9 notebook's:
- previous-season home/away goal baselines
- five-match prior shrinkage
- home/away attack and defence strength calculations
- Poisson score matrix (0..10 goals), normalized as in the notebook
- 1X2, Over 2.5, Under 3.5 and BTTS probabilities

No fitting, calibration, recent-form weighting, or other model changes are applied.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, Iterable

import numpy as np
import pandas as pd

PRIOR_MATCHES = 5
MAX_GOALS = 10

REQUIRED_COLUMNS = ["Date", "HomeTeam", "AwayTeam", "FTHG", "FTAG"]


def _validate_results(df: pd.DataFrame, label: str) -> pd.DataFrame:
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"{label} data is missing columns: {', '.join(missing)}")

    out = df[REQUIRED_COLUMNS].copy()
    out["Date"] = pd.to_datetime(out["Date"], errors="coerce")
    out["HomeTeam"] = out["HomeTeam"].astype("string").str.strip()
    out["AwayTeam"] = out["AwayTeam"].astype("string").str.strip()
    out["FTHG"] = pd.to_numeric(out["FTHG"], errors="coerce")
    out["FTAG"] = pd.to_numeric(out["FTAG"], errors="coerce")
    out = out.dropna(subset=REQUIRED_COLUMNS)
    out = out[(out["HomeTeam"] != "") & (out["AwayTeam"] != "")]
    out = out[(out["FTHG"] >= 0) & (out["FTAG"] >= 0)]
    out["FTHG"] = out["FTHG"].astype(int)
    out["FTAG"] = out["FTAG"].astype(int)
    out = out.drop_duplicates(["Date", "HomeTeam", "AwayTeam"], keep="last")
    return out.sort_values(["Date", "HomeTeam", "AwayTeam"]).reset_index(drop=True)


@dataclass
class TsukuyomiV19:
    previous: pd.DataFrame
    current: pd.DataFrame

    def __post_init__(self):
        self.previous = _validate_results(self.previous, "Previous-season")
        self.current = _validate_results(self.current, "Current-season")
        if self.previous.empty:
            raise ValueError("Previous-season data has no valid completed matches.")
        if self.current.empty:
            # Empty current season is allowed for manual upcoming-fixture predictions.
            self.current = pd.DataFrame(columns=REQUIRED_COLUMNS)
        self.baseline_home = self.previous["FTHG"].mean()
        self.baseline_away = self.previous["FTAG"].mean()
        if self.baseline_home <= 0 or self.baseline_away <= 0:
            raise ValueError("Previous-season goal averages must both be above zero.")

        teams = (
            set(self.previous["HomeTeam"]) | set(self.previous["AwayTeam"]) |
            set(self.current["HomeTeam"]) | set(self.current["AwayTeam"])
        )
        self.stats = {
            team: {
                "home_played": 0, "home_scored": 0, "home_conceded": 0,
                "away_played": 0, "away_scored": 0, "away_conceded": 0
            }
            for team in teams
        }

        # V1.9: load the entire previous season as historical knowledge.
        for _, match in self.previous.sort_values("Date").iterrows():
            self.update_team(match)

        # V1.9 walk-forward ordering: predict each current matchday before
        # adding that matchday's results. At the end, all completed current
        # season results are incorporated for future fixture predictions.
        for _, match in self.current.sort_values("Date").iterrows():
            self.update_team(match)

    def update_team(self, match):
        home = str(match["HomeTeam"])
        away = str(match["AwayTeam"])
        hg = int(match["FTHG"])
        ag = int(match["FTAG"])

        if home not in self.stats:
            self.stats[home] = {
                "home_played": 0, "home_scored": 0, "home_conceded": 0,
                "away_played": 0, "away_scored": 0, "away_conceded": 0
            }
        if away not in self.stats:
            self.stats[away] = {
                "home_played": 0, "home_scored": 0, "home_conceded": 0,
                "away_played": 0, "away_scored": 0, "away_conceded": 0
            }

        self.stats[home]["home_played"] += 1
        self.stats[home]["home_scored"] += hg
        self.stats[home]["home_conceded"] += ag

        self.stats[away]["away_played"] += 1
        self.stats[away]["away_scored"] += ag
        self.stats[away]["away_conceded"] += hg

    def calculate_xg(self, home: str, away: str):
        if home not in self.stats:
            raise ValueError(f"Home team '{home}' is not present in the loaded results.")
        if away not in self.stats:
            raise ValueError(f"Away team '{away}' is not present in the loaded results.")

        hs = self.stats[home]
        aws = self.stats[away]

        home_attack = (
            (hs["home_scored"] + PRIOR_MATCHES * self.baseline_home)
            / (hs["home_played"] + PRIOR_MATCHES)
        ) / self.baseline_home

        home_defence = (
            (hs["home_conceded"] + PRIOR_MATCHES * self.baseline_away)
            / (hs["home_played"] + PRIOR_MATCHES)
        ) / self.baseline_away

        away_attack = (
            (aws["away_scored"] + PRIOR_MATCHES * self.baseline_away)
            / (aws["away_played"] + PRIOR_MATCHES)
        ) / self.baseline_away

        away_defence = (
            (aws["away_conceded"] + PRIOR_MATCHES * self.baseline_home)
            / (aws["away_played"] + PRIOR_MATCHES)
        ) / self.baseline_home

        home_xg = self.baseline_home * home_attack * away_defence
        away_xg = self.baseline_away * away_attack * home_defence
        return float(home_xg), float(away_xg)

    @staticmethod
    def poisson_distribution(lam: float):
        probabilities = [math.exp(-lam)]
        for goal in range(1, MAX_GOALS + 1):
            probabilities.append(probabilities[-1] * lam / goal)
        return np.array(probabilities)

    @classmethod
    def calculate_markets(cls, home_xg: float, away_xg: float) -> Dict[str, float]:
        home_probs = cls.poisson_distribution(home_xg)
        away_probs = cls.poisson_distribution(away_xg)
        matrix = np.outer(home_probs, away_probs)

        # Preserve V1.9 normalization of the truncated 0..10 score matrix.
        matrix = matrix / matrix.sum()

        home_win = np.tril(matrix, -1).sum()
        draw = np.trace(matrix)
        away_win = np.triu(matrix, 1).sum()

        goals = np.add.outer(np.arange(MAX_GOALS + 1), np.arange(MAX_GOALS + 1))
        over25 = matrix[goals >= 3].sum()
        under35 = matrix[goals <= 3].sum()
        btts_yes = matrix[1:, 1:].sum()

        return {
            "P_Home": float(home_win),
            "P_Draw": float(draw),
            "P_Away": float(away_win),
            "P_Over25": float(over25),
            "P_Under35": float(under35),
            "P_BTTS": float(btts_yes),
        }

    def predict(self, home: str, away: str) -> dict:
        home_xg, away_xg = self.calculate_xg(home, away)
        markets = self.calculate_markets(home_xg, away_xg)
        probabilities = [markets["P_Home"], markets["P_Draw"], markets["P_Away"]]
        labels = ["Home win", "Draw", "Away win"]
        return {
            "HomeTeam": home,
            "AwayTeam": away,
            "Home_xG": home_xg,
            "Away_xG": away_xg,
            "Expected_total_goals": home_xg + away_xg,
            "Most_likely_1X2": labels[int(np.argmax(probabilities))],
            **markets,
        }

    def predict_many(self, fixtures: Iterable[tuple[str, str]]) -> pd.DataFrame:
        return pd.DataFrame([self.predict(h, a) for h, a in fixtures])
