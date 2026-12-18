"""Backing up everything of yours in AutoEQ Studio as one .zip, and restoring it (Settings › Your files): for a new PC,
a reinstall, or before trying something.

In the backup:
    data/settings.json             the devices, profiles, choices, hotkey, Online / Offline
    data/eq/settings.json, history.json, listen.json
                                   Make an EQ's settings, History, EQs to compare
    inputs/target/, inputs/measurement/, inputs/sources.json, output/
                                   your targets and measurements (and where each came from), saved EQs. (The
                                   names a backup has always had: one made before the Targets, Measurements and
                                   Saved EQs folders restores into them, and one made now into an older copy. An
                                   older backup's presets/ is left out.)
    apo-profiles/                  the profiles' EQ files (Equalizer APO's "AutoEQ Studio\\profiles" folder)
    backup.json                    what it is: when it was made, how many files
Not in it: downloads\\ (curves from the online databases: downloaded again when used), the database lists and the
logs, the Python environment.

Restoring first keeps a backup of how things are now (data\\backups\\), then puts the backup's files in place:
files with the same name are replaced, nothing else is deleted. The app starts again after it (ui\\app.py), since
everything it has loaded changed. No Qt here.
"""
import json
import os
import time
import zipfile

import paths
import textfile
from switcher import eqfile
from switcher.apo import OLD_TRIAL_FILE

FORMAT = 1
DATA_FILES = ["settings.json", "eq/settings.json", "eq/history.json", "eq/listen.json"]
FOLDERS = ["inputs", "output"]
PROFILES = "apo-profiles"
SOURCES = "inputs/sources.json"
MAX_FILE = 50_000_000    # bytes: one file of a backup, unpacked (a zip bomb unpacked whole ran out of memory)
MAX_TOTAL = 500_000_000  # bytes: all of a backup's files, unpacked
# (what a damaged or odd zip raises while it is read: a bad checksum, a packing Python can't unpack, a password, a cut)
_ZIP_ERRORS = (zipfile.BadZipFile, zipfile.LargeZipFile, KeyError, ValueError, UnicodeDecodeError, NotImplementedError,
               RuntimeError, EOFError, RecursionError)
DAMAGED = "This backup is damaged or incomplete, so nothing was restored"


def _dirs():
    """(name in a backup, the folder it's in on this PC) for your files: asked each time (the folder can change)."""
    return [("inputs/target", paths.TARGETS), ("inputs/measurement", paths.MEASUREMENTS), ("output", paths.SAVED_EQS)]


def _dest(name):
    """Where a backup's file of yours goes on this PC (None: not one of them)."""
    if name == SOURCES:
        return paths.SOURCES
    for arc, folder in _dirs():
        if name.startswith(arc + "/"):
            return os.path.join(folder, *name[len(arc) + 1:].split("/"))
    return None


def _files(apo_profiles):
    """(name in the backup, the file on this PC) for everything that's there now."""
    out = [("data/" + f, os.path.join(paths.DATA, *f.split("/"))) for f in DATA_FILES]
    for arc, base in _dirs():
        for d, _subs, names in os.walk(base):
            for n in names:
                p = os.path.join(d, n)
                out.append((arc + "/" + os.path.relpath(p, base).replace(os.sep, "/"), p))
    out.append((SOURCES, paths.SOURCES))
    if apo_profiles and os.path.isdir(apo_profiles):
        # ("_Aux.txt" is a profile, not a file to leave out: safe_name's reserved names)
        out += [(PROFILES + "/" + n, os.path.join(apo_profiles, n)) for n in sorted(os.listdir(apo_profiles))
                if n.lower().endswith(".txt") and n.lower() != OLD_TRIAL_FILE]
    return [(a, p) for a, p in out if os.path.isfile(p)]


def make(dest, apo_profiles):
    """Write a backup to dest (.zip). Returns its manifest. Raises OSError."""
    files = _files(apo_profiles)
    info = {"app": "AutoEQ Studio", "format": FORMAT, "made": time.strftime("%Y-%m-%d %H:%M"),
            "files": len(files), "profiles": sum(a.startswith(PROFILES + "/") for a, _ in files)}
    os.makedirs(os.path.dirname(os.path.abspath(dest)), exist_ok=True)
    tmp = dest + ".part"
    try:
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("backup.json", json.dumps(info, indent=1))
            for arc, p in files:
                z.write(p, arc)
        with open(tmp, "rb+") as fh:  # (on the disk before the rename: after a power loss, the old backup or the new)
            os.fsync(fh.fileno())
        os.replace(tmp, dest)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    return info


def _safe(name):
    """A name from a backup that may be restored: one of the parts above, never outside them."""
    parts = name.split("/")
    if not name or name.endswith("/") or name.startswith("/") or ".." in parts or ":" in name or "\\" in name:
        return False
    # (Windows' own names, a part ending in a dot or a space, control characters: a name Windows changes or refuses,
    # e.g. inputs/target/NUL, which is the NUL device)
    if any(p.split(".")[0].strip().upper() in textfile.RESERVED or p != p.rstrip(". ")
           or any(ord(ch) < 32 for ch in p) for p in parts):
        return False
    if parts[0] == PROFILES:  # (a profile's file: in the profiles folder itself, a .txt file)
        return len(parts) == 2 and parts[1].lower().endswith(".txt")
    if name.startswith("data/"):
        return name[5:] in DATA_FILES
    return parts[0] in FOLDERS + [PROFILES] and len(parts) >= 2 and all(parts)


def read(src):
    """A backup's manifest, checked. Raises ValueError (not one of AutoEQ Studio's backups) or OSError."""
    try:
        with zipfile.ZipFile(src) as z:
            if z.getinfo("backup.json").file_size > 1_000_000:
                raise ValueError("manifest too large")
            info = json.loads(_unpacked(z, "backup.json", 1_000_000).decode("utf-8"))
            names = z.namelist()
    except _ZIP_ERRORS:
        raise ValueError("This file isn't an AutoEQ Studio backup") from None
    if not isinstance(info, dict) or info.get("app") != "AutoEQ Studio" or not isinstance(info.get("format"), int):
        raise ValueError("This file isn't an AutoEQ Studio backup")
    if info["format"] > FORMAT:
        raise ValueError("This backup was created by a newer version of AutoEQ Studio. Update the app first.")
    info["names"] = [n for n in names if _safe(n)]
    # (the manifest's own words for the question before a restore: a backup made by hand can leave them out)
    info["made"] = info["made"] if isinstance(info.get("made"), str) else "an unknown date"
    for k in ("files", "profiles"):
        info[k] = info[k] if isinstance(info.get(k), int) and not isinstance(info.get(k), bool) else 0
    return info


def _unpacked(z, name, most):
    """A file of the zip, unpacked, refused past `most` bytes whatever its header says."""
    with z.open(name) as fh:
        raw = fh.read(most + 1)
    if len(raw) > most:
        raise ValueError(f"{name} is too large")
    return raw


def _runs_other_files(text):
    """A profile's file has an Include: or a Device: line, which a profile can't have (eqfile.summary refuses them
    on import): one from a backup would make APO read any file, or apply to other devices."""
    for line in text.splitlines():
        m = eqfile.apoline.COMMAND.match(line.strip())
        if m and m.group(1).lower() in ("include", "device"):
            return True
    return False


def _checked(src, info):
    """{name: its bytes} of every file to restore, all read and checked before anything is written: a damaged file
    found halfway left a restore half done. Raises ValueError for a damaged backup or one too large."""
    names = info["names"]
    files = set(names)
    folders = {"/".join(n.split("/")[:k]) for n in names for k in range(1, n.count("/") + 1)}
    if files & folders:  # (a name that is a file and a folder too: the second could not be written)
        raise ValueError(DAMAGED)
    out, total = {}, 0
    try:
        with zipfile.ZipFile(src) as z:
            for name in names:
                if z.getinfo(name).file_size > MAX_FILE:
                    raise ValueError(f"{DAMAGED}: {name} is larger than {MAX_FILE // 1_000_000} MB")
                raw = _unpacked(z, name, MAX_FILE)
                total += len(raw)
                if total > MAX_TOTAL:
                    raise ValueError(f"{DAMAGED}: its files are larger than {MAX_TOTAL // 1_000_000} MB together")
                if name.startswith(PROFILES + "/") and _runs_other_files(textfile.decode(raw)):
                    continue  # (an Include: or a Device: line: APO would read another file, or apply it elsewhere)
                out[name] = raw
    except ValueError:
        raise
    except _ZIP_ERRORS:
        raise ValueError(DAMAGED) from None
    return out


def restore(src, apo_profiles, keep_dir=None):
    """Put a backup's files in place, after keeping how things are now. Returns {"files", "profiles", "kept",
    "skipped"}. Raises ValueError (not a backup) or OSError."""
    info = read(src)
    contents = _checked(src, info)
    keep_dir = keep_dir or os.path.join(paths.DATA, "backups")
    kept = os.path.join(keep_dir, time.strftime("before restore %Y-%m-%d %H%M%S.zip"))
    make(kept, apo_profiles)
    done, profiles, skipped = 0, 0, []
    here = paths.chosen_folder()  # (your files go into this PC's folders: its settings keep pointing there)
    for name in info["names"]:
        if name not in contents:  # (a profile's file that isn't one)
            skipped.append(name)
            continue
        parts = name.split("/")
        if parts[0] == "data":
            dest = os.path.join(paths.DATA, *parts[1:])
        elif parts[0] == PROFILES:
            if not apo_profiles:
                skipped.append(name)
                continue
            dest = os.path.join(apo_profiles, *parts[1:])
        else:
            dest = _dest(name)
            if not dest:  # (not one of the folders: an older app's file, say)
                skipped.append(name)
                continue
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        raw = contents[name]
        if name == "data/settings.json":
            raw = _folder_here(raw, here)
        textfile.write_atomic(dest, raw)  # (whole or not at all, on the disk before the rename)
        done += 1
        profiles += parts[0] == PROFILES
    return {"files": done, "profiles": profiles, "kept": kept, "skipped": skipped}


def _folder_here(raw, here):
    """A backup's main settings with this PC's folder for your files (where restore put them), not the backup's, and
    its profiles without the files they were made from."""
    try:
        s = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError, RecursionError):  # (left as it is: the app reads it as damaged)
        return raw
    if not isinstance(s, dict):
        return raw
    # (each profile without the file it was made from: renaming a profile renames that file, and a backup's settings
    # could name any file of this PC there (the user, 2026-12-18: drop sources on restore))
    for p in (s.get("profiles") or {}).values() if isinstance(s.get("profiles"), dict) else []:
        if isinstance(p, dict):
            p.pop("source", None)
    s.pop(paths.FILES_KEY, None)
    if here:
        s[paths.FILES_KEY] = here
    return json.dumps(s, indent=1).encode("utf-8")


def default_name():
    return time.strftime("AutoEQ Studio backup %Y-%m-%d.zip")
