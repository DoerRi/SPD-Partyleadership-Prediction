import marimo

__generated_with = "0.26.0"
app = marimo.App(width="medium")


@app.cell
def _():
    import marimo as mo
    import plotly.graph_objects as go

    from spd_predictor import clean, config

    return clean, config, go, mo


@app.cell
def _(mo):
    mo.md(
        r"""
    # 02 · Data cleaning (`bronze` → `data/silber`)

    `uv run spd-predictor reference links` produces:

    * `people.csv`, `offices.csv`, `chairs.csv`, `elections.csv`: reference tables and **ground truth**
    * `pools/<snapshot>.csv`: the candidate pool at each snapshot (rule in `clean.py`)
    * `links/<snapshot>.jsonl`: per person, the resolved main-namespace links of the article **as of the snapshot**
    * `popularity.csv`: page views (90 days before the snapshot) and article size
    """
    )
    return


@app.cell
def _(clean, config, mo):
    mo.stop(not (config.SILVER / "elections.csv").exists(), mo.md("Run `uv run spd-predictor reference` first."))
    ref = clean.load_reference()
    elections = [{"election": e.isoformat(), "new chair(s)": " & ".join(ref.people[w]["title"] for w in clean.winners(e) if w in ref.people)} for e in config.ELECTION_DATES]
    mo.vstack([mo.md("## Ground truth: new chair(s) per election"), mo.ui.table(elections, selection=None)])
    return (ref,)


@app.cell
def _(clean, config, go, mo, ref):
    import collections

    rows = []
    for s in config.all_snapshots():
        pth = config.SILVER / "pools" / f"{s.key}.csv"
        if not pth.exists():
            continue
        pool = clean.load_pool(s)
        cls = collections.Counter(c for p in pool for c in p["offices"].split("|"))
        winners = set(clean.winners(s.election))
        rows.append({"snapshot": s.key, "lag": s.lag_days, "pool": len(pool), "winner in pool": any(p["qid"] in winners for p in pool), **cls})
    mo.stop(not rows, mo.md("No pools yet."))
    primary = [r for r in rows if r["lag"] == config.PRIMARY_LAG_DAYS]
    pool_fig = go.Figure(go.Bar(x=[r["snapshot"] for r in primary], y=[r["pool"] for r in primary]))
    pool_fig.update_layout(title="Candidate-pool size at the primary lag")
    mo.vstack([mo.md("## Candidate pools"), mo.ui.table(rows, selection=None), pool_fig])
    return


@app.cell
def _(clean, config, go, mo):
    snap = config.snapshot_for(config.ELECTION_DATES[-1], config.PRIMARY_LAG_DAYS)
    mo.stop(not (config.SILVER / "links" / f"{snap.key}.jsonl").exists(), mo.md("Run `uv run spd-predictor links` first."))
    links = clean.load_links(snap)
    hist = go.Figure(go.Histogram(x=[len(r["links"]) for r in links], nbinsx=40))
    hist.update_layout(title=f"Outgoing article links per candidate, snapshot {snap.key}")
    mo.vstack([mo.md(f"## Link statistics ({snap.key})\n\n{len(links)} articles, median {sorted(len(r['links']) for r in links)[len(links)//2]} links"), hist])
    return


if __name__ == "__main__":
    app.run()
