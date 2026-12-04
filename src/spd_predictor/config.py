"""Central configuration: paths, study design and pre-specified analysis parameters.

Everything that defines the *study design* lives here so that it is visible in one place
and can be cited in the paper. Values marked "pre-specified" were fixed before any
evaluation result was looked at (see ``documents/impl-docs/design.md``).
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
BRONZE = DATA / "bronze"  # raw, immutable API responses (HTTP cache)
SILVER = DATA / "silber"  # cleaned, structured tables
GOLD = DATA / "gold"  # graphs, scores, evaluation results
FIGURES = ROOT / "writing" / "figures"

# Wikimedia asks automated clients to identify themselves. Set SPD_PREDICTOR_USER_AGENT
# to add your own contact details; the default is deliberately generic.
USER_AGENT = os.environ.get(
    "SPD_PREDICTOR_USER_AGENT",
    "spd-predictor-research/0.1 (academic network-analysis project)",
)

WIKI = "de"  # language edition used for the relationship graph
WIKIDATA_SPD = "Q49768"  # Sozialdemokratische Partei Deutschlands

# --------------------------------------------------------------------------------------
# Study design
# --------------------------------------------------------------------------------------

# The last six leadership elections of the SPD (README: "development set").
# Dates are the days the Bundesparteitag confirmed the new chair(s). Winners are *not*
# hard-coded: they are derived from Wikidata (P488 "chairperson" of the SPD).
ELECTION_DATES: tuple[date, ...] = (
    date(2009, 11, 13),  # Sigmar Gabriel (Dresden)
    date(2017, 3, 19),  # Martin Schulz (Berlin)
    date(2018, 4, 22),  # Andrea Nahles (Wiesbaden)
    date(2019, 12, 6),  # Saskia Esken / Norbert Walter-Borjans (Berlin, membership vote)
    date(2021, 12, 11),  # Lars Klingbeil (Berlin; Esken re-elected, hence not "new")
    date(2025, 6, 29),  # Bärbel Bas (Berlin; Klingbeil re-elected, hence not "new")
)
# A new chair counts as winner of an election if Wikidata dates the start of their term
# within this many days of the election date (Wikidata dates are occasionally off by days).
WINNER_TOLERANCE_DAYS = 3

# Wikidata gaps patched by hand (verified against de.wikipedia "Parteivorsitzender der SPD").
# Norbert Walter-Borjans' term has no end date in Wikidata; he did not run again in 2021.
CHAIR_END_PATCHES: dict[str, date] = {"Q1756734": date(2021, 12, 11)}

# Forward-looking forecast of the *next* leadership election (fixed for reproducibility).
FORECAST_DATE = date(2026, 12, 4)

# Pre-specified: the prediction snapshot is taken this many days before the election.
PRIMARY_LAG_DAYS = 90
# Robustness: snapshot lags (days before election) explored in the sensitivity analysis.
# The primary lag is always processed first; ``SPD_LAGS=90`` restricts a run to it.
LAG_SWEEP_DAYS: tuple[int, ...] = tuple(
    int(x) for x in os.environ.get("SPD_LAGS", f"{PRIMARY_LAG_DAYS},0,365").split(",")
)
# A person holding an office up to this long before the snapshot still counts as active.
OFFICE_GRACE_DAYS = 365
# Window over which page views are summed to measure popularity.
PAGEVIEW_WINDOW_DAYS = 90
PAGEVIEWS_AVAILABLE_FROM = date(2015, 7, 1)  # Wikimedia pageview API starts here

# Pre-specified: Katz attenuation as a fraction of the critical value 1/lambda_max.
KATZ_ALPHA_FRACTION = 0.85
KATZ_ALPHA_SWEEP: tuple[float, ...] = (0.1, 0.5, 0.85, 0.95, 0.99)

# Monte-Carlo permutation test settings
N_PERMUTATIONS = 20_000
RNG_SEED = 20261204


@dataclass(frozen=True)
class Snapshot:
    """A point in time at which the Wikipedia graph is frozen to predict one election."""

    election: date | None  # None for the forward-looking forecast
    lag_days: int
    snapshot: date

    @property
    def key(self) -> str:
        if self.election is None:
            return f"forecast_{self.snapshot.isoformat()}"
        return f"{self.election.isoformat()}_lag{self.lag_days}"

    @property
    def timestamp(self) -> str:
        """ISO timestamp (end of the snapshot day, UTC) for the MediaWiki revision API."""
        return f"{self.snapshot.isoformat()}T00:00:00Z"


def snapshot_for(election: date, lag_days: int) -> Snapshot:
    return Snapshot(election, lag_days, election - timedelta(days=lag_days))


def all_snapshots(lags: tuple[int, ...] = LAG_SWEEP_DAYS) -> list[Snapshot]:
    return [snapshot_for(e, lag) for e in ELECTION_DATES for lag in lags]
