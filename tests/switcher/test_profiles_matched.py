"""A device's profiles at the same loudness (switcher\\core.py's profile_cut, the user, 2026-12-01), on a stand-in APO
folder in the test's own folder: with the setting on, the device's part of APO's file has a pre-amp before a louder
profile, which turns it down to the device's quietest; none before the quietest, with one profile, with the setting
off, for an EQ on trial; a changed profile is measured again; "off for now" is matched to the EQ as it plays."""
import os

import pytest

import textfile
from helpers import apo as stand_in
from switcher import core, level
from switcher import devices as D
from switcher.apo import Apo

KEY = "Headset|EarPods"
QUIET = "Preamp: -6 dB\nFilter 1: ON PK Fc 100 Hz Gain 6 dB Q 0.7\n"
LOUD = "Preamp: -1 dB\nFilter 1: ON PK Fc 3000 Hz Gain -2 dB Q 2\n"


def _write(path, text):
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return path


def _section(sw):
    with open(os.path.join(sw.apo.own, "switcher.txt"), encoding="utf-8") as fh:
        text = fh.read()
    start = text.index("# Headset (EarPods)")
    return [x for x in text[start:text.index("# everything after", start)].split("\n") if x.strip()][2:]


@pytest.fixture
def sw(tmp_path):
    top = str(tmp_path)
    conf = stand_in.fake_apo(top)
    eps = [D.Endpoint("{5}", "Headset", "EarPods", D.ACTIVE, True)]
    textfile.take_set_aside()
    s = core.Switcher(os.path.join(top, "s.json"), Apo(conf), endpoints=lambda: list(eps), playing=lambda: "{5}")
    s.quiet = s.import_profile(_write(os.path.join(top, "Quiet.txt"), QUIET), "Quiet")
    s.loud = s.import_profile(_write(os.path.join(top, "Loud.txt"), LOUD), "Loud")
    s.add_to_device(KEY, s.loud, switch_on=True)
    return s


def test_a_louder_profile_is_turned_down_to_the_quietest(sw, check):
    one = (sw.s["profiles_matched"], _section(sw))
    sw.set_profiles_matched(True)
    alone = _section(sw)
    sw.add_to_device(KEY, sw.quiet, switch_on=False)
    want = round(level.level(QUIET)["db"] - level.level(LOUD)["db"], 1)
    loud = (sw.profile_cut(KEY), _section(sw))
    sw.set_active(KEY, sw.quiet)
    quiet = (sw.profile_cut(KEY), _section(sw))
    sw.set_active(KEY, sw.loud)
    sw.set_profiles_matched(False)
    off = _section(sw)
    check("matched profiles: off to start with, and with one profile on the device, no pre-amp is added",
          one == (False, ["Include: profiles\\Loud.txt"]) and alone == one[1], (one, alone))
    check("matched profiles: with the setting on, the louder profile plays after a pre-amp that turns it down to the "
          "quietest profile's loudness (in the device's part of APO's file; its own file as it was)",
          want < -1 and loud == (want, [f"Preamp: {want:.1f} dB", "Include: profiles\\Loud.txt"])
          and textfile.read(os.path.join(sw.apo.profiles, "Loud.txt")).replace("\r\n", "\n") == LOUD, (want, loud))
    check("matched profiles: the quietest profile gets no pre-amp; the setting off again, none does",
          quiet == (0.0, ["Include: profiles\\Quiet.txt"]) and off == ["Include: profiles\\Loud.txt"], (quiet, off))


def test_a_changed_profile_a_trial_and_off_for_now(sw, check):
    sw.set_profiles_matched(True)
    sw.add_to_device(KEY, sw.quiet, switch_on=False)
    before = sw.profile_cut(KEY)
    path = os.path.join(sw.apo.profiles, sw.profiles()[sw.quiet]["file"])
    _write(path, QUIET.replace("-6 dB", "-9 dB"))
    os.utime(path, ns=(1, 1))  # (a change in the same moment and of the same size is still another file: its time)
    sw.apply()
    after = (sw.profile_cut(KEY), _section(sw)[0])
    off = sw.compare_toggle(KEY)
    want = round(min(0.0, level.level(LOUD)["db"] + after[0]), 1)
    during = _section(sw)
    sw.compare_toggle(KEY)
    sw.try_eq(KEY, "Preamp: 0 dB\n", "Tried")
    trial = (sw.profile_cut(KEY), _section(sw))
    sw.end_trial(keep=False)
    check("matched profiles: a profile whose file changed is measured again (3 dB quieter: the other 3 dB lower)",
          round(after[0] - before, 1) == -3.0 and after[1] == f"Preamp: {after[0]:.1f} dB", (before, after))
    check("matched profiles: “off for now” is as loud as the EQ plays, turned down too; no pre-amp of the profiles "
          "before it", off[0] == "off" and off[1]["db"] == want and during == ["Include: profiles\\_compare.txt"],
          (off, want, during))
    check("matched profiles: an EQ on trial is none of the device's profiles: as it is",
          trial == (0.0, ["Include: profiles\\_trying.txt"]), trial)
