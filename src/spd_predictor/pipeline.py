"""Pipeline steps shared by the CLI and the marimo notebooks."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from spd_predictor import acquire, clean, config
from spd_predictor.wikimedia import Client


def forecast_snapshot() -> config.Snapshot:
    return config.Snapshot(None, 0, config.FORECAST_DATE)


def study_snapshots() -> list[config.Snapshot]:
    """All election snapshots (every lag) plus the forward-looking forecast snapshot."""
    return [*config.all_snapshots(), forecast_snapshot()]


def step_wikidata() -> Any:
    client = Client()
    try:
        return acquire.fetch_wikidata(client)
    finally:
        client.close()


def step_reference() -> Any:
    ref = clean.build_reference()
    return {s.key: len(clean.build_pool(ref, s)) for s in study_snapshots()}


def step_wikipedia() -> Any:
    client = Client()
    try:
        titles: set[str] = set()  # people in a pool whose snapshot has a full page-view window
        forecast_titles: list[str] = []
        out = {}
        for snap in study_snapshots():
            pool = clean.load_pool(snap)
            if snap.snapshot - timedelta(days=config.PAGEVIEW_WINDOW_DAYS) >= config.PAGEVIEWS_AVAILABLE_FROM:
                titles.update(p["title"] for p in pool)
            if snap.election is None:
                forecast_titles = [p["title"] for p in pool]
            out[snap.key] = acquire.fetch_revisions(client, snap, pool)["found"]
            print(f"   {snap.key}: {out[snap.key]}/{len(pool)} articles", flush=True)
        n = acquire.fetch_pageviews(client, sorted(titles), forecast_titles, config.FORECAST_DATE)
        return {"articles": out, "pageview_series": n, "network_requests": client.n_network, "cached": client.n_cached}
    finally:
        client.close()


def step_links() -> Any:
    client = Client()
    try:
        counts = clean.build_links(client, study_snapshots())
    finally:
        client.close()
    clean.build_popularity(study_snapshots())
    return counts


def step_scores() -> Any:
    from spd_predictor import analysis

    return analysis.run(study_snapshots())


def step_evaluate() -> Any:
    from spd_predictor import report

    return report.run()


def step_figures() -> Any:
    from spd_predictor import figures

    return figures.run()
