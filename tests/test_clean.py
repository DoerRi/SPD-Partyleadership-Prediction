from datetime import date

from spd_predictor import clean, config


def test_parse_wd_date_handles_imprecise_dates():
    assert clean.parse_wd_date("+2019-12-06T00:00:00Z") == date(2019, 12, 6)
    assert clean.parse_wd_date("+2027-00-00T00:00:00Z") == date(2027, 1, 1)
    assert clean.parse_wd_date("+2027-00-00T00:00:00Z", end=True) == date(2027, 12, 31)
    assert clean.parse_wd_date("+2021-02-00T00:00:00Z", end=True) == date(2021, 2, 28)
    assert clean.parse_wd_date(None) is None and clean.parse_wd_date("garbage") is None


def _ref():
    people = {
        q: {"qid": q, "title": q, "birth": date(1960, 1, 1), "death": None, "member_start": None, "member_end": date.max}
        for q in ("A", "B", "C", "D")
    }
    people["D"]["death"] = date(2010, 1, 1)
    offices = [
        {"qid": "A", "class": "mdb", "office": "", "start": date(2005, 1, 1), "end": None},
        {"qid": "B", "class": "mdb", "office": "", "start": date(2000, 1, 1), "end": date(2016, 6, 1)},  # left within grace
        {"qid": "C", "class": "mdb", "office": "", "start": date(2000, 1, 1), "end": date(2010, 1, 1)},  # long gone
        {"qid": "D", "class": "mdb", "office": "", "start": date(2000, 1, 1), "end": None},  # dead
    ]
    chairs = [{"qid": "A", "name": "A", "start": date(2010, 1, 1), "end": date(2018, 1, 1)}]
    return clean.Reference(people, offices, chairs)


def test_pool_rules(tmp_path, monkeypatch):
    monkeypatch.setattr(clean, "POOLS_DIR", tmp_path)
    snap = config.Snapshot(date(2017, 3, 19), 90, date(2016, 12, 19))
    pool = clean.build_pool(_ref(), snap)
    # A is the sitting chair (excluded), C left office too long ago, D is dead
    assert [p["qid"] for p in pool] == ["B"]


def test_incumbents_use_inclusive_dates():
    assert clean.incumbents(_ref(), date(2010, 1, 1)) == {"A"}
    assert clean.incumbents(_ref(), date(2018, 1, 2)) == set()
