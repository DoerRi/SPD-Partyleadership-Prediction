"""Stage 5 - evaluation (``gold/scores.csv`` -> ``gold/metrics_*.csv``, forecast table)."""

from __future__ import annotations

import csv
from collections import defaultdict
from typing import Any

import numpy as np

from spd_predictor import analysis, clean, config, evaluate

METRICS_PER_ELECTION = config.GOLD / "metrics_per_election.csv"
METRICS_SUMMARY = config.GOLD / "metrics_summary.csv"
FORECAST = config.GOLD / "forecast_top.csv"
POOL_RECALL = config.GOLD / "pool_recall.csv"


def _write(path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def per_election() -> list[dict[str, Any]]:
    scores = analysis.load_scores()
    ref = clean.load_reference()
    rows: list[dict[str, Any]] = []
    for snap in config.all_snapshots():
        win = clean.winners(snap.election)
        names = " & ".join(ref.people[w]["title"] for w in win if w in ref.people)
        for (key, method), d in sorted(scores.items()):
            if key != snap.key:
                continue
            idx = [d["qid"].index(w) for w in win if w in d["qid"]]
            base = {"election": snap.election.isoformat(), "lag_days": snap.lag_days, "method": method,
                    "winners": names, "winners_in_pool": len(idx), "n_winners": len(win), "n_pool": len(d["qid"])}
            if not idx:
                rows.append({**base, "best_rank": "", "percentile": "", "reciprocal_rank": "", "hit@1": "", "hit@3": "", "hit@5": "", "hit@10": ""})
                continue
            s = evaluate.winner_stats(np.array(d["score"]), idx)
            s.pop("n_pool")
            rows.append({**base, **s})
    return rows


SCOPES = {"all": 0, "2017-2025": 2017}  # scope -> first election year included


def summarise(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Aggregate per (scope, lag, method).

    Scope ``all`` uses every election a method can be evaluated on (page-view based
    methods lack 2009); scope ``2017-2025`` restricts *all* methods to the elections
    where every method is available, which is the only fair comparison between them.
    """
    out = []
    for scope, first_year in SCOPES.items():
        groups: dict[tuple[int, str], list[dict[str, Any]]] = defaultdict(list)
        for r in rows:
            if int(r["election"][:4]) >= first_year:
                groups[(r["lag_days"], r["method"])].append(r)
        for (lag, method), rs in sorted(groups.items()):
            ok = [r for r in rs if r["best_rank"] != ""]
            if not ok:
                continue
            pools = [int(r["n_pool"]) for r in ok]
            k = [int(r["winners_in_pool"]) for r in ok]
            mean_pct = float(np.mean([r["percentile"] for r in ok]))
            null_mean, p = evaluate.null_mean_percentile(pools, k, mean_pct)
            out.append({
                "scope": scope, "lag_days": lag, "method": method, "n_elections": len(ok), "n_elections_total": len(rs),
                "mean_percentile": round(mean_pct, 4), "null_mean_percentile": round(null_mean, 4), "p_value": round(p, 4),
                "median_best_rank": float(np.median([r["best_rank"] for r in ok])),
                "mrr": round(float(np.mean([r["reciprocal_rank"] for r in ok])), 4),
                **{f"hits@{q}": int(sum(r[f"hit@{q}"] for r in ok)) for q in (1, 3, 5, 10)},
                **{f"null_hits@{q}": round(evaluate.null_hit_probability(pools, k, q), 3) for q in (1, 3, 5, 10)},
            })
    return out


def pool_recall() -> list[dict[str, Any]]:
    scores = analysis.load_scores()
    ref = clean.load_reference()
    rows = []
    for snap in config.all_snapshots():
        win = clean.winners(snap.election)
        d = scores.get((snap.key, analysis.PRIMARY_EIGEN))
        if d is None:
            continue
        rows.append({"election": snap.election.isoformat(), "lag_days": snap.lag_days, "n_pool": len(d["qid"]),
                     "winners": "; ".join(ref.people[w]["title"] for w in win if w in ref.people),
                     "winners_in_pool": "; ".join(ref.people[w]["title"] for w in win if w in d["qid"])})
    return rows


def forecast(top: int = 25) -> list[dict[str, Any]]:
    scores = analysis.load_scores()
    key = f"forecast_{config.FORECAST_DATE.isoformat()}"
    rows = []
    for method in (analysis.PRIMARY_EIGEN, analysis.PRIMARY_KATZ, "pageviews"):
        d = scores.get((key, method))
        if d is None:
            continue
        order = np.argsort(d["rank"])[:top]
        for i in order:
            rows.append({"method": method, "rank": d["rank"][i], "qid": d["qid"][i], "title": d["title"][i], "score": round(d["score"][i], 5)})
    return rows


def run() -> dict[str, int]:
    import json

    (config.GOLD / "run_info.json").write_text(json.dumps({"forecast_date": config.FORECAST_DATE.isoformat(), "lags_evaluated": sorted({s.lag_days for s in config.all_snapshots()}), "primary_lag": config.PRIMARY_LAG_DAYS}, indent=1))
    rows = per_election()
    _write(METRICS_PER_ELECTION, rows)
    summary = summarise(rows)
    _write(METRICS_SUMMARY, summary)
    recall = pool_recall()
    if recall:
        _write(POOL_RECALL, recall)
    fc = forecast()
    if fc:
        _write(FORECAST, fc)
    return {"per_election": len(rows), "summary": len(summary), "forecast_rows": len(fc)}
