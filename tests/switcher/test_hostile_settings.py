"""Settings files from outside the app's own use (switcher\\core.py, switcher\\apo.py, switcher\\level.py): the app's
settings.json as a restored backup or a hand edit brings it, EQ Switcher's settings, the device names Windows gives,
and the profile files an EQ file's numbers make. A profile's file can't name a file outside the profiles folder (no
deleting, renaming or writing over the user's files), no name can begin a line of Equalizer APO's own, values of
the wrong types are dropped or reset, and extreme numbers don't break the Devices screen or APO's file. Also
config.txt's includes as Setting up reads them (none outside APO's folder) and Benchmark's words and device ids."""
import json
import os

from helpers import apo as stand_in
from switcher import check as apo_check
from switcher import core
from switcher import devices as D
from switcher.apo import Apo
import textfile

KEY = "Headset|EarPods"


def _switcher(top, settings):
    """A Switcher on a stand-in APO folder, with this settings file."""
    conf = stand_in.fake_apo(top)
    path = os.path.join(top, "data", "settings.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(settings if isinstance(settings, str) else json.dumps(settings))
    textfile.take_set_aside()
    eps = [D.Endpoint("{5}", "Headset", "EarPods", D.ACTIVE, True)]
    return core.Switcher(path, Apo(conf), endpoints=lambda: list(eps), playing=lambda: "{5}")


def _users_file(top):
    """A file of the user's outside the app's folders, with its words."""
    path = os.path.join(top, "Documents", "thesis.docx")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("my thesis")
    return path


def test_a_profiles_file_from_settings_stays_in_the_profiles_folder(tmp_path, check):
    # (a backup's settings.json named "C:\\...\\thesis.docx" as a profile's file: Delete removed it for good, Use on
    # device wrote EQ text over it, Rename moved it into the profiles folder)
    top = str(tmp_path)
    mine = _users_file(top)
    sw = _switcher(top, {"profiles": {
        "abs": {"name": "Abs", "file": mine}, "up": {"name": "Up", "file": "..\\..\\Documents\\thesis.docx"},
        "ads": {"name": "Ads", "file": "a.txt:hidden"}, "dir": {"name": "Dir", "file": "sub\\a.txt"},
        "con": {"name": "Con", "file": "CON.txt"},
        "ok": {"name": "Ok", "file": "Ok.txt", "preamp": None, "filters": "x", "source": 5},
        "real": {"name": "Real", "file": "Real.txt", "preamp": -3.2, "filters": 5, "graphic": False}}})
    check("settings: profiles whose file is a path, a stream or not a .txt file in the profiles folder are dropped; "
          "the good one is kept with its values reset to their types",
          sorted(sw.s["profiles"]) == ["ok", "real"] and sw.s["profiles"]["ok"]["preamp"] == 0.0
          and sw.s["profiles"]["ok"]["filters"] == 0 and "source" not in sw.s["profiles"]["ok"], sw.s["profiles"])
    check("settings: a real profile keeps its values: its filter count and pre-amp",
          (sw.s["profiles"]["real"]["filters"], sw.s["profiles"]["real"]["preamp"]) == (5, -3.2), sw.s["profiles"]["real"])
    for pid in list(sw.s["profiles"]):
        sw.remove_profile(pid)
    check("settings: the user's file is untouched", open(mine, encoding="utf-8").read() == "my thesis", "")


def test_a_profiles_source_is_renamed_only_when_it_is_an_eq_file(tmp_path, check):
    # (a profile renamed renames the EQ file it was made from: a source naming any file renamed that file)
    top = str(tmp_path)
    mine = _users_file(top)
    sw = _switcher(top, {})
    eq = os.path.join(top, "Mine.txt")
    with open(eq, "w", encoding="utf-8") as fh:
        fh.write("Preamp: -2 dB\nFilter 1: ON PK Fc 100 Hz Gain 3 dB Q 1\n")
    pid = sw.import_profile(eq, "Mine")
    sw.s["profiles"][pid]["source"] = mine  # (as a restored settings file could have it)
    sw.rename_profile(pid, "Renamed")
    check("settings: renaming a profile whose source is no EQ file leaves that file as it is",
          os.path.isfile(mine) and open(mine, encoding="utf-8").read() == "my thesis"
          and sorted(os.listdir(os.path.dirname(mine))) == ["thesis.docx"], os.listdir(os.path.dirname(mine)))


def test_no_name_begins_a_line_of_apo(tmp_path, check):
    # (a device's name, an id or a profile's file with a line break wrote a line of APO's own into switcher.txt, e.g.
    # one that loads a plug-in into Windows' audio engine)
    evil = "x\r\nVSTPlugin: Library C:\\x\\evil.dll\r\n#"
    text = Apo.switcher_text([(f"Headphones ({evil})", ["{5}"], "Ok.txt"),
                              ("Buds", ["{1}\r\nInclude: C:\\x.txt", "-o x", "{2}"], f"a.txt{evil}.txt"),
                              ("Plain", ["{d3bfcd09-14ce-41c7-b4f5-e83278716021}"], None)])
    lines = [l for l in text.split("\r\n") if l and not l.startswith("#")]
    check("apo: only Device:, Include: and Preamp: lines, each id a Windows id and each file a plain name",
          all(l.split(":")[0] in ("Device", "Include", "Preamp") for l in lines)
          and "VSTPlugin" not in "\n".join(lines) and "evil" not in "\n".join(lines)
          and "Device: {2}" in lines and "Include: profiles\\Ok.txt" in lines, lines)
    top = str(tmp_path)
    sw = _switcher(top, {"devices": {KEY: {"label": f"Headset ({evil})", "guids": ["{5}", "{5}\r\nInclude: x"]}}})
    check("settings: a device's ids from settings are Windows ids only", sw.s["devices"][KEY]["guids"] == ["{5}"],
          sw.s["devices"][KEY])
    written = open(os.path.join(sw.apo.own, "switcher.txt"), encoding="utf-8").read()
    check("apo: the switcher file written from such settings has no line of the name's",
          "VSTPlugin" not in written and all(l.startswith(("#", "Device:", "Include:", "Preamp:")) or not l.strip()
                                             for l in written.splitlines()), written)


def test_extreme_numbers_in_a_profile(tmp_path, check):
    # (Preamp: -5000 dB or 4000 dB, GraphicEQ of -5000: 10 ** (g / 10) overflowed or log10(0) failed, and the
    # Devices screen and APO's file failed for that device)
    from switcher import level
    said = {}
    for text in ("Preamp: -5000 dB", "Preamp: 4000 dB", "GraphicEQ: 20 -5000; 20000 -5000", "GraphicEQ: 20 5000",
                 "Preamp: 9999999999999999999999999999 dB", "Preamp: nan dB", "Preamp: -3 dB",
                 "Filter 1: ON PK Fc 1000 Hz Gain 1e308 dB Q 1", "Filter 1: ON LS Fc 100 Hz Gain 20000 dB Q 0.7"):
        try:
            said[text] = level.level(text)["db"]
        except (ArithmeticError, ValueError) as e:
            said[text] = repr(e)
    check("level: any pre-amp or GraphicEQ gives a finite loudness", all(isinstance(v, float) for v in said.values())
          and said["Preamp: -3 dB"] == -3.0, said)


def test_eq_switchers_settings_of_the_wrong_shape(tmp_path, check):
    # (EQ Switcher's settings whose devices were a list, or a device's profiles a number: the first start failed,
    # and the bring-over never ran again; a profile's file as a path copied the user's file in)
    top = str(tmp_path)
    mine = _users_file(top)
    old_profiles = os.path.join(top, "old profiles")
    os.makedirs(old_profiles)
    with open(os.path.join(old_profiles, "Good.txt"), "w", encoding="utf-8") as fh:
        fh.write("Preamp: -1 dB\n")
    seen = {}
    for name, old in (("devices a list", {"profiles": {"g": {"name": "Good", "file": "Good.txt"}}, "devices": ["x"]}),
                      ("profiles a number", {"profiles": {"g": {"name": "Good", "file": "Good.txt"}},
                                             "devices": {KEY: {"profiles": 5, "guids": "{5}"}}}),
                      ("a path", {"profiles": {"p": {"name": "P", "file": mine}, "g": {"name": "Good", "file": "Good.txt"}},
                                  "devices": {KEY: {"profiles": ["p", "g"], "guids": ["{5}", "-x"], "active": "p"}}})):
        here = os.path.join(top, name)
        os.makedirs(here)
        sw = _switcher(here, {})
        old_settings = os.path.join(here, "eq switcher.json")
        textfile.write_json(old_settings, old)
        try:
            n = sw.bring_over(old_settings, old_profiles)
            seen[name] = (n, sorted(sw.s["profiles"]), sw.s["devices"].get(KEY, {}).get("guids"))
        except Exception as e:  # noqa: BLE001 - the check says it
            seen[name] = repr(e)
    check("bring over: EQ Switcher's settings of the wrong shape bring their good profiles, no error",
          seen["devices a list"][:2] == (1, ["g"]) and seen["profiles a number"][:2] == (1, ["g"])
          and seen["a path"][:2] == (1, ["g"]) and "-x" not in (seen["a path"][2] or []), seen)
    check("bring over: the user's file named as a profile's file is untouched and not copied in",
          open(mine, encoding="utf-8").read() == "my thesis", "")


def test_settings_nested_too_deep(tmp_path, check):
    # (200,000 "[": json raised RecursionError, which is no ValueError: the Switcher's start failed)
    top = str(tmp_path)
    sw = _switcher(top, "[" * 200_000)
    check("settings: a file nested too deep is kept aside and the app starts with fresh settings",
          sw.s["profiles"] == {} and os.path.isfile(os.path.join(top, "data", "settings.json.bad")),
          os.listdir(os.path.join(top, "data")))


def test_config_txts_includes_from_outside_apos_folder(tmp_path, check):
    # (Setting up offers the EQ files config.txt includes: an Include of \\server\share made it connect to that
    # server; one of gigabytes was read whole)
    conf = stand_in.fake_apo(str(tmp_path))
    apo = Apo(conf)
    good = os.path.join(conf, "Mine.txt")
    with open(good, "w", encoding="utf-8") as fh:
        fh.write("Preamp: -2 dB\n")
    big = os.path.join(conf, "Big.txt")
    with open(big, "wb") as fh:
        fh.seek(3_000_000)
        fh.write(b"0")
    outside = os.path.join(tmp_path, "Outside.txt")
    with open(outside, "w", encoding="utf-8") as fh:
        fh.write("Preamp: -1 dB\n")
    with open(apo.config_txt, "a", encoding="utf-8") as fh:
        fh.write("\nInclude: Mine.txt\nInclude: Big.txt\nInclude: \\\\attacker.example\\share\\x.txt\n"
                 f"Include: {outside}\nInclude: ..\\Outside.txt\nInclude: Gone.txt\n# Include: \x00\xff\n")
    got = [os.path.basename(p) for p in apo.referenced_files()]
    check("apo: only EQ files in APO's config folder under 2 MB are offered; nothing outside it is read",
          "Mine.txt" in got and not {"Big.txt", "x.txt", "Outside.txt", "Gone.txt"} & set(got), got)


def test_benchmarks_words_and_a_device_id_of_another_form(check):
    # (Benchmark's output read line by line: junk gives nothing found; an id beginning "-" went to it as an option)
    found = apo_check.parse("\x00\xff" * 1000 + "\nLoaded\nMatched\n" + "x" * 100_000)
    check("check: junk words of Benchmark give nothing found", found == {"loaded": [], "matched": []}, found)

    class NoApo:
        install = None
    for guid in ("-o C:\\x", "{5}\r\nInclude: x", ""):
        try:
            apo_check.run(NoApo(), guid)
            said = "ran"
        except OSError as e:
            said = str(e)
        check(f"check: a device id of another form ({guid[:6]!r}) is refused before anything runs",
              said.startswith("This device's id isn't one Windows gives"), said)


def test_a_profiles_file_name_from_an_eq_files_name(tmp_path, check):
    # (a profile's name comes from the EQ file's name: its file in APO's profiles folder is made from it)
    top = str(tmp_path)
    sw = _switcher(top, {})
    made = []
    for name in ("..\\..\\evil", "C:\\x", "a:b", "CON", "x\r\nInclude: y", "<b>x</b>"):
        eq = os.path.join(top, "src.txt")
        with open(eq, "w", encoding="utf-8") as fh:
            fh.write("Preamp: -1 dB\n")
        pid = sw.import_profile(eq, name)
        made.append(sw.s["profiles"][pid]["file"])
    from switcher.apo import plain_profile_file
    check("profiles: each profile's file from an odd name is a plain .txt name in the profiles folder",
          all(plain_profile_file(f) for f in made)
          and all(os.path.isfile(os.path.join(sw.apo.profiles, f)) for f in made), made)


def test_eq_switchers_profiles_come_without_a_source(tmp_path, check):
    # (the same for EQ Switcher's profiles brought over: the user, 2026-12-18)
    top = str(tmp_path)
    old_profiles = os.path.join(top, "old profiles")
    os.makedirs(old_profiles)
    with open(os.path.join(old_profiles, "Good.txt"), "w", encoding="utf-8") as fh:
        fh.write("Preamp: -1 dB\n")
    preset = os.path.join(top, "Elsewhere", "Preset.txt")
    os.makedirs(os.path.dirname(preset))
    with open(preset, "w", encoding="utf-8") as fh:
        fh.write("Preamp: -1 dB\n")
    here = os.path.join(top, "studio")
    os.makedirs(here)
    sw = _switcher(here, {})
    old_settings = os.path.join(here, "eq switcher.json")
    textfile.write_json(old_settings, {"profiles": {"g": {"name": "Good", "file": "Good.txt", "source": preset}}})
    sw.bring_over(old_settings, old_profiles)
    sw.rename_profile("g", "Renamed")
    check("bring over: a profile from EQ Switcher has no source, and renaming it leaves the file named there alone",
          "source" not in sw.s["profiles"]["g"] and os.listdir(os.path.dirname(preset)) == ["Preset.txt"],
          (sw.s["profiles"]["g"], os.listdir(os.path.dirname(preset))))


def test_an_ansi_config_txt_keeps_its_encoding(tmp_path, check):
    # (Set up rewrites config.txt: one saved as ANSI by Notepad was written back as UTF-8, and its accented letters,
    # a device's name, changed)
    conf = stand_in.fake_apo(str(tmp_path))
    apo = Apo(conf)
    line = "# Lautsprecher (Realtek) für Musik é".encode("cp1252")
    with open(apo.config_txt, "wb") as fh:  # (all of it ANSI, as Notepad saves it: no byte-order mark)
        fh.write(b"Include: Samson.txt\r\n" + line + b"\r\n")
    apo.install_line()
    with open(apo.config_txt, "rb") as fh:
        raw = fh.read()
    check("apo: an ANSI config.txt rewritten by Set up keeps its bytes, accented letters too",
          line in raw and b"\xc3" not in raw, raw[-200:])
