import marimo

__generated_with = "0.26.0"
app = marimo.App(width="medium")


@app.cell
def _():
    import csv

    import marimo as mo
    import plotly.graph_objects as go

    from spd_predictor import report

    return csv, go, mo, report


@app.cell
def _(mo):
    mo.md(
        r"""
    # 05 · Evaluation (`data/gold/metrics_*.csv`)

    For each election the model ranks the whole candidate pool; we read off the rank
    of the **new chair(s)**. Aggregates are compared against a *random-ranking null*
    (Monte-Carlo), because with six elections single hits are anecdotal.
    """
    )
    return


@app.cell
def _(csv, mo, report):
    mo.stop(not report.METRICS_SUMMARY.exists(), mo.md("Run `uv run spd-predictor evaluate` first."))

    def read(p):
        with p.open(newline="", encoding="utf-8") as fh:
            return list(csv.DictReader(fh))

    summary, per = read(report.METRICS_SUMMARY), read(report.METRICS_PER_ELECTION)
    lag = mo.ui.dropdown(sorted({r["lag_days"] for r in summary}), value="90", label="Snapshot lag (days before election)")
    scope = mo.ui.dropdown(sorted({r["scope"] for r in summary}), value="2017-2025", label="Elections (all methods are only comparable on 2017-2025)")
    mo.hstack([lag, scope])
    return lag, per, read, scope, summary


@app.cell
def _(lag, mo, per, scope, summary):
    s = sorted((r for r in summary if r["lag_days"] == lag.value and r["scope"] == scope.value), key=lambda r: -float(r["mean_percentile"]))
    p = [r for r in per if r["lag_days"] == lag.value and r["method"] in {"eigenvector", "katz_pageviews_a0.85", "katz_a0.85", "pageviews", "bytes"}]
    mo.vstack(
        [
            mo.md("## Aggregate over elections (higher percentile = better; chance = 0.5)"),
            mo.ui.table(s, selection=None),
            mo.md("## Per election (primary methods)"),
            mo.ui.table(p, selection=None),
        ]
    )
    return


@app.cell
def _(go, mo, read, report):
    mo.stop(not report.FORECAST.exists())
    fc = [r for r in read(report.FORECAST) if r["method"] == "eigenvector"][:15]
    mo.vstack([mo.md("## Forward-looking forecast (eigenvector centrality, snapshot = forecast date)"), go.Figure(go.Bar(x=[float(r["score"]) for r in fc[::-1]], y=[r["title"] for r in fc[::-1]], orientation="h"))])
    return


if __name__ == "__main__":
    app.run()
