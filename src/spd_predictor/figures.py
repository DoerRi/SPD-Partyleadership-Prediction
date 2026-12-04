"""Static figures for the paper (``writing/figures/*.svg``), generated from ``data/gold``."""

from __future__ import annotations

import csv
from collections import defaultdict

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import numpy as np

from spd_predictor import analysis, clean, config, report

plt.rcParams.update({"svg.fonttype": "none", "font.family": "DejaVu Sans", "font.size": 9, "axes.spines.top": False, "axes.spines.right": False})

PALETTE = {"eigenvector": "#1f6fb4", analysis.PRIMARY_KATZ: "#d9822b", "katz_a0.85": "#7a5fb0", "pageviews": "#6b7280", "bytes": "#a3a8b0", "strength": "#2a9d8f"}
LABELS = {"eigenvector": "Eigenvector (RQ-1)", analysis.PRIMARY_KATZ: "Katz + page-view weights (RQ-2)", "katz_a0.85": "Katz, uniform weights",
          "pageviews": "Page views only", "bytes": "Article size only", "strength": "Weighted degree"}


def _read(path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def fig_ranks() -> None:
    rows = [r for r in _read(report.METRICS_PER_ELECTION) if int(r["lag_days"]) == config.PRIMARY_LAG_DAYS and r["best_rank"]]
    elections = sorted({r["election"] for r in rows})
    methods = [m for m in LABELS if any(r["method"] == m for r in rows)]
    fig, ax = plt.subplots(figsize=(6.4, 3.4))
    w = 0.8 / len(methods)
    for k, m in enumerate(methods):
        xs, ys = [], []
        for i, e in enumerate(elections):
            hit = [r for r in rows if r["method"] == m and r["election"] == e]
            if hit:
                xs.append(i - 0.4 + w * (k + 0.5)); ys.append(float(hit[0]["percentile"]))
        ax.bar(xs, ys, width=w * 0.92, color=PALETTE[m], label=LABELS[m])
    ax.axhline(0.5, color="black", lw=0.8, ls="--")
    ax.text(len(elections) - 0.45, 0.51, "chance", ha="right", fontsize=7)
    names = {}
    for e in elections:
        names[e] = next(r["winners"] for r in rows if r["election"] == e).split(" & ")[-1].split()[-1]
    ax.set_xticks(range(len(elections)), [f"{e[:4]}\n{names[e]}" for e in elections])
    ax.set_ylabel("Percentile of winner's rank\n(1 = ranked first)")
    ax.set_ylim(0, 1.02)
    ax.legend(fontsize=6.5, ncol=2, frameon=False, loc="lower left", bbox_to_anchor=(0, 1.0))
    fig.tight_layout()
    fig.savefig(config.FIGURES / "ranks.svg")
    plt.close(fig)


def fig_lag() -> None:
    summ = [r for r in _read(report.METRICS_SUMMARY) if r["scope"] == "2017-2025"]
    methods = [m for m in (analysis.PRIMARY_EIGEN, analysis.PRIMARY_KATZ, "katz_a0.85", "pageviews", "bytes") if any(r["method"] == m for r in summ)]
    lags = sorted({int(r["lag_days"]) for r in summ})
    if len(lags) < 2:
        return
    fig, ax = plt.subplots(figsize=(4.6, 3.0))
    for m in methods:
        pts = sorted((int(r["lag_days"]), float(r["mean_percentile"])) for r in summ if r["method"] == m)
        ax.plot([p[0] for p in pts], [p[1] for p in pts], marker="o", color=PALETTE[m], label=LABELS[m])
    ax.axhline(0.5, color="black", lw=0.8, ls="--")
    ax.set_xlabel("Snapshot taken ... days before the election")
    ax.set_ylabel("Mean percentile of winner")
    ax.set_xticks(lags)
    ax.legend(fontsize=6.5, frameon=False)
    fig.tight_layout()
    fig.savefig(config.FIGURES / "lag.svg")
    plt.close(fig)


def fig_alpha() -> None:
    summ = [r for r in _read(report.METRICS_SUMMARY) if int(r["lag_days"]) == config.PRIMARY_LAG_DAYS and r["scope"] == "2017-2025"]
    alphas = config.KATZ_ALPHA_SWEEP
    fig, ax = plt.subplots(figsize=(4.6, 3.0))
    for prefix, label, color in (("katz", "Uniform weights", PALETTE["katz_a0.85"]), ("katz_pageviews", "Page-view weights", PALETTE[analysis.PRIMARY_KATZ]), ("katz_bytes", "Article-size weights", "#a3a8b0")):
        pts = []
        for a in alphas:
            hit = [r for r in summ if r["method"] == f"{prefix}_a{a}"]
            if hit:
                pts.append((a, float(hit[0]["mean_percentile"])))
        if pts:
            ax.plot(*zip(*pts, strict=True), marker="o", label=label, color=color)
    ax.axhline(0.5, color="black", lw=0.8, ls="--")
    ax.set_xlabel(r"Katz attenuation $\alpha\,\lambda_{max}$")
    ax.set_ylabel("Mean percentile of winner")
    ax.legend(fontsize=7, frameon=False)
    fig.tight_layout()
    fig.savefig(config.FIGURES / "alpha.svg")
    plt.close(fig)


def fig_networks() -> None:
    scores = analysis.load_scores()
    fig, axes = plt.subplots(2, 3, figsize=(7.4, 5.2))
    for ax, e in zip(axes.ravel(), config.ELECTION_DATES, strict=True):
        snap = config.snapshot_for(e, config.PRIMARY_LAG_DAYS)
        path = analysis.EDGES_DIR / f"{snap.key}_edges.csv"
        d = scores.get((snap.key, analysis.PRIMARY_EIGEN))
        ax.set_axis_off()
        if d is None or not path.exists():
            continue
        score = dict(zip(d["qid"], d["score"], strict=True))
        rank = dict(zip(d["qid"], d["rank"], strict=True))
        title = dict(zip(d["qid"], d["title"], strict=True))
        g = nx.Graph()
        g.add_nodes_from(d["qid"])
        for r in _read(path):
            g.add_edge(r["source_qid"], r["target_qid"], weight=float(r["weight"]))
        win = [w for w in clean.winners(e) if w in g]
        pos = nx.spring_layout(g, weight="weight", seed=7, k=0.4, iterations=80)
        nx.draw_networkx_edges(g, pos, ax=ax, width=0.25, alpha=0.25, edge_color="#8a8f98")
        rest = [n for n in g if n not in win]
        nx.draw_networkx_nodes(g, pos, nodelist=rest, ax=ax, node_size=[4 + 40 * score.get(n, 0) for n in rest], node_color="#9db7d5", linewidths=0)
        nx.draw_networkx_nodes(g, pos, nodelist=win, ax=ax, node_size=70, node_color="#c0392b", edgecolors="black", linewidths=0.6)
        top = sorted(rest, key=lambda n: -score.get(n, 0))[:2]
        nx.draw_networkx_labels(g, pos, {n: title[n].split(" (")[0].split()[-1] for n in top}, font_size=5.5, ax=ax, font_color="#2b3a55")
        for n in win:
            x, y = pos[n]
            ax.annotate(f"{title[n].split()[-1]} (rank {rank[n]:.0f})", (x, y), xytext=(0, 9), textcoords="offset points", ha="center", fontsize=6.5, color="#c0392b", fontweight="bold",
                        bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.85), arrowprops=dict(arrowstyle="-", color="#c0392b", lw=0.6))
        ax.set_title(f"{e.year}", fontsize=8)
    fig.tight_layout()
    fig.savefig(config.FIGURES / "networks.svg")
    plt.close(fig)


def fig_forecast() -> None:
    rows = [r for r in _read(report.FORECAST) if r["method"] == analysis.PRIMARY_EIGEN][:12] if report.FORECAST.exists() else []
    if not rows:
        return
    fig, ax = plt.subplots(figsize=(4.4, 3.2))
    ax.barh([r["title"] for r in rows][::-1], [float(r["score"]) for r in rows][::-1], color=PALETTE["eigenvector"])
    ax.set_xlabel("Eigenvector centrality (scaled to max 1)")
    fig.tight_layout()
    fig.savefig(config.FIGURES / "forecast.svg")
    plt.close(fig)


def run() -> list[str]:
    config.FIGURES.mkdir(parents=True, exist_ok=True)
    for f in (fig_ranks, fig_lag, fig_alpha, fig_networks, fig_forecast):
        f()
    return sorted(p.name for p in config.FIGURES.glob("*.svg"))
