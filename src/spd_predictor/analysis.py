"""Stage 3/4 - network construction and analysis (``silber`` -> ``gold``).

For every snapshot: build the relationship graph variants, compute all centralities and
baselines and store one long table ``gold/scores.csv``::

    snapshot, method, qid, title, score, rank

Method names
------------
``eigenvector``                     RQ-1, primary graph (``shared``)
``eigenvector_<variant>``           same on the ``direct`` / ``shared_norm`` / ``combined`` graph
``strength``                        weighted degree on the primary graph
``katz_a<f>``                       Katz, uniform node weights, alpha = f / lambda_max
``katz_pageviews_a<f>``             RQ-2: Katz with node weights = log page views
``katz_bytes_a<f>``                 RQ-2 variant: node weights = log article size
``pageviews`` / ``bytes``           popularity-only baselines (no network)
"""

from __future__ import annotations

import csv
from pathlib import Path

import numpy as np

from spd_predictor import centrality, clean, config, graph

SCORES = config.GOLD / "scores.csv"
EDGES_DIR = config.GOLD / "graphs"

PRIMARY_EIGEN = "eigenvector"
PRIMARY_KATZ = f"katz_pageviews_a{config.KATZ_ALPHA_FRACTION}"


def snapshot_scores(snap: config.Snapshot, popularity: dict) -> tuple[list[str], list[str], dict[str, np.ndarray], dict[str, np.ndarray]]:
    rows = clean.load_links(snap)
    qids = [r["qid"] for r in rows]
    titles = [r["title"] for r in rows]
    variants = graph.build_variants(titles, [r["links"] for r in rows])
    a = variants[graph.PRIMARY_VARIANT]

    pv = np.array([popularity[(snap.key, q)]["pageviews"] if popularity[(snap.key, q)]["pageviews"] is not None else np.nan for q in qids])
    by = np.array([popularity[(snap.key, q)]["bytes"] for q in qids])
    have_pv = not np.isnan(pv).any()

    out: dict[str, np.ndarray] = {PRIMARY_EIGEN: centrality.eigenvector(a)}
    for v in graph.VARIANTS:
        if v != graph.PRIMARY_VARIANT:
            out[f"eigenvector_{v}"] = centrality.eigenvector(variants[v])
    out["strength"] = centrality.strength(a)
    w_bytes = centrality.popularity_weights(by)
    w_pv = centrality.popularity_weights(pv) if have_pv else None
    for f in config.KATZ_ALPHA_SWEEP:
        out[f"katz_a{f}"] = centrality.katz(a, None, f)
        out[f"katz_bytes_a{f}"] = centrality.katz(a, w_bytes, f)
        if w_pv is not None:
            out[f"katz_pageviews_a{f}"] = centrality.katz(a, w_pv, f)
    out["bytes"] = by
    if have_pv:
        out["pageviews"] = pv
    return qids, titles, out, variants


def run(snapshots: list[config.Snapshot]) -> dict[str, int]:
    popularity = clean.load_popularity()
    config.GOLD.mkdir(parents=True, exist_ok=True)
    EDGES_DIR.mkdir(parents=True, exist_ok=True)
    counts = {}
    with SCORES.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["snapshot", "method", "qid", "title", "score", "rank"])
        for snap in snapshots:
            qids, titles, scores, variants = snapshot_scores(snap, popularity)
            from spd_predictor.evaluate import ranks

            for method, s in scores.items():
                r = ranks(s)
                for q, t, sc, rk in zip(qids, titles, s, r, strict=True):
                    w.writerow([snap.key, method, q, t, f"{sc:.10g}", f"{rk:g}"])
            counts[snap.key] = len(qids)
            if snap.lag_days == config.PRIMARY_LAG_DAYS or snap.election is None:
                write_edges(snap, qids, titles, variants[graph.PRIMARY_VARIANT])
    return counts


def write_edges(snap: config.Snapshot, qids: list[str], titles: list[str], a: np.ndarray, keep: int = 5) -> None:
    """Gold graph export: each node's strongest ``keep`` ties (union), for plotting."""
    n = len(qids)
    chosen: set[tuple[int, int]] = set()
    for i in range(n):
        for j in np.argsort(-a[i])[:keep]:
            if a[i, j] > 0:
                chosen.add((min(i, int(j)), max(i, int(j))))
    path = EDGES_DIR / f"{snap.key}_edges.csv"
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["source_qid", "source", "target_qid", "target", "weight"])
        for i, j in sorted(chosen):
            w.writerow([qids[i], titles[i], qids[j], titles[j], f"{a[i, j]:.6g}"])


def load_scores() -> dict[tuple[str, str], dict[str, list]]:
    """``{(snapshot, method): {qid, title, score, rank}}`` as parallel lists."""
    out: dict[tuple[str, str], dict[str, list]] = {}
    with SCORES.open(newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            d = out.setdefault((r["snapshot"], r["method"]), {"qid": [], "title": [], "score": [], "rank": []})
            d["qid"].append(r["qid"]); d["title"].append(r["title"])
            d["score"].append(float(r["score"])); d["rank"].append(float(r["rank"]))
    return out



