from spd_predictor.wikitext import extract_links, normalise_title


def test_basic_links_and_piped_and_anchor():
    text = "Er war [[Bundeskanzler]] und [[Gerhard Schröder|Schröder]] sah [[Agenda 2010#Reform|die Agenda]]."
    assert extract_links(text) == ["Bundeskanzler", "Gerhard Schröder", "Agenda 2010"]


def test_namespaces_interwiki_and_calendar_dropped():
    text = (
        "[[Datei:Foto.jpg|mini|[[Bild]]]] [[Kategorie:SPD-Mitglied]] [[:Kategorie:Politiker]] "
        "[[en:Olaf Scholz]] [[1958]] [[14. Juni]] [[Juni 2019]] [[Hamburg]]"
    )
    # nested link inside file caption ([[Bild]]) is a plain article link and is kept
    assert extract_links(text) == ["Bild", "Hamburg"]


def test_refs_comments_and_tail_sections_stripped():
    text = (
        "[[Hamburg]]<ref>[[Der Spiegel]]</ref><ref name=a/> <!-- [[Kommentar]] -->\n"
        "== Leben ==\n[[Bürgermeister]]\n== Literatur ==\n[[Autor Eins]]\n== Weblinks ==\n[[Autor Zwei]]"
    )
    assert extract_links(text) == ["Hamburg", "Bürgermeister"]


def test_self_link_removed_and_dedup_and_normalisation():
    text = "[[Olaf Scholz|Scholz]] [[Hamburg]] [[hamburg|Hamburg]] [[Freie_und_Hansestadt Hamburg]]"
    assert extract_links(text, own_title="Olaf Scholz") == ["Hamburg", "Freie und Hansestadt Hamburg"]


def test_normalise_title():
    assert normalise_title("  freie_und  hansestadt ") == "Freie und hansestadt"
