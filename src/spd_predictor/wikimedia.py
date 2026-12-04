"""Thin, polite, cached client for the Wikimedia APIs used in this project.

* Every response is stored gzip-compressed under ``data/bronze/http`` keyed by a hash of
  the request. The bronze layer is therefore the raw, replayable record of what the
  APIs returned; re-running the pipeline hits the network only for new requests.
* Requests are rate limited and retried; HTTP 429 / 5xx honour ``Retry-After``.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import time
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import quote

import httpx

from spd_predictor import config

DE_API = "https://de.wikipedia.org/w/api.php"
WD_API = "https://www.wikidata.org/w/api.php"
WD_SPARQL = "https://query.wikidata.org/sparql"
PAGEVIEWS = "https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article"


class WikimediaError(RuntimeError):
    pass


class Client:
    def __init__(
        self,
        cache_dir: Path | None = None,
        min_interval: float = 1.0,
        max_wait: float = 2400.0,
        verbose: bool = True,
    ) -> None:
        self.cache_dir = cache_dir or (config.BRONZE / "http")
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.min_interval = min_interval
        self.max_wait = max_wait
        self.verbose = verbose
        self._last = 0.0
        self.n_network = 0
        self.n_cached = 0
        self._http = httpx.Client(
            headers={"User-Agent": config.USER_AGENT, "Accept-Encoding": "gzip"},
            timeout=httpx.Timeout(120.0, connect=20.0),
            follow_redirects=True,
        )

    def close(self) -> None:
        self._http.close()

    # -- cache -----------------------------------------------------------------------
    def _path(self, key: str) -> Path:
        return self.cache_dir / key[:2] / f"{key}.json.gz"

    @staticmethod
    def _key(method: str, url: str, params: dict[str, Any] | None, data: dict[str, Any] | None) -> str:
        blob = json.dumps([method, url, params or {}, data or {}], sort_keys=True, default=str)
        return hashlib.sha256(blob.encode()).hexdigest()

    # -- core ------------------------------------------------------------------------
    def request_json(
        self,
        url: str,
        params: dict[str, Any] | None = None,
        *,
        data: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        allow_404: bool = False,
    ) -> Any:
        method = "POST" if data is not None else "GET"
        key = self._key(method, url, params, data)
        path = self._path(key)
        if path.exists():
            self.n_cached += 1
            with gzip.open(path, "rt", encoding="utf-8") as fh:
                return json.load(fh)

        waited = 0.0
        attempt = 0
        while True:
            attempt += 1
            interval = 0.1 if url.startswith(PAGEVIEWS) else self.min_interval
            gap = time.monotonic() - self._last
            if gap < interval:
                time.sleep(interval - gap)
            self._last = time.monotonic()
            try:
                resp = self._http.request(method, url, params=params, data=data, headers=headers)
            except httpx.TransportError as exc:
                if attempt >= 6:
                    raise WikimediaError(f"transport error for {url}: {exc}") from exc
                time.sleep(min(2**attempt, 60))
                continue
            self.n_network += 1
            if resp.status_code == 404 and allow_404:
                payload: Any = {"__status__": 404}
                break
            if resp.status_code == 200:
                try:
                    payload = resp.json()
                except json.JSONDecodeError as exc:  # truncated / HTML error page
                    if attempt >= 6:
                        raise WikimediaError(f"non-JSON answer from {url}") from exc
                    time.sleep(min(2**attempt, 60))
                    continue
                break
            if resp.status_code in (429, 500, 502, 503, 504):
                retry_after = resp.headers.get("Retry-After")
                wait = float(retry_after) if retry_after and retry_after.isdigit() else min(2**attempt, 120)
                wait += 2.0
                if waited + wait > self.max_wait:
                    raise WikimediaError(f"{resp.status_code} from {url}; would wait beyond max_wait")
                if self.verbose:
                    print(f"  [wikimedia] HTTP {resp.status_code}, sleeping {wait:.0f}s", flush=True)
                time.sleep(wait)
                waited += wait
                continue
            raise WikimediaError(f"HTTP {resp.status_code} for {url}: {resp.text[:200]}")

        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        with gzip.open(tmp, "wt", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False)
        tmp.replace(path)
        return payload

    # -- Wikidata --------------------------------------------------------------------
    def sparql(self, query: str) -> list[dict[str, str]]:
        """Run a SPARQL query, returning rows as ``{variable: value}`` dicts."""
        payload = self.request_json(
            WD_SPARQL,
            data={"query": query},
            headers={"Accept": "application/sparql-results+json"},
        )
        return [{k: v["value"] for k, v in row.items()} for row in payload["results"]["bindings"]]

    def wikidata_labels(self, qids: list[str]) -> dict[str, str]:
        """German (fallback English) labels for Wikidata entities, 50 per request."""
        out: dict[str, str] = {}
        for i in range(0, len(qids), 50):
            chunk = qids[i : i + 50]
            payload = self.request_json(
                WD_API,
                {
                    "action": "wbgetentities",
                    "ids": "|".join(chunk),
                    "props": "labels",
                    "languages": "de|en",
                    "format": "json",
                },
            )
            for qid, ent in payload.get("entities", {}).items():
                labels = ent.get("labels", {})
                label = (labels.get("de") or labels.get("en") or {}).get("value")
                if label:
                    out[qid] = label
        return out

    # -- Wikipedia -------------------------------------------------------------------
    def revision_at(self, title: str, timestamp: str, _depth: int = 0) -> dict[str, Any] | None:
        """Wikitext of the last revision of ``title`` made at or before ``timestamp``.

        Returns ``None`` if the page did not exist yet. Redirect revisions are followed.
        Using *wikitext* (not rendered HTML) is deliberate: rendered pages re-expand
        templates (navigation boxes!) with their *current* content, which would leak
        post-snapshot knowledge such as who became party leader.
        """
        payload = self.request_json(
            DE_API,
            {
                "action": "query",
                "format": "json",
                "formatversion": "2",
                "prop": "revisions",
                "titles": title,
                "rvlimit": "1",
                "rvdir": "older",
                "rvstart": timestamp,
                "rvprop": "ids|timestamp|size|content",
                "rvslots": "main",
            },
        )
        pages = payload.get("query", {}).get("pages", [])
        if not pages or pages[0].get("missing") or not pages[0].get("revisions"):
            return None
        rev = pages[0]["revisions"][0]
        content = rev["slots"]["main"].get("content", "")
        head = content.lstrip()[:20].lower()
        if (head.startswith("#redirect") or head.startswith("#weiterleitung")) and _depth < 3:
            import re

            m = re.search(r"\[\[([^\]|#]+)", content)
            if m:
                return self.revision_at(m.group(1).strip(), timestamp, _depth + 1)
        return {
            "title": pages[0]["title"],
            "revid": rev["revid"],
            "timestamp": rev["timestamp"],
            "size": rev["size"],
            "content": content,
        }

    def resolve_redirects(self, titles: list[str]) -> dict[str, str]:
        """Map titles to their current canonical title (normalisation + redirects)."""
        out: dict[str, str] = {}
        for i in range(0, len(titles), 50):
            chunk = titles[i : i + 50]
            payload = self.request_json(
                DE_API,
                {
                    "action": "query",
                    "format": "json",
                    "formatversion": "2",
                    "titles": "|".join(chunk),
                    "redirects": "1",
                },
            )
            q = payload.get("query", {})
            step1 = {n["from"]: n["to"] for n in q.get("normalized", [])}
            step2 = {r["from"]: r["to"] for r in q.get("redirects", [])}
            for t in chunk:
                n = step1.get(t, t)
                out[t] = step2.get(n, n)
        return out

    def daily_pageviews(self, title: str, start: date, end: date) -> dict[str, int]:
        """Daily user page views of a de.wikipedia article, ``{YYYYMMDD: views}``."""
        art = quote(title.replace(" ", "_"), safe="")
        url = (
            f"{PAGEVIEWS}/{config.WIKI}.wikipedia/all-access/user/{art}/daily/"
            f"{start:%Y%m%d}/{end:%Y%m%d}"
        )
        payload = self.request_json(url, allow_404=True)
        if payload.get("__status__") == 404:
            return {}
        return {item["timestamp"][:8]: int(item["views"]) for item in payload.get("items", [])}
