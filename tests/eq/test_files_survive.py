"""Each file the EQ part writes, through a power cut in the middle of its save and damaged on load: its settings,
History, Listen's lists, the database lists' cache, squig.link's list, the list-only marks, the search's cache, the
calculations' timing, the record of where files came from, the saved EQ files, the curve files added and downloaded,
and AutoEQ Local's files brought over. After a cut the file is as it was (no half file, no temporary file); a
damaged one loads as none or the defaults, with no error. Every file is in the test's own folder (tmp_path).
(tests\\helpers\\files.py: the power cut)"""
import json
import os

import pytest

from eq import autoset, bring_over, databases, eqtext, exports, history, inputs, library, listening, rigs, settings
from helpers.files import saved_under_cut
import textfile

CURVE = "".join(f"{20 * 1.1 ** i:.2f}\t{80 + i % 5}\n" for i in range(80))
FILTERS = [{"type": "PK", "freq": 1000, "gain": -2.0, "q": 1.0, "enabled": True}]
DAMAGED = ("", "{\"cut off", "\x00\xff" * 50, "[" * 50_000)  # (empty, cut off, binary, nested too deep)


def _write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", errors="surrogateescape") as fh:
        fh.write(text)


def _survives(check, name, folder, path, save_first, save_again):
    """save_first makes the file; save_again, during a power cut, changes nothing."""
    save_first()
    check(f"{name}: the save writes the file", os.path.isfile(path), path)
    err, changed, left = saved_under_cut(folder, save_again)
    check(f"{name}: a power cut in the middle of a save leaves the file as it was, and no temporary file",
          not changed and not left, (err, sorted(changed), left))


def _loads_damaged(check, name, path, load):
    """load() of each damaged form gives no error."""
    said = {}
    for text in DAMAGED:
        _write(path, text)
        try:
            load()
            said[text[:10]] = "ok"
        except Exception as e:  # noqa: BLE001 - the check says it
            said[text[:10]] = repr(e)
    check(f"{name}: a damaged file loads with no error", set(said.values()) == {"ok"}, said)


def test_eq_settings(tmp_path, check):
    path = os.path.join(tmp_path, "settings.json")
    cfg = settings.with_auto({"mode": "best_fit"})
    _survives(check, "eq settings", tmp_path, path, lambda: settings.save(cfg, path),
              lambda: settings.save(dict(cfg, eq_app="apo"), path))
    _loads_damaged(check, "eq settings", path, lambda: settings.load(path))


def test_history(monkeypatch, tmp_path, check):
    monkeypatch.setattr(history, "PATH", os.path.join(tmp_path, "history.json"))
    entry = {"key": "k", "filters": FILTERS, "label": "A"}
    _survives(check, "history", tmp_path, history.PATH, lambda: history.add(entry),
              lambda: history.add(dict(entry, key="k2")))
    _loads_damaged(check, "history", history.PATH, history.entries)


def test_listen_lists(monkeypatch, tmp_path, check):
    monkeypatch.setattr(listening, "PATH", os.path.join(tmp_path, "listen.json"))
    eq = {"name": "A", "filters": FILTERS, "preamp": -2.0}
    _survives(check, "listen", tmp_path, listening.PATH, lambda: listening.put("IEM", [eq]),
              lambda: listening.put("IEM", [eq, dict(eq, name="B")]))
    _loads_damaged(check, "listen", listening.PATH, lambda: listening.get("IEM"))


def test_database_lists_cache(monkeypatch, tmp_path, check):
    monkeypatch.setattr(databases, "CACHE_PATH", os.path.join(tmp_path, "databases.json"))
    one = {"https://a/": {"time": 1.0, "v": databases.LIST_VERSION, "items": [{"kind": "target", "name": "N"}]}}
    _survives(check, "lists' cache", tmp_path, databases.CACHE_PATH, lambda: databases._save_cache(one),
              lambda: databases._save_cache(dict(one, **{"https://b/": one["https://a/"]})))
    _loads_damaged(check, "lists' cache", databases.CACHE_PATH, databases.load_cache)


def test_squiglinks_list_and_the_list_only_marks(db_guard, monkeypatch, tmp_path, check):
    monkeypatch.setattr(databases, "DIRECTORY_PATH", os.path.join(tmp_path, "squigsites.json"))
    sites = [{"username": "a", "urlType": "subdomain", "name": "A", "dbs": [{"type": "iems", "folder": "/"}]}]
    db_guard.stub_get(lambda url, **k: (json.dumps(sites), url))
    _survives(check, "squig.link's list", tmp_path, databases.DIRECTORY_PATH, lambda: databases.directory(refresh=True),
              lambda: databases.directory(refresh=True))
    _loads_damaged(check, "squig.link's list", databases.DIRECTORY_PATH, databases.saved_directory)
    monkeypatch.setattr(databases, "LIST_ONLY_PATH", os.path.join(tmp_path, "list_only.json"))
    _survives(check, "list-only marks", tmp_path, databases.LIST_ONLY_PATH,
              lambda: databases._keep_refusal("https://a.squig.link/", True),
              lambda: databases._keep_refusal("https://b.squig.link/", True))
    _loads_damaged(check, "list-only marks", databases.LIST_ONLY_PATH, databases._read_marks)


def test_the_searchs_cache(monkeypatch, tmp_path, check):
    monkeypatch.setattr(library, "CACHE_PATH", os.path.join(tmp_path, "cache", "library.json"))
    found = os.path.join(tmp_path, "Documents")
    _write(os.path.join(found, "c.txt"), CURVE)
    _survives(check, "search's cache", os.path.join(tmp_path, "cache"), library.CACHE_PATH,
              lambda: library._scan([found]), lambda: library._scan([found, str(tmp_path)]))
    _loads_damaged(check, "search's cache", library.CACHE_PATH, lambda: library._scan([found]))
    check("search's cache: the search after a damaged cache ends with no error", not library.status().get("error"),
          library.status())


def test_timing_and_the_record_of_sources(monkeypatch, tmp_path, check):
    monkeypatch.setattr(autoset, "TIMING_PATH", os.path.join(tmp_path, "timing.json"))
    monkeypatch.setattr(autoset, "_work_of_run", lambda cfg, mode: (1.0, 10.0))
    cfg = settings.with_auto({"mode": "best_fit"})
    _survives(check, "timing", tmp_path, autoset.TIMING_PATH, lambda: autoset.learn(cfg, "best_fit", 30.0),
              lambda: autoset.learn(cfg, "best_fit", 60.0))
    _loads_damaged(check, "timing", autoset.TIMING_PATH, autoset._timing_factors)
    monkeypatch.setattr(rigs, "SOURCES_PATH", os.path.join(tmp_path, "sources.json"))
    it = {"site_url": "https://a/", "site": "A", "sub": "", "name": "N", "kind": "measurement"}
    _survives(check, "sources", tmp_path, rigs.SOURCES_PATH, lambda: rigs.record_source(["N.txt"], it),
              lambda: rigs.record_source(["M.txt"], it))
    _loads_damaged(check, "sources", rigs.SOURCES_PATH, lambda: rigs.record_source(["K.txt"], it))


def test_saved_eq_files(tmp_path, check):
    out = os.path.join(tmp_path, "Saved EQs")
    cfg = settings.with_auto({"mode": "best_fit"})
    path = os.path.join(out, exports.file_base("My EQ") + " - ParametricEQ.txt")
    save = lambda gain: exports.write(cfg, [dict(FILTERS[0], gain=gain)], -2.0, "My EQ", formats=["apo"],  # noqa: E731
                                      out_dir=out)
    written, _pre = save(-2.0)
    path = next(iter(written.values()))
    _survives(check, "saved EQ", out, path, lambda: save(-2.0), lambda: save(-5.0))
    _loads_damaged(check, "saved EQ", path, lambda: eqtext.read(textfile.read(path)))


def test_curve_files_added_and_downloaded(db_guard, monkeypatch, tmp_path, check):
    where = os.path.join(tmp_path, "Targets")
    monkeypatch.setattr(inputs, "folder", lambda kind: where)
    _survives(check, "added curve", where, os.path.join(where, "T.txt"),
              lambda: inputs.add_files("target", [("T.txt", CURVE)]),
              lambda: inputs.add_files("target", [("U.txt", CURVE)]))
    _loads_damaged(check, "added curve", os.path.join(where, "T.txt"),
                   lambda: library.sniff(os.path.join(where, "T.txt")))
    it = {"id": "i", "site": "S", "site_url": "https://s.test/", "name": "N", "tag": "S", "kind": "measurement",
          "ref": {"file": "N"}}
    monkeypatch.setattr(databases, "item", lambda item_id: it)
    monkeypatch.setattr(databases, "DOWNLOAD_DIR", os.path.join(tmp_path, "downloads"))
    monkeypatch.setattr(databases, "_conf_for", lambda item: {"base": "https://s.test/data/", "samples": 0,
                                                              "channels": ["L"]})
    db_guard.stub_get(lambda url, **k: (CURVE, url))
    folder = os.path.join(databases.DOWNLOAD_DIR, "S")
    err, changed, left = saved_under_cut(tmp_path, lambda: databases.download("i", lambda t: 80))
    check("downloaded curve: a power cut in the middle of a download leaves no file and no temporary file",
          not changed and not left and err is not None, (err, sorted(changed), left))
    paths, _it = databases.download("i", lambda t: len(t.splitlines()))
    with open(paths[0], "w", encoding="utf-8") as fh:  # (cut off: a copy from before the downloads were whole)
        fh.write(CURVE[:30])
    got, _it = databases.download("i", lambda t: len(t.splitlines()))
    check("downloaded curve: a damaged copy is downloaded again whole",
          textfile.read(got[0]).replace("\r\n", "\n") == CURVE,
          textfile.read(got[0])[:40])
    assert folder


def test_autoeq_locals_files_brought_over(monkeypatch, tmp_path, check):
    src = os.path.join(tmp_path, "AutoEQ Local")
    _write(os.path.join(src, "inputs", "target", "T.csv"), "20,0\n")
    _write(os.path.join(src, "data", "history.json"), "[]")
    dest = os.path.join(tmp_path, "studio")
    monkeypatch.setattr(bring_over.paths, "SETTINGS_PATH", os.path.join(dest, "data", "settings.json"))
    monkeypatch.setattr(bring_over.paths, "CACHE", os.path.join(dest, "data", "cache"))
    monkeypatch.setattr(bring_over.paths, "DATA", os.path.join(dest, "data"))
    monkeypatch.setattr(bring_over.paths, "SOURCES_PATH", os.path.join(dest, "inputs", "sources.json"))
    monkeypatch.setattr(bring_over, "FOLDERS", [(r"inputs\target", os.path.join(dest, "Targets"))])
    os.makedirs(dest)
    err, changed, left = saved_under_cut(dest, lambda: bring_over.bring_over(src))
    check("bring over: a power cut in the middle leaves no half copy, and it is done again at the next start",
          not changed and not left, (err, sorted(changed), left))
    done = bring_over.bring_over(src)
    check("bring over: the next start brings the files whole", len(done) == 2
          and textfile.read(os.path.join(dest, "Targets", "T.csv")).replace("\r\n", "\n") == "20,0\n", done)


@pytest.mark.parametrize("text", DAMAGED, ids=["empty", "cut off", "binary", "nested"])
def test_a_damaged_curve_file_is_no_curve(tmp_path, text, check):
    path = os.path.join(tmp_path, "c.txt")
    _write(path, text)
    check("curve files: a damaged one is no curve, with no error", library.sniff(path) is None, library.sniff(path))


def test_a_saved_eq_as_a_wav_file(tmp_path, check):
    out = os.path.join(tmp_path, "Saved EQs")
    cfg = settings.with_auto({"mode": "best_fit"})
    fmt = "convolution"  # (exports.FORMATS: the impulse response, a .wav file)
    written, _pre = exports.write(cfg, FILTERS, -2.0, "My EQ", formats=[fmt], out_dir=out)
    check("saved EQ: the impulse response is written", any(p.lower().endswith(".wav") for p in written.values()), written)
    err, changed, left = saved_under_cut(out, lambda: exports.write(cfg, [dict(FILTERS[0], gain=-6.0)], -6.0, "My EQ",
                                                                      formats=[fmt], out_dir=out))
    check("saved EQ: a power cut while the impulse response is saved leaves it as it was", not changed and not left,
          (err, sorted(changed), left))


def test_two_curve_files_added_at_once(monkeypatch, tmp_path, check):
    # (a measurement's two files are written one after the other: a cut leaves neither half)
    where = os.path.join(tmp_path, "Measurements")
    monkeypatch.setattr(inputs, "folder", lambda kind: where)
    err, changed, left = saved_under_cut(tmp_path, lambda: inputs.add_files("measurement", [("M L.txt", CURVE),
                                                                                            ("M R.txt", CURVE)]))
    check("added curves: a power cut while two files are added leaves no half file and no temporary file",
          not changed and not left, (err, sorted(changed), left))
