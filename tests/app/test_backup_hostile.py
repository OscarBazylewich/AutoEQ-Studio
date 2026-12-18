"""Backups from outside the app (backup.py): one made by hand or by another program. Nothing is written before every
file of it is read and checked, a damaged or odd zip is said as damaged (no restore half done), a zip bomb is refused
by its size, Windows' device names and names that are a file and a folder are refused, and a profile's file must be
an EQ file as one imported in Profiles (no Include:, no Device:). The app's folders point at this file's own test
folder, as in test_backup.py, and are put back afterwards."""
import json
import os
import zipfile

import pytest

import backup
import paths

MANIFEST = json.dumps({"app": "AutoEQ Studio", "format": 1})


@pytest.fixture
def place(tmp_path, monkeypatch):
    top = str(tmp_path)
    monkeypatch.setenv("AUTOEQSTUDIO_ROOT", top)
    monkeypatch.setenv("AUTOEQSTUDIO_DATA", os.path.join(top, "data"))
    paths.locate()
    prof = os.path.join(top, "apo", "AutoEQ Studio", "profiles")
    os.makedirs(prof)
    os.makedirs(os.path.join(top, "data"))
    yield top, prof
    monkeypatch.undo()
    paths.locate()


def _zip(path, members, compress=zipfile.ZIP_DEFLATED):
    with zipfile.ZipFile(path, "w", compress) as z:
        for name, data in members.items():
            z.writestr(name, data)
    return path


def _files(top):
    """Every file under the test folder, but the backups kept before a restore."""
    out = set()
    for d, _subs, names in os.walk(top):
        if os.sep + "backups" in d:
            continue
        out |= {os.path.relpath(os.path.join(d, n), top) for n in names}
    return out


def test_a_backup_that_cant_be_restored_whole_changes_nothing(place, check):
    # (a member with a bad checksum, a member's name that is also a folder, Windows' NUL: a restore stopped halfway,
    # with some files already written)
    top, prof = place
    before = _files(top)
    seen = {}
    good = {"backup.json": MANIFEST, "data/settings.json": "{}", "inputs/target/A.txt": "20 1\n"}
    cases = {"a file and a folder": dict(good, **{"inputs/target/x": "1", "inputs/target/x/y.txt": "2"}),
             "too large": dict(good, **{"inputs/target/big.txt": b"0" * (backup.MAX_FILE + 1)})}
    for name, members in cases.items():
        try:
            backup.restore(_zip(os.path.join(top, name + ".zip"), members), prof)
            seen[name] = "restored"
        except ValueError as e:
            seen[name] = str(e).split(":")[0]
    bad_crc = _zip(os.path.join(top, "crc.zip"), good, zipfile.ZIP_STORED)
    with open(bad_crc, "r+b") as fh:  # (one byte of A.txt's data changed: its checksum no longer fits)
        data = fh.read()
        at = data.index(b"20 1\n")
        fh.seek(at)
        fh.write(b"21")
    try:
        backup.restore(bad_crc, prof)
        seen["bad checksum"] = "restored"
    except ValueError as e:
        seen["bad checksum"] = str(e).split(":")[0]
    check("backup: a backup that is damaged, too large or has a name that is a file and a folder is refused whole",
          set(seen.values()) == {backup.DAMAGED}, seen)
    check("backup: nothing was written", _files(top) - before <= {"a file and a folder.zip", "too large.zip", "crc.zip"},
          sorted(_files(top) - before))


def test_odd_names_and_profiles_are_left_out(place, check):
    # (inputs/target/NUL is Windows' NUL device; a profile's file had Include: and VSTPlugin: lines that APO runs,
    # and could go into a folder of the profiles folder)
    top, prof = place
    members = {"backup.json": MANIFEST, "inputs/target/NUL": "1", "inputs/target/COM1.txt": "1",
               "inputs/target/end.": "1", "inputs/target/ok.txt": "20 1\n",
               "apo-profiles/Inc.txt": "Include: C:\\other.txt\nPreamp: -1 dB\n",
               "apo-profiles/Dev.txt": "Device: all\nPreamp: -1 dB\n",
               "apo-profiles/sub/P.txt": "Preamp: -1 dB\n", "apo-profiles/P.exe": "MZ",
               "apo-profiles/Good.txt": "Preamp: -2 dB\nFilter 1: ON PK Fc 100 Hz Gain 3 dB Q 1\n",
               "../evil.txt": "x", "C:/evil.txt": "x", "data/../../evil.txt": "x"}
    got = backup.restore(_zip(os.path.join(top, "odd.zip"), members), prof)
    check("backup: only the good target and the good profile are restored",
          sorted(os.listdir(prof)) == ["Good.txt"] and sorted(os.listdir(paths.TARGETS)) == ["ok.txt"]
          and got["files"] == 2, (os.listdir(prof), os.listdir(paths.TARGETS), got))
    check("backup: nothing outside the app's folders", not os.path.exists(os.path.join(os.path.dirname(top), "evil.txt"))
          and not os.path.exists(os.path.join(top, "evil.txt")), "")


def test_a_zip_bomb_and_a_manifest_of_another_form(place, check):
    # (members unpacked whole: a backup.json of gigabytes ran out of memory before the question; a manifest without
    # "made" made the question fail)
    top, prof = place
    bomb = _zip(os.path.join(top, "bomb.zip"), {"backup.json": MANIFEST[:-1] + ', "pad": "' + "0" * 3_000_000 + '"}'})
    try:
        backup.read(bomb)
        said = "read"
    except ValueError as e:
        said = str(e)
    check("backup: a manifest past 1 MB is refused as no backup", said == "This file isn't an AutoEQ Studio backup", said)
    info = backup.read(_zip(os.path.join(top, "plain.zip"), {"backup.json": MANIFEST}))
    check("backup: a manifest without its date and counts has words and numbers for the question",
          (info["made"], info["files"], info["profiles"]) == ("an unknown date", 0, 0), info)
    for name, members in (("not json", {"backup.json": "{"}), ("deep", {"backup.json": "[" * 100_000}),
                          ("no manifest", {"x.txt": "1"})):
        try:
            backup.read(_zip(os.path.join(top, name + ".zip"), members))
            said = "read"
        except ValueError as e:
            said = str(e)
        check(f"backup: {name} is said as no backup", said == "This file isn't an AutoEQ Studio backup", said)


def test_a_backup_whose_settings_are_nested_too_deep(place, check):
    # (the main settings are rewritten with this PC's folder as they are restored: json raised RecursionError there,
    # after files before them were written; and the app's start read them again for the folder and stopped)
    top, prof = place
    members = {"backup.json": MANIFEST, "inputs/target/A.txt": "20 1\n", "data/settings.json": "[" * 100_000,
               "apo-profiles/Real.txt": "# made in AutoEQ Studio\n", "apo-profiles/Conv.txt": "Convolution: room.wav\n"}
    try:
        got = backup.restore(_zip(os.path.join(top, "deep.zip"), members), prof)
        said = got["files"]
    except Exception as e:  # noqa: BLE001 - the check says it
        said = repr(e)
    check("backup: a backup whose settings are nested too deep is restored whole, its settings as they are",
          said == 4 and sorted(os.listdir(prof)) == ["Conv.txt", "Real.txt"], (said, os.listdir(prof)))
    check("paths: settings nested too deep give no chosen folder, no error", paths.chosen_folder() is None, "")


def test_a_restored_backups_profiles_have_no_source(place, check):
    # (renaming a profile renames the file it was made from: a backup's settings could name any file of this PC as
    # that file. The user, 2026-12-18: a restore drops it)
    top, prof = place
    elsewhere = os.path.join(top, "Elsewhere", "Preset.txt")
    os.makedirs(os.path.dirname(elsewhere))
    with open(elsewhere, "w", encoding="utf-8") as fh:
        fh.write("Preamp: -1 dB\n")
    settings = {"profiles": {"p": {"name": "P", "file": "P.txt", "filters": 1, "source": elsewhere}}}
    members = {"backup.json": MANIFEST, "data/settings.json": json.dumps(settings), "apo-profiles/P.txt": "Preamp: -1 dB\n"}
    backup.restore(_zip(os.path.join(top, "src.zip"), members), prof)
    with open(os.path.join(paths.DATA, "settings.json"), encoding="utf-8") as fh:
        restored = json.load(fh)["profiles"]["p"]
    check("backup: a restored profile keeps its values but not the file it was made from",
          "source" not in restored and restored["file"] == "P.txt" and restored["filters"] == 1, restored)
