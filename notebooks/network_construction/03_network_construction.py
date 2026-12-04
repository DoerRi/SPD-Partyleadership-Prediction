import marimo

__generated_with = "0.26.0"
app = marimo.App(width="medium")


@app.cell
def _():
    import marimo as mo
    import networkx as nx
    import numpy as np
    import plotly.graph_objects as go

    from spd_predictor import clean, config, graph

    return clean, config, go, graph, mo, np, nx


@app.cell
def _(mo):
    mo.md(
        r"""
    # 03 · Network construction

    Nodes = candidate pool at the snapshot. Four undirected weighted graphs
    (`graph.py`): **shared** (Adamic–Adar projection of the person × linked-page
    matrix, *primary*), **direct** links, **shared_norm** (length-normalised) and **combined**.
    """
    )
    return


@app.cell
def _(config, mo):
    options = {e.isoformat(): e for e in config.ELECTION_DATES}
    election = mo.ui.dropdown(options, value=config.ELECTION_DATES[-1].isoformat(), label="Election")
    variant = mo.ui.dropdown(["shared", "direct", "shared_norm", "combined"], value="shared", label="Graph")
    mo.hstack([election, variant])
    return election, variant


@app.cell
def _(clean, config, election, graph, mo, np, variant):
    snap = config.snapshot_for(election.value, config.PRIMARY_LAG_DAYS)
    mo.stop(not (config.SILVER / "links" / f"{snap.key}.jsonl").exists(), mo.md("Run `uv run spd-predictor links` first."))
    rows = clean.load_links(snap)
    titles = [r["title"] for r in rows]
    a = graph.build_variants(titles, [r["links"] for r in rows])[variant.value]
    n = len(a)
    density = float((a > 0).sum() / (n * (n - 1)))
    mo.md(f"**{n} nodes**, density **{density:.2f}**, median weighted degree **{np.median(a.sum(axis=1)):.1f}**")
    return a, rows, titles


@app.cell
def _(a, go, mo, np, nx, titles):
    from spd_predictor import centrality

    score = centrality.eigenvector(a)
    g = nx.Graph()
    keep = np.argsort(-score)[:40]
    for i in keep:
        for j in keep:
            if i < j and a[i, j] > 0:
                g.add_edge(int(i), int(j), weight=float(a[i, j]))
    pos = nx.spring_layout(g, weight="weight", seed=3)
    ex = [c for e in g.edges for c in (pos[e[0]][0], pos[e[1]][0], None)]
    ey = [c for e in g.edges for c in (pos[e[0]][1], pos[e[1]][1], None)]
    fig = go.Figure(
        [
            go.Scatter(x=ex, y=ey, mode="lines", line=dict(width=0.4, color="#9aa0a6"), hoverinfo="none"),
            go.Scatter(
                x=[pos[n][0] for n in g], y=[pos[n][1] for n in g], mode="markers+text",
                text=[titles[n].split()[-1] for n in g], textposition="top center", textfont=dict(size=8),
                marker=dict(size=[6 + 22 * score[n] for n in g], color="#1f6fb4"),
                hovertext=[f"{titles[n]}<br>EV {score[n]:.2f}" for n in g], hoverinfo="text",
            ),
        ]
    )
    fig.update_layout(showlegend=False, height=560, xaxis=dict(visible=False), yaxis=dict(visible=False), title="Top-40 nodes by eigenvector centrality")
    mo.vstack([fig])
    return


if __name__ == "__main__":
    app.run()
