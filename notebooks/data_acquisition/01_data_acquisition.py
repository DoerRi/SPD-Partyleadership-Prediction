import marimo

__generated_with = "0.26.0"
app = marimo.App(width="medium")


@app.cell
def _():
    import json

    import marimo as mo

    from spd_predictor import config
    from spd_predictor.acquire import WD_DIR, WP_DIR

    return WD_DIR, WP_DIR, config, json, mo


@app.cell
def _(mo):
    mo.md(
        r"""
    # 01 · Data acquisition (→ `data/bronze`)

    Raw data comes from two public sources, always fetched by **scripts**, never by hand:

    | source | what | step |
    |---|---|---|
    | Wikidata (SPARQL) | SPD politicians, offices with dates, party-chair history | `uv run spd-predictor wikidata` |
    | de.wikipedia (MediaWiki API) | article **wikitext as of each snapshot date**; daily page views | `uv run spd-predictor wikipedia` |

    Every API response is cached verbatim in `data/bronze/http/` (gzip JSON), so the
    bronze layer is the immutable record the rest of the pipeline is derived from.
    """
    )
    return


@app.cell
def _(WD_DIR, json, mo):
    mo.stop(not (WD_DIR / "people.json").exists(), mo.md("Run `uv run spd-predictor wikidata` first."))
    counts = {f.stem: len(json.loads(f.read_text())) for f in sorted(WD_DIR.glob("*.json"))}
    chairs = json.loads((WD_DIR / "chairs.json").read_text())
    mo.vstack(
        [
            mo.md("## Wikidata extracts (rows per file)"),
            mo.ui.table([{"file": k, "rows": v} for k, v in counts.items()], selection=None),
            mo.md("## Party-chair history (P488 on the SPD item)"),
            mo.ui.table(
                [{"chair": r.get("pLabel"), "start": r.get("start", "")[:10], "end": r.get("end", "")[:10]} for r in chairs],
                selection=None,
            ),
        ]
    )
    return


@app.cell
def _(WP_DIR, config, json, mo):
    manifests = sorted(WP_DIR.glob("manifest_*.json"))
    mo.stop(not manifests, mo.md("Run `uv run spd-predictor wikipedia` first."))
    rows = []
    for p in manifests:
        m = json.loads(p.read_text())
        rows.append({"snapshot": p.stem.removeprefix("manifest_"), "requested": len(m), "article_found": sum(x["revid"] is not None for x in m)})
    http = config.BRONZE / "http"
    n_cache = sum(1 for _ in http.rglob("*.json.gz")) if http.exists() else 0
    mo.vstack([mo.md(f"## Wikipedia revisions per snapshot\n\nCached API responses in bronze: **{n_cache:,}**"), mo.ui.table(rows, selection=None)])
    return


if __name__ == "__main__":
    app.run()
