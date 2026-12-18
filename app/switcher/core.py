"""What AutoEQ Studio knows and does, without any window: your profiles, the devices and the profiles each one has,
the one switched on for each, and keeping APO's file (apo.py) in step with them.

Settings (settings.json in the data folder: paths.SETTINGS):
- profiles: {id: {"name", "file" (its copy in APO's "AutoEQ Studio\\profiles"), "filters", "preamp", "source"}}
- devices: {key ("Headset|EarPods"): {"label" (Windows' name), "nickname" (yours, or none: shown(rec) is the name
  to show), "guids" (every endpoint seen for it), "profiles" [ids], "active" id or None}}. A device is remembered
  once seen, so its EQ is in APO's file even while it's not plugged in: plugging it in then switches by itself, with
  or without AutoEQ Studio running.
- hidden_devices: [keys] of the devices that you removed (remove_device) while Windows still lists them, not
  connected: no record, not in self.devices, until Windows shows them connected again (then a new device) or no
  longer lists them.
- notify (a notice when the EQ changes), hotkey ("Ctrl+Alt+E": switch the playing device's EQ), autostart,
  offline (the whole app: net.py), page (the screen the window shows).

A start removes OLD_TRIAL_FILE, an EQ tried for a few minutes by an older version, and writes APO's file again
without it.

Off for now, to compare (compare_toggle: the on/off hotkey): the playing device's EQ off until it's
pressed again, never saved (a start, or any other choice for the device, ends it). Level-matched (onoff_matched, on
to start with): instead of nothing, the device plays COMPARE_FILE, a pre-amp alone that turns it down to the EQ's
loudness (switcher\\level.py, Listen's measure), so "off" isn't louder and the louder one doesn't win for that.
Every "off" is that one (the user decided, 2026-12-06: Off in Devices too): with onoff_matched, a
device switched off plays a pre-amp alone at the loudness of the EQ it had on last (off_level), in its part of
APO's file. Without it, or with no such EQ among its profiles, "off" is nothing at all.

A device's profiles at the same loudness (profiles_matched, off to start with; the user, 2026-12-01): the device's
part of APO's file gets a pre-amp before its profile, which turns it down to the loudness of the device's quietest
profile (profile_cut). Never up: nothing can clip for it. The profiles' own files stay as they are.

Listeners (on_change) are told after every change, with what changed: "devices" (plugged in or out, another one
playing), "profiles", "active" (an EQ switched), "settings", "apo".
"""
import copy
import math
import os
import re
import time
import uuid

import textfile

from . import devices as devices_mod
from . import eqfile
from . import level
from .apo import Apo, device_id_ok, plain_profile_file
from .apo import OLD_TRIAL_FILE
COMPARE_FILE = "_compare.txt"
_UPDATED = ("filters", "preamp", "graphic", "changed", "source")


def shown(rec):
    return (rec.get("nickname") or rec["label"]) if rec else ""


def _checked_profile(p):
    """A profile record from a settings file, its values of the types the app uses: a pre-amp that is no finite number
    is 0, filters that are no list none, a source that is no text none (a hand edit, a restored backup or EQ Switcher's
    record had null or words there, and the Devices and Profiles screens failed as they were drawn). "filters" is
    the number of filters switched on (eqfile.summary's)."""
    p = dict(p)
    pre = p.get("preamp", 0.0)
    p["preamp"] = float(pre) if isinstance(pre, (int, float)) and not isinstance(pre, bool) and math.isfinite(pre) else 0.0
    n = p.get("filters", 0)
    p["filters"] = n if isinstance(n, int) and not isinstance(n, bool) and n >= 0 else 0
    if "source" in p and not isinstance(p["source"], str):
        del p["source"]
    return p


def _file_name(name, suffix):
    """A profile's file in APO's profiles folder: the name made safe, at most 80 characters before ".txt", with the
    number of a second name of the same words (" (2)", from _unique_name) and suffix (" 2") after the cut, so a
    cut never ends in " (" or "(2" and two numbered names keep two files."""
    m = re.fullmatch(r"(.*\S)( \(\d+\))", name, re.S)
    head, tail = (m.group(1), m.group(2)) if m and len(name) + len(suffix) > 80 else (name, "")
    file = textfile.safe_name(head, "EQ", 80 - len(tail + suffix), keep_ext=False) + tail + suffix + ".txt"
    # (never one of the switcher's own files: a profile named "_compare" was written over by the on/off hotkey)
    return "EQ " + file if file.lower() in (OLD_TRIAL_FILE, COMPARE_FILE.lower()) else file


DEFAULTS = {"profiles": {}, "devices": {}, "notify": True, "hotkey": "Ctrl+Alt+E", "autostart": False,
            "told_tray": False, "offline": False, "page": "eq", "onoff_hotkey": "Ctrl+Alt+Space",
            "onoff_matched": True, "profiles_matched": False}


class Switcher:
    def __init__(self, settings_path, apo, endpoints=devices_mod.endpoints, playing=devices_mod.playing_guid):
        self.path, self.apo = settings_path, apo
        self._endpoints, self._playing = endpoints, playing
        self.s = self._load()
        self.devices, self.playing_key, self.listeners = [], None, []
        self.compare = None  # {"key", "matched", "db", "louder", "complete"}: a device's EQ off for now (compare_toggle)
        self._levels = {}  # {a profile's file: (its time and size, level.level of it)}: measured again when it changed
        self.refresh(quiet=True)
        old = os.path.join(self.apo.profiles, OLD_TRIAL_FILE)
        mine = any(p.get("file", "").lower() == OLD_TRIAL_FILE for p in self.s["profiles"].values())
        # (a file of older versions, unless a profile of yours has that name: it goes once APO's file is
        # written without it. Not written (the settings read-only): it stays, or the device played no EQ)
        if os.path.isfile(old) and not self.hold and not mine and self.apply():
            try:
                os.remove(old)
            except OSError:
                pass

    # ---------------------------------------------------------------- settings
    def _load(self):
        """The settings, checked. One that can't be read isn't written over: a damaged one is kept as .bad (and said:
        `problem`), a locked one (another program has it open) makes the switcher read-only until the next start, so
        neither the settings nor APO's file are changed."""
        self.problem, self.read_only, self.hold = "", False, False
        try:
            s = textfile.read_json_kept(self.path, dict)
        except OSError as e:
            s, self.read_only = {}, True
            self.problem = (f"Couldn't read the settings file ({e}). Your device EQs are unchanged. Close any app using "
                            "this file and restart AutoEQ Studio.")
        aside = textfile.take_set_aside_files()
        if aside:
            own = os.path.normcase(os.path.abspath(self.path))
            mine = [os.path.normcase(os.path.abspath(p)) == own for p, _ in aside]
            # (APO's file not written until you change a device's EQ, only when the switcher's own settings were set
            # aside: from those empty settings every EQ would go off. A file of another part, e.g. history.json, set
            # aside before this start leaves the settings, and so APO's file, as they were)
            self.hold = any(mine)
            # (the settings' own words, the text survey 2026-11-24; a file of another part keeps the shared words.
            # Joined after a problem already said, e.g. a locked settings file, so that one is not lost)
            self.problem = " ".join([self.problem] * bool(self.problem) + [
                f"Couldn't read {os.path.basename(p)}. Backed it up as {os.path.basename(b)} in the data folder and "
                "created a new settings file. Your device EQs are unchanged, but profiles were reset: re-import them "
                "in Profiles from Equalizer APO's “AutoEQ Studio\\profiles” folder."
                if m else textfile.set_aside_words(p, b) for (p, b), m in zip(aside, mine)])
        # (keys of other parts, e.g. Listen's and the tracer's choices, kept as they are)
        out = {k: v for k, v in s.items() if k not in DEFAULTS}
        out.update({k: s.get(k, v) if isinstance(s.get(k, v), type(v)) else v for k, v in DEFAULTS.items()})
        out["profiles"] = {k: _checked_profile(p) for k, p in out["profiles"].items()
                           if isinstance(p, dict) and isinstance(p.get("name"), str) and plain_profile_file(p.get("file"))}
        devs = {}
        for k, d in out["devices"].items():
            if not isinstance(d, dict):
                continue
            ids = [i for i in d.get("profiles", []) if i in out["profiles"]] if isinstance(d.get("profiles"), list) else []
            devs[k] = {"label": str(d.get("label") or k), "guids": [g for g in d.get("guids", []) if device_id_ok(g)]
                       if isinstance(d.get("guids"), list) else [], "profiles": ids,
                       "active": d.get("active") if d.get("active") in ids else None}
            if isinstance(d.get("nickname"), str) and d["nickname"].strip():
                devs[k]["nickname"] = d["nickname"].strip()[:60]
            if d.get("last") in ids:  # (the EQ it had before it was switched off: the on/off hotkey's way back)
                devs[k]["last"] = d["last"]
        out["devices"] = devs
        hidden = s.get("hidden_devices")  # (older settings have none; a damaged value: none hidden)
        out["hidden_devices"] = list(hidden) if isinstance(hidden, list) and all(isinstance(k, str) for k in hidden) \
            else []
        # (Match loudness's two settings, which older versions put aside in Features while it was hidden, come back:
        # its tick boxes always show)
        kept = out.get("features_kept")
        mine = kept.pop("match loudness", None) if isinstance(kept, dict) else None
        if isinstance(mine, dict):
            out.update({k: bool(mine[k]) for k in ("onoff_matched", "profiles_matched") if k in mine})
        return out

    def save(self):
        if self.read_only:
            return
        textfile.write_json(self.path, self.s, indent=1, quiet=False)

    def set(self, key, value, tell=True):
        """A setting changed and saved; the listeners told, unless tell is False (a setting nothing shows: the
        window's last screen, whose telling had the window draw every screen again at each tab's click)."""
        self.s[key] = value
        self.save()
        if tell:
            self._tell("settings")

    def _tell(self, what, **info):
        for fn in list(self.listeners):
            fn(what, info)

    # ---------------------------------------------------------------- devices
    def refresh(self, quiet=False):
        """Read the devices again: new ones are remembered, endpoints seen are added to their device. Tells the
        listeners when something they show changed (returns that too). A device that you removed (hidden_devices)
        stays out while it is not connected; connected again, it is a new device; no longer in Windows' list, its key
        goes from hidden_devices (as does a key that has a record again)."""
        devs = devices_mod.group(self._endpoints())
        hidden = [k for k in self.s["hidden_devices"] if k not in self.s["devices"]
                  and any(d.key == k and not d.connected for d in devs)]
        changed_settings = hidden != self.s["hidden_devices"]
        self.s["hidden_devices"] = hidden
        devs = [d for d in devs if d.key not in hidden]
        playing = self._playing()
        key = next((d.key for d in devs if playing and playing in d.guids), None)
        before = [(d.key, d.connected, d.apo) for d in self.devices], self.playing_key
        for d in devs:
            rec = self.s["devices"].setdefault(d.key, {"label": d.label, "guids": [], "profiles": [], "active": None})
            new = [g for g in d.guids if g not in rec["guids"]]
            if new or rec["label"] != d.label:
                rec["guids"] += new
                rec["label"] = d.label
                changed_settings = True
        self.devices, old_key, self.playing_key = devs, self.playing_key, key
        if changed_settings:
            self.save()
            self.apply(auto=True)
        changed = before != ([(d.key, d.connected, d.apo) for d in devs], key)
        if changed and not quiet:
            self._tell("devices", playing_changed=old_key != key)
        return changed

    def device(self, key):
        return next((d for d in self.devices if d.key == key), None)

    def device_sort_key(self, key):
        """A device's place in the lists of devices (the Devices screen, Use on device): connected ones first, then A to
        Z by the name shown, your name for it or Windows' (numbers as numbers: .claude/notes/UI-RULES.md 22)."""
        d = self.device(key)
        name = " ".join(shown(self.record(key) or {"label": key}).casefold().split())
        return (not (d and d.connected), [float(t) if i % 2 else t for i, t in enumerate(re.split(r"(\d+)", name))])

    def record(self, key):
        return self.s["devices"].get(key)

    def listed(self):
        """The keys of the lists of devices (the Devices screen, Use on device and its Guide picture: one list for
        all, so a device is in each or in none): each device that Windows lists (not one that you removed), and each
        one that Windows does not list but that has profiles, in the order of device_sort_key."""
        keys = [d.key for d in self.devices]
        keys += [k for k, d in self.s["devices"].items() if k not in keys and d["profiles"]]
        return sorted(keys, key=self.device_sort_key)

    def remove_device(self, key):
        """A device off the lists (the Devices screen's Remove): its record goes (its profiles stay in Profiles and on
        other devices), with its section in APO's file; while Windows still lists it, it is hidden (hidden_devices)
        until it is connected again. Its EQ off to compare stops first. Returns what
        restore_device needs, or None (nothing done): no record, a connected device, or read-only settings.
        Windows' list is read again first: the last poll can be up to POLL_MS old, and a device connected since then
        must stay (the listeners are told if it changed, so each list shows it connected)."""
        self.refresh()
        rec, d = self.record(key), self.device(key)
        if not rec or self.read_only or (d and d.connected):
            return None
        self._clear_compare(key)
        before = {"key": key, "rec": copy.deepcopy(rec), "order": list(self.s["devices"]), "hidden": bool(d)}
        del self.s["devices"][key]
        if d:
            if key not in self.s["hidden_devices"]:
                self.s["hidden_devices"].append(key)
            self.devices = [x for x in self.devices if x.key != key]
        if self.playing_key == key:  # (Windows names only a connected device as the default; a stand-in can do more)
            self.playing_key = None
        self.save()
        self.apply(auto=True)  # (no EQ changed: with the settings set aside (hold), APO's file keeps the EQs)
        self._tell("devices")
        return before

    def restore_device(self, before):
        """Undo of remove_device (before: what it returned): the record as it was, in its place among the others,
        with its profiles in their order, the one on, the last one and your name (a profile deleted meanwhile stays
        out), and out of hidden_devices. Returns "" (done) or "back" (a record with that key is there again: the
        device was connected meanwhile and is a new device; nothing changes). Raises OSError (read-only)."""
        key = before["key"]
        if key in self.s["devices"]:
            return "back"
        self._require_writable()
        rec = copy.deepcopy(before["rec"])
        rec["profiles"] = [i for i in rec["profiles"] if i in self.s["profiles"]]
        if rec["active"] not in rec["profiles"]:
            rec["active"] = None
        if rec.get("last") not in rec["profiles"]:
            rec.pop("last", None)
        items = list(self.s["devices"].items())
        items.insert(self._place(before["order"], key, [k for k, _ in items]), (key, rec))
        self.s["devices"].clear()  # (the same dict, in the old sequence: APO's file lists the devices in it)
        self.s["devices"].update(items)
        if key in self.s["hidden_devices"]:
            self.s["hidden_devices"].remove(key)
        self.refresh(quiet=True)  # (Windows' list read again: a device that it lists is in self.devices again)
        self.save()
        self.apply(auto=True)
        self._tell("devices")
        return ""

    @staticmethod
    def _place(order, key, now):
        """Where Undo puts key back in now (the keys of the records at this time): order is the keys at its removal.
        After the nearest record before it that is there, and after each record that was not there at its removal
        (one put back by an earlier Undo: two removals, then their Undos in either sequence, give the first order);
        else before the nearest record after it; else last."""
        at = order.index(key)
        for k in reversed(order[:at]):
            if k in now:
                i = now.index(k) + 1
                while i < len(now) and now[i] not in order:
                    i += 1
                return i
        return next((now.index(k) for k in order[at + 1:] if k in now), len(now))

    def set_nickname(self, key, name):
        rec = self.record(key)
        if not rec:
            return
        name = (name or "").strip()[:60]
        if name and name != rec["label"]:
            rec["nickname"] = name
        else:
            rec.pop("nickname", None)
        self.save()
        self._tell("devices")

    def playing(self):
        return (self.playing_key, self.record(self.playing_key)) if self.playing_key else (None, None)

    # ---------------------------------------------------------------- profiles
    def profiles(self):
        return self.s["profiles"]

    def profile_name(self, pid):
        p = self.s["profiles"].get(pid)
        return p["name"] if p else None

    def _unique_name(self, name, but=None):
        taken = {p["name"].lower() for i, p in self.s["profiles"].items() if i != but}
        base, n = name, 2
        while name.lower() in taken:
            name, n = f"{base} ({n})", n + 1
        return name

    def import_profile(self, path, name=None):
        """Copy an EQ file into APO's profiles folder as a new profile. Returns its id. Raises eqfile.NotAnEqFile
        (said as it is) or OSError (couldn't read or write)."""
        if not self.apo.found:
            raise OSError("Equalizer APO isn't installed. Install it to import and save profiles.")
        self._require_writable()
        raw, info = eqfile.read_eq(path)
        name = self._unique_name((name or eqfile.name_from_file(path)).strip() or "EQ")
        file = _file_name(name, "")
        n = 2
        while os.path.exists(os.path.join(self.apo.profiles, file)):
            # (the number after the cut: safe_name("<name of 77 or more> 2", 80) would cut it off, so each try would
            # give the same file name and this would never end)
            file, n = _file_name(name, f" {n}"), n + 1
        os.makedirs(self.apo.profiles, exist_ok=True)
        textfile.write_atomic(os.path.join(self.apo.profiles, file), raw)
        pid = uuid.uuid4().hex[:10]
        self.s["profiles"][pid] = {"name": name, "file": file, "filters": info["filters"], "preamp": info["preamp"],
                                   "graphic": info["graphic"], "source": os.path.abspath(path),
                                   "added": time.strftime("%Y-%m-%d %H:%M")}
        self.save()
        self._tell("profiles")
        return pid

    def update_profile(self, pid, path, source=None):
        """A profile's EQ replaced by this file's (a result of Make an EQ, or its EQ by hand begun from it): its name,
        its file's name, the devices that have it and where it's switched on stay; Equalizer APO reads its file again,
        so they hear it at once. source: the profile's new "From" file (None: it stays). Returns what restore_profile
        needs to undo it. Raises eqfile.NotAnEqFile (said as it is) or OSError. Every read comes before the first
        write, so a refusal changes nothing; a save that fails puts the file and the record back first."""
        p = self.s["profiles"].get(pid)
        if not p:
            raise OSError("This profile no longer exists")
        self._require_writable()
        raw, info = eqfile.read_eq(path)
        file = os.path.join(self.apo.profiles, p["file"])
        try:
            with open(file, "rb") as fh:
                old = fh.read()
        except FileNotFoundError:  # (a profile whose file is gone: the update makes it again, Undo removes it)
            old = None
        before = {"raw": old, "written": raw, "rec": {k: p[k] for k in _UPDATED if k in p}}
        kept = dict(p)
        os.makedirs(self.apo.profiles, exist_ok=True)
        textfile.write_atomic(file, raw)
        p.update(filters=info["filters"], preamp=info["preamp"], graphic=info["graphic"],
                 changed=time.strftime("%Y-%m-%d %H:%M"))
        if source:
            p["source"] = source
        self._save_or_put_back(p, kept, file, old)
        self.apply()
        self._tell("profiles")
        return before

    def restore_profile(self, pid, before):
        """Undo of update_profile: the profile's file (byte for byte) and its record as they were (before: what
        update_profile returned). Returns "" (done), "deleted" (the profile is gone) or "changed" (its file isn't what
        the update wrote: left as it is, so that other change isn't lost). Raises OSError."""
        p = self.s["profiles"].get(pid)
        if not p:
            return "deleted"
        self._require_writable()
        file = os.path.join(self.apo.profiles, p["file"])
        try:
            with open(file, "rb") as fh:
                now = fh.read()
        except FileNotFoundError:
            now = None
        if now != before["written"]:
            return "changed"
        kept = dict(p)
        if before["raw"] is None:
            os.remove(file)
        else:
            textfile.write_atomic(file, before["raw"])
        for k in _UPDATED:
            if k in before["rec"]:
                p[k] = before["rec"][k]
            else:
                p.pop(k, None)
        self._save_or_put_back(p, kept, file, now)
        self.apply()
        self._tell("profiles")
        return ""

    def _save_or_put_back(self, p, kept, file, raw):
        """The settings saved after a profile's file was written (update_profile, restore_profile); when the save
        fails, the profile's record (kept) and its file (raw: its bytes before, None: it had none) as they were, then
        the error raised: else its devices would play the new file while the settings on the disk and the page (no
        Undo) said the old one."""
        try:
            self.save()
        except OSError:
            p.clear()
            p.update(kept)
            try:
                if raw is None:
                    os.remove(file)
                else:
                    textfile.write_atomic(file, raw)
            except OSError:
                pass
            raise

    def rename_profile(self, pid, name):
        """A profile's new name, and its file in APO's profiles folder named after it (the user, 2026-12-01: the file
        kept its first name, so the folder and Equalizer APO's own editor showed another name than the app). The file
        is first copied under the new name, then APO's lines are written, then the old file goes: APO never reads a
        line that names a file that is not there. A file that can't be copied keeps its name; the profile is renamed
        all the same. The file it was made from (its "From") is renamed too, where it is: _rename_source."""
        name = (name or "").strip()[:80]
        p = self.s["profiles"].get(pid)
        if not p or not name:
            return False
        p["name"] = self._unique_name(name, but=pid)
        old = os.path.join(self.apo.profiles, p["file"])
        file, n = _file_name(p["name"], ""), 2
        while file.lower() != p["file"].lower() and os.path.exists(os.path.join(self.apo.profiles, file)):
            file, n = _file_name(p["name"], f" {n}"), n + 1  # (another profile's file, or a file put there by hand)
        gone = None
        if file != p["file"] and os.path.isfile(old) and not self.read_only:
            try:
                if file.lower() == p["file"].lower():  # (only capitals differ: the same file to Windows)
                    os.rename(old, os.path.join(self.apo.profiles, file))
                else:
                    with open(old, "rb") as fh:
                        textfile.write_atomic(os.path.join(self.apo.profiles, file), fh.read())
                    gone = old
                p["file"] = file
            except OSError:
                gone = None
        self._rename_source(p)
        self.save()
        self.apply()
        if gone:
            try:
                os.remove(gone)
            except OSError:
                pass
        self._tell("profiles")
        return True

    def _rename_source(self, p):
        """The file a profile was made from, named after the profile in its own folder, with its own ending (the
        user, 2026-12-01: the EQ file itself, not only the app's copy), and the other profiles made from it told.
        Never over another file (a number after the name then). Left as it is: a file that is gone (a profile from
        Use on device was made from a file of a moment), a file in Equalizer APO's config folder (config.txt can
        name it), one that Windows won't rename."""
        src = p.get("source") or ""
        if self.read_only or not isinstance(src, str) or not os.path.isfile(src):
            return
        try:  # (only an EQ file: a settings file from a backup could name any file of the user's)
            eqfile.read_eq(src)
        except (OSError, ValueError):
            return
        inside = os.path.normcase(os.path.abspath(self.apo.config)) + os.sep
        if os.path.normcase(os.path.abspath(src)).startswith(inside):
            return
        folder, ext = os.path.dirname(src), os.path.splitext(src)[1]
        want = textfile.safe_name(p["name"], "EQ", 80, keep_ext=False)
        new, n = os.path.join(folder, want + ext), 2
        while os.path.normcase(new) != os.path.normcase(src) and os.path.exists(new):
            new, n = os.path.join(folder, f"{want} ({n}){ext}"), n + 1
        if new == src:
            return
        try:
            os.rename(src, new)
        except OSError:
            return
        for other in self.s["profiles"].values():
            if os.path.normcase(other.get("source") or "") == os.path.normcase(src):
                other["source"] = new

    def remove_profile(self, pid):
        p = self.s["profiles"].pop(pid, None)
        if not p:
            return
        for key, d in self.s["devices"].items():
            if pid in d["profiles"]:
                d["profiles"].remove(pid)
            if d["active"] == pid:
                d["active"] = None
                d.pop("last", None)  # (the EQ it had on last is this one: "off" is not matched to an older one)
                self._clear_compare(key)
            if d.get("last") == pid:
                d.pop("last")
        self.save()
        self.apply()
        try:
            os.remove(os.path.join(self.apo.profiles, p["file"]))
        except OSError:
            pass
        self._tell("profiles")

    def profile_missing(self, pid):
        p = self.s["profiles"].get(pid)
        return bool(p) and not os.path.isfile(os.path.join(self.apo.profiles, p["file"]))

    def has_profile_like(self, path):
        """Is there a profile of this file already: made from it, or with the same contents (brought over from EQ
        Switcher, or imported from a copy)?"""
        try:
            with open(path, "rb") as fh:
                raw = fh.read()
        except OSError:
            return False
        for p in self.s["profiles"].values():
            if os.path.normcase(p.get("source", "")) == os.path.normcase(os.path.abspath(path)):
                return True
            try:
                with open(os.path.join(self.apo.profiles, p["file"]), "rb") as fh:
                    if fh.read() == raw:
                        return True
            except OSError:
                pass
        return False

    def used_by(self, pid):
        return [shown(d) for d in self.s["devices"].values() if pid in d["profiles"]]

    def on_for(self, pid):
        """The keys of the devices that have this profile switched on (not only in their list: used_by gives both), in
        the order of the lists of devices (device_sort_key)."""
        return sorted((k for k, d in self.s["devices"].items() if d["active"] == pid), key=self.device_sort_key)

    # ---------------------------------------------------------------- a device's profiles
    def add_to_device(self, key, pid, switch_on=True, at=None, last=False):
        """A profile on a device's list: at its end, switched on when switch_on (or when it's the device's only one and
        none is on); at=n (Undo after taking it off): back in its place n, on only if it was (switch_on), and the EQ the
        device had last again if it was (last: the on/off hotkey's way back), so the device is exactly as it was."""
        d = self.record(key)
        if not d or pid not in self.s["profiles"]:
            return
        if pid not in d["profiles"]:
            if at is None:
                d["profiles"].append(pid)
            else:
                d["profiles"].insert(min(max(0, at), len(d["profiles"])), pid)
        if switch_on or at is None and d["active"] is None and len(d["profiles"]) == 1:
            d["active"] = pid
        if last:
            d["last"] = pid
        self.save()
        self.apply()
        self._tell("active", key=key)

    def remove_from_device(self, key, pid):
        d = self.record(key)
        if not d or pid not in d["profiles"]:
            return
        d["profiles"].remove(pid)
        if d["active"] == pid:
            d["active"] = None
            d.pop("last", None)  # (as in remove_profile)
            self._clear_compare(key)
        if d.get("last") == pid:
            d.pop("last")
        self.save()
        self.apply()
        self._tell("active", key=key)

    def set_active(self, key, pid):
        d = self.record(key)
        ended = self._clear_compare(key)
        if not d or (pid is not None and pid not in d["profiles"]) or d["active"] == pid:
            if ended:
                self.apply()
                self._tell("active", key=key)
            return ended
        if pid is None and d["active"] is not None:
            d["last"] = d["active"]
        d["active"] = pid
        self.save()
        self.apply()
        self._tell("active", key=key)
        return True

    def cycle(self, key=None):
        """The next of a device's choices (its profiles, then off), for the hotkey. The playing device when key is
        None. Returns (key, the profile id now or None) or None when there's nothing to switch between."""
        key = key or self.playing_key
        d = self.record(key)
        if not d or not d["profiles"]:
            return None
        order = d["profiles"] + [None]
        nxt = order[(order.index(d["active"]) + 1) % len(order)]
        self.set_active(key, nxt)
        return key, nxt

    # ---------------------------------------------------------------- off for now, to compare (the on/off hotkey)
    def compare_path(self):
        return os.path.join(self.apo.profiles, COMPARE_FILE)

    def eq_file(self, key):
        d = self.record(key)
        p = self.s["profiles"].get(d["active"]) if d else None
        return os.path.join(self.apo.profiles, p["file"]) if p else None

    def eq_name(self, key):
        d = self.record(key)
        return self.profile_name(d["active"]) if d else None

    def compare_toggle(self, key=None):
        """The on/off hotkey (and the tray's "EQ off for now"): the device's EQ (the playing one's when key is None)
        off for now, to compare, then back on. ("off", self.compare) or ("on", the EQ's name); with no EQ on, its last
        one (or its first profile) switched on instead, ("on", name); None with nothing to switch. Raises OSError when
        APO's files can't be written."""
        key = key or self.playing_key
        d = self.record(key)
        if not d:
            return None
        if self.compare and self.compare["key"] == key:
            self.compare = None
            self.apply()
            self._tell("active", key=key)
            return "on", self.eq_name(key)
        path = self.eq_file(key)
        if path is None:
            pid = d.get("last") if d.get("last") in d["profiles"] else (d["profiles"][0] if d["profiles"] else None)
            if pid is None:
                return None
            self.set_active(key, pid)
            return "on", self.profile_name(pid)
        self._require_writable()
        matched = bool(self.s.get("onoff_matched", True))
        c = {"key": key, "matched": matched, "db": None, "louder": False, "complete": True}
        if matched:
            try:
                text = textfile.read(path)
            except OSError:
                text = ""
            lv = level.level(text)
            db = lv["db"] + self.profile_cut(key)  # (the EQ as it plays: turned down to the device's quietest profile)
            c.update(db=round(min(0.0, db), 1), louder=db > 0.05, complete=lv["complete"])
            os.makedirs(self.apo.profiles, exist_ok=True)
            textfile.write_atomic(self.compare_path(), f"Preamp: {c['db']:.1f} dB\n")  # (written with Windows' line end)
        self.compare = c
        self.apply()
        self._tell("active", key=key)
        return "off", c

    def compare_end(self):
        """Off for now ended (the app quits): the device's EQ back in APO's file."""
        if self.compare:
            key, self.compare = self.compare["key"], None
            self.apply()
            self._tell("active", key=key)

    def _clear_compare(self, key):
        """Off for now ended for this device, quietly (another choice for it): True when it was."""
        if self.compare and self.compare["key"] == key:
            self.compare = None
            return True
        return False

    # ---------------------------------------------------------------- a device's profiles at the same loudness
    def _level_of(self, file):
        """level.level of a profile's file, or None (no file). Measured again only when the file changed: APO's file
        is written at every change of any device."""
        path = os.path.join(self.apo.profiles, file)
        try:
            st = os.stat(path)
            stamp = (st.st_mtime_ns, st.st_size)
            got = self._levels.get(path)
            if not got or got[0] != stamp:
                got = self._levels[path] = (stamp, level.level(textfile.read(path)))
        except OSError:
            return None
        return got[1]

    def profile_cut(self, key, as_on=None):
        """How much the device's profile is turned down (dB, 0 or less) to play as loud as the quietest of the
        device's profiles (profiles_matched). 0: the setting off, one profile only, no profile on. as_on: for this
        one of its profiles, as if it were on."""
        d = self.record(key)
        if not self.s.get("profiles_matched") or not d:
            return 0.0
        dbs = {}
        for pid in d["profiles"]:
            lv = self._level_of(self.s["profiles"][pid]["file"])
            if lv:
                dbs[pid] = lv["db"]
        on = as_on if as_on is not None else d["active"]
        if on not in dbs or len(dbs) < 2:
            return 0.0
        return round(min(0.0, min(dbs.values()) - dbs[on]), 1)

    def set_profiles_matched(self, on):
        self.set("profiles_matched", bool(on))
        self.apply()

    def off_level(self, key):
        """A device that is off, with onoff_matched: how "off" plays, {"db": the pre-amp (0 or less), "louder": the
        EQ is louder than none (no pre-amp: "off" is never turned up), "complete", "name"} for the EQ it had on
        last, as that EQ plays. None: plainly off (the setting off, an EQ on, no last EQ among its profiles)."""
        d = self.record(key)
        if not d or d["active"] is not None or not self.s.get("onoff_matched", True) \
                or d.get("last") not in d["profiles"]:
            return None
        lv = self._level_of(self.s["profiles"][d["last"]]["file"])
        if not lv:
            return None
        db = lv["db"] + self.profile_cut(key, d["last"])
        return {"db": round(min(0.0, db), 1), "louder": db > 0.05, "complete": lv["complete"],
                "name": self.profile_name(d["last"])}

    def set_onoff_matched(self, on):
        self.set("onoff_matched", bool(on))
        self.apply()

    # ---------------------------------------------------------------- APO's file
    def sections(self):
        """[(Windows' name, ids, the file to play or None, the pre-amp before it in dB)] for each device."""
        out = []
        for key, d in self.s["devices"].items():
            p = self.s["profiles"].get(d["active"])
            file = p["file"] if p else None
            off = None if file else self.off_level(key)
            cut = self.profile_cut(key) if file else off["db"] if off else 0.0
            if self.compare and self.compare["key"] == key:
                file, cut = (COMPARE_FILE if self.compare["matched"] else None), 0.0
            out.append((d["label"], d["guids"], file, cut))
        return out

    def apply(self, auto=False):
        """Write APO's per-device file when APO is there (it changes nothing until config.txt includes it). Not by
        itself (auto: devices seen) after the settings were set aside (hold), until you change something."""
        if not self.apo.found or self.read_only or (auto and self.hold):
            return False
        self.hold = False
        try:
            return self.apo.write_switcher(self.sections())
        except OSError as e:
            print(f"Couldn't write {self.apo.own}\\switcher.txt: {e}")
            self._tell("apo", error=str(e))
            return False

    def _require_writable(self):
        """Read-only (the settings file held by another program): nothing of APO's is changed either (set-up and
        imports too)."""
        if self.read_only:
            raise OSError(self.problem or "Couldn't read settings")

    def add_to_apo(self, turn_off=True):
        self._require_writable()
        off = self.apo.install_line(turn_off)
        self.apply()
        self._tell("apo")
        return off

    def remove_from_apo(self):
        self._require_writable()
        self.apo.remove_line()
        self._tell("apo")

    # ---------------------------------------------------------------- from EQ Switcher
    def has_profiles_from(self, old_settings):
        """Whether a profile here came over from EQ Switcher (bring_over keeps its id there): not any profile, which
        can be an imported file."""
        old = textfile.read_json(old_settings, None)
        ids = old.get("profiles") if isinstance(old, dict) else None
        return isinstance(ids, dict) and any(i in self.s["profiles"] for i in ids)

    def bring_over(self, old_settings, old_profiles):
        """EQ Switcher's profiles (their files copied from old_profiles) and devices' choices, when this app has none
        yet (its first start). Returns how many profiles came over (0: nothing to bring, or already done)."""
        old = textfile.read_json(old_settings, None)
        if not isinstance(old, dict) or self.s["profiles"] or not isinstance(old.get("profiles"), dict):
            return 0
        os.makedirs(self.apo.profiles, exist_ok=True)
        for pid, p in old["profiles"].items():
            if not (isinstance(p, dict) and plain_profile_file(p.get("file")) and isinstance(p.get("name"), str)):
                continue
            src = os.path.join(old_profiles, p["file"])
            if not os.path.isfile(src):
                continue
            with open(src, "rb") as fh:
                textfile.write_atomic(os.path.join(self.apo.profiles, p["file"]), fh.read())
            # (without the file it was made from: renaming would rename it; the user, 2026-12-18)
            self.s["profiles"][pid] = _checked_profile({k: v for k, v in p.items() if k != "source"})
        devices = old.get("devices") if isinstance(old.get("devices"), dict) else {}
        for key, d in devices.items():
            if not isinstance(d, dict):
                continue
            rec = self.s["devices"].setdefault(key, {"label": str(d.get("label") or key), "guids": [], "profiles": [],
                                                     "active": None})
            guids, ids = d.get("guids"), d.get("profiles")
            rec["guids"] += [g for g in (guids if isinstance(guids, list) else []) if device_id_ok(g)
                             and g not in rec["guids"]]
            rec["profiles"] = [i for i in (ids if isinstance(ids, list) else []) if isinstance(i, str)
                               and i in self.s["profiles"]]
            rec["active"] = d.get("active") if d.get("active") in rec["profiles"] else None
        for k in ("notify", "hotkey"):
            if isinstance(old.get(k), type(DEFAULTS[k])):
                self.s[k] = old[k]
        self.save()
        self.apply()
        self._tell("profiles")
        return len(self.s["profiles"])


def make(settings_path, config=None, install=None):
    """The Switcher for this PC (or for the APO folder given: tests)."""
    import paths
    if config is None:
        install, config = paths.apo_folders()
    return Switcher(settings_path, Apo(config, install))
