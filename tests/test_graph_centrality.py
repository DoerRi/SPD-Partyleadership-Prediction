import numpy as np
import pytest

from spd_predictor import centrality, graph


def star(n=5):
    a = np.zeros((n, n))
    a[0, 1:] = a[1:, 0] = 1
    return a


def test_eigenvector_star_center_is_max_and_matches_closed_form():
    v = centrality.eigenvector(star(5))
    assert v.argmax() == 0 and v[0] == pytest.approx(1.0)
    # star K_{1,4}: lambda = 2, leaves = center / 2
    assert v[1] == pytest.approx(0.5)


def test_eigenvector_disconnected_graph_ties_the_minor_component_at_zero():
    a = np.zeros((5, 5))
    a[0, 1] = a[1, 0] = a[1, 2] = a[2, 1] = a[0, 2] = a[2, 0] = 1  # triangle
    a[3, 4] = a[4, 3] = 1  # separate edge, smaller lambda
    v = centrality.eigenvector(a)
    assert v[:3].min() > 0 and v[3] == 0 and v[4] == 0


def test_katz_uniform_matches_series_and_beta_shifts_ranking():
    a = star(4)
    lam = centrality.leading_eigenvalue(a)
    alpha = 0.5 / lam
    series = sum(np.linalg.matrix_power(alpha * a, k) @ np.ones(4) for k in range(200))
    x = centrality.katz(a, None, 0.5)
    assert np.allclose(x, series / series.max())
    # a hugely popular leaf outranks the hub
    beta = np.array([1.0, 1.0, 1.0, 50.0])
    assert centrality.katz(a, beta, 0.5).argmax() == 3


def test_popularity_weights_mean_one_and_monotone():
    w = centrality.popularity_weights(np.array([0, 10, 1000]))
    assert w.mean() == pytest.approx(1.0) and w[0] < w[1] < w[2]


def test_shared_adjacency_adamic_adar_by_hand():
    # persons: A:{x,y} B:{x,y} C:{x}; df(x)=3, df(y)=2
    links = [["x", "y"], ["x", "y"], ["x"]]
    a = graph.build_variants(["A", "B", "C"], links)["shared"]
    assert a[0, 1] == pytest.approx(1 / np.log(3) + 1 / np.log(2))
    assert a[0, 2] == pytest.approx(1 / np.log(3))
    assert np.allclose(a, a.T) and np.all(np.diag(a) == 0)


def test_direct_adjacency_is_symmetrised_and_pool_only():
    d = graph.direct_adjacency(["A", "B", "C"], [["B", "Outside"], [], ["A"]])
    assert d[0, 1] == d[1, 0] == 1 and d[0, 2] == d[2, 0] == 1 and d[1, 2] == 0
