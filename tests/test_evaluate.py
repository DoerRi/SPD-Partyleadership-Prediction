import numpy as np
import pytest

from spd_predictor import evaluate


def test_ranks_average_ties_and_percentile():
    r = evaluate.ranks(np.array([3.0, 3.0, 1.0, 5.0]))
    assert list(r) == [2.5, 2.5, 4.0, 1.0]
    assert evaluate.percentile(1, 10) == 1.0 and evaluate.percentile(10, 10) == 0.0


def test_winner_stats_uses_best_of_co_winners():
    s = evaluate.winner_stats(np.array([5.0, 4.0, 3.0, 2.0, 1.0]), [1, 4])
    assert s["best_rank"] == 2 and s["hit@3"] == 1 and s["hit@1"] == 0
    assert s["reciprocal_rank"] == pytest.approx(0.5)


def test_null_is_centered_and_perfect_prediction_is_significant():
    mean, p = evaluate.null_mean_percentile([100] * 6, [1] * 6, observed=1.0, n_sim=4000)
    assert 0.45 < mean < 0.55 and p == 0.0
    _, p_mid = evaluate.null_mean_percentile([100] * 6, [1] * 6, observed=0.5, n_sim=4000)
    assert 0.3 < p_mid < 0.7


def test_null_hit_probability_single_winner():
    assert evaluate.null_hit_probability([100, 50], [1, 1], 10) == pytest.approx(0.1 + 0.2)
