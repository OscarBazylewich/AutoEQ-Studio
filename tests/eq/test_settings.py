"""The EQ part's settings (eq\\settings.py): the defaults, settings of the wrong kind or past their limits put right,
settings.json read whatever it was saved as, kept aside when broken, waited for when another program has it open;
settings taken out of the app leaving an older copy's settings. Moved from eq_checks.py's
module_checks and removed_settings_checks."""
import json
import os
import types

import pytest

from eq import settings


@pytest.fixture(scope="module")
def wrong_kinds():
    """Settings of every wrong kind and past every limit, put right (eq_checks.py lines 116-119)."""
    bad = {"mode": 3, "site": "x", "scoring": {"band_hz": [15000, 100]},
           "best_fit": {"filter_counts": list(range(-5, 500)), "gain_max": []}, "auto": {"level": "90", "manual": "x"},
           "files": {"excluded": "abc"}, "performance": {"cores": 1e9}}
    return settings.with_auto(bad)


def test_defaults_valid(check):
    d = json.loads(json.dumps(settings.DEFAULTS))
    # was eq_checks.py:112
    check("settings: the defaults are valid as they are", settings.clamp(json.loads(json.dumps(d))) == d)


def test_every_path_has_a_default(check):
    # (the old check spoke only when a path was missing; here each path says ok, under the same name)
    for p in settings.ALL_AUTO_PATHS + list(settings.LIMITS):
        # was eq_checks.py:115
        check(f"settings: {p} exists in the defaults",
              not (settings.get_path(settings.DEFAULTS, p) is None and not settings.LIMITS.get(p, {}).get("empty")))


def test_wrong_kinds_go_back(wrong_kinds, check):
    c = wrong_kinds
    # was eq_checks.py:120
    check("settings: wrong kinds go back to the defaults",
          c["mode"] == "best_fit" and isinstance(c["site"], dict) and c["files"]["excluded"] == [] and "level" not in c["auto"], c)


def test_numbers_within_limits(wrong_kinds, check):
    c = wrong_kinds
    ceil = lambda p: settings.LIMITS[p]["max"]
    # was eq_checks.py:123
    check("settings: numbers kept within their limits", c["performance"]["cores"] == ceil("performance.cores")
          and max(c["best_fit"]["filter_counts"]) == ceil("best_fit.filter_counts") and min(c["best_fit"]["filter_counts"]) == 1, c)


def test_pairs_in_order(wrong_kinds, check):
    c = wrong_kinds
    # was eq_checks.py:126
    check("settings: from/to pairs in order", all(not settings.pair_wrong(c, lo, hi, s) for lo, hi, s in settings.LIMIT_PAIRS))


def test_loaded_settings_have_the_automatic_settings_on(tmp_path, check):
    # (the user, 2026-12-03: the tick box Automatic settings went, so settings saved with them off would have no
    # control to turn them on. A file with "fixed" keeps them as they are: the tests' starting settings)
    got = {}
    for name, auto in (("off", {"enabled": False, "manual": ["best_fit.q_max"]}), ("on", {"enabled": True}),
                       ("fixed", {"enabled": False, "fixed": True})):
        sp = os.path.join(tmp_path, f"{name}.json")
        with open(sp, "w", encoding="utf-8") as fh:
            json.dump({"auto": auto}, fh)
        a = settings.load(sp)["auto"]
        got[name] = (a["enabled"], a["manual"])
    check("settings: settings saved with the automatic settings off load with them on, their custom values kept; "
          "a file whose \"auto\" has \"fixed\" keeps them off",
          got == {"off": (True, ["best_fit.q_max"]), "on": (True, []), "fixed": (False, [])}, got)


def test_not_settings_at_all(check):
    # was eq_checks.py:127
    check("settings: something that isn't settings at all gives the defaults",
          all(settings.with_auto(x)["mode"] == "best_fit" for x in ("text", 5, [], None)))


@pytest.mark.parametrize("enc", ["utf-16", "utf-8-sig", "cp1252"])
def test_read_whatever_it_was_saved_as(enc, tmp_path, check):
    sp = os.path.join(tmp_path, "test settings.json")
    with open(sp, "w", encoding=enc) as fh:
        json.dump({"scoring": {"ear_db": 0.5}}, fh)
    # was eq_checks.py:134
    check(f"settings: settings.json read when saved as {enc}", settings.load(sp)["scoring"]["ear_db"] == 0.5)


def test_autoeq_method_becomes_best_fit(check):
    old = settings.with_auto({"mode": "autoeq", "autoeq": {"preset": "QUDELIX_5K"}})
    # was eq_checks.py:138
    check("settings: the AutoEq method's settings (taken out) become Best fit's", old["mode"] == "best_fit" and "autoeq" not in old)


def test_broken_file_kept_aside(tmp_path, check):
    import textfile
    sp = os.path.join(tmp_path, "test settings.json")
    with open(sp, "w", encoding="utf-8") as fh:
        fh.write('{"mode": "autoeq",')
    try:
        # was eq_checks.py:139
        check("settings: a broken settings.json gives the defaults and is kept as .bad",
              settings.load(sp)["mode"] == "best_fit" and os.path.exists(sp + ".bad"))
    finally:
        textfile.take_set_aside()  # (the notice it set aside for the window: no other test should see it)


def test_send_to_apo_settings_dropped(check):
    old = settings.with_auto({"export": {"apo_folder": "C:\\x", "apo_on_save": True, "apo_enable": True, "poweramp": True}})
    # was eq_checks.py:628
    check("settings: Send to Equalizer APO's old settings are dropped (the rest kept)",
          not any(k.startswith("apo_") for k in old["export"]) and old["export"]["poweramp"] is True, old["export"])


def test_locked_file_said_and_kept(tmp_path, monkeypatch, check):
    import textfile
    sp = os.path.join(tmp_path, "locked settings.json")
    settings.save(settings.with_auto({"scoring": {"ear_db": 0.3}}), sp)
    msg = ""
    with monkeypatch.context() as m:
        # (the file in use: its reading refused; settings' waits made instant. Only settings' own time is stood in
        # for, not every thread's, as the old check did with time.sleep)
        m.setattr(textfile, "read", lambda p: (_ for _ in ()).throw(PermissionError(13, "The file is in use")))
        m.setattr(settings, "time", types.SimpleNamespace(sleep=lambda s: None, time=settings.time.time,
                                                          monotonic=settings.time.monotonic))
        try:
            settings.load(sp)
        except OSError as err:
            msg = str(err)
    # was eq_checks.py:761
    check("settings: a locked settings.json says so and stays (not moved to .bad for the defaults)",
          "because another program is using it" in msg and os.path.exists(sp) and not os.path.exists(sp + ".bad")
          and settings.load(sp)["scoring"]["ear_db"] == 0.3, msg)


def test_removed_settings_leave_older_copies(check):
    old = settings.with_auto({"app": {"browser": "auto", "window": "tab"},
                              "best_fit": {"build": "scratch", "random_starts": 5, "seed_with_site": True},
                              "scoring": {"pick": "simplest", "tolerance_db": 0.2}})
    kept = settings.with_auto({"best_fit": {"gain_penalty": 0.001, "high_shelf": True},
                               "scoring": {"priority": ["max_q", "n_filters", "max_boost"]}})
    gone = ["app" in old, *(k in old["best_fit"] for k in ("build", "random_starts", "seed_with_site")),
            "tolerance_db" in old["scoring"]]
    # was eq_checks.py:2173
    check("settings: the removed ones leave an older copy's settings (the old pick becomes the audible one); the hidden "
          "ones still work",
          not any(gone) and old["scoring"]["pick"] == "audible" and kept["best_fit"]["gain_penalty"] == 0.001
          and kept["best_fit"]["high_shelf"] is True and kept["scoring"]["priority"][0] == "max_q", (gone, old["scoring"]))


# ---------------------------------------------------------------- the Website AutoEQ methods, out in 1.7.16
def test_website_methods_settings_dropped(tmp_path, check):
    # (the user, 2026-12-04: the two Website methods went; the curves' values are the app's own and none shows,
    # except the sample rate, which stays yours)
    saved = {"mode": "site_sweep", "site_sweep": {"filter_rows": [4]}, "site_single": {"rows": 5},
             "panel": {"gain": [-12, 12]},
             "site": {"profile": "custom", "normalization": "dB", "norm_hz": 1000, "norm_db": 70, "smooth_level": 5,
                      "scale_smoothing": 0.1, "phon_table": "ISO 226:2003", "treble_start_from": 7000,
                      "sample_rate": 44100},
             "auto": {"enabled": True, "manual": ["site.smooth_level", "site_sweep.q_max", "scoring.band_hz.1"]}}
    sp = os.path.join(tmp_path, "settings.json")
    with open(sp, "w", encoding="utf-8") as fh:
        json.dump(saved, fh)
    got = settings.load(sp)
    check("settings: settings saved with a Website method load as Best fit, without the methods' own settings",
          got["mode"] == "best_fit" and not any(k in got for k in ("site_sweep", "site_single", "panel")),
          (got["mode"], sorted(got)))
    check("settings: the saved values of the curves are not used (the app's own), and the saved sample rate is",
          got["site"] == dict(settings.DEFAULTS["site"], sample_rate=44100), got["site"])
    check("settings: of the custom values, only one of a setting that the app still has stays custom",
          got["auto"]["manual"] == ["scoring.band_hz.1"], got["auto"])
    odd = settings.with_auto({"site": {"sample_rate": 12345}})["site"]["sample_rate"]
    check("settings: a sample rate that is not in the list goes back to 48000", odd == 48000, odd)
    check("settings: Best fit is the one method, and no value of the curves is an automatic setting",
          list(settings.MODES) == ["best_fit"] and not [p for p in settings.ALL_AUTO_PATHS if p.startswith("site")],
          settings.ALL_AUTO_PATHS)


def test_added_databases_off_mark(check):
    # (the control audit, 2026-11-27, 4-1: an added database switched off in Sources is listed in "extra_off". Settings
    # saved before have no such list: they load with an empty one; in a list with something that is not text, only the
    # text stays, as in the other lists of databases)
    old = settings.clamp(settings.with_auto({"databases": {"extra": ["https://a.example.org/"], "disabled": []}}))
    odd = settings.clamp(settings.with_auto({"databases": {"extra_off": ["https://a.example.org/", 5, None]}}))
    check("settings: settings from before the Off mark of added databases load, with no database off",
          old["databases"]["extra"] == ["https://a.example.org/"] and old["databases"]["extra_off"] == []
          and odd["databases"]["extra_off"] == ["https://a.example.org/"], (old["databases"], odd["databases"]))


# (the six settings whose boxes went in 1.7.16, the user, 2026-12-05, each with a value other than its default)
OLD_SIX = {"best_fit": {"low_shelf_freq": [100, 300], "fight_penalty": [0.0]},
           "export": {"convolution_rate": 96000, "preamp_rounding": "site", "extra_headroom": 6.0, "q_decimals": 1},
           "auto": {"enabled": True, "manual": ["best_fit.fight_penalty", "best_fit.q_max"]}}


def test_six_removed_settings_fixed(tmp_path, check):
    from eq import exports, history
    sp = os.path.join(tmp_path, "settings.json")
    with open(sp, "w", encoding="utf-8") as fh:
        json.dump(dict(OLD_SIX, best_fit=dict(OLD_SIX["best_fit"], q_max=[2])), fh)
    got = settings.load(sp)
    same = settings.load(os.path.join(tmp_path, "none.json"))  # (no file: the defaults)
    same["best_fit"]["q_max"], same["auto"]["manual"] = [2], ["best_fit.q_max"]
    check("settings: a settings file (or a backup's) with other values of the six removed settings loads with "
          "their defaults, the penalties not yours: the same settings as without them, so the same EQ",
          got == same and all(settings.get_path(got, p) == settings.get_path(settings.DEFAULTS, p)
                              for p in settings.FIXED), {p: settings.get_path(got, p) for p in settings.FIXED})
    check("settings: the six removed settings have no limits, choices or names for a box any more",
          not [p for p in list(settings.LIMITS) + list(settings.CHOICES) + list(settings.AUTO_NAMES)
               + list(settings.PAIR_NAMES) if p.rsplit(".", 1)[0] in settings.FIXED or p in settings.FIXED],
          "")
    filters = [{"type": "PK", "freq": 1000, "gain": 4.0, "q": 1.2345}, {"type": "PK", "freq": 105, "gain": -3.0,
                                                                        "q": 0.04}]
    old_dir, new_dir = os.path.join(tmp_path, "old"), os.path.join(tmp_path, "new")
    old_cfg = settings.with_auto(OLD_SIX)
    files = {}
    for cfg, out in ((old_cfg, old_dir), (settings.with_auto({}), new_dir)):
        written, pre = exports.write(cfg, filters, -4.04, "My EQ", list(exports.FORMATS), out)
        with_bytes = {}
        for p in written.values():
            with open(p, "rb") as fh:
                with_bytes[os.path.basename(p)] = fh.read()
        files[out] = (pre, with_bytes)
    check("settings: the same saved files, byte for byte, with the old values of the six as with the defaults",
          files[old_dir] == files[new_dir] and len(files[new_dir][1]) == len(exports.FORMATS),
          (files[old_dir][0], files[new_dir][0], sorted(files[old_dir][1]), sorted(files[new_dir][1])))
    history.add({"key": "six", "filters": filters, "preamp": -4.04, "settings": OLD_SIX, "export": OLD_SIX["export"]})
    kept = next(e for e in history.entries() if e["key"] == "six")
    check("settings: a History entry keeps none of the six (only its EQ, its pre-amp and what shaped its curves)",
          not {"settings", "export", "best_fit"} & set(kept) and kept["preamp"] == -4.04, sorted(kept))
    history.remove(["six"])
