"""Relationship-graph construction from per-person Wikipedia link sets.

Nodes are the candidate pool (SPD politicians active at the snapshot). Each person ``i``
has a set ``L_i`` of Wikipedia pages their article links to. Four undirected, weighted
adjacency variants are built (all symmetric, zero diagonal):

``direct``       1 if either article links to the other (pool members only)
``shared``       Adamic-Adar projection of the person x page incidence matrix:
                 ``w_ij = sum_{t in L_i & L_j} 1 / ln(df_t)`` where ``df_t`` is the number
                 of pool members linking to page ``t``. Pages everybody links to ("SPD",
                 "Deutschland") get small weight, rare shared pages get large weight.
                 *This is the primary specification* (README: "connection ... if those
                 share a common neighbor").
``shared_norm``  like ``shared`` but each person's incidence row is L2-normalised first, so
                 that long articles do not mechanically obtain more/stronger ties.
``combined``     ``shared / max(shared) + direct``
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from scipy import sparse

VARIANTS = ("shared", "direct", "shared_norm", "combined")
PRIMARY_VARIANT = "shared"


def incidence(links: Sequence[Sequence[str]]) -> tuple[sparse.csr_matrix, list[str]]:
    """Binary person x page matrix and the page vocabulary."""
    vocab: dict[str, int] = {}
    rows: list[int] = []
    cols: list[int] = []
    for i, ls in enumerate(links):
        for t in set(ls):
            rows.append(i)
            cols.append(vocab.setdefault(t, len(vocab)))
    b = sparse.csr_matrix(
        (np.ones(len(rows)), (rows, cols)), shape=(len(links), len(vocab)), dtype=float
    )
    return b, list(vocab)


def direct_adjacency(titles: Sequence[str], links: Sequence[Sequence[str]]) -> np.ndarray:
    index = {t: i for i, t in enumerate(titles)}
    n = len(titles)
    a = np.zeros((n, n))
    for i, ls in enumerate(links):
        for t in ls:
            j = index.get(t)
            if j is not None and j != i:
                a[i, j] = a[j, i] = 1.0
    return a


def shared_adjacency(b: sparse.csr_matrix, normalise_rows: bool = False) -> np.ndarray:
    df = np.asarray(b.sum(axis=0)).ravel()
    w = np.zeros_like(df)
    mask = df >= 2
    w[mask] = 1.0 / np.log(df[mask])
    bw = b
    if normalise_rows:
        norms = np.sqrt(np.asarray(b.multiply(b).sum(axis=1)).ravel())
        norms[norms == 0] = 1.0
        bw = sparse.diags(1.0 / norms) @ b
    a = (bw @ sparse.diags(w) @ bw.T).toarray()
    np.fill_diagonal(a, 0.0)
    return a


def build_variants(titles: Sequence[str], links: Sequence[Sequence[str]]) -> dict[str, np.ndarray]:
    b, _ = incidence(links)
    shared = shared_adjacency(b)
    direct = direct_adjacency(titles, links)
    peak = shared.max()
    return {
        "shared": shared,
        "direct": direct,
        "shared_norm": shared_adjacency(b, normalise_rows=True),
        "combined": (shared / peak if peak > 0 else shared) + direct,
    }
