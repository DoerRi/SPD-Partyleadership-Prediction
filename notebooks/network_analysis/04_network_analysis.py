import marimo

__generated_with = "0.26.0"
app = marimo.App(width="medium")


@app.cell
def _():
    import marimo as mo

    from spd_predictor import analysis, clean, config

    return analysis, clean, config, mo


@app.cell
def _(mo):
    mo.md(
        r"""
    # 04 · Network analysis → `data/gold/scores.csv`

    `uv run spd-predictor scores` computes, for every snapshot, **eigenvector centrality (RQ-1)**,
    **Katz centrality with page-view-weighted nodes (RQ-2)**, weighted degree, and the
    popularity-only baselines. Pick a snapshot and method to see who comes out on top.
    """
    )
    return


@app.cell
def _(analysis, config, mo):
    mo.stop(not analysis.SCORES.exists(), mo.md("Run `uv run spd-predictor scores` first."))
    scores = analysis.load_scores()
    snapshots = sorted({k for k, _ in scores})
    methods = sorted({m for _, m in scores})
    snap = mo.ui.dropdown(snapshots, value=next((s for s in snapshots if s.endswith(f"lag{config.PRIMARY_LAG_DAYS}")), snapshots[0]), label="Snapshot")
    method = mo.ui.dropdown(methods, value=analysis.PRIMARY_EIGEN, label="Method")
    mo.hstack([snap, method])
    return method, scores, snap


@app.cell
def _(clean, config, method, mo, scores, snap):
    d = scores[(snap.value, method.value)] if (snap.value, method.value) in scores else None
    mo.stop(d is None, mo.md("This method is not available at this snapshot (page views start in 2015)."))
    order = sorted(range(len(d["qid"])), key=lambda i: d["rank"][i])[:15]
    win = set()
    if not snap.value.startswith("forecast"):
        from datetime import date

        win = set(clean.winners(date.fromisoformat(snap.value[:10])))
    mo.ui.table(
        [{"rank": d["rank"][i], "person": d["title"][i], "score": round(d["score"][i], 3), "new chair": d["qid"][i] in win} for i in order],
        selection=None,
    )
    return


if __name__ == "__main__":
    app.run()
