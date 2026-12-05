"""What AutoEQ Studio knows and does without a window (switcher\\core.py's Switcher), on a stand-in APO folder and
settings files in the test's own folder, with two stand-in playback devices the tests change: settings with junk in
them, other parts' settings kept, a damaged or a locked settings file (nothing written over), profiles imported, put
on devices and switched with the hotkey, a device starting to play, a profile removed or renamed, the settings read
back, setting APO up, and importing without APO. Moved from selftest.py's core_checks.

core_checks was one long chain on one Switcher. Here its state is in module-wide fixtures, made in the old order, and
the tests run in the chain's order (pytest runs a file's tests in the order written): `start` is the Switcher and
what it works on; `locked`, `imported`, `on_devices` and `started_playing` each do the old steps a later check needs,
so the whole file does exactly what core_checks did, and a test run alone still has what it needs.

textfile keeps a list of the files it set aside (a damaged one kept as .bad), and a Switcher takes it as it starts:
it's emptied before each Switcher whose start the checks depend on, and after the damaged start, so nothing another
test left reaches these checks and nothing of theirs reaches another test."""
import os
import types

import pytest

import textfile
from helpers import apo as stand_in
from switcher import core
from switcher import devices as D
from switcher.apo import Apo

EP, BUDS = "Headset|EarPods", "Headphones|Buds"  # (the two devices' keys, selftest.py line 202)


def _read(path, **kw):
    """A file's text (the old checks read with open(path, ...).read())."""
    with open(path, **kw) as fh:
        return fh.read()


@pytest.fixture(scope="module")
def start(tmp_path_factory):
    """core_checks' start (selftest.py lines 136-143): a stand-in APO folder, a settings file with junk in it, two
    stand-in endpoints (the headset {5} connected, the earbuds {1} not) that tests change, a holder for the device
    playing ({5}), and the Switcher on them (it saves the cleaned settings and writes APO's switcher.txt)."""
    top = str(tmp_path_factory.mktemp("core"))
    conf = stand_in.fake_apo(top)
    data = os.path.join(top, "data", "settings.json")
    os.makedirs(os.path.dirname(data))
    with open(data, "w") as fh:  # (a hand-edited file with junk: what can't be used is dropped)
        fh.write('{"profiles": {"x": 5}, "devices": {"k": {"profiles": "no", "active": "x"}}, "notify": "yes"}')
    eps = [D.Endpoint("{5}", "Headset", "EarPods", D.ACTIVE, True), D.Endpoint("{1}", "Headphones", "Buds", D.NOT_PRESENT, True)]
    now = {"playing": "{5}"}
    textfile.take_set_aside()  # (nothing another test set aside: the Switcher would take it as its own)
    sw = core.Switcher(data, Apo(conf), endpoints=lambda: list(eps), playing=lambda: now["playing"])
    return types.SimpleNamespace(top=top, conf=conf, data=data, eps=eps, now=now, sw=sw)


def test_junk_dropped(start, check):
    sw = start.sw
    # was selftest.py:144
    check("core: settings with junk in them load (what can't be used dropped)",
          sw.s["profiles"] == {} and sw.s["notify"] is True and sw.s["devices"]["k"]["profiles"] == [])


def test_other_parts_kept(start, check):
    c, sw = start, start.sw
    # (review #29: other parts' choices, e.g. Listen's, kept from one start to the next)
    sw.s["listen"] = {"vol": -40}
    sw.save()
    again = core.Switcher(c.data, Apo(c.conf), endpoints=lambda: list(c.eps), playing=lambda: c.now["playing"])
    # was selftest.py:150
    check("core: other parts' settings (Listen's, the tracer's) are kept from one start to the next",
          again.s.get("listen") == {"vol": -40}, again.s.get("listen"))


def test_damaged_settings(start, check):
    c = start
    # (review #5: a settings file that can't be read is never written over)
    bad = os.path.join(c.top, "bad", "settings.json")
    os.makedirs(os.path.dirname(bad))
    with open(bad, "w") as fh:
        fh.write('{"profiles": {"a": {"name": "Mine", "file": "x.txt"}}, "dev')  # (cut off)
    own = os.path.join(c.conf, "AutoEQ Studio", "switcher.txt")
    with open(own, "w", encoding="utf-8") as fh:
        fh.write("Device: x\nInclude: profiles\\x.txt\n")  # (an EQ on: still on after the damaged start)
    apo_before = _read(own, encoding="utf-8")
    try:
        broken = core.Switcher(bad, Apo(c.conf), endpoints=lambda: list(c.eps), playing=lambda: c.now["playing"])
    finally:
        textfile.take_set_aside()  # (the Switcher took its own notice; none is left for another test)
    apo_after = _read(own, encoding="utf-8") if os.path.isfile(own) else None
    # was selftest.py:164
    check("core: a damaged settings file is kept as .bad and said; the app starts fresh; APO's file isn't written "
          "(every EQ would go off: review 2)", os.path.exists(bad + ".bad")
          and broken.problem == (f"Couldn't read {os.path.basename(bad)}. Backed it up as {os.path.basename(bad)}.bad "
                                 "in the data folder and created a new settings file. Your device EQs are unchanged, "
                                 "but profiles were reset: re-import them in Profiles from Equalizer APO's “AutoEQ "
                                 "Studio\\profiles” folder.")
          and not broken.read_only and broken.s["profiles"] == {} and apo_after == apo_before,
          (broken.problem, apo_before, apo_after))


def _in_use(path, kind):
    """textfile.read_json_kept's stand-in: the settings file held by another program."""
    raise PermissionError(13, "in use")


@pytest.fixture(scope="module")
def locked(start):
    """A Switcher started while another program holds the settings file (selftest.py lines 168-175): APO's file says
    "kept" first, and textfile.read_json_kept raises PermissionError while the Switcher starts (a stand-in, put back
    at once)."""
    c = start
    with open(os.path.join(c.conf, "AutoEQ Studio", "switcher.txt"), "w") as fh:
        fh.write("kept")
    textfile.take_set_aside()  # (nothing another test set aside: it would take the place of the "in use" problem)
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(textfile, "read_json_kept", _in_use)
        return core.Switcher(c.data, Apo(c.conf), endpoints=lambda: list(c.eps), playing=lambda: c.now["playing"])


def test_locked_settings(start, locked, check):
    c = start
    before = _read(c.data, encoding="utf-8")
    locked.set("notify", False)
    locked.apply()
    apo_now = _read(os.path.join(c.conf, "AutoEQ Studio", "switcher.txt"))
    # was selftest.py:181
    check("core: a settings file another program holds makes nothing change: neither it nor APO's file is written",
          locked.read_only and "in use" in locked.problem and _read(c.data, encoding="utf-8") == before
          and apo_now == "kept", (locked.read_only, locked.problem))


def test_locked_refuses_apo(locked, check):
    refused = []
    for act in (locked.add_to_apo, locked.remove_from_apo):
        try:
            act()
        except OSError:
            refused.append(act.__name__)
    # was selftest.py:190
    check("core: read-only, setting APO up or taking it out is refused too (review 2)",
          refused == ["add_to_apo", "remove_from_apo"], refused)


@pytest.fixture(scope="module")
def imported(start):
    """A listener noting what the Switcher tells (and whether the device playing changed), then EarPods.txt,
    Samson.txt and EarPods.txt again imported as profiles (selftest.py lines 192-196): their ids."""
    c = start
    told = []
    c.sw.listeners.append(lambda what, info: told.append((what, info.get("playing_changed"))))
    ear = c.sw.import_profile(os.path.join(c.conf, "EarPods.txt"))
    sam = c.sw.import_profile(os.path.join(c.conf, "Samson.txt"))
    again = c.sw.import_profile(os.path.join(c.conf, "EarPods.txt"))
    return types.SimpleNamespace(told=told, ear=ear, sam=sam, again=again)


def test_profiles_imported(start, imported, check):
    sw, ear, sam, again = start.sw, imported.ear, imported.sam, imported.again
    names = [sw.profile_name(i) for i in (ear, sam, again)]
    # was selftest.py:198
    check("core: profiles imported (the same file twice: its own name and file)",
          names == ["EarPods", "Samson", "EarPods (2)"] and len(set(p["file"] for p in sw.profiles().values())) == 3, names)


def test_profile_is_the_files_bytes(start, imported, check):
    sw = start.sw
    with open(os.path.join(sw.apo.profiles, sw.profiles()[imported.sam]["file"]), "rb") as fh:
        # was selftest.py:201
        check("core: a profile is the file's bytes as they were (UTF-16 kept)", fh.read() == stand_in.SAMSON)


@pytest.fixture(scope="module")
def on_devices(start, imported):
    """EarPods and Samson (not switched on) put on the headset, Samson on the earbuds (selftest.py lines 202-205)."""
    sw = start.sw
    sw.add_to_device(EP, imported.ear)
    sw.add_to_device(EP, imported.sam, switch_on=False)
    sw.add_to_device(BUDS, imported.sam)
    return imported


def test_apo_file_has_each_profile(start, on_devices, check):
    with open(os.path.join(start.sw.apo.own, "switcher.txt")) as fh:
        text = fh.read()
    # was selftest.py:208
    check("core: APO's file has each device's profile",
          "Device: {5}\nInclude: profiles\\EarPods.txt" in text and "Device: {1}\nInclude: profiles\\Samson.txt" in text, text)


def test_hotkey_cycles(start, on_devices, check):
    sw, ear, sam = start.sw, on_devices.ear, on_devices.sam
    order = [sw.cycle()[1] for _ in range(3)]
    # was selftest.py:211
    check("core: the hotkey goes through the playing device's profiles, then Off", order == [sam, None, ear], order)


def test_profile_not_on_device_refused(start, on_devices, check):
    # was selftest.py:212
    check("core: switching to a profile the device doesn't have is refused", not start.sw.set_active(EP, on_devices.again))


@pytest.fixture(scope="module")
def started_playing(start, on_devices):
    """The earbuds start to play (selftest.py lines 213-217): what was told forgotten, their Hands-Free endpoint {2}
    appears, {1} plays and is connected, and the devices are read again. Whether that changed something."""
    c = start
    on_devices.told.clear()
    c.eps.append(D.Endpoint("{2}", "Headset", "Buds Hands-Free", D.NOT_PRESENT, True))
    c.now["playing"] = "{1}"
    c.eps[1].state = D.ACTIVE
    return c.sw.refresh()


def test_device_starts_playing(start, on_devices, started_playing, check):
    sw, told, changed = start.sw, on_devices.told, started_playing
    # was selftest.py:218
    check("core: a device starting to play is told (with playing_changed), its new endpoint remembered",
          changed and ("devices", True) in told and sw.record(BUDS)["guids"] == ["{1}", "{2}"]
          and sw.playing_key == BUDS, (told, sw.record(BUDS)))


def test_nothing_changed(start, started_playing, check):
    # was selftest.py:221
    check("core: nothing changed, nothing told", not start.sw.refresh())


def test_profile_removed(start, on_devices, check):
    sw, sam = start.sw, on_devices.sam
    file = os.path.join(sw.apo.profiles, sw.profiles()[sam]["file"])
    sw.remove_profile(sam)
    # was selftest.py:224
    check("core: removing a profile takes it off every device (those it was on are off) and deletes its copy",
          sw.record(BUDS)["active"] is None and sam not in sw.record(EP)["profiles"] and not os.path.exists(file))


def test_rename_to_a_name_in_use(start, imported, check):
    sw, again = start.sw, imported.again
    sw.rename_profile(again, "EarPods")
    # was selftest.py:227
    check("core: a rename to a name in use gets its own", sw.profile_name(again) == "EarPods (2)")


def test_a_rename_names_the_file_too(start, imported, check):
    # (the user, 2026-12-01: a renamed profile kept its file's first name in APO's profiles folder)
    sw, pid = start.sw, imported.again
    folder = sw.apo.profiles
    was_name, was_file = sw.profile_name(pid), sw.profiles()[pid]["file"]
    with open(os.path.join(folder, was_file), "rb") as fh:
        text = fh.read()
    with open(os.path.join(folder, "Taken.txt"), "wb") as fh:
        fh.write(b"Preamp: 0 dB\n")  # (a file put there by hand: never written over)
    try:
        sw.rename_profile(pid, "Evening / walk")
        file = sw.profiles()[pid]["file"]
        with open(os.path.join(folder, file), "rb") as fh:
            same = fh.read() == text
        own = _read(os.path.join(sw.apo.own, "switcher.txt"), encoding="utf-8")
        renamed = (file, same, os.path.exists(os.path.join(folder, was_file)), sw.profile_missing(pid),
                   was_file in own)
        sw.rename_profile(pid, "evening / walk")  # (only a capital differs: the same file to Windows)
        capital = (sw.profiles()[pid]["file"], sorted(f for f in os.listdir(folder) if f.lower().startswith("evening")))
        sw.rename_profile(pid, "Taken")
        taken = sw.profiles()[pid]["file"]
        with open(os.path.join(folder, "Taken.txt"), "rb") as fh:
            kept = fh.read() == b"Preamp: 0 dB\n"
    finally:
        sw.rename_profile(pid, was_name)
        os.remove(os.path.join(folder, "Taken.txt"))
    check("core: a renamed profile's file in APO's profiles folder gets the name too (made safe for a file), with "
          "the same EQ in it; the old file is gone, and APO's lines do not name it",
          renamed == ("Evening _ walk.txt", True, False, False, False), renamed)
    check("core: a rename that changes only a capital renames the one file",
          capital == ("evening _ walk.txt", ["evening _ walk.txt"]), capital)
    check("core: a rename to the name of a file that is already in the folder takes a numbered file name and "
          "leaves that file as it is", taken == "Taken 2.txt" and kept, (taken, kept))
    check("core: renamed back, the profile has its first file name again",
          sw.profiles()[pid]["file"] == was_file and not sw.profile_missing(pid), sw.profiles()[pid]["file"])


def test_a_rename_names_the_file_it_was_made_from(start, check, tmp_path):
    # (the user, 2026-12-01: "the eq file itself, not just the profile": the file in the From column)
    sw = start.sw
    eq = "Preamp: -2 dB\nFilter 1: ON PK Fc 900 Hz Gain 2 dB Q 1\n"
    mine = tmp_path / "mine"
    mine.mkdir()
    (mine / "First name.txt").write_text(eq, encoding="utf-8")
    (mine / "Second.txt").write_text("another file", encoding="utf-8")
    in_apo = os.path.join(sw.apo.config, "In config.txt")
    with open(in_apo, "w", encoding="utf-8") as fh:
        fh.write(eq.replace("900", "950"))
    a = sw.import_profile(str(mine / "First name.txt"))
    b = sw.import_profile(in_apo)
    try:
        sw.rename_profile(a, "Evening")
        renamed = (sorted(os.listdir(mine)), sw.profiles()[a]["source"] == str(mine / "Evening.txt"),
                   (mine / "Evening.txt").read_text(encoding="utf-8") == eq)
        sw.rename_profile(a, "Second")
        taken = (sorted(os.listdir(mine)), (mine / "Second.txt").read_text(encoding="utf-8"),
                 os.path.basename(sw.profiles()[a]["source"]))
        sw.rename_profile(b, "Elsewhere")
        apo_file = (os.path.isfile(in_apo), sw.profiles()[b]["source"] == os.path.abspath(in_apo))
        os.remove(sw.profiles()[a]["source"])
        gone = (sw.rename_profile(a, "No file now"), sw.profile_name(a), sorted(os.listdir(mine)))
    finally:
        sw.remove_profile(a)
        sw.remove_profile(b)
        os.remove(in_apo)
    check("core: a renamed profile's From file gets the name too, in its own folder with its own ending, and the "
          "profile knows it by that name", renamed == (["Evening.txt", "Second.txt"], True, True), renamed)
    check("core: a rename to the name of another file of that folder leaves that file as it is: the From file "
          "gets a number", taken == (["Second (2).txt", "Second.txt"], "another file", "Second (2).txt"), taken)
    check("core: a From file in Equalizer APO's config folder (config.txt can name it) keeps its name",
          apo_file == (True, True), apo_file)
    check("core: a profile whose From file is gone is renamed all the same, and no file is made",
          gone == (True, "No file now", ["Second.txt"]), gone)


def test_settings_read_back(start, on_devices, started_playing, check):
    c = start
    sw2 = core.Switcher(c.data, Apo(c.conf), endpoints=lambda: list(c.eps), playing=lambda: "{1}")
    # was selftest.py:229
    check("core: settings saved and read back",
          sw2.record(EP)["active"] == on_devices.ear and sw2.record(BUDS)["guids"] == ["{1}", "{2}"])


def test_setting_up_apo(start, check):
    sw = start.sw
    off = sw.add_to_apo()
    # was selftest.py:231
    check("core: setting up APO", off == ["Include: EarPods.txt"] and sw.apo.includes_studio())


def test_without_apo(start, check):
    c = start
    gone = core.Switcher(os.path.join(c.top, "d2.json"), Apo(os.path.join(c.top, "nowhere")), endpoints=lambda: [],
                         playing=lambda: None)
    try:
        gone.import_profile(os.path.join(c.conf, "EarPods.txt"))
        said = ""
    except OSError as e:
        said = str(e)
    # was selftest.py:239
    check("core: without APO, importing says so and nothing is written", "Equalizer APO isn't installed" in said and not gone.apply(), said)


def test_another_parts_set_aside_file_does_not_hold_apo_file(tmp_path, check):
    # (2026-11-24, the text survey's older faults: any file set aside before the start, also one of another part such
    # as history.json, set hold, so APO's file was not written although the switcher's own settings loaded; and a
    # set-aside file's words replaced the words of a locked settings file)
    top = str(tmp_path)
    conf = stand_in.fake_apo(top)
    data = os.path.join(top, "settings.json")
    other = os.path.join(top, "history.json")
    eps = [D.Endpoint("{5}", "Headset", "EarPods", D.ACTIVE, True)]
    textfile.take_set_aside()  # (nothing another test set aside)
    got = {}
    try:
        for case in ("fine", "locked"):
            with open(other, "w", encoding="utf-8") as fh:
                fh.write("{ damaged")
            textfile.read_json_kept(other, list)  # (set aside as history.json.bad, then .2.bad)
            with pytest.MonkeyPatch.context() as mp:
                if case == "locked":
                    mp.setattr(textfile, "read_json_kept", _in_use)
                sw = core.Switcher(data, Apo(conf), endpoints=lambda: list(eps), playing=lambda: "{5}")
            got[case] = (sw.hold, sw.problem)
    finally:
        textfile.take_set_aside()
    words = lambda bad: textfile.set_aside_words(other, other + bad)  # noqa: E731
    check("core: a file of another part set aside before the start does not hold APO's file (only the switcher's own "
          "settings do); its words join the words of a locked settings file instead of replacing them",
          got["fine"] == (False, words(".bad")) and got["locked"][0] is False
          and got["locked"][1].startswith("Couldn't read the settings file (")
          and got["locked"][1].endswith(" " + words(".2.bad")), got)


def test_a_trial_file_of_an_older_version_goes_at_start(tmp_path, check):
    # (versions before 1.7.16 had "Use for 5 minutes on": an EQ tried on a device from _trying.txt in APO's profiles
    # folder. One left there by such a version, and named in APO's file, goes at the next start)
    top = str(tmp_path)
    conf = stand_in.fake_apo(top)
    data = os.path.join(top, "settings.json")
    eps = [D.Endpoint("{5}", "Headset", "EarPods", D.ACTIVE, True)]
    textfile.take_set_aside()  # (nothing another test set aside)
    sw = core.Switcher(data, Apo(conf), endpoints=lambda: list(eps), playing=lambda: "{5}")
    pid = sw.import_profile(os.path.join(conf, "EarPods.txt"))
    sw.add_to_device(EP, pid, switch_on=True)
    own = os.path.join(sw.apo.own, "switcher.txt")
    mine = sw.profiles()[pid]["file"]
    old = os.path.join(sw.apo.profiles, core.OLD_TRIAL_FILE)
    with open(old, "w", encoding="utf-8") as fh:
        fh.write("Preamp: -1 dB\n")
    text = _read(own, encoding="utf-8")
    with open(own, "w", encoding="utf-8") as fh:  # (APO's file as the older version wrote it during the trial)
        fh.write(text.replace(mine, core.OLD_TRIAL_FILE))
    before = core.OLD_TRIAL_FILE in _read(own, encoding="utf-8")
    core.Switcher(data, Apo(conf), endpoints=lambda: list(eps), playing=lambda: "{5}")
    after = _read(own, encoding="utf-8")
    got = (before, os.path.exists(old), core.OLD_TRIAL_FILE in after, mine in after)
    check("core: a _trying.txt left by a version before 1.7.16 is removed at start, and APO's file is written again "
          "without it (the device's own profile in its place)", got == (True, False, False, True), got)


def test_a_profile_named_as_the_old_trial_file_stays(tmp_path, check):
    # (the separate check, 2026-12-05: a profile named "_trying" had the file _trying.txt, which the next start
    # removed; one named "_compare" had the file that the on/off hotkey writes)
    top = str(tmp_path)
    conf = stand_in.fake_apo(top)
    data = os.path.join(top, "settings.json")
    eps = [D.Endpoint("{5}", "Headset", "EarPods", D.ACTIVE, True)]
    textfile.take_set_aside()
    sw = core.Switcher(data, Apo(conf), endpoints=lambda: list(eps), playing=lambda: "{5}")
    pid = sw.import_profile(os.path.join(conf, "EarPods.txt"), "_trying")
    cmp_pid = sw.import_profile(os.path.join(conf, "EarPods.txt"), "_Compare")
    files = (sw.profiles()[pid]["file"], sw.profiles()[cmp_pid]["file"])
    check("core: a new profile named “_trying” or “_Compare” gets a file of another name than the switcher's own "
          "two", all(f.lower() not in (core.OLD_TRIAL_FILE, core.COMPARE_FILE.lower()) for f in files)
          and all(os.path.isfile(os.path.join(sw.apo.profiles, f)) for f in files), files)
    # (a profile that an older version gave that file: its record names _trying.txt)
    old = os.path.join(sw.apo.profiles, core.OLD_TRIAL_FILE)
    os.replace(os.path.join(sw.apo.profiles, files[0]), old)
    sw.s["profiles"][pid]["file"] = core.OLD_TRIAL_FILE
    sw.save()
    again = core.Switcher(data, Apo(conf), endpoints=lambda: list(eps), playing=lambda: "{5}")
    check("core: a profile whose file is _trying.txt keeps its file at the next start",
          os.path.isfile(old) and again.profiles()[pid]["file"] == core.OLD_TRIAL_FILE, os.listdir(sw.apo.profiles))
