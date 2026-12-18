"""Each file the Switcher writes, through a power cut in the middle of its save and damaged on load: its settings,
Equalizer APO's config.txt (and the copy kept before Set up changes it), AutoEQ Studio's switcher.txt, the compare
file of the on/off hotkey, and the profiles' EQ files. After a cut the file is as it was (no half file, no temporary
file); a damaged one is read with no error (settings kept aside as .bad, the others read as they are or written
again). A stand-in APO folder and settings in the test's own folder. (tests\\helpers\\files.py: the power cut)"""
import os

from helpers import apo as stand_in
from helpers.files import saved_under_cut
from switcher import core, level
from switcher import devices as D
from switcher.apo import Apo
import textfile

KEY = "Headset|EarPods"
DAMAGED = (b"", b"Preamp: -3 d", b"\x00\xff" * 50, b"\xef\xbb\xbf\xff\xfe junk \r\r\n\x00")


def _sw(top, conf=None):
    conf = conf or stand_in.fake_apo(top)
    path = os.path.join(top, "data", "settings.json")
    textfile.take_set_aside()
    eps = [D.Endpoint("{5}", "Headset", "EarPods", D.ACTIVE, True)]
    return core.Switcher(path, Apo(conf), endpoints=lambda: list(eps), playing=lambda: "{5}")


def _eq(top, name="Mine.txt", text="Preamp: -2 dB\nFilter 1: ON PK Fc 100 Hz Gain 3 dB Q 1\n"):
    path = os.path.join(top, name)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return path


def test_the_switchers_settings(tmp_path, check):
    top = str(tmp_path)
    sw = _sw(top)
    sw.save()
    check("settings: the save writes the file", os.path.isfile(sw.path), sw.path)
    sw.s["notify"] = not sw.s["notify"]
    err, changed, left = saved_under_cut(os.path.dirname(sw.path), sw.save)
    check("settings: a power cut in the middle of a save leaves the file as it was, and no temporary file",
          not changed and not left, (err, sorted(changed), left))
    said = {}
    for raw in DAMAGED:
        with open(sw.path, "wb") as fh:
            fh.write(raw)
        try:
            again = _sw(top, sw.apo.config)
            said[raw[:8]] = (again.s["profiles"] == {}, os.path.isfile(sw.path + ".bad") or raw == b"")
        except Exception as e:  # noqa: BLE001 - the check says it
            said[raw[:8]] = repr(e)
    check("settings: a damaged file is kept aside and the Switcher starts with fresh settings",
          all(v == (True, True) for v in said.values()), said)


def test_apos_config_txt_and_its_kept_copy(tmp_path, check):
    top = str(tmp_path)
    apo = Apo(stand_in.fake_apo(top))
    err, changed, left = saved_under_cut(apo.config, apo.install_line)
    check("config.txt: a power cut in the middle of Set up leaves config.txt as it was, no copy and no temporary file",
          not changed and not left, (err, sorted(changed), left))
    apo.install_line()
    check("config.txt: Set up writes AutoEQ Studio's line", apo.includes_studio(), apo.read_config())
    err, changed, left = saved_under_cut(apo.config, apo.remove_line)
    check("config.txt: a power cut in the middle of Remove leaves config.txt as it was", not changed and not left,
          (err, sorted(changed), left))
    said = {}
    for raw in DAMAGED:
        with open(apo.config_txt, "wb") as fh:
            fh.write(raw)
        try:
            apo.includes_studio()
            apo.referenced_files()
            apo.install_line()
            said[raw[:8]] = apo.includes_studio()
        except Exception as e:  # noqa: BLE001
            said[raw[:8]] = repr(e)
    check("config.txt: a damaged one is read, and Set up writes it again with AutoEQ Studio's line",
          all(v is True for v in said.values()), said)


def test_switcher_txt_and_the_compare_file(tmp_path, check):
    top = str(tmp_path)
    sw = _sw(top)
    pid = sw.import_profile(_eq(top), "Mine")
    sw.add_to_device(KEY, pid, switch_on=True)
    own = os.path.join(sw.apo.own, "switcher.txt")
    check("switcher.txt: written for the device's EQ", os.path.isfile(own), own)
    err, changed, left = saved_under_cut(sw.apo.own, lambda: sw.set_active(KEY, None))
    check("switcher.txt: a power cut in the middle of a switch leaves it as it was", not changed and not left,
          (err, sorted(changed), left))
    err, changed, left = saved_under_cut(sw.apo.own, lambda: sw.compare_toggle(KEY))
    check("compare file: a power cut in the middle of the on/off hotkey leaves APO's files as they were",
          not changed and not left, (err, sorted(changed), left))
    said = {}
    for raw in DAMAGED:
        for name in ("switcher.txt", os.path.basename(sw.compare_path())):
            with open(os.path.join(sw.apo.own, name), "wb") as fh:
                fh.write(raw)
        try:
            sw.set_active(KEY, None)
            sw.set_active(KEY, pid)
            sw.compare_toggle(KEY)
            sw.compare_toggle(KEY)
            said[raw[:8]] = "Mine" in textfile.read(own)
        except Exception as e:  # noqa: BLE001
            said[raw[:8]] = repr(e)
    check("switcher.txt and the compare file: damaged ones are written again whole at the next switch",
          all(v is True for v in said.values()), said)


def test_the_profiles_eq_files(tmp_path, check):
    top = str(tmp_path)
    sw = _sw(top)
    err, changed, left = saved_under_cut(sw.apo.profiles if os.path.isdir(sw.apo.profiles) else top,
                                         lambda: sw.import_profile(_eq(top), "Mine"))
    check("profiles: a power cut in the middle of an import leaves no profile file and no temporary file",
          not [p for p in changed if p.startswith(sw.apo.profiles)] and not left, (err, sorted(changed), left))
    pid = sw.import_profile(_eq(top), "Mine")
    path = os.path.join(sw.apo.profiles, sw.s["profiles"][pid]["file"])
    err, changed, left = saved_under_cut(sw.apo.profiles,
                                         lambda: sw.update_profile(pid, _eq(top, "New.txt", "Preamp: -6 dB\n")))
    check("profiles: a power cut in the middle of an update leaves the profile's file as it was",
          not changed and not left, (err, sorted(changed), left))
    sw.add_to_device(KEY, pid, switch_on=True)
    said = {}
    for raw in DAMAGED:
        with open(path, "wb") as fh:
            fh.write(raw)
        try:
            level.level(textfile.read(path))
            sw.set_active(KEY, None)
            sw.set_active(KEY, pid)
            said[raw[:8]] = "ok"
        except Exception as e:  # noqa: BLE001
            said[raw[:8]] = repr(e)
    check("profiles: a damaged profile file is read with no error, and the device switches to it and away",
          set(said.values()) == {"ok"}, said)


def test_a_profiles_undo(tmp_path, check):
    # (Undo of an update writes the profile's file back: a cut there leaves the file as it was)
    top = str(tmp_path)
    sw = _sw(top)
    pid = sw.import_profile(_eq(top), "Mine")
    before = sw.update_profile(pid, _eq(top, "New.txt", "Preamp: -6 dB\n"))
    err, changed, left = saved_under_cut(sw.apo.profiles, lambda: sw.restore_profile(pid, before))
    check("profiles: a power cut in the middle of an Undo leaves the profile's file as it was",
          not changed and not left, (err, sorted(changed), left))


def test_a_profiles_rename_and_eq_switchers_copies(tmp_path, check):
    # (a profile renamed writes its file under the new name; EQ Switcher's profiles are copied in at the first start)
    top = str(tmp_path)
    sw = _sw(top)
    pid = sw.import_profile(_eq(top), "Mine")
    err, changed, left = saved_under_cut(sw.apo.profiles, lambda: sw.rename_profile(pid, "Renamed"))
    check("profiles: a power cut in the middle of a rename leaves the profile's file as it was", not changed and not left,
          (err, sorted(changed), left))
    old_profiles = os.path.join(top, "old profiles")
    os.makedirs(old_profiles)
    _eq(old_profiles, "Good.txt")
    here = os.path.join(top, "fresh")
    os.makedirs(here)
    sw2 = _sw(here)
    old = os.path.join(here, "eq switcher.json")
    textfile.write_json(old, {"profiles": {"g": {"name": "Good", "file": "Good.txt"}}})
    os.makedirs(sw2.apo.profiles, exist_ok=True)
    err, changed, left = saved_under_cut(sw2.apo.profiles, lambda: sw2.bring_over(old, old_profiles))
    check("bring over: a power cut while EQ Switcher's profiles are copied leaves no half profile",
          not changed and not left, (err, sorted(changed), left))
