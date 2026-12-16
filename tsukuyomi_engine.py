
from __future__ import annotations

from dataclasses import dataclass, field
import math

import numpy as np
import pandas as pd


PRIOR_MATCHES = 5
MAX_GOALS = 10


def _validate_results(df, label):
    required = ["Date", "HomeTeam", "AwayTeam", "FTHG", "FTAG"]

    if df is None or df.empty:
        return pd.DataFrame(columns=required)

    data = df.copy()

    missing = [
        column for column in required
        if column not in data.columns
    ]

    if missing:
        raise ValueError(
            f"{label} is missing required columns: "
            f"{', '.join(missing)}"
        )

    data["Date"] = pd.to_datetime(data["Date"], errors="coerce")
    data["FTHG"] = pd.to_numeric(data["FTHG"], errors="coerce")
    data["FTAG"] = pd.to_numeric(data["FTAG"], errors="coerce")

    data = data.dropna(subset=required)

    data["HomeTeam"] = data["HomeTeam"].astype(str).str.strip()
    data["AwayTeam"] = data["AwayTeam"].astype(str).str.strip()

    data = data[
        (data["HomeTeam"] != "")
        & (data["AwayTeam"] != "")
        & (data["FTHG"] >= 0)
        & (data["FTAG"] >= 0)
    ]

    return data.sort_values("Date").reset_index(drop=True)


@dataclass
class TsukuyomiV19:

    previous: pd.DataFrame
    current: pd.DataFrame

    promoted_previous: pd.DataFrame | None = None
    promoted_teams: list[str] | None = None

    baseline_home: float = field(init=False)
    baseline_away: float = field(init=False)
    stats: dict = field(init=False, default_factory=dict)
    promotion_diagnostics: list = field(init=False, default_factory=list)

    def __post_init__(self):

        self.previous = _validate_results(
            self.previous,
            "Previous season",
        )

        self.current = _validate_results(
            self.current,
            "Current season",
        )

        if self.previous.empty:
            raise ValueError("Previous-season data is empty.")

        self.promoted_previous = _validate_results(
            self.promoted_previous,
            "Promotion feeder history",
        )

        self.baseline_home = float(self.previous["FTHG"].mean())
        self.baseline_away = float(self.previous["FTAG"].mean())

        if self.baseline_home <= 0 or self.baseline_away <= 0:
            raise ValueError("Invalid league goal averages.")

        teams = (
            set(self.previous["HomeTeam"])
            | set(self.previous["AwayTeam"])
            | set(self.current["HomeTeam"])
            | set(self.current["AwayTeam"])
        )

        if self.promoted_teams is not None:
            teams.update(
                str(team).strip()
                for team in self.promoted_teams
                if team is not None and str(team).strip()
            )

        self.stats = {
            team: self._empty_team_stats()
            for team in teams
        }

        self._seed_promoted_teams()

        for _, match in self.previous.iterrows():
            self.update_team(
                match["HomeTeam"],
                match["AwayTeam"],
                match["FTHG"],
                match["FTAG"],
            )

        for _, match in self.current.iterrows():
            self.update_team(
                match["HomeTeam"],
                match["AwayTeam"],
                match["FTHG"],
                match["FTAG"],
            )

    def _seed_promoted_teams(self):

        if self.promoted_teams is None:
            promoted = (
                set(self.current["HomeTeam"])
                | set(self.current["AwayTeam"])
            )
        else:
            promoted = {
                str(team).strip()
                for team in self.promoted_teams
                if team is not None and str(team).strip()
            }

        destination_teams = (
            set(self.previous["HomeTeam"])
            | set(self.previous["AwayTeam"])
        )

        feeder = self.promoted_previous.copy()

        feeder_home = feeder.groupby("HomeTeam").agg(
            played=("FTHG", "count"),
            scored=("FTHG", "sum"),
            conceded=("FTAG", "sum"),
        )

        feeder_away = feeder.groupby("AwayTeam").agg(
            played=("FTAG", "count"),
            scored=("FTAG", "sum"),
            conceded=("FTHG", "sum"),
        )

        feeder_home_avg = (
            float(feeder["FTHG"].mean())
            if not feeder.empty else 0.0
        )

        feeder_away_avg = (
            float(feeder["FTAG"].mean())
            if not feeder.empty else 0.0
        )

        for team in sorted(promoted):

            diagnostic = {
                "Team": team,
                "Status": "",
                "Feeder home matches": 0,
                "Feeder away matches": 0,
                "Seeded home matches": 0,
                "Seeded away matches": 0,
            }

            if team in destination_teams:
                diagnostic["Status"] = "Already in destination league"
                self.promotion_diagnostics.append(diagnostic)
                continue

            if team not in self.stats:
                diagnostic["Status"] = "Missing engine statistics"
                self.promotion_diagnostics.append(diagnostic)
                continue

            if feeder.empty:
                diagnostic["Status"] = "No feeder history loaded"
                self.promotion_diagnostics.append(diagnostic)
                continue

            home_exists = team in feeder_home.index
            away_exists = team in feeder_away.index

            if home_exists:
                home = feeder_home.loc[team]
                diagnostic["Feeder home matches"] = int(home["played"])

            if away_exists:
                away = feeder_away.loc[team]
                diagnostic["Feeder away matches"] = int(away["played"])

            if not home_exists or not away_exists:
                diagnostic["Status"] = "Team name not matched in feeder"
                self.promotion_diagnostics.append(diagnostic)
                continue

            if (
                home["played"] <= 0
                or away["played"] <= 0
            ):
                diagnostic["Status"] = "Insufficient feeder matches"
                self.promotion_diagnostics.append(diagnostic)
                continue

            if feeder_home_avg <= 0 or feeder_away_avg <= 0:
                diagnostic["Status"] = "Invalid feeder goal averages"
                self.promotion_diagnostics.append(diagnostic)
                continue

            home_attack = (
                home["scored"] / home["played"]
            ) / feeder_home_avg

            home_defence = (
                home["conceded"] / home["played"]
            ) / feeder_away_avg

            away_attack = (
                away["scored"] / away["played"]
            ) / feeder_away_avg

            away_defence = (
                away["conceded"] / away["played"]
            ) / feeder_home_avg

            weight = PRIOR_MATCHES

            self.stats[team]["home_played"] = weight
            self.stats[team]["home_scored"] = (
                weight * self.baseline_home * home_attack
            )
            self.stats[team]["home_conceded"] = (
                weight * self.baseline_away * home_defence
            )

            self.stats[team]["away_played"] = weight
            self.stats[team]["away_scored"] = (
                weight * self.baseline_away * away_attack
            )
            self.stats[team]["away_conceded"] = (
                weight * self.baseline_home * away_defence
            )

            diagnostic["Seeded home matches"] = weight
            diagnostic["Seeded away matches"] = weight
            diagnostic["Status"] = "Successfully seeded"

            self.promotion_diagnostics.append(diagnostic)

    def get_promotion_diagnostics(self):

        return pd.DataFrame(self.promotion_diagnostics)

    @staticmethod
    def _empty_team_stats():

        return {
            "home_played": 0,
            "home_scored": 0.0,
            "home_conceded": 0.0,
            "away_played": 0,
            "away_scored": 0.0,
            "away_conceded": 0.0,
        }

    def update_team(
        self,
        home,
        away,
        home_goals,
        away_goals,
    ):

        if home not in self.stats:
            self.stats[home] = self._empty_team_stats()

        if away not in self.stats:
            self.stats[away] = self._empty_team_stats()

        self.stats[home]["home_played"] += 1
        self.stats[home]["home_scored"] += float(home_goals)
        self.stats[home]["home_conceded"] += float(away_goals)

        self.stats[away]["away_played"] += 1
        self.stats[away]["away_scored"] += float(away_goals)
        self.stats[away]["away_conceded"] += float(home_goals)

    def calculate_xg(self, home_team, away_team):

        if home_team not in self.stats:
            raise ValueError(f"Missing team data: {home_team}")

        if away_team not in self.stats:
            raise ValueError(f"Missing team data: {away_team}")

        home = self.stats[home_team]
        away = self.stats[away_team]

        home_attack = (
            (home["home_scored"] + PRIOR_MATCHES * self.baseline_home)
            / (home["home_played"] + PRIOR_MATCHES)
        ) / self.baseline_home

        home_defence = (
            (home["home_conceded"] + PRIOR_MATCHES * self.baseline_away)
            / (home["home_played"] + PRIOR_MATCHES)
        ) / self.baseline_away

        away_attack = (
            (away["away_scored"] + PRIOR_MATCHES * self.baseline_away)
            / (away["away_played"] + PRIOR_MATCHES)
        ) / self.baseline_away

        away_defence = (
            (away["away_conceded"] + PRIOR_MATCHES * self.baseline_home)
            / (away["away_played"] + PRIOR_MATCHES)
        ) / self.baseline_home

        home_xg = self.baseline_home * home_attack * away_defence
        away_xg = self.baseline_away * away_attack * home_defence

        return max(home_xg, 0.01), max(away_xg, 0.01)

    @staticmethod
    def _poisson_probability(goals, expected_goals):

        return (
            math.exp(-expected_goals)
            * expected_goals ** goals
            / math.factorial(goals)
        )

    def predict(self, home_team, away_team):

        home_xg, away_xg = self.calculate_xg(
            home_team,
            away_team,
        )

        home_probs = np.array([
            self._poisson_probability(i, home_xg)
            for i in range(MAX_GOALS + 1)
        ])

        away_probs = np.array([
            self._poisson_probability(i, away_xg)
            for i in range(MAX_GOALS + 1)
        ])

        matrix = np.outer(home_probs, away_probs)
        matrix = matrix / matrix.sum()

        home_win = float(np.tril(matrix, -1).sum())
        draw = float(np.trace(matrix))
        away_win = float(np.triu(matrix, 1).sum())

        over_25 = float(
            sum(
                matrix[h, a]
                for h in range(MAX_GOALS + 1)
                for a in range(MAX_GOALS + 1)
                if h + a > 2
            )
        )

        under_35 = float(
            sum(
                matrix[h, a]
                for h in range(MAX_GOALS + 1)
                for a in range(MAX_GOALS + 1)
                if h + a < 4
            )
        )

        btts_yes = float(matrix[1:, 1:].sum())

        most_likely = max(
            [
                ("Home", home_win),
                ("Draw", draw),
                ("Away", away_win),
            ],
            key=lambda item: item[1],
        )[0]

        return {
            "home_team": home_team,
            "away_team": away_team,
            "home_xg": round(home_xg, 3),
            "away_xg": round(away_xg, 3),
            "home_win": round(home_win, 4),
            "draw": round(draw, 4),
            "away_win": round(away_win, 4),
            "over_2_5": round(over_25, 4),
            "under_3_5": round(under_35, 4),
            "btts_yes": round(btts_yes, 4),
            "most_likely": most_likely,
        }
        
