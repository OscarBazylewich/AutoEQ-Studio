"""Rigs and rig conversions (eq\\rigs.py, eq\\rigconv.py, eq\\rigmap.py; the shipped app\\eq\\rigdata.json and
rigmap.json): the rig tags, a file's rig and a target's from their names, a conversion by zero, the shipped
conversions complete, a database's own conversion (with a made-up database), the ranking's kinds of conversion, the
search list's marks, a headphones folder, a per-entry rig the app doesn't know, sources.json read once per list, a
conversion without its error figures, and the conversion by the measurement's own curve (the shipped ones complete,
its sum on a made-up one with a database's own part, a measurement the app converts by it and one whose file is too
short for it, and tools\\build_rig_conversions.py: its fit against a relation put into made-up curves, a database's
own part, and AutoEq's in-ear and over-ear files of one source kept apart).

The made-up database (the fake_db fixture) is added for the TestFakeDatabase checks only and taken away after
them."""
import os

import numpy as np
import pytest

import textfile
from eq import databases, rigconv, rigmap, rigs, settings
from helpers import paths, session, studio


def top():
    """The studio's own folder (your files' folders and data)."""
    return session.SESSION.studio


# ---------------------------------------------------------------- tags and names
def test_rig_tags(check):
    check("rigs: tags", [rigs.rig_tag(r) for r in (("5128", True), ("711", False), (None, False))] == ["5128", "711?", ""])


def test_sample_iem_on_a_5128(check):
    meas = studio.measurement_paths()
    check("rigs: the sample IEM is on a 5128", rigs.file_rig(os.path.basename(meas[0]))[0] == "5128", meas[0])


def test_target_rig_from_its_name(check):
    named = [rigs.target_rig(n, {})[0] for n in ("Harman IE 2019.txt", "Harman OE 2018 Linear.txt", "Crinacle OE.txt",
                                                  "IEF Neutral 2020.txt")]
    check("rigs: target rig from its name (over-ear names before the IEM ones: review 2)",
          named == ["711", "43AG", "43AG", "711"], named)


def test_converting_by_zero(check):
    check("rigs: converting by zero changes nothing", "\t1.000" in rigconv.convert_text("1000 1\n", [0.0] * len(rigconv.data()["grid"])))


def test_shipped_conversions_complete(check):
    # a database's own conversion (build_unit_conversions.py): used for files from that database, whatever its rig
    n = len(rigconv.data()["grid"])
    shipped = rigconv.data().get("units", [])
    check("rig units: the shipped conversions are complete", shipped and all(
        u["from"] in rigs.RIGS and len(u["conversion"]) == n and len(u["uncertainty"]) == n and u["device"] in ("iem", "headphone")
        for u in shipped), len(shipped))


# ---------------------------------------------------------------- a database's own conversion (a made-up database)
@pytest.fixture(scope="class")
def fake_db():
    """A made-up database, "Fake DB", with its own conversion: two of its files recorded in sources.json as
    downloaded from it (one of them measured on a 711) and its conversion added to the shipped ones. Afterwards the
    conversion is taken out and sources.json written back as it was.
    Gives the database's unit key."""
    saved_sources, n = rigs.sources(), len(rigconv.data()["grid"])
    with pytest.MonkeyPatch.context() as mp:
        try:
            rec = {"site_url": "https://fakedb.squig.link/", "site": "Fake DB", "name": "Test IEM"}
            rigs.record_source(["Test IEM (Fake DB) L1.txt"], rec)
            rigs.record_source(["Test IEM 711 (Fake DB) L1.txt"], dict(rec, rig="711"))
            key = rigmap.unit_key(rec)
            fake = {"unit": key, "name": "Fake DB", "device": "iem", "from": "5128", "rig": None, "models": 30,
                    "conversion": [2.0] * n, "uncertainty": [1.0] * n, "mismatch": [3.0] * n,
                    "bands": {"3000-6000": [3.0, 1.5], "10000-16000": [5.0, 3.0]}}
            mp.setitem(rigconv.data(), "units", [*rigconv.data().get("units", []), fake])
            yield key
        finally:
            textfile.write_json(rigs.SOURCES_PATH, saved_sources, indent=1)


class TestFakeDatabase:
    """The made-up database's checks, in order."""

    def test_database_from_where_downloaded(self, fake_db, check):
        key = fake_db
        check("rig units: a file's database from where it was downloaded", rigs.file_unit("Test IEM (Fake DB) L1.txt") == key
              and rigs.file_unit("unknown.txt") is None, rigs.file_unit("Test IEM (Fake DB) L1.txt"))

    def test_unknown_rig_gets_its_own_conversion(self, fake_db, check):
        c = settings.with_auto({})
        st = rigconv.status(c, "IEM 5128 DF.txt", [os.path.join(top(), "Measurements", "Test IEM (Fake DB) L1.txt")])
        check("rig units: a database of unknown rig gets its own conversion", st.get("state") == "available" and st.get("unit") == "Fake DB"
              and st["meas_rig"] is None and st["conversion"][0] == 2.0, {k: st.get(k) for k in ("state", "unit", "meas_rig")})

    def test_own_conversion_before_the_rigs_average(self, fake_db, check):
        c = settings.with_auto({})
        st = rigconv.status(c, "IEM 5128 DF.txt", [os.path.join(top(), "Measurements", "Test IEM 711 (Fake DB) L1.txt")])
        check("rig units: its own conversion before the rigs' average", st.get("unit") == "Fake DB" and st["meas_rig"] == "711", st.get("unit"))

    def test_none_from_that_rig_same_rig(self, fake_db, check):
        c = settings.with_auto({})
        st = rigconv.status(c, "Harman IE 2019.txt", [os.path.join(top(), "Measurements", "Test IEM 711 (Fake DB) L1.txt")])
        check("rig units: none from that rig: as before (same rig)", st.get("state") == "same" and not st.get("unit"), st.get("state"))

    def test_ranking_kinds_of_conversion(self, fake_db, check):
        # ranking measurements ("Other measurements of this model"): the rig counts by the error left after converting
        key = fake_db
        own, avg = rigconv.expected_rig_error("iem", "5128", None, key), rigconv.expected_rig_error("iem", "5128", "711", None)
        check("rig ranking: own conversion, the rigs' average, same rig, unknown", own["how"] == "own" and avg["how"] == "rigs"
              and 0 <= avg["rig_part"] < avg["error"] and rigconv.expected_rig_error("iem", "5128", "5128", None)["how"] == "same"
              and rigconv.expected_rig_error("iem", "5128", None, None)["how"] == "unknown", (own.get("how"), avg))

    def test_search_list_marks(self, fake_db, check):
        pu = rigconv.page_units()
        check("rig units: the search list's marks", "Fake DB" in pu and pu["Fake DB"][0]["from"] == "5128", list(pu)[:3])


# ---------------------------------------------------------------- odd cases
def test_headphones_folder_without_a_record(eq_cfg, check):
    # IEM or headphone: the folder when a file has no record (the hint was " ")
    hp_dir = os.path.join(databases.DOWNLOAD_DIR, databases.folder_name("Earphones Archive headphones (5128)"))
    # (an HMS target: its name says no kind, so the measurement's folder decides; a 711 target means an IEM anyway)
    st_hp = rigconv.status(eq_cfg, os.path.join(top(), "Targets", "Neutral HMS target.txt"),
                           [os.path.join(hp_dir, "Some Model L.txt")])
    check("rigs: a file's folder says headphones when there's no record", st_hp.get("device") == "headphone",
          {k: st_hp.get(k) for k in ("state", "meas_rig", "target_rig", "device")})


def test_a_file_known_by_its_tag_has_its_databases_rig(monkeypatch, check):
    # (a file with a "(database)" tag and no record had the rig of the app's list of databases, not the
    # rig worked out from the database's measurements, which a recorded file of the same database had)
    units = {"https://sai.squig.link": {"rig": "43AG", "confidence": "high", "models": 59, "wins": 0.8},
             "https://squig.link": {"rig": "711", "confidence": "high", "models": 60, "wins": 0.9,
                                    "entries": {"Odd One": "5128"}}}
    monkeypatch.setitem(rigmap._data, "d", {"units": units})
    names = ("Sony WH-1000XM5 (Unheard).txt", "Some IEM (Super) L.txt", "Odd One (Super) R.txt")
    by_tag = [rigs.file_rig(n, recorded={}) for n in names]
    recorded = [rigs.file_rig("a.txt", recorded={"a.txt": {"site_url": u, "name": n}})
                for u, n in (("https://sai.squig.link/", "Sony WH-1000XM5"), ("https://squig.link/", "Some IEM"),
                             ("https://squig.link/", "Odd One"))]
    monkeypatch.setitem(rigmap._data, "d", {"units": {}})
    listed = [rigs.file_rig(n, recorded={}) for n in names[:2]]
    monkeypatch.undo()
    check("rigs: a file known by its “(database)” tag has the rig worked out from that database's measurements, as "
          "a file with a record has (an entry's own rig too)",
          by_tag == recorded == [("43AG", True), ("711", True), ("5128", True)], (by_tag, recorded))
    check("rigs: without an answer from the measurements, it has the rig of the list of databases (none for Unheard "
          "Lab's headphones; a guess for Super* Review's IEMs)", listed == [(None, False), ("711", False)], listed)
    guesses = [rigs.file_rig(n, recorded={}) for n in ("KZ ZS10 Pro_BK5128_raw.txt", "Part 15128-2.txt",
                                                       "Model 7110.txt", "IEM on a 711.txt")]
    check("rigs: a rig in a file's name is a guess, and a longer number that has 5128 or 711 in it is none",
          guesses == [("5128", False), (None, False), (None, False), ("711", False)], guesses)


def test_unknown_per_entry_rig_not_used(monkeypatch, check):
    # a per-entry rig the app doesn't know isn't used
    monkeypatch.setitem(rigmap._data, "d", {"units": {"https://m.squig.link": {"rig": "711", "confidence": "high", "models": 5, "wins": 4,
                                                                            "entries": {"Odd": "unknown", "Fine": "5128"}}}})
    odd_rig = rigmap.lookup({"site_url": "https://m.squig.link/", "name": "Odd"})
    fine_rig = rigmap.lookup({"site_url": "https://m.squig.link/", "name": "Fine"})
    monkeypatch.undo()  # (rigmap.json's own data back)
    # (the answer has no third value, words on how the rig was found, that no screen showed)
    check("rigs: a per-entry rig the app doesn't know isn't used (it broke the comparison)",
          odd_rig == (None, False) and fine_rig == ("5128", True), (odd_rig, fine_rig))


def test_targets_rigs_read_sources_once(monkeypatch, check):
    # targets' rigs: sources.json read once per list, not once per target
    reads, real_sources = [], rigs.sources
    monkeypatch.setattr(rigs, "sources", lambda: (reads.append(1), real_sources())[1])
    rigs.library_rigs([{"kind": "target", "name": f"T{i}", "files": [f"T{i}.txt"], "folder": top()} for i in range(5)])
    monkeypatch.undo()
    check("rigs: the targets' rigs read sources.json once per list", len(reads) == 1, len(reads))


def test_conversion_without_error_figures_not_used(tmp_path, monkeypatch, check):
    # a rig conversion without its error figures isn't used (working out its error stopped the app's start)
    rigconv.data()  # (the shipped conversions loaded, so they are put back after the test)
    monkeypatch.delitem(rigconv._data, "d")
    monkeypatch.setattr(rigconv, "DATA_PATH", os.path.join(tmp_path, "odd rigdata.json"))
    good = {"device": "iem", "from": "5128", "to": "711", "models": 3, "bands": {"1000-3000": [2, 1]}, "conversion": [0, 0],
            "uncertainty": [1, 1], "mismatch": [0, 0]}
    textfile.write_json(rigconv.DATA_PATH, {"grid": [20, 20000], "pairs": [good, dict(good, bands={}, to="43AG")],
                                            "units": [{"unit": "u", "from": "711", "name": "U", "bands": None}]})
    kept_pairs, units = [p["to"] for p in rigconv.data()["pairs"]], rigconv.page_units()
    monkeypatch.undo()  # (the shipped conversions back)
    check("rigs: a conversion without its error figures isn't used (no crash)", kept_pairs == ["711"] and units == {},
          (kept_pairs, units))


def test_traced_file_rig_from_its_record(check):
    # (the picture from a website: the tracer's file of a database entry has the name that the user gave,
    # or "… (2)"; its source record gives the database's rig)
    names = ["My own name.txt", "Truthear Gate (Hangout 5128) (2).txt"]
    before = [rigs.file_rig(n) for n in names]
    rigs.record_source(names, {"site_url": "https://graph.hangout.audio/iem/5128/",
                               "site": "Hangout.Audio IEMs (Crinacle, 5128)", "name": "Truthear Gate"})
    try:
        after = [rigs.file_rig(n) for n in names]
    finally:
        rigs.forget_source(names)
    check("rigs: a traced file's rig comes from its record when the name has no tag (or a number after it)",
          after == [("5128", True), ("5128", True)] and before[0] == (None, False) and before[1] != ("5128", True),
          (before, after))


def test_rig_notes_of_the_tags(monkeypatch, check):
    # (how the app found a rig, in the tooltip of a rig tag. Each part ends without a
    # period, so the joined text has no doubled punctuation)
    units = {"https://a.squig.link": {"name": "A", "rig": "5128", "confidence": "stated", "source": "its About page"},
             "https://b.squig.link": {"name": "B", "rig": "711", "confidence": "high", "models": 41, "wins": 0.93},
             "https://c.squig.link": {"name": "C", "rig": "711", "confidence": "medium", "models": 12, "wins": 0.67,
                                      "loose": True, "mixed": True},
             "https://d.squig.link": {"name": "D", "rig": "unknown", "confidence": "high", "models": 9, "wins": 0.4},
             "https://e.squig.link": {"name": "E", "rig": "711", "confidence": "low", "models": 3, "wins": 0.5}}
    monkeypatch.setitem(rigmap._data, "d", {"units": units})
    notes = rigmap.site_notes()
    unknown = rigmap.lookup({"site_url": "https://d.squig.link/", "name": "X"})
    monkeypatch.undo()
    check("rig notes: a rig that the source gives, with the place", notes.get("A") == "from source (its About page)",
          notes.get("A"))
    check("rig notes: a rig from the measurements, sure", notes.get("B") == "estimated from 41 shared models (93% match "
          "this rig)", notes.get("B"))
    check("rig notes: a weaker match, entries with a rig of their own, and not sure: one sentence each",
          notes.get("C") == "estimated from 12 shared models (67% match this rig). Weaker match than same-rig "
          "measurements (likely a clone or different rig). Some measurements match another rig and are labeled "
          "individually. Low confidence", notes.get("C"))
    check("rig notes: a database on none of the rigs that the app knows",
          notes.get("D") == "matches none of the 4 known rigs: estimated from 9 shared models (40% match this rig)"
          and unknown == (None, False), (notes.get("D"), unknown))
    check("rig notes: a weak result gives no note, and no note has doubled punctuation",
          "E" not in notes and not any(bad in t for t in notes.values() for bad in ("..", ". .", " ,", "  ")), notes)


def test_target_rig_says_where_it_is_from(check):
    # (the list "Rig of your target" shows it in ( ) after the rig: "Automatic: … (from its name)")
    rec = {"My target.txt": {"site_url": "https://graph.hangout.audio/iem/5128/",
                             "site": "Hangout.Audio IEMs (Crinacle, 5128)", "name": "My target"}}
    recorded = rigs.target_rig("My target.txt", rec)
    named = rigs.target_rig("Harman IE 2019.txt", {})
    check("rigs: a target from a database says “from {its database}”, one by its name “from its name”",
          recorded == ("5128", "from Hangout.Audio IEMs (Crinacle, 5128)") and named == ("711", "from its name"),
          (recorded, named))


def test_target_saved_from_adjust_says_your_adjusted(check):
    # (Save as a target… of Adjust records rigs.ADJUSTED and the name of the target it was made from. A record made
    # by an older version has the words of that time in the file: it shows with the words of today.)
    new = rigs.target_rig("Mine.csv", {"Mine.csv": {"site": rigs.ADJUSTED + "Harman IE 2019", "rig": "711"}})
    old = rigs.target_rig("Mine.csv", {"Mine.csv": {"site": "your adjustments of Harman IE 2019", "rig": "711"}})
    check("rigs: a target saved from Adjust says “from your adjusted {target}”, an older record too",
          new == old == ("711", "from your adjusted Harman IE 2019"), (new, old))


# ---------------------------------------------------------------- the conversion by the measurement's own curve
def _made_up_shape(n):
    """A pair's "shape" for a made-up pair of rigs: the difference is 1 dB everywhere, plus 0.5 dB for each dB the
    curve is above 0 dB at the grid's point 100, spread over the whole curve."""
    p, q = np.zeros((n, 1)), np.full((1, n), 0.5)
    p[100, 0] = 1.0
    side = {"mx": [0.0] * n, "md": [1.0] * n, "p": p.tolist(), "q": q.tolist(), "models": 40,
            "bands": {"1000-3000": [3.0, 1.0]}, "uncertainty": [0.7] * n, "own": {"a database": [0.25] * n}}
    return {"to": side, "from": dict(side, md=[2.0] * n)}


def _curve_text(grid, values):
    return "".join(f"{f:.3f}\t{v:.3f}\n" for f, v in zip(grid, values, strict=True))


def test_shipped_conversions_by_curve_complete(check):
    # (a pair with under 30 models on the two rigs has none: IEMs between a 711 and an HMS)
    grid = rigconv.data()["grid"]
    n, bad, have = len(grid), [], []
    for pair in rigconv.data()["pairs"]:
        for side, m in (pair.get("shape") or {}).items():
            ok = side in ("to", "from") and np.shape(m["p"])[0] == n and np.shape(m["q"]) == (np.shape(m["p"])[1], n) \
                and len(m["mx"]) == len(m["md"]) == len(m["uncertainty"]) == n and m["models"] >= 30 \
                and rigconv.error_of(m["bands"]) < rigconv.error_of(m["bands"], after=False) \
                and all(u in rigmap.data()["units"] and len(v) == n for u, v in m["own"].items())
            have.append((pair["device"], pair["from"], pair["to"], side))
            if not ok:
                bad.append(have[-1])
    check("rigs: the shipped conversions by the curve are complete, gain, and name databases the app knows",
          not bad and {("iem", "711", "5128", "to"), ("iem", "711", "5128", "from"), ("headphone", "43AG", "5128", "to"),
                       ("headphone", "43AG", "5128", "from")} <= set(have), (bad, have))


def test_shipped_conversions_by_curve_point_the_average_s_way(check):
    # (the builder's two sides and the app's sign: for the average curve of a side's models, the conversion by the
    # curve is close to the pair's average, the same way round, both ways)
    grid, far = rigconv.data()["grid"], []
    band = (grid >= 1000) & (grid <= 10000)
    for pair in rigconv.data()["pairs"]:
        for side, frm, to in (("to", pair["from"], pair["to"]), ("from", pair["to"], pair["from"])):
            m = (pair.get("shape") or {}).get(side)
            if m:
                # (mx is smoothed already; smoothed once more it is nearly the same)
                got = np.array(rigconv.find_by_curve(pair["device"], frm, to, np.array(m["mx"]))["conversion"])[band]
                average = np.array(rigconv.find(pair["device"], frm, to)["conversion"])[band]
                if np.corrcoef(got, average)[0, 1] < 0.5:
                    far.append((pair["device"], frm, to, round(float(np.corrcoef(got, average)[0, 1]), 2)))
    check("rigs: the shipped conversions by the curve point the same way as the pairs' averages", not far, far)


def test_conversion_by_curve_is_the_data_s_sum(monkeypatch, check):
    grid = rigconv.data()["grid"]
    n = len(grid)
    pair = dict(rigconv.data()["pairs"][0], device="iem", to="rigB", shape=_made_up_shape(n))
    pair["from"] = "rigA"
    monkeypatch.setitem(rigconv.data(), "pairs", [*rigconv.data()["pairs"], pair])
    curve = np.zeros(n)
    curve[60:140] = 4.0  # (smoothed, it is still 4 dB at point 100)
    on_b = rigconv.find_by_curve("iem", "rigA", "rigB", curve)   # (a rigA target for a measurement on rigB)
    on_a = rigconv.find_by_curve("iem", "rigB", "rigA", curve)   # (the other way round: the "from" side, taken away)
    own = rigconv.find_by_curve("iem", "rigB", "rigA", curve, "a database")
    other = rigconv.find_by_curve("iem", "rigB", "rigA", curve, "another database")
    check("rigs: the conversion by the curve is the mean plus the curve's part (and the database's own part, for a "
          "database that has one), taken away for the other way round",
          np.allclose(on_b["conversion"], 3.0) and np.allclose(on_a["conversion"], -4.0) and on_b["by_curve"]
          and np.allclose(own["conversion"], -4.25) and other["conversion"] == on_a["conversion"]
          and on_b["uncertainty"][0] == 0.7 and on_b["models"] == 40
          and rigconv.find_by_curve("iem", "rigA", "rigB", None) is None
          and rigconv.find_by_curve("iem", "rigA", "43AG", curve) is None,
          (on_b["conversion"][:2], on_a["conversion"][:2]))


def test_measurement_converted_by_its_own_curve(tmp_path, check):
    # (two measurements with a 5128 tag and a 711 target: each gets its own conversion; a file that ends at 8 kHz
    # can't be read for it and gets the rigs' average)
    grid = rigconv.data()["grid"]
    cfg = settings.with_auto({})
    bright = np.where(grid > 3000, 6.0, 0.0)
    files = {"flat": np.zeros(len(grid)), "bright": bright}
    st = {}
    for name, values in files.items():
        path = os.path.join(tmp_path, f"Model {name} (Crinacle 5128) L.txt")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(_curve_text(grid, values))
        st[name] = rigconv.status(cfg, "Harman IE 2019.txt", [path])
    short = os.path.join(tmp_path, "Model short (Crinacle 5128) L.txt")
    with open(short, "w", encoding="utf-8") as fh:
        fh.write(_curve_text(grid[grid < 8000], np.zeros(int((grid < 8000).sum()))))
    st["short"] = rigconv.status(cfg, "Harman IE 2019.txt", [short])
    average = rigconv.find("iem", "711", "5128")
    check("rigs: a measurement on another rig than the target's is converted by its own curve; a file too short "
          "for that by the rigs' average",
          all(s["state"] == "available" and s["meas_rig"] == "5128" for s in st.values())
          and st["flat"]["by_curve"] and st["bright"]["by_curve"] and not st["short"]["by_curve"]
          and not np.allclose(st["flat"]["conversion"], st["bright"]["conversion"], atol=0.2)
          and st["short"]["conversion"] == average["conversion"] and len(st["flat"]["conversion"]) == len(grid),
          {k: (s.get("state"), s.get("meas_rig"), s.get("by_curve")) for k, s in st.items()})


def test_ranking_uses_the_conversion_by_curve_s_error(check):
    got = rigconv.expected_rig_error("iem", "711", "5128", None)
    side = next(p for p in rigconv.data()["pairs"] if (p["device"], p["from"], p["to"]) == ("iem", "711", "5128"))["shape"]["to"]
    check("rig ranking: a measurement on another rig counts by the error the conversion by its curve leaves",
          got["how"] == "rigs" and got["error"] == rigconv.error_of(side["bands"]) and got["models"] == side["models"], got)


def test_builder_finds_a_relation_put_into_curves(check):
    # (tools\\build_rig_conversions.py: 80 made-up curves whose difference is 2 dB plus half of what the curve has
    # above 3 kHz, and 1.5 dB more in the 20 curves of the database "odd"; its fit, kept in the data's form, gives a
    # new curve's difference)
    tool = paths.import_tool("build_rig_conversions")
    grid = np.geomspace(20, 20000, 120)
    rng = np.random.default_rng(3)
    tilt = rng.normal(0, 3, 80)
    curves = np.outer(tilt, grid > 3000) + rng.normal(0, 0.05, (80, 120))
    x = np.array([rigconv.smooth(c, grid) for c in curves])
    units = ["odd" if i % 4 == 0 else "usual" for i in range(80)]
    diff = 2.0 + 0.5 * np.outer(tilt, grid > 3000) + np.array([[1.5 * (u == "odd")] * 120 for u in units])
    side = tool.build_side(x, diff, [f"m{i}" for i in range(80)], units, grid)
    new = np.where(grid > 3000, 4.0, 0.0)
    got = tool.predict({k: np.array(side[k]) for k in ("mx", "md", "p", "q")}, rigconv.smooth(new, grid))
    usual, odd = got + np.array(side["own"]["usual"]), got + np.array(side["own"]["odd"])
    check("rig builder: the fit finds the relation and a database's own part, and its figures say that it gained",
          np.allclose(usual[grid > 5000], 4.0, atol=0.4) and np.allclose(usual[grid < 1500], 2.0, atol=0.4)
          and np.allclose((odd - usual)[grid < 1500], 1.5, atol=0.4) and side["models"] == 80
          and side["bands"]["6000-10000"][1] < 0.3 * side["bands"]["6000-10000"][0] and len(side["uncertainty"]) == 120,
          (usual[:2], (odd - usual)[:2], side["bands"]["6000-10000"]))


def test_builder_keeps_autoeq_s_two_kinds_apart(tmp_path, check):
    # (an AutoEq file's name, "<model> (<source>).csv", doesn't say in-ear or over-ear; a source's two kinds are on
    # different rigs: over-ears were learned from as IEMs. The databases' lists say the kind.)
    tool = paths.import_tool("build_rig_conversions")
    folder = os.path.join(tmp_path, "downloads", "AutoEq (GitHub)")
    os.makedirs(folder)
    for name in ("An IEM (Src).csv", "A Headphone (Src).csv", "In Both (Src).csv", "Not Listed (Src).csv"):
        with open(os.path.join(folder, name), "w", encoding="utf-8") as fh:
            fh.write("frequency,raw\n20,0\n20000,0\n")
    item = lambda name, form: {"kind": "measurement", "name": name, "sub": f"Src · {form}"}  # noqa: E731
    lists = {"https://github.com/jaakkopasanen/AutoEq": {"items": [
        item("An IEM", "in-ear"), item("A Headphone", "over-ear"), item("In Both", "in-ear"), item("In Both", "over-ear")]}}
    units = {"autoeq|Src|in-ear": {"name": "AutoEq: Src (in-ear)", "device": "iem", "rig": "711", "confidence": "stated"},
             "autoeq|Src|over-ear": {"name": "AutoEq: Src (over-ear)", "device": "headphone", "rig": "43AG", "confidence": "high"}}
    got = tool.models_by_rig(os.path.join(tmp_path, "downloads"), units, tool.autoeq_forms(lists))
    check("rig builder: an AutoEq source's in-ear and over-ear files go to their own rigs (one in both: to neither)",
          {k: sorted(v) for k, v in got.items()} == {("iem", "711"): ["an iem"], ("headphone", "43AG"): ["a headphone"]}
          and list(got["iem", "711"]["an iem"]) == ["autoeq|Src|in-ear"], {k: sorted(v) for k, v in got.items()})
