"""Extract article-to-article links from raw MediaWiki wikitext.

Design choices (documented in ``documents/impl-docs/design.md``):

* Only links written in the article's own wikitext are used. Links that appear only
  because a *template* is expanded (navigation boxes, succession boxes) are invisible,
  which prevents leaking knowledge from after the snapshot.
* Only main-namespace article links count: no files, categories, interwiki links.
* References, and everything from the "Literatur / Weblinks / Einzelnachweise"
  sections onwards, are dropped: they mostly cite news outlets and book authors that
  would make *every* politician look related to every other.
* Calendar links (years, "17. Juli") are dropped: they connect people by coincidence.
"""

from __future__ import annotations

import re

_COMMENT = re.compile(r"<!--.*?-->", re.S)
_REF_BLOCK = re.compile(r"<ref\b[^>/]*>.*?</ref\s*>", re.S | re.I)
_REF_SELF = re.compile(r"<ref\b[^>]*/>", re.I)
_GALLERY = re.compile(r"<gallery\b.*?</gallery\s*>", re.S | re.I)
_NOWIKI = re.compile(r"<nowiki>.*?</nowiki>", re.S | re.I)
_TAIL_SECTION = re.compile(
    r"^=+\s*(Literatur|Weblinks?|Einzelnachweise|Anmerkungen|Fußnoten|Quellen|Siehe auch)\s*=+\s*$",
    re.M | re.I,
)
_LINK = re.compile(r"\[\[([^\[\]|]+?)(?:\|[^\[\]]*)?\]\]")

# Namespaces (German + English aliases) and other non-article prefixes
_NS_PREFIXES = {
    "datei", "file", "bild", "image", "kategorie", "category", "wikipedia", "wp", "hilfe",
    "help", "portal", "vorlage", "template", "spezial", "special", "benutzer", "user",
    "diskussion", "talk", "mediawiki", "modul", "module", "media", "commons", "wikt",
    "wikisource", "wikiquote", "wikidata", "d", "w", "c", "s", "b", "q", "n", "v",
}
_INTERWIKI = re.compile(r"^[a-z]{2,3}(-[a-z]+)?:", re.I)
_MONTHS = (
    "Januar|Februar|März|April|Mai|Juni|Juli|August|September|Oktober|November|Dezember"
)
_CALENDAR = re.compile(rf"^(\d{{1,4}}( v\. Chr\.)?|\d{{1,2}}\. ({_MONTHS})|({_MONTHS}) \d{{4}}|\d{{4}}er|\d+\. Jahrhundert)$")


def normalise_title(raw: str) -> str:
    """Canonical-ish page title: underscores to spaces, collapsed whitespace, capital first letter."""
    t = raw.replace("_", " ").strip()
    t = re.sub(r"\s+", " ", t)
    return t[:1].upper() + t[1:] if t else t


def strip_noise(wikitext: str) -> str:
    text = _COMMENT.sub("", wikitext)
    text = _NOWIKI.sub("", text)
    text = _REF_BLOCK.sub("", text)
    text = _REF_SELF.sub("", text)
    text = _GALLERY.sub("", text)
    m = _TAIL_SECTION.search(text)
    if m:
        text = text[: m.start()]
    return text


def extract_links(wikitext: str, own_title: str | None = None) -> list[str]:
    """Unique, normalised main-namespace link targets in order of first appearance."""
    seen: dict[str, None] = {}
    own = normalise_title(own_title) if own_title else None
    for m in _LINK.finditer(strip_noise(wikitext)):
        target = m.group(1).split("#", 1)[0]
        if not target.strip() or target.lstrip().startswith(":"):
            continue  # [[:Kategorie:X]] / [[:en:X]] and pure anchors
        target = normalise_title(target)
        if ":" in target:
            prefix = target.split(":", 1)[0].lower()
            if prefix in _NS_PREFIXES or _INTERWIKI.match(target):
                continue
        if _CALENDAR.match(target) or target == own:
            continue
        seen.setdefault(target)
    return list(seen)
