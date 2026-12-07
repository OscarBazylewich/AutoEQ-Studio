"""The on/off hotkey's "EQ off for now, to compare" (switcher\\core.py's compare_toggle and switcher\\level.py,
2026-10-26), on a stand-in APO folder in the test's own folder: how loud an EQ plays next to none, worked out in plain
Python (the tray never loads the EQ part; that it's Listen's measure is checked with Listen's tests,
tests\\listen\\test_hotkey_level.py, as it needs the EQ part); a graphic EQ's points, a part it can't measure said,
per-channel parts passed over. Then the device's EQ off for now: level-matched, a pre-amp alone turned down to the
EQ's loudness (in APO's file for that device); back on; truly off when Level-matched is off; never saved; ended by
choosing an EQ for the device; with no EQ on, the one the device had last switched on (kept through a
start)."""
import json
import os

import pytest

import textfile
from helpers import apo as stand_in
from switcher import core, level
from switcher import devices as D
from switcher.apo import Apo

KEY = "Headset|EarPods"


def _write(path, text):
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return path


def _read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def test_what_level_can_and_cannot_measure(check):
    graphic = level.level("GraphicEQ: 20 0; 1000 0; 2000 6; 20000 6")
    flat = level.level("Preamp: 0 dB")
    conv = level.level("Preamp: -2 dB\nConvolution: C:\\x.wav")
    chan = level.level("Channel: L\nFilter 1: ON PK Fc 1000 Hz Gain 10 dB Q 1\nChannel: all\nPreamp: -1 dB")
    other = level.level("Filter 1: ON LP Fc 2000 Hz\nFilter 2: ON IIR Order 2 Coefficients 1 0 0 1 0 0")
    check("level: a graphic EQ's points count (straight between them on a log scale); a convolution is said to be left "
          "out (incomplete); a part for some channels only is passed over; low-pass filters count, a word APO doesn't "
          "take is said",
          graphic["db"] > 2 and graphic["complete"] and flat["db"] == 0 and conv["db"] == -2 and not conv["complete"]
          and chan["db"] == -1 and chan["complete"] and other["db"] < -1 and not other["complete"],
          (graphic, flat, conv, chan, other))


@pytest.fixture
def sw(tmp_path):
    top = str(tmp_path)
    conf = stand_in.fake_apo(top)
    eps = [D.Endpoint("{5}", "Headset", "EarPods", D.ACTIVE, True)]
    textfile.take_set_aside()
    make = lambda path: core.Switcher(path, Apo(conf), endpoints=lambda: list(eps), playing=lambda: "{5}")
    s = make(os.path.join(top, "s.json"))
    s.top, s.make = top, make
    s.pid = s.import_profile(_write(os.path.join(top, "Mine.txt"), "Preamp: -4 dB\nFilter 1: ON PK Fc 100 Hz Gain 6 dB Q 0.7\n"
                                    "Filter 2: ON PK Fc 3000 Hz Gain -4 dB Q 2\n"), "Mine")
    s.add_to_device(KEY, s.pid, switch_on=True)
    return s


def _section(sw):
    """The stand-in device's part of APO's per-device file (switcher.txt): from its heading to the end of devices."""
    text = _read(os.path.join(sw.apo.own, "switcher.txt"))
    start = text.index("# Headset (EarPods)")
    return text[start:text.index("# everything after", start)]


def test_off_for_now_level_matched_then_back(sw, check):
    told = []
    sw.listeners.append(lambda what, info: told.append(what))
    off = sw.compare_toggle(KEY)
    want = round(min(0.0, level.level(_read(os.path.join(sw.apo.profiles, "Mine.txt")))["db"]), 1)
    during = (_section(sw), _read(sw.compare_path()), json.loads(_read(sw.path)).get("compare"))
    on = sw.compare_toggle(KEY)
    after = _section(sw)
    check("compare: off for now, level-matched, the device plays a pre-amp alone turned down to the EQ's loudness (APO's "
          "file for it includes it instead of the EQ); never saved; pressed again, its EQ is back; the screens are told",
          off[0] == "off" and off[1]["matched"] and off[1]["db"] == want < 0 and "Include: profiles\\_compare.txt" in during[0]
          and during[1].strip() == f"Preamp: {want:.1f} dB" and during[2] is None and on == ("on", "Mine")
          and "Include: profiles\\Mine.txt" in after and sw.compare is None and told.count("active") == 2,
          (off, during, on, after))


def test_truly_off_when_not_level_matched(sw, check):
    sw.set("onoff_matched", False)
    off = sw.compare_toggle(KEY)
    section = _section(sw)
    sw.compare_toggle(KEY)
    check("compare: with Level-matched off, “off” is no EQ at all (the device's part of APO's file includes nothing)",
          off[0] == "off" and not off[1]["matched"] and "Include:" not in section.split("Device: all")[0], section)


def test_every_off_is_the_off_to_compare(sw, check):
    # (the user, 2026-12-06: Off in Devices was a plain off while the hotkey's off was at the EQ's loudness. With
    # Match loudness when EQ is off, each "off" is the same one; without it, each is no EQ and nothing else)
    want = round(min(0.0, level.level(_read(os.path.join(sw.apo.profiles, "Mine.txt")))["db"]), 1)
    sw.compare_toggle(KEY)
    hotkey = ([x for x in _section(sw).splitlines() if x.startswith(("Preamp", "Include"))],
              _read(sw.compare_path()).strip())
    sw.compare_toggle(KEY)
    sw.set_active(KEY, None)  # (Off in Devices and in the tray; the Next EQ hotkey ends on it too)
    off = (sw.off_level(KEY), [x for x in _section(sw).splitlines() if x.startswith(("Preamp", "Include"))])
    kept = sw.make(sw.path).off_level(KEY)  # (a start: Off stays as it was)
    sw.set_onoff_matched(False)
    plain = (sw.off_level(KEY), [x for x in _section(sw).splitlines() if x.startswith(("Preamp", "Include"))])
    sw.set_onoff_matched(True)
    ticked = [x for x in _section(sw).splitlines() if x.startswith(("Preamp", "Include"))]
    sw.set_active(KEY, sw.pid)
    on = (sw.off_level(KEY), [x for x in _section(sw).splitlines() if x.startswith(("Preamp", "Include"))])
    sw.set_active(KEY, None)
    sw.remove_from_device(KEY, sw.pid)  # (no EQ that it had on: nothing to match)
    none = (sw.off_level(KEY), [x for x in _section(sw).splitlines() if x.startswith(("Preamp", "Include"))])
    check("off: with Match loudness when EQ is off, a device switched off plays a pre-amp alone at the loudness of "
          "the EQ it had on last, the same as the hotkey's off, also after a start; with the setting off, nothing "
          "at all; ticked again, the pre-amp again; an EQ on has none of it; with no EQ left for the device, "
          "nothing",
          want < 0 and hotkey == (["Include: profiles\\_compare.txt"], f"Preamp: {want:.1f} dB")
          and off == ({"db": want, "louder": False, "complete": True, "name": "Mine"}, [f"Preamp: {want:.1f} dB"])
          and kept == off[0] and plain == (None, []) and ticked == off[1]
          and on == (None, ["Include: profiles\\Mine.txt"]) and none == (None, []),
          (want, hotkey, off, kept, plain, ticked, on, none))


def test_off_follows_the_eq_as_it_played(sw, check):
    # (off is matched to the EQ as it played: turned down with the device's other profiles; an EQ louder than none
    # gets no pre-amp, as "off" is never turned up; an EQ taken off the device while on leaves nothing to match)
    quiet = sw.import_profile(_write(os.path.join(sw.top, "Quiet.txt"), "Preamp: -12 dB\n"), "Quiet")
    loud = sw.import_profile(_write(os.path.join(sw.top, "Loud.txt"),
                                    "Filter 1: ON PK Fc 1000 Hz Gain 6 dB Q 0.7\n"), "Loud")
    lines = lambda: [x for x in _section(sw).splitlines() if x.startswith(("Preamp", "Include"))]
    sw.add_to_device(KEY, loud, switch_on=True)
    sw.set_active(KEY, None)
    louder = (sw.off_level(KEY), lines())
    sw.add_to_device(KEY, quiet, switch_on=False)
    sw.set_profiles_matched(True)
    sw.set_active(KEY, sw.pid)
    cut = sw.profile_cut(KEY)
    sw.set_active(KEY, None)
    want = round(min(0.0, level.level(_read(os.path.join(sw.apo.profiles, "Mine.txt")))["db"] + cut), 1)
    matched = (sw.off_level(KEY)["db"], lines())
    sw.set_active(KEY, loud)  # (Mine was on before it: the device's "last" is an older EQ than the one removed)
    sw.remove_from_device(KEY, loud)
    removed = (sw.record(KEY)["active"], sw.off_level(KEY), lines())
    check("off: an EQ louder than none gets no pre-amp, and it is said; with the device's profiles at the same "
          "loudness, off is as loud as the EQ played, turned down too; an EQ removed from the device while it was "
          "on leaves a plain off, not matched to an older EQ",
          louder[0]["louder"] and louder[0]["db"] == 0 and louder[1] == []
          and cut < 0 and matched == (want, [f"Preamp: {want:.1f} dB"]) and removed == (None, None, []),
          (louder, cut, want, matched, removed))


def test_settings_put_aside_by_features_come_back(sw, check):
    # (Match loudness's two tick boxes were a feature of Features until 1.7.16: hidden, your two settings were put
    # aside in "features_kept" and the defaults used. The boxes always show now, so a start gives yours back)
    sw.s["features_kept"] = {"match loudness": {"onoff_matched": False, "profiles_matched": True}, "other": 5}
    sw.save()
    again = sw.make(sw.path)
    got = (again.s["onoff_matched"], again.s["profiles_matched"], again.s["features_kept"])
    check("settings: Match loudness's two settings that Features had put aside are in use again after a start, "
          "and no longer aside; another feature's value stays aside", got == (False, True, {"other": 5}), got)


def test_another_choice_ends_it(sw, check):
    sw.compare_toggle(KEY)
    sw.set_active(KEY, sw.pid)  # (the same EQ chosen again, e.g. in the tray: it's back)
    first = (sw.compare, "Mine.txt" in _section(sw))
    check("compare: choosing an EQ for the device ends it (the same one too)", first == (None, True), first)


def test_with_no_eq_on_its_last_one_comes_on(sw, check):
    sw.set_active(KEY, None)
    again = sw.make(sw.path)  # (as at the next start)
    on = again.compare_toggle(KEY)
    bare = sw.make(os.path.join(sw.top, "bare.json"))
    nothing = bare.compare_toggle(KEY)
    check("compare: with no EQ on, the on/off hotkey switches on the one the device had last (kept through a start); "
          "a device with no profiles has nothing to switch",
          on == ("on", "Mine") and again.record(KEY)["active"] == sw.pid and nothing is None, (on, nothing))


def test_quitting_puts_the_eq_back(sw, check):
    sw.compare_toggle(KEY)
    sw.compare_end()
    check("compare: quitting (compare_end) puts the device's EQ back in APO's file",
          sw.compare is None and "Include: profiles\\Mine.txt" in _section(sw), _section(sw))
