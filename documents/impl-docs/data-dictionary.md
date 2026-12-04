# Data dictionary

## bronze
* `http/<aa>/<sha256>.json.gz` – one raw API response per request (Wikidata SPARQL, Wikidata
  `wbgetentities`, de.wikipedia `action=query`, Wikimedia pageviews REST). Key = hash of method/url/params.
* `wikidata/{people,offices,chairs,position_labels,terms}.json` – the Wikidata extracts as returned.
* `wikipedia/manifest_<snapshot>.json` – per candidate: revision id/timestamp/size valid at the snapshot (null = no article yet).
* `wikipedia/pageviews.json` – `{title: {YYYYMMDD: views}}`.

## silber
* `people.csv` qid, title (de.wikipedia), birth, death, member_start, member_end
* `offices.csv` qid, class (`mdb|mdep|federal_government|state_government_head|bundestag_presidium|party_general_secretary`), office label, start, end
* `chairs.csv` qid, name, start, end (SPD chair terms; one manual end-date patch, see `config.CHAIR_END_PATCHES`)
* `elections.csv` election, winner_qid, winner_name
* `pools/<snapshot>.csv` qid, title, offices (candidate pool)
* `links/<snapshot>.jsonl` qid, title, revid, timestamp, bytes, links (redirect-resolved)
* `popularity.csv` snapshot, qid, title, pageviews (blank before July 2015), bytes
* `redirects.json` title → canonical title

Snapshot key: `<election date>_lag<days>` or `forecast_<date>`.

## gold
* `scores.csv` snapshot, method, qid, title, score, rank (rank 1 = best, ties averaged)
* `graphs/<snapshot>_edges.csv` each node's strongest ties in the primary graph (for plots)
* `metrics_per_election.csv`, `metrics_summary.csv`, `pool_recall.csv`, `forecast_top.csv`
