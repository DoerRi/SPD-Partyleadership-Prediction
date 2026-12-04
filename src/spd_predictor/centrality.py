"""Centrality measures on small dense symmetric non-negative adjacency matrices."""

from __future__ import annotations

import numpy as np


def strength(a: np.ndarray) -> np.ndarray:
    """Weighted degree."""
    return a.sum(axis=1)


def leading_eigenvalue(a: np.ndarray) -> float:
    return float(np.linalg.eigvalsh(a)[-1]) if a.size else 0.0


def eigenvector(a: np.ndarray) -> np.ndarray:
    """Eigenvector centrality (RQ-1): principal eigenvector, scaled to unit maximum.

    For a disconnected graph the principal eigenvector is concentrated on the dominant
    component; all other nodes score (numerically) zero and are ranked as tied.
    """
    if not a.size or not a.any():
        return np.zeros(len(a))
    vals, vecs = np.linalg.eigh(a)
    v = vecs[:, -1]
    if v.sum() < 0:
        v = -v
    v = np.clip(v, 0.0, None)
    v[v < 1e-12 * v.max()] = 0.0
    return v / v.max()


def katz(a: np.ndarray, beta: np.ndarray | None = None, alpha_fraction: float = 0.85) -> np.ndarray:
    """Katz centrality ``x = (I - alpha A)^-1 beta`` with ``alpha = fraction / lambda_max``.

    ``beta`` is the exogenous per-node weight (RQ-2: node popularity). ``beta=None`` means
    uniform weight 1, the classical Katz centrality. ``alpha_fraction`` < 1 guarantees
    convergence of the walk series.
    """
    n = len(a)
    if n == 0:
        return np.zeros(0)
    lam = leading_eigenvalue(a)
    if lam <= 0:
        return np.ones(n) if beta is None else np.asarray(beta, dtype=float)
    b = np.ones(n) if beta is None else np.asarray(beta, dtype=float)
    alpha = alpha_fraction / lam
    x = np.linalg.solve(np.eye(n) - alpha * a, b)
    return x / x.max() if x.max() > 0 else x


def popularity_weights(raw: np.ndarray) -> np.ndarray:
    """Node weights from raw popularity counts: log-scaled, normalised to mean 1.

    Page views are extremely heavy tailed, so ``log(1 + x)`` is used (pre-specified).
    """
    w = np.log1p(np.asarray(raw, dtype=float))
    m = w.mean()
    return w / m if m > 0 else np.ones_like(w)
