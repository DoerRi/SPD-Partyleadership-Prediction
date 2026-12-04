# Predicting the next SPD party leader from a Wikipedia relationship graph

Inspired by a study that predicted the next Pope from the relationships among cardinals, we ask the
same question for the **SPD chair**. Candidates are the SPD's prominent office-holders; their
relationships are read from the de.wikipedia link structure *as it was* before each of the last six
leadership elections.

**RQ-1** Can the next SPD chair be predicted from a candidate's relationships to other important SPD
members (eigenvector centrality)?
**RQ-2** Is the prediction improved by Katz centrality with node weights given by popularity?

The paper is in [`writing/paper.typ`](writing/paper.typ) (Typst); design decisions and what was
pre-specified vs. exploratory are in [`documents/impl-docs/design.md`](documents/impl-docs/design.md).

## Reproduce everything

Requires [uv](https://docs.astral.sh/uv/) and [Typst](https://typst.app).

```bash
make all         # download -> clean -> graphs/centralities -> evaluation -> figures -> writing/paper.pdf
make test        # unit tests
make notebooks   # marimo notebooks, one per stage
```

or step by step: `uv run spd-predictor wikidata reference wikipedia links scores evaluate figures`.

| stage | step(s) | layer | notebook |
|---|---|---|---|
| acquisition | `wikidata`, `wikipedia` | `data/bronze` (raw API responses) | `notebooks/data_acquisition` |
| cleaning | `reference`, `links` | `data/silber` (tables) | `notebooks/data_cleanup` |
| construction | (`scores`) | | `notebooks/network_construction` |
| analysis | `scores` | `data/gold/scores.csv` | `notebooks/network_analysis` |
| evaluation | `evaluate`, `figures` | `data/gold/metrics_*.csv` | `notebooks/evaluation` |

**Download time.** Wikipedia throttles clients with a generic User-Agent to roughly 10 requests per
minute; the full download takes hours. Set `SPD_PREDICTOR_USER_AGENT="yourproject/1.0 (you@example.org)"`
(Wikimedia's policy) for much better limits. Everything is cached, so re-runs are free, and
`make data SPD_LAGS=90` fetches only the primary snapshot lag.

`data/bronze` is git-ignored; `data/silber` and `data/gold` are committed so the paper can be rebuilt offline.
