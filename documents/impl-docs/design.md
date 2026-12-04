# Study design and implementation notes

This file records every design decision *and when it was made*. Items marked
**pre-specified** were fixed before any evaluation result was inspected; everything
else that was added after looking at results is marked **exploratory** and is reported
as such in the paper.

## Question

Can the next SPD party chair be predicted from the position of the candidates in a
Wikipedia relationship graph (RQ-1: eigenvector centrality; RQ-2: Katz centrality with
popularity-weighted nodes)?

## Reproducibility

```
make all            # = uv run spd-predictor all  +  typst compile
```

| layer | dir | content | produced by |
|---|---|---|---|
| bronze | `data/bronze/` | verbatim API responses (`http/`) + small extracts (`wikidata/`, `wikipedia/`) | `wikidata`, `wikipedia` |
| silber | `data/silber/` | cleaned tables: people, offices, chairs, elections, candidate pools, link sets, popularity | `reference`, `links` |
| gold | `data/gold/` | `scores.csv` (every method × snapshot × person), `metrics_*.csv`, `forecast_top.csv`, exported graphs | `scores`, `evaluate` |

Bronze is git-ignored (large). Silber and gold are committed. The paper reads the gold
CSVs directly (Typst `csv()`), so no number in the paper is typed by hand.

## Units of analysis

* **Election**: the six most recent SPD chair elections (2009, 2017, 2018, 2019, 2021, 2025).
* **Winner**: persons whose term as chair (Wikidata P488 on the SPD item) starts within
  ±3 days of the election date, i.e. *new* chairs. Re-elected incumbents (Esken 2021,
  Klingbeil 2025) are not winners. 2019 has two winners; the better-ranked one counts.
* **Snapshot**: the Wikipedia state `lag` days before the election. **Pre-specified
  primary lag: 90 days.** Sensitivity: 0 and 365 days.

## Candidate pool (pre-specified)

Persons with a de.wikipedia article existing at the snapshot who are SPD members and
alive, and who hold or held (≤ 365 days before) one of: member of the Bundestag or
European Parliament, federal minister/chancellor, head of a state government, Bundestag
(vice-)president, SPD general secretary — **excluding sitting chairs** (we predict the
successor). Source: Wikidata P39 statements with start/end dates (or parliamentary term
dates). Consequence: someone without such a mandate at the time cannot be predicted
(Norbert Walter-Borjans in 2019); the paper reports pool recall.

## Graph (pre-specified)

* No leakage: **raw wikitext** of the revision valid at the snapshot is used, never
  rendered pages (templates such as navigation boxes would expand with *current*
  content and reveal later chairs).
* Links: main-namespace `[[...]]` links; references, "Literatur/Weblinks/Einzelnachweise"
  sections, calendar links, files, categories, interwiki links removed.
* Redirects are resolved with *today's* redirect table, and only for pages linked by ≥ 2
  pool members (single-use pages cannot create shared-neighbour edges). Both are
  small anachronisms/approximations.
* Primary graph `shared`: Adamic–Adar projection of person × page; README: "connection
  ... if those share a common neighbor".
* Other variants (`direct`, `shared_norm`, `combined`) were **pre-specified as
  robustness checks** but the interpretation of which is "best" is exploratory.

## Centralities (pre-specified)

* RQ-1: eigenvector centrality of the primary graph.
* RQ-2: Katz, `x = (I − αA)⁻¹β`, α = 0.85/λ_max, β = log(1+page views in the 90 days
  before the snapshot), normalised to mean 1. Page views exist from July 2015, so RQ-2
  is evaluable for 2017–2025 only; a variant with β = log(article size) covers 2009.
* Baselines without network: page views, article size; plus uniform-β Katz and
  weighted degree. Sweep α ∈ {0.1, 0.5, 0.85, 0.95, 0.99}/λ_max (exploratory).

## Evaluation (pre-specified)

* Rank of the (best) winner among the pool, as *percentile* (1 = first; chance = 0.5),
  reciprocal rank, hit@{1,3,5,10}.
* Aggregate: mean percentile, tested against random rankings of the same pools
  (Monte-Carlo, 20 000 draws). With n = 6 this is a feasibility study, not proof.
* Forward-looking forecast with the snapshot at `config.FORECAST_DATE`: **a ranking, not
  a probability.**

## Post-hoc corrections and additions (exploratory)

* *Common election set.* A first reading compared page-view methods (five elections) with
  network methods (six elections, including the 2009 outlier). That mixes different
  election sets, so `metrics_summary.csv` now has a `scope` column: `all` (every election
  a method supports) and `2017-2025` (the same five elections for every method). Method
  comparisons in the paper use the latter.
* *Graph-variant ranking* and the *α sweep* were interpreted after seeing results.
* *Lag sweep (0 / 365 days)* is implemented (`SPD_LAGS`, default `90,0,365`) but was **not run**:
  Wikipedia throttled the client (generic User-Agent) to ~10 requests/min, so each extra lag
  is a multi-hour download. Reported results are for the 90-day primary lag only.

## Known limitations

See the paper; in short: n = 6; Wikipedia coverage/length is correlated with prominence;
winners sometimes enter Wikipedia prominence *because* they become candidates (hence
the lag); Wikidata offices incomplete; membership votes (2019) and co-chairs complicate
"the" winner.
