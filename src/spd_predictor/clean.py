"""Stage 2 - data cleaning (``data/bronze`` -> ``data/silber``).

* classifies and time-stamps offices held by SPD politicians,
* derives the ground truth (new party chairs per election) from Wikidata,
* builds the *candidate pool* for every prediction snapshot,
* parses article wikitext into resolved link sets and popularity measures.

Candidate pool (pre-specified): a person is a candidate at snapshot date ``t`` if

1. they have a de.wikipedia article that exists at ``t``,
2. they are not dead at ``t`` and their SPD membership (Wikidata P102) is not marked as ended before ``t``,
3. they hold, or within the last ``OFFICE_GRACE_DAYS`` held, at least one *prominent office*:
   member of the Bundestag or European Parliament, federal minister / chancellor,
   head of a state government, Bundestag (vice-)president, or SPD general secretary,
4. they are **not** a sitting SPD chair at ``t`` (we predict the *successor*).
"""

from __future__ import annotations

import csv
import json
import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from spd_predictor import config
from spd_predictor.acquire import WD_DIR, WP_DIR
from spd_predictor.wikimedia import Client
from spd_predictor.wikitext import extract_links

POOLS_DIR = config.SILVER / "pools"
LINKS_DIR = config.SILVER / "links"

Q_MDB = "Q1939555"
Q_MDEP = "Q27169"
# Regular expressions on the German Wikidata label of the office (checked against the
# 590 offices SPD members hold in Wikidata, see notebooks/data_cleanup).
OFFICE_CLASSES: dict[str, re.Pattern[str]] = {
    "federal_government": re.compile(r"^Bundesminister|^Bundeskanzler|^Vizekanzler|^Chef des Bundeskanzleramtes", re.I),
    "state_government_head": re.compile(
        r"Ministerpräsident|^Regierender Bürgermeister|^Erster Bürgermeister|^Präsident des Senats", re.I
    ),
    "bundestag_presidium": re.compile(r"[Pp]räsident(in)? des Deutschen Bundestages"),
    "party_general_secretary": re.compile(r"^Generalsekretär(in)? der SPD"),
}


# -- helpers -------------------------------------------------------------------------
def qid(uri: str) -> str:
    return uri.rsplit("/", 1)[-1]


def parse_wd_date(raw: str | None, *, end: bool = False) -> date | None:
    """Parse Wikidata timestamps including imprecise ones such as ``+2027-00-00``."""
    if not raw:
        return None
    m = re.match(r"^[+-]?(\d{4})-(\d{2})-(\d{2})", raw)
    if not m:
        return None
    y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if y < 1 or y > 9000:
        return None
    if mo == 0:
        mo, d = (12, 31) if end else (1, 1)
    elif d == 0:
        d = 31 if end else 1
        # clamp to a real day
        while True:
            try:
                return date(y, mo, d)
            except ValueError:
                d -= 1
    try:
        return date(y, mo, d)
    except ValueError:
        return None


def _write_csv(path: Path, rows: list[dict[str, Any]], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _iso(d: date | None) -> str:
    return d.isoformat() if d else ""


def _date(s: str) -> date | None:
    return date.fromisoformat(s) if s else None


# -- reference tables ------------------------------------------------------------------
@dataclass
class Reference:
    people: dict[str, dict[str, Any]]  # qid -> {title, birth, death, member_start, member_end}
    offices: list[dict[str, Any]]  # classified offices with effective dates
    chairs: list[dict[str, Any]]  # {qid, name, start, end}


def build_reference() -> Reference:
    """Bronze Wikidata extracts -> silver people / offices / chairs / elections tables."""
    raw_people = json.loads((WD_DIR / "people.json").read_text())
    raw_offices = json.loads((WD_DIR / "offices.json").read_text())
    raw_chairs = json.loads((WD_DIR / "chairs.json").read_text())
    labels: dict[str, str] = json.loads((WD_DIR / "position_labels.json").read_text())
    terms: dict[str, dict[str, str]] = json.loads((WD_DIR / "terms.json").read_text())

    people: dict[str, dict[str, Any]] = {}
    for r in raw_people:
        q = qid(r["p"])
        p = people.setdefault(
            q,
            {"qid": q, "title": r["title"], "birth": parse_wd_date(r.get("birth")),
             "death": parse_wd_date(r.get("death")), "member_start": None, "member_end": None},
        )
        # several P102 statements (e.g. left and re-joined): keep earliest start / latest end
        ms, me = parse_wd_date(r.get("mStart")), parse_wd_date(r.get("mEnd"), end=True)
        if ms and (p["member_start"] is None or ms < p["member_start"]):
            p["member_start"] = ms
        if me and (p["member_end"] is None or me > p["member_end"]):
            p["member_end"] = me
        if "mEnd" not in r:
            p["member_end"] = date.max  # an open-ended membership statement exists

    offices: list[dict[str, Any]] = []
    seen: set[tuple] = set()
    for r in raw_offices:
        q, pos = qid(r["p"]), qid(r["pos"])
        if q not in people:
            continue
        label = labels.get(pos, "")
        if pos == Q_MDB:
            klass = "mdb"
        elif pos == Q_MDEP:
            klass = "mdep"
        else:
            klass = next((k for k, pat in OFFICE_CLASSES.items() if pat.search(label)), None)
        if klass is None:
            continue
        term = terms.get(qid(r["term"])) if "term" in r else None
        start = parse_wd_date(r.get("start")) or (parse_wd_date(term["start"]) if term else None)
        end = parse_wd_date(r.get("end"), end=True) or (parse_wd_date(term["end"], end=True) if term else None)
        if start is None:
            continue  # cannot be placed in time
        key = (q, pos, start, end)
        if key in seen:
            continue
        seen.add(key)
        offices.append({"qid": q, "class": klass, "office": label or pos, "start": start, "end": end})

    chairs = []
    for r in raw_chairs:
        q = qid(r["p"])
        end = parse_wd_date(r.get("end"), end=True) or config.CHAIR_END_PATCHES.get(q)
        chairs.append({"qid": q, "name": r.get("pLabel", q), "start": parse_wd_date(r.get("start")), "end": end})

    # persist silver tables
    _write_csv(
        config.SILVER / "people.csv",
        [{**p, "birth": _iso(p["birth"]), "death": _iso(p["death"]),
          "member_start": _iso(p["member_start"]), "member_end": "" if p["member_end"] == date.max else _iso(p["member_end"])}
         for p in people.values()],
        ["qid", "title", "birth", "death", "member_start", "member_end"],
    )
    _write_csv(
        config.SILVER / "offices.csv",
        [{**o, "start": _iso(o["start"]), "end": _iso(o["end"])} for o in offices],
        ["qid", "class", "office", "start", "end"],
    )
    _write_csv(
        config.SILVER / "chairs.csv",
        [{**c, "start": _iso(c["start"]), "end": _iso(c["end"])} for c in chairs],
        ["qid", "name", "start", "end"],
    )
    ref = Reference(people, offices, chairs)
    _write_csv(config.SILVER / "elections.csv", election_table(ref), ["election", "winner_qid", "winner_name"])
    return ref


def election_table(ref: Reference) -> list[dict[str, str]]:
    """Ground truth: persons whose chair term starts within the tolerance of each election."""
    rows = []
    for e in config.ELECTION_DATES:
        tol = timedelta(days=config.WINNER_TOLERANCE_DAYS)
        for c in ref.chairs:
            if c["start"] and abs(c["start"] - e) <= tol:
                rows.append({"election": e.isoformat(), "winner_qid": c["qid"], "winner_name": c["name"]})
    return rows


def winners(election: date) -> list[str]:
    return [r["winner_qid"] for r in _read_csv(config.SILVER / "elections.csv") if r["election"] == election.isoformat()]


def load_reference() -> Reference:
    people = {
        r["qid"]: {**r, "birth": _date(r["birth"]), "death": _date(r["death"]),
                   "member_start": _date(r["member_start"]),
                   "member_end": _date(r["member_end"]) or date.max}
        for r in _read_csv(config.SILVER / "people.csv")
    }
    offices = [{**r, "start": _date(r["start"]), "end": _date(r["end"])} for r in _read_csv(config.SILVER / "offices.csv")]
    chairs = [{**r, "start": _date(r["start"]), "end": _date(r["end"])} for r in _read_csv(config.SILVER / "chairs.csv")]
    return Reference(people, offices, chairs)


# -- candidate pools -------------------------------------------------------------------
def incumbents(ref: Reference, t: date) -> set[str]:
    return {c["qid"] for c in ref.chairs if c["start"] and c["start"] <= t and (c["end"] is None or c["end"] >= t)}


def build_pool(ref: Reference, snap: config.Snapshot) -> list[dict[str, str]]:
    t = snap.snapshot
    grace = timedelta(days=config.OFFICE_GRACE_DAYS)
    active: dict[str, set[str]] = defaultdict(set)
    for o in ref.offices:
        if o["start"] <= t and (o["end"] is None or o["end"] >= t - grace):
            active[o["qid"]].add(o["class"])
    sitting = incumbents(ref, t)
    pool = []
    for q, klasses in active.items():
        p = ref.people[q]
        if q in sitting:
            continue
        if p["death"] and p["death"] <= t:
            continue
        if p["birth"] and p["birth"] > t - timedelta(days=365 * 18):
            continue
        if p["member_start"] and p["member_start"] > t:
            continue
        if p["member_end"] != date.max and p["member_end"] is not None and p["member_end"] < t:
            continue
        pool.append({"qid": q, "title": p["title"], "offices": "|".join(sorted(klasses))})
    pool.sort(key=lambda r: r["qid"])
    _write_csv(POOLS_DIR / f"{snap.key}.csv", pool, ["qid", "title", "offices"])
    return pool


def load_pool(snap: config.Snapshot) -> list[dict[str, str]]:
    return _read_csv(POOLS_DIR / f"{snap.key}.csv")


# -- links and popularity -------------------------------------------------------------
def build_links(client: Client, snapshots: list[config.Snapshot]) -> dict[str, int]:
    """Parse every cached revision into link sets, resolve redirects, write silver tables.

    Output ``silber/links/<snapshot>.jsonl``: one line per pool member with an article,
    ``{qid, title, revid, timestamp, bytes, links: [...]}``.
    """
    parsed: dict[str, list[dict[str, Any]]] = {}
    for snap in snapshots:
        manifest = json.loads((WP_DIR / f"manifest_{snap.key}.json").read_text())
        rows = []
        for m in manifest:
            if m["revid"] is None:
                continue
            rev = client.revision_at(m["title"], snap.timestamp)  # served from the bronze cache
            assert rev is not None
            rows.append(
                {
                    "qid": m["qid"], "title": m["title"], "revid": rev["revid"], "timestamp": rev["timestamp"],
                    "bytes": rev["size"], "links": extract_links(rev["content"], own_title=rev["title"]),
                }
            )
        parsed[snap.key] = rows

    # redirect resolution (cached across snapshots)
    redirect_path = config.SILVER / "redirects.json"
    known: dict[str, str] = json.loads(redirect_path.read_text()) if redirect_path.exists() else {}
    # A page linked by a single person can never create a shared-neighbour edge, so (to keep
    # API usage manageable) only pages with document frequency >= 2 in some snapshot are
    # redirect-resolved, plus the pool members' own titles.
    wanted: set[str] = set()
    for rows in parsed.values():
        df: dict[str, int] = defaultdict(int)
        for r in rows:
            for t in r["links"]:
                df[t] += 1
        wanted.update(t for t, n in df.items() if n >= 2)
        wanted.update(r["title"] for r in rows)
    todo = sorted(wanted - known.keys())
    if todo:
        known.update(client.resolve_redirects(todo))
        redirect_path.write_text(json.dumps(known, ensure_ascii=False))

    for key, rows in parsed.items():
        LINKS_DIR.mkdir(parents=True, exist_ok=True)
        with (LINKS_DIR / f"{key}.jsonl").open("w", encoding="utf-8") as fh:
            for r in rows:
                own = known.get(r["title"], r["title"])
                resolved = dict.fromkeys(known.get(t, t) for t in r["links"])
                resolved.pop(own, None)
                fh.write(json.dumps({**r, "title": own, "links": list(resolved)}, ensure_ascii=False) + "\n")
    return {k: len(v) for k, v in parsed.items()}


def load_links(snap: config.Snapshot) -> list[dict[str, Any]]:
    path = LINKS_DIR / f"{snap.key}.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def build_popularity(snapshots: list[config.Snapshot]) -> None:
    """Page views in the window before each snapshot, plus article size, per person."""
    views: dict[str, dict[str, int]] = json.loads((WP_DIR / "pageviews.json").read_text())
    rows = []
    for snap in snapshots:
        start = snap.snapshot - timedelta(days=config.PAGEVIEW_WINDOW_DAYS)
        have_views = snap.snapshot - timedelta(days=config.PAGEVIEW_WINDOW_DAYS) >= config.PAGEVIEWS_AVAILABLE_FROM
        for r in load_links(snap):
            total = ""
            if have_views:
                series = views.get(r["title"]) or views.get(next((p["title"] for p in load_pool(snap) if p["qid"] == r["qid"]), ""), {})
                total = sum(
                    v for d, v in series.items() if start <= date(int(d[:4]), int(d[4:6]), int(d[6:8])) < snap.snapshot
                )
            rows.append({"snapshot": snap.key, "qid": r["qid"], "title": r["title"], "pageviews": total, "bytes": r["bytes"]})
    _write_csv(config.SILVER / "popularity.csv", rows, ["snapshot", "qid", "title", "pageviews", "bytes"])


def load_popularity() -> dict[tuple[str, str], dict[str, float | None]]:
    out: dict[tuple[str, str], dict[str, float | None]] = {}
    for r in _read_csv(config.SILVER / "popularity.csv"):
        out[(r["snapshot"], r["qid"])] = {
            "pageviews": float(r["pageviews"]) if r["pageviews"] != "" else None,
            "bytes": float(r["bytes"]),
        }
    return out

