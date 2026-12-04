"""Evaluation of rankings against the true election outcomes.

For each election the model ranks the whole candidate pool; we look at where the *new
chair(s)* end up. With two co-chairs (2019) the better-ranked winner counts ("best
winner rank"). Ties share the average rank.

Because there are only six elections, we report per-election ranks first, and use an
exact-null Monte-Carlo test (random rankings) for the aggregate - never a p-value
computed from the six numbers' spread.
"""

from __future__ import annotations

import numpy as np
from scipy.stats import rankdata

from spd_predictor import config


def ranks(scores: np.ndarray) -> np.ndarray:
    """Rank 1 = highest score; ties get the average rank."""
    return rankdata(-np.asarray(scores, dtype=float), method="average")


def percentile(rank: float, n: int) -> float:
    """1.0 = ranked first, 0.0 = ranked last, 0.5 = chance level in expectation."""
    return 1.0 - (rank - 1.0) / (n - 1.0) if n > 1 else 1.0


def winner_stats(scores: np.ndarray, winner_idx: list[int]) -> dict[str, float]:
    n = len(scores)
    r = ranks(scores)
    best = float(min(r[i] for i in winner_idx))
    return {
        "n_pool": n,
        "best_rank": best,
        "percentile": percentile(best, n),
        "reciprocal_rank": 1.0 / best,
        "hit@1": float(best <= 1),
        "hit@3": float(best <= 3),
        "hit@5": float(best <= 5),
        "hit@10": float(best <= 10),
    }


def null_mean_percentile(
    pool_sizes: list[int],
    n_winners: list[int],
    observed: float,
    n_sim: int = config.N_PERMUTATIONS,
    seed: int = config.RNG_SEED,
) -> tuple[float, float]:
    """Expected mean best-winner percentile under random ranking, and P(null >= observed)."""
    rng = np.random.default_rng(seed)
    sims = np.zeros(n_sim)
    for n, k in zip(pool_sizes, n_winners, strict=True):
        # best rank of k winners at random distinct positions among n
        pos = np.argsort(rng.random((n_sim, n)), axis=1)[:, :k]  # ranks-1 of winners
        best = pos.min(axis=1) + 1
        sims += 1.0 - (best - 1.0) / (n - 1.0)
    sims /= len(pool_sizes)
    return float(sims.mean()), float((sims >= observed - 1e-12).mean())


def null_hit_probability(pool_sizes: list[int], n_winners: list[int], k: int) -> float:
    """Expected number of elections with a winner in the top-k under random ranking."""
    from math import comb

    return float(
        sum(1.0 - comb(n - k, w) / comb(n, w) if n - k >= w else 1.0 for n, w in zip(pool_sizes, n_winners, strict=True))
    )
