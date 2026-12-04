"""Stage 1 - data acquisition (-> ``data/bronze``).

Pulls raw data from Wikidata (who is/was an SPD politician, which offices they held,
who chaired the party when) and Wikipedia (article wikitext as of each snapshot date,
page views). Raw API responses are cached by :class:`spd_predictor.wikimedia.Client`;
this module additionally writes small, human-readable extracts into ``data/bronze``.
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from spd_predictor import config
from spd_predictor.wikimedia import Client

WD_DIR = config.BRONZE / "wikidata"
WP_DIR = config.BRONZE / "wikipedia"

Q_PEOPLE = f"""
SELECT ?p ?title ?birth ?death ?mStart ?mEnd WHERE {{
  ?p wdt:P31 wd:Q5 ; p:P102 ?m .
  ?m ps:P102 wd:{config.WIKIDATA_SPD} .
  OPTIONAL {{ ?m pq:P580 ?mStart }} OPTIONAL {{ ?m pq:P582 ?mEnd }}
  ?a schema:about ?p ; schema:isPartOf <https://{config.WIKI}.wikipedia.org/> ; schema:name ?title .
  OPTIONAL {{ ?p wdt:P569 ?birth }} OPTIONAL {{ ?p wdt:P570 ?death }}
  FILTER(!BOUND(?death) || ?death >= "1995-01-01T00:00:00Z"^^xsd:dateTime)
}}
"""

Q_OFFICES = f"""
SELECT ?p ?pos ?start ?end ?term WHERE {{
  ?p wdt:P31 wd:Q5 ; wdt:P102 wd:{config.WIKIDATA_SPD} ; p:P39 ?st .
  ?st ps:P39 ?pos .
  OPTIONAL {{ ?st pq:P580 ?start }} OPTIONAL {{ ?st pq:P582 ?end }} OPTIONAL {{ ?st pq:P2937 ?term }}
  FILTER(!BOUND(?end) || ?end >= "1995-01-01T00:00:00Z"^^xsd:dateTime)
}}
"""

Q_CHAIRS = f"""
SELECT ?p ?pLabel ?start ?end WHERE {{
  wd:{config.WIKIDATA_SPD} p:P488 ?st . ?st ps:P488 ?p .
  OPTIONAL {{ ?st pq:P580 ?start }} OPTIONAL {{ ?st pq:P582 ?end }}
  SERVICE wikibase:label {{ bd:serviceParam wikibase:language "de,en". }}
}} ORDER BY ?start
"""


def _write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1))


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text())


def fetch_wikidata(client: Client) -> dict[str, int]:
    """SPD politicians, their offices, term dates, office labels and the chair history."""
    people = client.sparql(Q_PEOPLE)
    _write_json(WD_DIR / "people.json", people)
    chairs = client.sparql(Q_CHAIRS)
    _write_json(WD_DIR / "chairs.json", chairs)
    offices = client.sparql(Q_OFFICES)
    _write_json(WD_DIR / "offices.json", offices)

    qids = lambda rows, key: sorted({r[key].rsplit("/", 1)[-1] for r in rows if key in r})  # noqa: E731
    pos_labels = client.wikidata_labels(qids(offices, "pos"))
    _write_json(WD_DIR / "position_labels.json", pos_labels)

    # Parliamentary terms (P2937) carry the dates when a statement has no start/end of its own.
    term_ids = qids(offices, "term")
    term_dates: dict[str, dict[str, str]] = {}
    for i in range(0, len(term_ids), 50):
        chunk = term_ids[i : i + 50]
        payload = client.request_json(
            "https://www.wikidata.org/w/api.php",
            {"action": "wbgetentities", "ids": "|".join(chunk), "props": "claims|labels", "languages": "de", "format": "json"},
        )
        for qid, ent in payload.get("entities", {}).items():
            claims = ent.get("claims", {})

            def first(prop: str) -> str | None:
                for c in claims.get(prop, []):
                    v = c.get("mainsnak", {}).get("datavalue", {}).get("value")
                    if isinstance(v, dict) and "time" in v:
                        return v["time"]
                return None

            term_dates[qid] = {
                "start": first("P580") or first("P571") or "",
                "end": first("P582") or first("P576") or "",
                "label": ent.get("labels", {}).get("de", {}).get("value", ""),
            }
    _write_json(WD_DIR / "terms.json", term_dates)
    return {
        "people": len(people),
        "offices": len(offices),
        "chair_terms": len(chairs),
        "positions": len(pos_labels),
        "terms": len(term_dates),
    }


def fetch_revisions(client: Client, snapshot: config.Snapshot, pool: list[dict[str, str]]) -> dict[str, Any]:
    """Fetch (and thereby cache) each pool member's article wikitext as of the snapshot."""
    manifest: list[dict[str, Any]] = []
    for i, person in enumerate(pool, 1):
        rev = client.revision_at(person["title"], snapshot.timestamp)
        manifest.append(
            {
                "qid": person["qid"],
                "title": person["title"],
                "revid": rev["revid"] if rev else None,
                "rev_title": rev["title"] if rev else None,
                "rev_timestamp": rev["timestamp"] if rev else None,
                "size": rev["size"] if rev else None,
            }
        )
        if client.verbose and i % 50 == 0:
            print(f"    {snapshot.key}: {i}/{len(pool)} revisions", flush=True)
    _write_json(WP_DIR / f"manifest_{snapshot.key}.json", manifest)
    return {"requested": len(pool), "found": sum(m["revid"] is not None for m in manifest)}


HIST_PAGEVIEW_END = date(2025, 12, 31)


def fetch_pageviews(client: Client, titles: list[str], forecast_titles: list[str] | None = None, forecast_date: date | None = None) -> int:
    """Daily page views for every title: a long historical window plus the forecast window."""
    out: dict[str, dict[str, int]] = {}
    path = WP_DIR / "pageviews.json"
    for i, title in enumerate(titles, 1):
        views = client.daily_pageviews(title, config.PAGEVIEWS_AVAILABLE_FROM, HIST_PAGEVIEW_END)
        if forecast_date is not None and title in set(forecast_titles or []):
            start = max(HIST_PAGEVIEW_END + timedelta(days=1), forecast_date - timedelta(days=config.PAGEVIEW_WINDOW_DAYS))
            if start <= forecast_date:
                views.update(client.daily_pageviews(title, start, forecast_date))
        out[title] = views
        if client.verbose and i % 100 == 0:
            print(f"    pageviews {i}/{len(titles)}", flush=True)
    _write_json(path, out)
    return len(out)
