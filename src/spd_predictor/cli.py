"""Command line interface: ``uv run spd-predictor <step>...`` (or ``all``).

Steps run in dependency order and are idempotent: raw API responses are cached in
``data/bronze/http`` so re-running only fetches what is missing.

====== ========== ===========================================================
step   layer      what it does
====== ========== ===========================================================
wikidata   bronze   SPD politicians, offices, chair history from Wikidata
reference  silber   classify offices, derive ground truth, build candidate pools
wikipedia  bronze   article wikitext at every snapshot date + page views
links      silber   parse wikitext -> link sets; popularity table
scores     gold     build graphs, compute centralities for every snapshot
evaluate   gold     rank metrics, permutation tests, sweeps, forecast
figures    writing  static figures for the paper
====== ========== ===========================================================
"""

from __future__ import annotations

import argparse
import time

from spd_predictor import pipeline

STEPS = ["wikidata", "reference", "wikipedia", "links", "scores", "evaluate", "figures"]


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="spd-predictor", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("steps", nargs="+", choices=[*STEPS, "all"], help="pipeline steps to run")
    args = ap.parse_args(argv)
    steps = STEPS if "all" in args.steps else [s for s in STEPS if s in args.steps]
    for step in steps:
        t0 = time.time()
        print(f"== {step}", flush=True)
        result = getattr(pipeline, f"step_{step}")()
        print(f"   done in {time.time() - t0:.0f}s {result or ''}", flush=True)


if __name__ == "__main__":
    main()
