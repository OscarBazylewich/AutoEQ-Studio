"""Set up's two lines that tell what it does (ui\\setup_dialog.py; the wording audit, 2026-11-30): "The enabled EQ
file becomes the active EQ for …" only for a playing device with no profile (with profiles there, Set up leaves its EQ
as it is), and "AutoEQ Studio has your EQ Switcher profiles and selections" only when a profile came over from EQ
Switcher (any profile, an imported one too, gave that line). On the ui folder's window before Set up
(tests\\ui\\conftest.py's devices_window); the dialogs are made, never shown."""
import json
import os

from helpers import qt

KEY = "Headset|EarPods"


def _lines(w):
    """The words of a Set up dialog made now (not shown), then the dialog gone."""
    from PySide6.QtWidgets import QLabel
    from ui.setup_dialog import SetUpDialog
    dlg = SetUpDialog(w.sw, w.win)
    words = [lab.text() for lab in dlg.findChildren(QLabel)]
    qt.close(dlg)
    return words


def _profile(w, name):
    path = os.path.join(w.top, name + ".txt")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("Preamp: -3 dB\nFilter 1: ON PK Fc 1000 Hz Gain 3 dB Q 1\n")
    return w.sw.import_profile(path, name)


def test_the_active_eq_line_only_for_a_device_with_no_profile(devices_window, check, monkeypatch):
    from ui import winsys
    w = devices_window
    monkeypatch.setattr(winsys, "eq_switcher_autostart", lambda: False)
    monkeypatch.setattr(winsys, "eq_switcher_running", lambda: False)
    line = "The enabled EQ file becomes the active EQ for"
    none = any(line in t for t in _lines(w))
    pid = _profile(w, "Mine")
    w.sw.add_to_device(KEY, pid)
    try:
        some = any(line in t for t in _lines(w))
    finally:
        w.sw.remove_from_device(KEY, pid)
    check("set up: the line that the enabled EQ file becomes the playing device's EQ shows for a device with no "
          "profile, and not for one that has profiles (Set up leaves its EQ as it is)", none and not some,
          (none, some))


def test_the_eq_switcher_line_only_when_its_profiles_came_over(devices_window, check, monkeypatch):
    import paths
    from ui import winsys
    w = devices_window
    monkeypatch.setattr(winsys, "eq_switcher_autostart", lambda: False)
    monkeypatch.setattr(winsys, "eq_switcher_running", lambda: False)
    pid = _profile(w, "Imported")
    old = os.path.join(w.top, "eq-switcher-settings.json")
    monkeypatch.setattr(paths, "EQ_SWITCHER_SETTINGS", old)
    config = os.path.join(w.conf, "config.txt")
    with open(config, encoding="utf-8") as fh:
        was = fh.read()
    has, has_not = "AutoEQ Studio has your EQ Switcher profiles", "does not have the EQ Switcher profiles"
    try:
        with open(config, "w", encoding="utf-8") as fh:
            fh.write("Include: EQ Switcher\\switcher.txt\n" + was)
        seen = []
        for ids in (None, {"another-id": {"name": "Old", "file": "Old.txt"}}, {pid: {"name": "Imported", "file": "i.txt"}}):
            if ids is not None:
                with open(old, "w", encoding="utf-8") as fh:
                    json.dump({"profiles": ids}, fh)
            words = " ".join(_lines(w))
            seen.append((has in words, has_not in words))
    finally:
        with open(config, "w", encoding="utf-8") as fh:
            fh.write(was)
    check("set up: with a profile that did not come from EQ Switcher (no settings of EQ Switcher found, or none of "
          "its profiles here), the line says that AutoEQ Studio does not have the EQ Switcher profiles; with one of "
          "them here, that it has them", seen == [(False, True), (False, True), (True, False)], seen)
