"""Use on device › Update a profile on Make an EQ (ui\\eq_page_result.py over switcher\\core.py, 2026-11-10): any
result (here a calculated one) goes into a profile that you have, with no question first. The menu keeps its device
rows first (the connected ones; the others in the submenu Other devices), then the submenu Update a profile: the
profiles that are on for a device first, in the device rows' sequence (the device in the keys' column), a separator,
then the other profiles, A to Z (since 2026-12-04; before, each profile that was on had a row Update “…” in the menu
itself). An EQ begun from a profile keeps its own row Update “…” at the top of the menu, and is first in Update a
profile. The profile keeps its name, its file's name, its id and its devices; the message names only the devices
where it is on and offers Undo, which puts the old file back byte for byte (or says why it can't). Also: a graphic profile as the target, the profile an EQ by hand came from when it can't
show all of it (off), a device that plays an EQ for 5 minutes or has its EQ off to compare (kept, and said apart, as
a device not connected and one without Equalizer APO), read-only settings (refused, Undo too), long names (cut, so the
menu stays narrow), "&" in a device's name, the file's bytes (CRLF, not CR CR LF). One page for the
file (the eq_screen fixture: a stand-in APO folder and one stand-in device, Headset (EarPods); a second one,
Speakers (Realtek), stood in where a test needs two)."""
import os

import pytest

import textfile
from helpers import eqpage
from switcher import devices as D

HEADSET = D.Endpoint("{5}", "Headset", "EarPods", D.ACTIVE, True)
SPEAKERS = D.Endpoint("{6}", "Speakers", "Realtek", D.ACTIVE, True)
KEY, KEY2 = eqpage.DEVICE, "Speakers|Realtek"
EQ = "Preamp: -3 dB\r\nFilter 1: ON PK Fc 1000 Hz Gain 3 dB Q 1\r\n# a note\r\n"


def _write(path, text):
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(text)
    return path


def _bytes(path):
    with open(path, "rb") as fh:
        return fh.read()


def _rows(menu):
    """The words of a menu's rows (not its separators)."""
    return [a.text() for a in menu.actions() if not a.isSeparator()]


def _row(menu, start):
    return next(a for a in menu.actions() if not a.isSeparator() and a.text().startswith(start))


def _sub(page, title):
    """The submenu of Use on device with this title."""
    return next((a.menu() for a in page.use_menu.actions() if a.menu() is not None and a.text() == title), None)


def _update(page, name):
    """The row of this profile in Use on device › Update a profile (the name, then a tab and where it is on)."""
    return _row(_sub(page, "Update a profile"), name + "\t")


def _profiles(sw, tmp, *specs, text=EQ):
    """Every profile removed, then these made: (name, {device key: "on" or "list"}). Returns {name: id}."""
    for pid in list(sw.profiles()):
        sw.remove_profile(pid)
    ids = {}
    for name, _ in specs:
        ids[name] = sw.import_profile(_write(os.path.join(tmp, textfile.safe_name(name, "EQ", 80) + ".txt"), text), name)
    for want in ("on", "list"):  # (on first: a device's only profile is switched on whatever was asked)
        for name, where in specs:
            for key, how in where.items():
                if how == want:
                    sw.add_to_device(key, ids[name], switch_on=how == "on")
    return ids


def _two_devices(sw, monkeypatch, *more):
    """Speakers (Realtek) connected too, or these endpoints with Headset (put back by _apart)."""
    monkeypatch.setattr(sw, "_endpoints", lambda: [HEADSET, *(more or [SPEAKERS])])
    sw.refresh(quiet=True)


def _apart(sw, monkeypatch):
    """Only the stand-in device again: the others' records go too (else they stay as devices not connected)."""
    monkeypatch.undo()
    sw.refresh(quiet=True)
    for key in [k for k in sw.s["devices"] if k != KEY]:
        del sw.s["devices"][key]


def _file(sw, pid):
    return os.path.join(sw.apo.profiles, sw.profiles()[pid]["file"])


@pytest.fixture(scope="module")
def result(eq_screen):
    """A calculated result on the card (Best fit, quick)."""
    eq_screen.page.choose_app("apo")
    return eqpage.quick_run(eq_screen)


def test_no_profiles_no_update_rows(eq_screen, result, tmp_path, check):
    page, sw = eq_screen.page, eq_screen.sw
    _profiles(sw, str(tmp_path))
    page._fill_use_menu()
    rows = _rows(page.use_menu)
    check("update a profile: with no profiles the menu has no Update rows and no empty submenu",
          rows and rows[0].startswith("Headset (EarPods)") and not any(r.startswith("Update") for r in rows)
          and _sub(page, "Update a profile") is None and _sub(page, "Use for 5 minutes on") is not None, rows)


def test_menu_has_the_update_rows(eq_screen, result, tmp_path, check):
    from ui.window_parts import profile_line
    page, sw = eq_screen.page, eq_screen.sw
    ids = _profiles(sw, str(tmp_path), ("Daily", {KEY: "on"}), ("Beta", {KEY: "list"}), ("alpha & co", {}))
    page._fill_use_menu()
    rows = _rows(page.use_menu)
    check("update a profile: the menu keeps the device rows first (one click), then Update a profile, then Use for 5 "
          "minutes on; it has no row Update “…” for the profile that is on",
          rows == ["Headset (EarPods)\tactive", "Update a profile", "Use for 5 minutes on"], rows)
    sub = _sub(page, "Update a profile")
    check("update a profile: the submenu lists the profile that is on first, then a separator, then the others A to "
          "Z, each with the devices where it is on, or “off”; a name with & shows as it is",
          sub is not None and _rows(sub) == ["Daily\tactive on Headset (EarPods)", "alpha && co\toff", "Beta\toff"]
          and [a.isSeparator() for a in sub.actions()] == [False, True, False, False]
          and all(a.isEnabled() for a in sub.actions()), sub and _rows(sub))
    daily, beta = _update(page, "Daily"), _row(sub, "Beta")
    check("update a profile: each update row's tooltip says which devices use the EQ immediately and the profile's EQ "
          "at this time (no “it” or “its” that can be the EQ or the device)",
          daily.toolTip() == "Updates this profile with this EQ. Headset (EarPods) uses the new EQ immediately. Current: "
                             f"{profile_line(sw.profiles()[ids['Daily']], preamp_last=True)}."
          and "Not active on any device" in beta.toolTip(), (daily.toolTip(), beta.toolTip()))
    from PySide6.QtGui import QAccessible
    face = QAccessible.queryAccessibleInterface(sub)
    names = [face.child(k).text(QAccessible.Name) for k in range(face.childCount())] if face else []
    check("update a profile: a screen reader reads an update row's profile name and where it is on",
          any(n.startswith("Daily") and "active on Headset (EarPods)" in n for n in names), names)


def test_one_row_for_a_profile_on_for_two_devices(eq_screen, result, tmp_path, check, monkeypatch):
    page, sw, said = eq_screen.page, eq_screen.sw, eq_screen.said
    _two_devices(sw, monkeypatch)
    try:
        ids = _profiles(sw, str(tmp_path), ("Daily", {KEY: "on", KEY2: "on"}))
        page._fill_use_menu()
        flats = [r for r in _rows(page.use_menu) if r.startswith("Update “")]
        ups = _rows(_sub(page, "Update a profile"))
        tip = _update(page, "Daily").toolTip()
        _update(page, "Daily").trigger()
        message = said[-1]
        eq_screen.undo()
    finally:
        _apart(sw, monkeypatch)
    # (since 2026-11-12 the row gives the first device and the count, the message up to 3 names: first_names)
    check("update a profile: a profile that is on for two devices has one row in Update a profile, “active on … and 1 "
          "more device”, and none in the menu itself; its tooltip and the message name the two devices",
          flats == [] and ups == ["Daily\tactive on Headset (EarPods) and 1 more device"]
          and "Headset (EarPods) and Speakers (Realtek) use the new EQ immediately" in tip
          and "Headset (EarPods) and Speakers (Realtek) use the new EQ immediately" in message
          and sw.record(KEY)["active"] == ids["Daily"], (flats, ups, tip, message))


def test_a_calculated_result_updates_a_profile(eq_screen, result, tmp_path, check, dialogs, monkeypatch):
    page, sw, said = eq_screen.page, eq_screen.sw, eq_screen.said
    _two_devices(sw, monkeypatch)
    try:
        ids = _profiles(sw, str(tmp_path), ("Daily", {KEY: "on", KEY2: "list"}), ("Night", {KEY2: "on"}))
        pid = ids["Daily"]
        p = sw.profiles()[pid]
        name_before, file_before = p["name"], p["file"]
        rec_before = dict(p)
        old = _bytes(_file(sw, pid))
        lists = {k: (list(sw.record(k)["profiles"]), sw.record(k)["active"]) for k in (KEY, KEY2)}
        dialogs.reset()
        page._fill_use_menu()
        _update(page, "Daily").trigger()
        text = page._apo_text("Update the profile")
        now = _bytes(_file(sw, pid))
        p = sw.profiles()[pid]
        with open(os.path.join(sw.apo.own, "switcher.txt"), encoding="utf-8") as fh:
            sw_text = fh.read()
        message, offered = said[-1], eq_screen.undo_offered()
        result_name = (page.name_edit.text().strip() or page.auto_name())[:80]
        source = os.path.basename(p["source"])
        after = {k: (list(sw.record(k)["profiles"]), sw.record(k)["active"]) for k in (KEY, KEY2)}
        check("update a profile: a calculated result goes into the profile's own file with no question, byte for byte "
              "(its CRLF line ends, not CR CR LF); its name, its file's name, its id, its devices' lists and what is "
              "on stay; APO's file still includes it",
              text and now == text.encode("utf-8") and b"\r\r\n" not in now and b"Filter 1:" in now
              and (p["name"], p["file"]) == (name_before, file_before) and pid in sw.profiles()
              and after == lists and "profiles\\Daily.txt" in sw_text and not dialogs.asked,
              (now[:200], after, lists, dialogs.asked))
        check("update a profile: the message names only the devices where the profile is on (not one that has it only "
              "in its list) and offers Undo",
              "Headset (EarPods) uses the new EQ immediately" in message and "Speakers" not in message and offered,
              message)
        check("update a profile: the profile's From becomes the result's name",
              source == textfile.safe_name(result_name, "EQ", 80, keep_ext=False) + ".txt", (source, result_name))
        eq_screen.undo()
        check("update a profile: Undo puts the profile's file back byte for byte, with its old counts and From, and "
              "says so",
              _bytes(_file(sw, pid)) == old and sw.profiles()[pid] == rec_before
              and said[-1] == "Restored previous EQ for “Daily”", (sw.profiles()[pid], rec_before, said[-1]))
    finally:
        _apart(sw, monkeypatch)


def test_update_from_the_submenu_of_a_profile_that_is_not_on(eq_screen, result, tmp_path, check):
    page, sw, said = eq_screen.page, eq_screen.sw, eq_screen.said
    ids = _profiles(sw, str(tmp_path), ("Daily", {KEY: "on"}), ("Beta", {KEY: "list"}))
    old = _bytes(_file(sw, ids["Beta"]))
    active = {k: d["active"] for k, d in sw.s["devices"].items()}
    page._fill_use_menu()
    _row(_sub(page, "Update a profile"), "Beta\t").trigger()
    check("update a profile: Update a profile › a profile that is on for no device updates it; the message says no "
          "device has it on; no device changes",
          _bytes(_file(sw, ids["Beta"])) != old and "Not active on any device." in said[-1]
          and {k: d["active"] for k, d in sw.s["devices"].items()} == active, (said[-1], active))


def test_undo_after_delete_or_change(eq_screen, result, tmp_path, check):
    page, sw, said = eq_screen.page, eq_screen.sw, eq_screen.said
    ids = _profiles(sw, str(tmp_path), ("Daily", {KEY: "on"}))
    page._fill_use_menu()
    _update(page, "Daily").trigger()
    gone = ids["Daily"]
    sw.remove_profile(gone)
    eq_screen.undo()
    deleted = said[-1]
    still_gone = gone not in sw.profiles() and not any(d["active"] == gone for d in sw.s["devices"].values())
    ids = _profiles(sw, str(tmp_path), ("Daily", {KEY: "on"}))
    page._fill_use_menu()
    _update(page, "Daily").trigger()
    with open(_file(sw, ids["Daily"]), "ab") as fh:  # (another program changes the file after the update)
        fh.write(b"Filter 9: ON PK Fc 200 Hz Gain 1 dB Q 1\r\n")
    changed_bytes = _bytes(_file(sw, ids["Daily"]))
    eq_screen.undo()
    changed = said[-1]
    check("update a profile: Undo after the profile was deleted, or after its file changed, says it is not possible "
          "and changes nothing",
          "Can't undo: “Daily” was deleted from Profiles" in deleted and still_gone
          and "Can't undo: “Daily” was modified externally after the update" in changed
          and _bytes(_file(sw, ids["Daily"])) == changed_bytes, (deleted, changed))


def test_a_graphic_profile_can_be_the_target(eq_screen, result, tmp_path, check):
    page, sw, said = eq_screen.page, eq_screen.sw, eq_screen.said
    ids = _profiles(sw, str(tmp_path), ("Wavelet", {KEY: "on"}), text="GraphicEQ: 20 0; 1000 2; 20000 0\r\n")
    old = _bytes(_file(sw, ids["Wavelet"]))
    page._fill_use_menu()
    row = _update(page, "Wavelet")
    on, tip = row.isEnabled(), row.toolTip()
    row.trigger()
    updated = _bytes(_file(sw, ids["Wavelet"])) != old
    eq_screen.undo()
    check("update a profile: a different profile that is a graphic EQ can be updated (its row is on, its tooltip shows "
          "“GraphicEQ”); Undo puts the graphic EQ back",
          on and "GraphicEQ" in tip and updated and _bytes(_file(sw, ids["Wavelet"])) == old
          and sw.profiles()[ids["Wavelet"]]["graphic"], (tip, said[-2:]))


def test_update_refused_when_settings_are_read_only(eq_screen, result, tmp_path, check, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    page, sw, said = eq_screen.page, eq_screen.sw, eq_screen.said
    ids = _profiles(sw, str(tmp_path), ("Daily", {KEY: "on"}))
    old, n = _bytes(_file(sw, ids["Daily"])), len(said)
    page._fill_use_menu()
    boxes = []
    monkeypatch.setattr(QMessageBox, "warning", staticmethod(lambda parent, title, text, *a, **k: boxes.append((title, text))))
    monkeypatch.setattr(sw, "read_only", True)
    _update(page, "Daily").trigger()
    monkeypatch.undo()
    check("update a profile: with the settings read-only the update is refused in a box titled Update the profile and "
          "the file stays",
          len(boxes) == 1 and boxes[0][0] == "Update the profile" and "settings" in boxes[0][1]
          and _bytes(_file(sw, ids["Daily"])) == old and len(said) == n, (boxes, said[n:]))


def test_a_device_trying_an_eq_keeps_it(eq_screen, result, tmp_path, check):
    page, sw, said = eq_screen.page, eq_screen.sw, eq_screen.said
    _profiles(sw, str(tmp_path), ("Daily", {KEY: "on"}))
    try:
        page.start_trial(KEY)
        page._fill_use_menu()
        _update(page, "Daily").trigger()
        with open(os.path.join(sw.apo.own, "switcher.txt"), encoding="utf-8") as fh:
            sw_text = fh.read()
        trial = sw.trial and sw.trial["key"]
    finally:
        sw.end_trial()
    check("update a profile: updating the profile of a device that plays an EQ for 5 minutes leaves the 5 minutes "
          "running (APO's file still has _trying.txt); the message says that device uses the new EQ after that, not "
          "immediately",
          trial == KEY and "_trying.txt" in sw_text
          and "Headset (EarPods) has a 5-minute preview active. Unless you click Keep it, Headset (EarPods) uses the "
          "new EQ afterward." in said[-1] and "immediately" not in said[-1], (trial, said[-1]))


def test_a_device_with_its_eq_off_to_compare_keeps_it(eq_screen, result, tmp_path, check):
    page, sw, said = eq_screen.page, eq_screen.sw, eq_screen.said
    _profiles(sw, str(tmp_path), ("Daily", {KEY: "on"}))
    try:
        off = sw.compare_toggle(KEY)
        page._fill_use_menu()
        _update(page, "Daily").trigger()
        compare = sw.compare and sw.compare["key"]
    finally:
        sw.compare_end()
    check("update a profile: updating the profile of a device with its EQ off to compare leaves it off; the message "
          "says that device uses the new EQ after that, not immediately",
          off and off[0] == "off" and compare == KEY
          and "Headset (EarPods) has its EQ bypassed for comparison. Headset (EarPods) uses the new EQ afterward."
          in said[-1] and "5-minute" not in said[-1] and "immediately" not in said[-1], (off, compare, said[-1]))


def _without_the_app(eq_screen, tmp_path, monkeypatch, on, *endpoints, compare=None):
    """The message and the tooltip of Daily's row in Update a profile (on for these devices, or for none) when
    Equalizer APO does not include AutoEQ Studio; compare: a device with its EQ off to compare meanwhile."""
    page, sw, said = eq_screen.page, eq_screen.sw, eq_screen.said
    _two_devices(sw, monkeypatch, *endpoints)
    try:
        _profiles(sw, str(tmp_path), ("Daily", on))
        off = sw.compare_toggle(compare) if compare else ("off",)
        try:
            with monkeypatch.context() as mp:
                mp.setattr(sw.apo, "includes_studio", lambda: False)
                page._fill_use_menu()
                row = _update(page, "Daily")
                tip = row.toolTip()
                row.trigger()
        finally:
            if compare:
                sw.compare_end()
    finally:
        _apart(sw, monkeypatch)
    return said[-1], tip, off[0]


def test_apo_without_the_app_and_devices_not_used_now(eq_screen, result, tmp_path, check, monkeypatch):
    # (2026-11-11: the APO sentence was tested only with connected devices; a device not connected was said to use
    # the new EQ when you connect it, but APO uses it only after the app is added)
    apo = "Equalizer APO isn't linked to AutoEQ Studio. Click Add AutoEQ Studio to APO… in Devices."
    line = "Current: 1 filter, -3 dB pre-amp."
    away = D.Endpoint("{6}", "Speakers", "Realtek", D.UNPLUGGED, True)
    held = _without_the_app(eq_screen, tmp_path, monkeypatch, {KEY: "on"}, compare=KEY)
    words = f"{apo} Headset (EarPods) has its EQ bypassed for comparison. Headset (EarPods) uses the new EQ afterward."
    check("update a profile: Equalizer APO without the app and a device with its EQ off to compare only: the APO "
          "sentence first, then the held sentence, in the message and the tooltip",
          held == (f"Updated “Daily”. {words}", f"Updates this profile with this EQ. {words} {line}", "off"), held)
    one = _without_the_app(eq_screen, tmp_path, monkeypatch, {KEY2: "on"}, away)
    words = f"{apo} Speakers (Realtek) uses the new EQ after that, when you connect it"
    check("update a profile: Equalizer APO without the app and a device that is not connected only: the APO sentence, "
          "then the device uses the new EQ “after that, when you connect it”, in the message and the tooltip",
          one == (f"Updated “Daily”. {words}", f"Updates this profile with this EQ. {words}. {line}", "off"), one)
    two = _without_the_app(eq_screen, tmp_path, monkeypatch, {KEY2: "on", "TV|NVIDIA": "on"}, away,
                           D.Endpoint("{7}", "TV", "NVIDIA", D.UNPLUGGED, True))
    words = f"{apo} Speakers (Realtek) and TV (NVIDIA) use the new EQ after that, when you connect them"
    check("update a profile: the same with two devices that are not connected (“use … them”, plural; the message "
          "names the two)",
          two == (f"Updated “Daily”. {words}", f"Updates this profile with this EQ. {words}. {line}", "off"), two)
    none = _without_the_app(eq_screen, tmp_path, monkeypatch, {})
    check("update a profile: Equalizer APO without the app and a profile that no device has on: no APO sentence, only "
          "“Not active on any device.”, in the message and in the tooltip",
          none == ("Updated “Daily”. Not active on any device.",
                   f"Updates this profile with this EQ. Not active on any device. {line}", "off"), none)


def test_undo_refused_when_settings_are_read_only(eq_screen, result, tmp_path, check, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    page, sw, said = eq_screen.page, eq_screen.sw, eq_screen.said
    ids = _profiles(sw, str(tmp_path), ("Daily", {KEY: "on"}))
    page._fill_use_menu()
    _update(page, "Daily").trigger()
    updated, n = _bytes(_file(sw, ids["Daily"])), len(said)
    boxes = []
    monkeypatch.setattr(QMessageBox, "warning",
                        staticmethod(lambda parent, title, text, *a, **k: boxes.append((title, text))))
    monkeypatch.setattr(sw, "read_only", True)
    eq_screen.undo()
    monkeypatch.undo()
    check("update a profile: with the settings read-only, Undo is refused in a box titled Update the profile, with no "
          "message, and the file keeps the update",
          len(boxes) == 1 and boxes[0][0] == "Update the profile" and len(said) == n
          and _bytes(_file(sw, ids["Daily"])) == updated, (boxes, said[n:]))


def test_devices_not_connected_or_without_apo_are_said_apart(eq_screen, result, tmp_path, check, monkeypatch):
    page, sw, said = eq_screen.page, eq_screen.sw, eq_screen.said
    _two_devices(sw, monkeypatch, D.Endpoint("{6}", "Speakers", "Realtek", D.UNPLUGGED, True),
                 D.Endpoint("{7}", "TV", "NVIDIA", D.ACTIVE, False))
    try:
        _profiles(sw, str(tmp_path), ("Daily", {KEY: "on", KEY2: "on", "TV|NVIDIA": "on"}))
        page._fill_use_menu()
        row = _update(page, "Daily")
        tip = row.toolTip()
        row.trigger()
        message = said[-1]
    finally:
        _apart(sw, monkeypatch)
    check("update a profile: the message says that only a connected device with Equalizer APO uses the new EQ "
          "immediately, a device not connected uses it when you connect it, and Equalizer APO is not installed on "
          "the other; the tooltip says the same",
          message == "Updated “Daily”. Headset (EarPods) uses the new EQ immediately. Speakers (Realtek) uses "
                     "the new EQ when you connect it. Equalizer APO isn't installed on TV (NVIDIA) (see Devices)"
          and "Headset (EarPods) uses the new EQ immediately. Speakers (Realtek) uses the new EQ when you connect it. "
              "Equalizer APO isn't installed on TV (NVIDIA) (see Devices). Current:" in tip, (message, tip))


def test_a_device_name_with_and_sign_shows_as_it_is(eq_screen, result, tmp_path, check, monkeypatch):
    page, sw = eq_screen.page, eq_screen.sw
    _two_devices(sw, monkeypatch, D.Endpoint("{7}", "TV", "R&D Audio", D.ACTIVE, True))
    try:
        _profiles(sw, str(tmp_path), ("Daily", {"TV|R&D Audio": "on"}))
        page._fill_use_menu()
        rows = _rows(page.use_menu)
        ups = _rows(_sub(page, "Update a profile"))
        tries = _rows(_sub(page, "Use for 5 minutes on"))
    finally:
        _apart(sw, monkeypatch)
    check("update a profile: a device name with & shows as it is in the device rows, the rows of Update a profile and "
          "Use for 5 minutes on (Qt reads one & as a key's mark)",
          "TV (R&&D Audio)\tconnected" in rows and "Daily\tactive on TV (R&&D Audio)" in ups
          and "TV (R&&D Audio)" in tries, (rows, ups, tries))


def test_long_names_do_not_make_the_menu_wide(eq_screen, result, tmp_path, check, monkeypatch):
    page, sw = eq_screen.page, eq_screen.sw
    long_key = "Speakers|Realtek(R) High Definition Audio"
    name = ("Truthear x Crinacle Zero Red to Harman in-ear 2019 v2 - best fit 10f with a very long name, 80 ch")[:80]
    _two_devices(sw, monkeypatch, D.Endpoint("{8}", "Speakers", "Realtek(R) High Definition Audio", D.ACTIVE, True))
    try:
        ids = _profiles(sw, str(tmp_path), (name, {long_key: "on"}), ("Daily", {KEY: "on"}))
        page._fill_use_menu()
        sub = _sub(page, "Update a profile")
        wide = (page.use_menu.sizeHint().width(), sub.sizeHint().width())
        row = _row(sub, "Truthear")
        text, tip = row.text(), row.toolTip()
        short = _update(page, "Daily").text()
    finally:
        _apart(sw, monkeypatch)
    check("update a profile: a profile name of 80 characters and a long Windows device name are cut with “…” so the "
          "menu and Update a profile stay narrower than 700 px; the tooltip has the whole name and the device; a short "
          "name stays whole",
          len(sw.profiles()[ids[name]]["name"]) == 80 and max(wide) < 700 and "…" in text and name not in text
          and text.startswith("Truthear") and f"Updates “{name}” with this EQ." in tip
          and "Speakers (Realtek(R) High Definition Audio) uses the new EQ immediately." in tip
          and short == "Daily\tactive on Headset (EarPods)", (wide, text, tip, short))
    first = text.split("\t")[0]
    check("update a profile: a long profile name is cut in the middle: the row keeps its start and its end (the end, "
          "“… 10f”, tells automatic names apart)",
          first.startswith(name[:8]) and first.endswith(name[-5:]) and "…" in first, first)


def test_own_profile_with_items_left_out_stays_protected(eq_screen, result, tmp_path, check):
    page, sw = eq_screen.page, eq_screen.sw
    ids = _profiles(sw, str(tmp_path), ("Graphic one", {KEY: "on"}), ("Daily", {KEY: "list"}),
                    text="Filter 1: ON PK Fc 500 Hz Gain 1 dB Q 1\r\nGraphicEQ: 20 0; 1000 2; 20000 0\r\n")
    page.set_way("hand", remember=False)
    page.fill_manual_sources()
    c = page.hand_source
    c.setCurrentIndex(next(k for k in range(c.count()) if c.itemText(k).startswith("Profile: Graphic one")))
    page.hand_start.click()
    run, _ = page.current()
    page._fill_use_menu()
    first = page.use_menu.actions()[0]
    sub = _sub(page, "Update a profile")
    own, other = _row(sub, "Graphic one\t"), _row(sub, "Daily\t")
    check("update a profile: the profile an EQ by hand came from, when the EQ can't show all of it, is off in the first "
          "row and in Update a profile, with the reason; other profiles' rows stay on",
          run.get("profile") == ids["Graphic one"] and run.get("left_out")
          and first.text().startswith("Update “Graphic one”") and not first.isEnabled() and not own.isEnabled()
          and "graphic EQ" in first.toolTip() and "graphic EQ" in own.toolTip() and other.isEnabled(),
          (run.get("profile"), run.get("left_out"), first.text(), own.toolTip()))
    why = ("Can't update; its file has unsupported items (" + " · ".join(run.get("left_out") or []) + "). Click a "
           "device in this menu to save as a new profile.")  # (the words of the text survey, 2026-11-24)
    check("update a profile: the off row of a whole (short) name has the reason with no name (“Can't update; …”), in "
          "the menu and in Update a profile",
          first.toolTip() == why and own.toolTip() == why and "Can't update “" not in first.toolTip() + own.toolTip(),
          (first.toolTip(), own.toolTip()))
    # (from test_by_hand.py, the test audit of 2026-11-25: the profile stays, and a device row, which saves the EQ as a
    # new profile, stays on)
    check("by hand: a profile with parts an EQ here can't show (a graphic EQ) can't be updated from it (said why); "
          "using it as a new profile stays open",
          not first.isEnabled() and "graphic EQ" in first.toolTip() and sw.profiles().get(ids["Graphic one"])
          and not own.isEnabled() and "graphic EQ" in own.toolTip()
          and any(a.isEnabled() and a.text().startswith("Headset") for a in page.use_menu.actions()),
          (first.toolTip(), own.toolTip(), _rows(page.use_menu)))


def test_an_eq_by_hand_updates_its_own_profile(eq_screen, result, tmp_path, check):
    # (after the test above: the page's way is By hand)
    page, sw = eq_screen.page, eq_screen.sw
    ids = _profiles(sw, str(tmp_path), ("A & B", {KEY: "on"}))
    pid = ids["A & B"]
    source = sw.profiles()[pid]["source"]
    page.set_way("hand", remember=False)
    page.fill_manual_sources()
    c = page.hand_source
    c.setCurrentIndex(next(k for k in range(c.count()) if c.itemText(k).startswith("Profile: A & B")))
    page.hand_start.click()
    page._fill_use_menu()
    rows = _rows(page.use_menu)
    ups = _rows(_sub(page, "Update a profile"))
    page.use_menu.actions()[0].trigger()
    check("update a profile: an EQ by hand begun from a profile that is on has its Update “…” row first (a name with & "
          "as it is), with no second Update row in the menu, and is the one row of Update a profile; the update keeps "
          "the profile's From",
          rows[0] == "Update “A && B”\tactive on Headset (EarPods)"
          and not any(r.startswith("Update “") for r in rows[1:]) and ups == ["A && B\tactive on Headset (EarPods)"]
          and sw.profiles()[pid]["source"] == source
          and "Updated “A & B”" in eq_screen.said[-1], (rows, ups, sw.profiles()[pid]["source"], source))


def test_own_profile_off_with_a_long_name_gives_the_whole_name(eq_screen, result, tmp_path, check):
    page, sw = eq_screen.page, eq_screen.sw
    name = ("Graphic one, a profile with a very long name that the menu cuts in the middle of it, end")[:80]
    ids = _profiles(sw, str(tmp_path), (name, {KEY: "on"}),
                    text="Filter 1: ON PK Fc 500 Hz Gain 1 dB Q 1\r\nGraphicEQ: 20 0; 1000 2; 20000 0\r\n")
    page.set_way("hand", remember=False)
    page.fill_manual_sources()
    c = page.hand_source
    c.setCurrentIndex(next(k for k in range(c.count()) if c.itemText(k).startswith("Profile: Graphic one, a")))
    page.hand_start.click()
    run, _ = page.current()
    page._fill_use_menu()
    first = page.use_menu.actions()[0]
    check("update a profile: the off row of the profile an EQ by hand came from, its name cut, has a tooltip that "
          "starts with the whole name, then the reason",
          run.get("profile") == ids[name] and not first.isEnabled() and "…" in first.text()
          and first.toolTip().startswith(f"Can't update “{name}”: its file has unsupported items (")
          and "graphic EQ" in first.toolTip(), (first.text(), first.toolTip()))


def test_a_profile_or_a_copy_starts_when_it_is_selected(eq_screen, result, tmp_path, check, dialogs):
    # (the user, 2026-12-02: a profile selected in Start from, and nothing loaded: it waited for Start)
    page, sw = eq_screen.page, eq_screen.sw
    ids = _profiles(sw, str(tmp_path), ("Daily", {KEY: "on"}))
    calc = next(r for r in page.session_runs if r.get("mode") != "manual")
    page.set_way("hand", remember=False)
    page.fill_manual_sources()
    c = page.hand_source

    def select(key):
        """As a click on a row of the list: the row chosen, then the box's activated."""
        i = c.findData(key)
        c.setCurrentIndex(i)
        c.activated.emit(i)
        return page.current()[0]

    try:
        page.show_run(calc)
        n = page.runs
        waits = [select(k) is calc and page.runs == n for k in ("empty", "file", "paste")]
        run = select("profile:" + ids["Daily"])
        prof = (run.get("mode"), run.get("profile") == ids["Daily"], [f["freq"] for f in page.EDIT], page.runs - n,
                page.hand_start.isVisibleTo(page))
        page.show_run(calc)
        copy = select("copy")
        copied = (copy.get("mode"), copy.get("source"), len(page.EDIT) == len(calc["results"][0]["filters"]) or
                  len(page.EDIT) > 0)
        page.show_run(calc)
        page.add_filter()
        n, told = page.runs, len(dialogs.asked)
        kept = (page.edited(), select("profile:" + ids["Daily"]) is calc, page.runs == n, dialogs.asked[told:])
        page.hand_start.click()
        by_start = page.current()[0].get("profile") == ids["Daily"]
    finally:
        page.show_run(calc)
        page.undo_all()
        page.set_way("auto", remember=False)
    check("by hand: An empty EQ, An EQ file and Pasted filters, selected in Start from, start nothing (they wait for "
          "their button)", waits == [True, True, True], waits)
    check("by hand: a device's profile selected in Start from starts at once as a manual EQ with its filters, and "
          "Start stays", prof == ("manual", True, [1000.0], 1, True), prof)
    check("by hand: A copy of the selected EQ, selected with an EQ shown, starts at once",
          copied[0] == "manual" and copied[1].startswith("copy of #") and copied[2], copied)
    check("by hand: with a calculated EQ shown that has edits, a profile selected starts nothing and a bubble at "
          "Start says why; Start then starts it",
          kept == (True, True, True, [("bubble", "The EQ shown has edits. Click Start to replace it.")]) and by_start,
          (kept, by_start))


LONG_SPEAKERS = D.Endpoint("{8}", "Speakers", "Realtek(R) High Definition Audio", D.ACTIVE, True)
TV = D.Endpoint("{7}", "TV", "NVIDIA", D.ACTIVE, True)


def test_cut_on_words_keep_the_count(eq_screen, result, tmp_path, check, monkeypatch):
    from ui.eq_page_parts import UPDATE_ROOM
    page, sw = eq_screen.page, eq_screen.sw
    long_key = "Speakers|Realtek(R) High Definition Audio"
    _two_devices(sw, monkeypatch, LONG_SPEAKERS, TV)
    try:
        _profiles(sw, str(tmp_path), ("Night", {long_key: "on", "TV|NVIDIA": "on"}), ("Daily", {KEY: "on"}))
        page._fill_use_menu()
        sub = _sub(page, "Update a profile")
        row = _update(page, "Night")
        wide = (page.use_menu.sizeHint().width(), sub.sizeHint().width())
        fm = sub.fontMetrics()
        where, tip = row.text().split("\t")[1], row.toolTip()
    finally:
        _apart(sw, monkeypatch)
    check("update a profile: on words too long for their room cut the first device's name, not the count: the row "
          "of Update a profile ends with “and 1 more device”, has “…”, fits in its room, and the menus stay narrower "
          "than 700 px; the tooltip names the two devices",
          where.startswith("active on Speakers (Realtek") and "…" in where and where.endswith("… and 1 more device")
          and fm.horizontalAdvance(where) <= fm.averageCharWidth() * UPDATE_ROOM
          and max(wide) < 700
          and "Speakers (Realtek(R) High Definition Audio) and TV (NVIDIA) use the new EQ immediately." in tip,
          (where, wide, tip))
    # (one device only, its name wider than the room: cut too, 2026-11-11: only names of two or more were tested)
    dock = D.Endpoint("{9}", "Speakers", "Realtek(R) High Definition Audio, the second output of the dock", D.ACTIVE,
                      True)
    _two_devices(sw, monkeypatch, dock)
    try:
        _profiles(sw, str(tmp_path), ("Solo", {"Speakers|" + dock.conn: "on"}))
        page._fill_use_menu()
        fm = _sub(page, "Update a profile").fontMetrics()
        one = _update(page, "Solo").text().split("\t")[1]
    finally:
        _apart(sw, monkeypatch)
    check("update a profile: the on words of one device with a name of 60 or more characters are cut too: “active on "
          "…” with “…”, in their room",
          len(f"Speakers ({dock.conn})") >= 60 and one.startswith("active on Speakers (Realtek") and "…" in one
          and " more device" not in one and fm.horizontalAdvance(one) <= fm.averageCharWidth() * UPDATE_ROOM, one)


def test_two_held_devices_are_said_in_the_plural(eq_screen, result, tmp_path, check, monkeypatch):
    page, sw, said = eq_screen.page, eq_screen.sw, eq_screen.said
    _two_devices(sw, monkeypatch)
    try:
        _profiles(sw, str(tmp_path), ("Daily", {KEY: "on", KEY2: "on"}))
        try:
            page.start_trial(KEY)
            off = sw.compare_toggle(KEY2)
            page._fill_use_menu()
            row = _update(page, "Daily")
            tip = row.toolTip()
            row.trigger()
            message = said[-1]
            held = (sw.trial and sw.trial["key"], sw.compare and sw.compare["key"])
        finally:
            sw.end_trial()
            sw.compare_end()
    finally:
        _apart(sw, monkeypatch)
    # (2026-11-12: the two were one sentence, "have an EQ for 5 minutes, or their EQ off to compare. They use the new
    # EQ after that": untrue after Keep it, which makes the EQ for 5 minutes a new profile. Now a sentence for each)
    words = ("Headset (EarPods) has a 5-minute preview active. Unless you click Keep it, Headset (EarPods) uses the "
             "new EQ afterward. Speakers (Realtek) has its EQ bypassed for comparison. Speakers (Realtek) uses the new "
             "EQ afterward.")
    check("update a profile: a device with an EQ for 5 minutes and a second with its EQ off to compare: the message "
          "and the tooltip give a sentence for each (Keep it only with the EQ for 5 minutes), and nothing "
          "“immediately”",
          off and off[0] == "off" and held == (KEY, KEY2) and message == f"Updated “Daily”. {words}"
          and f"Updates this profile with this EQ. {words} Current:" in tip
          and "immediately" not in message + tip, (held, message, tip))


def test_the_groups_are_said_in_their_sequence(eq_screen, result, tmp_path, check, monkeypatch):
    page, sw, said = eq_screen.page, eq_screen.sw, eq_screen.said
    _two_devices(sw, monkeypatch, D.Endpoint("{6}", "Speakers", "Realtek", D.UNPLUGGED, True),
                 D.Endpoint("{7}", "TV", "NVIDIA", D.ACTIVE, False), D.Endpoint("{9}", "Monitor", "Dell", D.ACTIVE, True))
    try:
        _profiles(sw, str(tmp_path), ("Daily", {KEY: "on", KEY2: "on", "TV|NVIDIA": "on", "Monitor|Dell": "on"}))
        try:
            off = sw.compare_toggle(KEY)
            page._fill_use_menu()
            row = _update(page, "Daily")
            tip = row.toolTip()
            row.trigger()
            message = said[-1]
        finally:
            sw.compare_end()
    finally:
        _apart(sw, monkeypatch)
    words = ("Monitor (Dell) uses the new EQ immediately. Headset (EarPods) has its EQ bypassed for comparison. "
             "Headset (EarPods) uses the new EQ afterward. Speakers (Realtek) uses the new EQ when you connect it. "
             "Equalizer APO isn't installed on TV (NVIDIA) (see Devices)")
    check("update a profile: the message and the tooltip give the groups in this sequence: immediately, an EQ for 5 "
          "minutes or off to compare, not connected, no Equalizer APO (the held sentence in the tooltip too)",
          off and off[0] == "off" and message == f"Updated “Daily”. {words}"
          and tip == f"Updates this profile with this EQ. {words}. Current: 1 filter, -3 dB pre-amp.", (message, tip))


def test_a_profile_on_only_for_a_device_that_windows_does_not_list(eq_screen, result, tmp_path, check, monkeypatch):
    # (2026-11-11: a device's record stays when Windows no longer lists it; nothing checked its profile's Update row)
    page, sw, said = eq_screen.page, eq_screen.sw, eq_screen.said
    _two_devices(sw, monkeypatch)
    try:
        ids = _profiles(sw, str(tmp_path), ("Daily", {KEY2: "on"}))
        monkeypatch.setattr(sw, "_endpoints", lambda: [HEADSET])  # (Speakers gone from Windows' list, its record kept)
        sw.refresh(quiet=True)
        gone = sw.device(KEY2) is None and sw.record(KEY2)["active"] == ids["Daily"]
        page._fill_use_menu()
        other = _sub(page, "Other devices")
        rows = _rows(other) if other else []
        ups = _rows(_sub(page, "Update a profile"))
        row = _update(page, "Daily")
        tip = row.toolTip()
        row.trigger()
        message = said[-1]
    finally:
        _apart(sw, monkeypatch)
    words = "Speakers (Realtek) uses the new EQ when you connect it"
    check("update a profile: a profile that is on only for a device that Windows does not list has its row in Update a "
          "profile (“active on” that device; the device in Other devices); its tooltip and the message say the device "
          "uses the new EQ when you connect it",
          gone and rows == ["Speakers (Realtek)\tnot connected"] and ups == ["Daily\tactive on Speakers (Realtek)"]
          and f"Updates this profile with this EQ. {words}. Current:" in tip
          and message == f"Updated “Daily”. {words}", (gone, rows, ups, tip, message))


def test_submenu_sorts_numbers_as_numbers(eq_screen, result, tmp_path, check):
    page, sw = eq_screen.page, eq_screen.sw
    # (no profile on: they are all in the part of the submenu that goes A to Z)
    _profiles(sw, str(tmp_path), ("EQ 10", {}), ("EQ 2", {}), ("EQ 1", {}), ("alpha", {}), ("Beta", {}))
    page._fill_use_menu()
    rows = [r.split("\t")[0] for r in _rows(_sub(page, "Update a profile"))]
    check("update a profile: the submenu Update a profile sorts the profiles that no device has on A to Z with "
          "numbers as numbers (EQ 2 before EQ 10)",
          rows == ["alpha", "Beta", "EQ 1", "EQ 2", "EQ 10"], rows)


def test_undo_after_a_rename_says_the_new_name(eq_screen, result, tmp_path, check):
    page, sw, said = eq_screen.page, eq_screen.sw, eq_screen.said
    ids = _profiles(sw, str(tmp_path), ("Daily", {KEY: "on"}))
    page._fill_use_menu()
    _update(page, "Daily").trigger()
    sw.rename_profile(ids["Daily"], "Evening")
    eq_screen.undo()
    check("update a profile: Undo of an update after a rename of the profile says its name at that time",
          said[-1] == "Restored previous EQ for “Evening”", said[-1])


def test_each_device_row_uses_its_device(eq_screen, result, tmp_path, check, monkeypatch):
    page, sw = eq_screen.page, eq_screen.sw
    _two_devices(sw, monkeypatch)
    try:
        _profiles(sw, str(tmp_path))
        page._fill_use_menu()
        rows = _rows(page.use_menu)
        _row(page.use_menu, "Speakers (Realtek)").trigger()
        on = {k: bool(sw.record(k)["active"]) for k in (KEY, KEY2)}
    finally:
        _apart(sw, monkeypatch)
    check("use on device: the row of the second device makes the EQ the profile of that device, not of the first",
          on == {KEY: False, KEY2: True}, (rows, on))


def test_a_device_not_connected_is_in_other_devices(eq_screen, result, tmp_path, check, monkeypatch):
    # (the user, 2026-12-04: a menu of 15 rows was too long; the devices that are not connected went into a submenu)
    page, sw = eq_screen.page, eq_screen.sw
    _two_devices(sw, monkeypatch, D.Endpoint("{6}", "Speakers", "Realtek", D.UNPLUGGED, True))
    try:
        _profiles(sw, str(tmp_path))
        page._fill_use_menu()
        rows = _rows(page.use_menu)
        other = _sub(page, "Other devices")
        away = _rows(other) if other else []
        if other:
            _row(other, "Speakers (Realtek)").trigger()
        on = {k: sw.record(k)["active"] for k in (KEY, KEY2)}
        name = sw.profile_name(on[KEY2]) if on[KEY2] else None
    finally:
        _apart(sw, monkeypatch)
    check("use on device: a device that is not connected is in the submenu Other devices (“not connected” in the "
          "keys' column), not in the menu itself, which keeps the connected device first",
          rows == ["Headset (EarPods)\tactive", "Other devices", "Use for 5 minutes on"]
          and away == ["Speakers (Realtek)\tnot connected"], (rows, away))
    check("use on device: a device's row in Other devices makes the EQ that device's profile, switched on, and not "
          "the profile of the connected device",
          on[KEY2] and name and not on[KEY], (on, name))


def test_with_every_device_disconnected_all_are_in_the_menu(eq_screen, result, tmp_path, check, monkeypatch):
    page, sw = eq_screen.page, eq_screen.sw
    monkeypatch.setattr(sw, "_endpoints", lambda: [D.Endpoint("{5}", "Headset", "EarPods", D.UNPLUGGED, True),
                                                   D.Endpoint("{6}", "Speakers", "Realtek", D.UNPLUGGED, True)])
    try:
        sw.refresh(quiet=True)
        _profiles(sw, str(tmp_path))
        live = [d.key for d in sw.devices if d.connected]
        page._fill_use_menu()
        rows = _rows(page.use_menu)
    finally:
        _apart(sw, monkeypatch)
    check("use on device: with every device disconnected, all the devices stay in the menu itself, A to Z, and there "
          "is no Other devices (nor Use for 5 minutes on)",
          live == [] and [r.split("\t")[0] for r in rows] == ["Headset (EarPods)", "Speakers (Realtek)"]
          and rows[1] == "Speakers (Realtek)\tnot connected" and _sub(page, "Other devices") is None
          and _sub(page, "Use for 5 minutes on") is None, (live, rows))


def test_update_a_profile_lists_the_profiles_that_are_on_first(eq_screen, result, tmp_path, check, monkeypatch):
    # (the user, 2026-12-04: the rows Update “…” of the profiles that are on left the menu for Update a profile)
    page, sw = eq_screen.page, eq_screen.sw
    _two_devices(sw, monkeypatch)
    try:
        # (Night on the first device, Morning on the second: the device rows' sequence, not A to Z)
        _profiles(sw, str(tmp_path), ("Beta", {}), ("Night", {KEY: "on"}), ("alpha", {KEY: "list"}),
                  ("Morning", {KEY2: "on"}))
        page._fill_use_menu()
        rows = _rows(page.use_menu)
        sub = _sub(page, "Update a profile")
        ups = [None if a.isSeparator() else a.text() for a in sub.actions()] if sub else []
    finally:
        _apart(sw, monkeypatch)
    check("update a profile: the menu has no row Update “…” for a profile that a device has on: the device rows, "
          "then Update a profile, then Use for 5 minutes on",
          rows == ["Headset (EarPods)\tactive", "Speakers (Realtek)\tconnected", "Update a profile",
                   "Use for 5 minutes on"], rows)
    check("update a profile: Update a profile lists the profiles that are on first, in the device rows' sequence, "
          "then a separator, then the other profiles A to Z",
          ups == ["Night\tactive on Headset (EarPods)", "Morning\tactive on Speakers (Realtek)", None, "alpha\toff",
                  "Beta\toff"], ups)


def _devices(n, conn=D.ACTIVE, apo=True, start=20):
    """n stand-in endpoints "Dev NN (Maker)", from start."""
    return [D.Endpoint("{%d}" % k, f"Dev {k:02d}", "Maker", conn, apo) for k in range(start, start + n)]


def _message_for(eq_screen, tmp_path, monkeypatch, eps, *, unused=False, held=False):
    """The message, the row's tooltip and the row's words after Update a profile › Daily, on for these endpoints only
    (held: the first has its EQ off to compare)."""
    page, sw, said = eq_screen.page, eq_screen.sw, eq_screen.said
    _two_devices(sw, monkeypatch, *eps)
    try:
        _profiles(sw, str(tmp_path), ("Daily", {f"{e.name}|{e.conn}": "on" for e in eps}))
        if held:
            sw.compare_toggle(f"{eps[0].name}|{eps[0].conn}")
        try:
            with monkeypatch.context() as mp:
                if unused:
                    mp.setattr(sw.apo, "includes_studio", lambda: False)
                page._fill_use_menu()
                row = _update(page, "Daily")
                text, tip = row.text(), row.toolTip()
                row.trigger()
        finally:
            if held:
                sw.compare_end()
    finally:
        _apart(sw, monkeypatch)
    return said[-1], tip, text


# The names of each group in the message after Update, for 1, 2, 3, 4 and 12 devices (the rule of 2026-11-12: up to 3
# names, as and_list; 4 or more: the first 3 and the number of the others, in the same list, with its comma)
GROUP_WORDS = {
    1: "Dev 20 (Maker)",
    2: "Dev 20 (Maker) and Dev 21 (Maker)",
    3: "Dev 20 (Maker), Dev 21 (Maker), and Dev 22 (Maker)",
    4: "Dev 20 (Maker), Dev 21 (Maker), Dev 22 (Maker), and 1 more device",
    12: "Dev 20 (Maker), Dev 21 (Maker), Dev 22 (Maker), and 9 more devices",
}
# (the checks of Equalizer APO without the app, by the number of devices, with their names of before 2026-11-25)
APO_WITHOUT_THE_APP = {
    1: "update a profile: when Equalizer APO does not include AutoEQ Studio, no device uses the new EQ immediately: "
       "the message says so first, how to add it, then that the device uses the new EQ after that; the tooltip says "
       "the same",
    2: "update a profile: the same with two devices (“use”, plural; the message names the two)",
}


@pytest.mark.parametrize("n", [1, 2, 3, 4, 12])
def test_the_message_gives_three_names_and_the_count(eq_screen, result, tmp_path, check, monkeypatch, n):
    # (2026-11-11: the message after Update gave every name, 12 names in one sentence of about 600 characters; then
    # one name and the count, which hid the second of two devices; now up to 3 names for each group and the count)
    names, verb = GROUP_WORDS[n], "uses" if n == 1 else "use"
    all_names = [f"Dev {k:02d} (Maker)" for k in range(20, 20 + n)]
    now, tip, text = _message_for(eq_screen, tmp_path, monkeypatch, _devices(n))
    check(f"update a profile: {n} connected devices: the message gives up to 3 names and the count; the tooltip all",
          now == f"Updated “Daily”. {names} {verb} the new EQ immediately."
          and all(x in tip for x in all_names), (now, tip))
    if n == 3:  # (from test_three_devices_named_in_the_message, the test audit of 2026-11-25: the row's words too)
        check("update a profile: a profile on for three devices: its row names the first and “2 more devices”; its "
              "tooltip and the message name the three, “A, B, and C”",
              text == "Daily\tactive on Dev 20 (Maker) and 2 more devices"
              and f"{names} use the new EQ immediately." in tip and f"{names} use the new EQ immediately." in now,
              (text, tip, now))
    # (the tooltip halves of the next two checks are from test_the_message_of_twelve_devices, the test audit of
    # 2026-11-25: only the message is short; a tooltip that also cut the not-connected or the no-APO group to 3 names
    # was caught by that test alone)
    away, away_tip, _ = _message_for(eq_screen, tmp_path, monkeypatch, _devices(n, D.UNPLUGGED))
    check(f"update a profile: {n} devices that are not connected: up to 3 names and the count; the tooltip all",
          away == f"Updated “Daily”. {names} {verb} the new EQ when you connect {'it' if n == 1 else 'them'}"
          and all(x in away_tip for x in all_names), (away, away_tip))
    no_apo, no_apo_tip, _ = _message_for(eq_screen, tmp_path, monkeypatch, _devices(n, apo=False))
    check(f"update a profile: {n} devices with no Equalizer APO: up to 3 names and the count; the tooltip all",
          no_apo == f"Updated “Daily”. Equalizer APO isn't installed on {names} (see Devices)"
          and all(x in no_apo_tip for x in all_names), (no_apo, no_apo_tip))
    apo = "Equalizer APO isn't linked to AutoEQ Studio. Click Add AutoEQ Studio to APO… in Devices."
    later, later_tip, _ = _message_for(eq_screen, tmp_path, monkeypatch, _devices(n), unused=True)
    check(f"update a profile: {n} devices, Equalizer APO without the app: up to 3 names and the count",
          later == f"Updated “Daily”. {apo} {names} {verb} the new EQ after that.", later)
    # (from test_apo_without_the_app_is_said, the test audit of 2026-11-25: the tooltip of the row also says it; that
    # test made the same message with Headset and Speakers)
    if n in APO_WITHOUT_THE_APP:
        check(APO_WITHOUT_THE_APP[n],
              later == f"Updated “Daily”. {apo} {names} {verb} the new EQ after that."
              and f"{apo} {names} {verb} the new EQ after that. Current:" in later_tip
              and "immediately" not in later + later_tip, (later, later_tip))


def test_the_menu_and_the_message_have_their_own_limit(check):
    # (2026-11-12: one limit for the two hid the second of two devices in the message; the menu must stay narrow)
    from ui.eq_page_parts import MESSAGE_NAMES, NAMES_SHOWN, first_names, on_words
    names = [f"Dev {k}" for k in range(1, 13)]
    check("update a profile: the menu's on words give one name and the count; the message's limit is 3 names",
          (NAMES_SHOWN, MESSAGE_NAMES) == (1, 3) and on_words(names[:2]) == "active on Dev 1 and 1 more device"
          and on_words(names) == "active on Dev 1 and 11 more devices" and on_words([]) == "off"
          and first_names(names, MESSAGE_NAMES) == "Dev 1, Dev 2, Dev 3, and 9 more devices"
          and first_names(names[:3], MESSAGE_NAMES) == "Dev 1, Dev 2, and Dev 3",
          (on_words(names[:2]), on_words(names), first_names(names, MESSAGE_NAMES)))


def test_config_is_read_one_time_for_a_menu(eq_screen, result, tmp_path, check, monkeypatch):
    # (2026-11-11: includes_studio() read Equalizer APO's config.txt one time for each Update row when the menu filled)
    page, sw = eq_screen.page, eq_screen.sw
    eps = _devices(12)
    _two_devices(sw, monkeypatch, *eps)
    try:
        _profiles(sw, str(tmp_path), *[(f"EQ {k}", {f"{e.name}|{e.conn}": "on"}) for k, e in enumerate(eps)])
        real, reads = sw.apo.includes_studio, []
        with monkeypatch.context() as mp:
            mp.setattr(sw.apo, "includes_studio", lambda: reads.append(1) or real())
            page._fill_use_menu()
            fill = len(reads)
            rows = _rows(_sub(page, "Update a profile"))
            del reads[:]
            _update(page, "EQ 0").trigger()
            message = len(reads)
    finally:
        _apart(sw, monkeypatch)
    check("update a profile: a menu with 12 rows in Update a profile, each a profile that is on, reads config.txt one "
          "time; the message after an update one time", len(rows) == 12 and fill == 1 and message == 1,
          (len(rows), fill, message))


@pytest.mark.parametrize("letter", ["W", "i"])
def test_long_device_names_are_cut_in_their_rows(eq_screen, result, tmp_path, check, monkeypatch, letter):
    # (2026-11-11: only the Update rows were cut; a device name of 65 characters made the menu 760 px, W x 200 3,023 px.
    # "W" x 80 is wider than the room and is cut; "i" x 80 fits it and stays whole)
    from ui.eq_page_parts import UPDATE_ROOM
    page, sw = eq_screen.page, eq_screen.sw
    long = D.Endpoint("{50}", "Speakers", letter * 69, D.ACTIVE, True)  # ("Speakers (WWW…)": 80 characters)
    amp = D.Endpoint("{51}", "TV", "R&D " + letter * 69, D.ACTIVE, True)
    whole, whole_amp = f"Speakers ({letter * 69})", f"TV (R&D {letter * 69})"
    _two_devices(sw, monkeypatch, long, amp)
    try:
        _profiles(sw, str(tmp_path), ("Daily", {KEY: "on"}))
        page._fill_use_menu()
        menu, tries = page.use_menu, _sub(page, "Use for 5 minutes on")
        fm = menu.fontMetrics()
        rows = [_row(menu, "Speakers ("), _row(menu, "TV (R")]
        trial = [_row(tries, "Speakers ("), _row(tries, "TV (R")]
        wide = (menu.sizeHint().width(), tries.sizeHint().width())
        room = fm.averageCharWidth() * UPDATE_ROOM
        cut = fm.horizontalAdvance(whole) > room
        first = [a.text().split("\t")[0].replace("&&", "&") for a in rows]
        short = [a.text() for a in menu.actions() if a.text().startswith("Headset")]
    finally:
        _apart(sw, monkeypatch)
    names = (whole, whole_amp)
    check(f"use on device: device names of 80 characters ({letter}) wider than the room of the Update rows are cut in "
          "the middle with “…”, "
          "names that fit stay whole, and the two menus stay narrower than 700 px",
          len(whole) == 80 and cut == (letter == "W")
          and all(fm.horizontalAdvance(t) <= room and (("…" in t) if cut else t == n)
                  for t, n in zip(first, names))
          and first[0].startswith("Speakers (") and first[1].startswith("TV (R&D") and max(wide) < 700,
          (first, wide, room))
    tips = [a.toolTip() for a in rows] + [a.toolTip() for a in trial]
    check("use on device: the tooltip of a cut device row has the whole name (also in Use for 5 minutes on, then what "
          "the row does); a name with & shows && in the row and one & in the tooltip",
          (not cut or (tips[:2] == list(names) and tips[3].startswith(whole_amp)
                       and tips[2].startswith(whole + "\nApplies this EQ in all apps for 5 minutes.")))
          and "R&&D" in rows[1].text() and "R&&D" in trial[1].text(), (tips, [a.text() for a in rows + trial]))
    check("use on device: a short device name stays whole",
          short == ["Headset (EarPods)\tactive"], short)


def _uses(sw, key):
    """What APO's file of the app gives this device now: the file name in its section (None: no EQ), and its bytes."""
    with open(os.path.join(sw.apo.own, "switcher.txt"), encoding="utf-8") as fh:
        text = fh.read()
    path = sw.eq_file(key)
    name = os.path.basename(path) if path else None
    return (name if name and name in text else None), (_bytes(path) if path else b"")


@pytest.mark.parametrize("keep", [True, False], ids=["Keep it", "Do not keep it"])
def test_the_message_is_true_after_keep_it(eq_screen, result, tmp_path, check, keep):
    # (2026-11-12: the message said "has an EQ for 5 minutes, or its EQ off to compare. It uses the new EQ after that"
    # for both states; after Keep it, the EQ for 5 minutes becomes a new profile that is on, and the device does not
    # use the new EQ. The app's real switcher and its APO file on the tests' stand-in device)
    page, sw, said = eq_screen.page, eq_screen.sw, eq_screen.said
    ids = _profiles(sw, str(tmp_path), ("Daily", {KEY: "on"}))
    tried = "Preamp: -1 dB\r\nFilter 1: ON PK Fc 250 Hz Gain -2 dB Q 2\r\n"
    try:
        page.start_trial(KEY)
        sw.trial_update(tried)  # (the EQ for 5 minutes differs from the result that goes into the profile)
        page._fill_use_menu()
        _update(page, "Daily").trigger()
        message = said[-1]
        new = _bytes(_file(sw, ids["Daily"]))
    finally:
        kept = sw.end_trial(keep=keep)
    file, now = _uses(sw, KEY)
    active = sw.record(KEY)["active"]
    if keep:
        check("update a profile: Keep it after the update: the device uses the EQ for 5 minutes as a new profile, not "
              "the new EQ; the message says the condition (“Unless you click Keep it”) and not that it always uses "
              "the new EQ",
              kept and active == kept != ids["Daily"] and now == tried.encode("utf-8") and now != new
              and file == sw.profiles()[kept]["file"]
              and "Headset (EarPods) has a 5-minute preview active. Unless you click Keep it, Headset (EarPods) uses "
              "the new EQ afterward." in message and "bypassed for comparison" not in message,
              (kept, active, file, now[:80], message))
    else:
        check("update a profile: no Keep it after the update: the device uses the new EQ of the profile, as the "
              "message says",
              kept is None and active == ids["Daily"] and now == new and file == sw.profiles()[ids["Daily"]]["file"]
              and "Unless you click Keep it, Headset (EarPods) uses the new EQ afterward." in message,
              (kept, active, file, message))


def test_the_message_is_true_after_the_compare(eq_screen, result, tmp_path, check):
    # (2026-11-12: with its EQ off to compare, the device uses the new EQ when its EQ is on again: no Keep it there)
    page, sw, said = eq_screen.page, eq_screen.sw, eq_screen.said
    ids = _profiles(sw, str(tmp_path), ("Daily", {KEY: "on"}))
    try:
        off = sw.compare_toggle(KEY)
        page._fill_use_menu()
        _update(page, "Daily").trigger()
        message = said[-1]
        during = _uses(sw, KEY)[0]
        on = sw.compare_toggle(KEY)
    finally:
        sw.compare_end()
    file, now = _uses(sw, KEY)
    check("update a profile: EQ off to compare, then on again: the device uses the new EQ of the profile, as the "
          "message says (no Keep it in its words)",
          off[0] == "off" and on[0] == "on" and during != "Daily.txt" and file == "Daily.txt"
          and now == _bytes(_file(sw, ids["Daily"]))
          and "Headset (EarPods) has its EQ bypassed for comparison. Headset (EarPods) uses the new EQ afterward."
          in message and "Keep it" not in message, (off, on, during, file, message))


@pytest.mark.parametrize("keep", [True, False], ids=["Keep it", "Do not keep it"])
def test_a_device_with_an_eq_for_5_minutes_and_its_eq_off_to_compare(eq_screen, result, tmp_path, check, keep):
    # (2026-11-12, from the verification: the on/off hotkey while the EQ for 5 minutes plays gives one device both
    # states. The message says it as the EQ for 5 minutes, which plays again when the compare ends; Keep it then
    # keeps that EQ, and Don't keep it gives the new EQ of the profile)
    page, sw, said = eq_screen.page, eq_screen.sw, eq_screen.said
    ids = _profiles(sw, str(tmp_path), ("Daily", {KEY: "on"}))
    tried = "Preamp: -1 dB\r\nFilter 1: ON PK Fc 250 Hz Gain -2 dB Q 2\r\n"
    kept = None
    try:
        page.start_trial(KEY)
        sw.trial_update(tried)
        off = sw.compare_toggle(KEY)
        both = (sw.trial and sw.trial["key"], sw.compare and sw.compare["key"])
        page._fill_use_menu()
        row = _update(page, "Daily")
        tip = row.toolTip()
        row.trigger()
        message = said[-1]
        on = sw.compare_toggle(KEY)
        between = _uses(sw, KEY)[0]
        kept = sw.end_trial(keep=keep)
    finally:
        sw.compare_end()
        if sw.trial:
            sw.end_trial()
    file, now = _uses(sw, KEY)
    new = _bytes(_file(sw, ids["Daily"]))
    words = ("Headset (EarPods) has a 5-minute preview active. Unless you click Keep it, Headset (EarPods) uses the "
             "new EQ afterward." in message and "bypassed for comparison" not in message
             and "Unless you click Keep it" in tip and "bypassed for comparison" not in tip)
    if keep:
        uses = kept and now == tried.encode("utf-8") and now != new
    else:
        uses = kept is None and file == "Daily.txt" and now == new
    check("update a profile: a device with an EQ for 5 minutes and its EQ off to compare at the same time: the message "
          "and the tooltip say the EQ for 5 minutes only, the EQ for 5 minutes plays again after the compare, and the "
          "device then uses what the message says (the EQ for 5 minutes after Keep it, else the new EQ)",
          uses and words and off[0] == "off" and on[0] == "on" and both == (KEY, KEY) and between == "_trying.txt",
          (both, message, tip, between, file, kept))


def test_picture_of_the_longest_message(eq_screen, result, tmp_path, check, monkeypatch):
    """The longest form of the held words (an EQ for 5 minutes on one device, the EQ off to compare on a second) in
    the main window's message bubble (bubble.Messages), light and dark: the words show fully, in the window."""
    from PySide6.QtWidgets import QMainWindow

    from helpers import qt
    from ui import bubble, winsys
    page, sw, said = eq_screen.page, eq_screen.sw, eq_screen.said
    _two_devices(sw, monkeypatch)
    try:
        _profiles(sw, str(tmp_path), ("Daily", {KEY: "on", KEY2: "on"}))
        try:
            page.start_trial(KEY)
            sw.compare_toggle(KEY2)
            page._fill_use_menu()
            _update(page, "Daily").trigger()
            message = said[-1]
        finally:
            sw.end_trial()
            sw.compare_end()
    finally:
        _apart(sw, monkeypatch)
    host = QMainWindow()
    host.resize(1100, 760)
    host.show()
    seen = []
    try:
        monkeypatch.setattr(winsys, "idle_ms", lambda: 10 ** 9)  # (no recent use: the bubble at the window's bottom)
        messages = bubble.Messages(host)
        for name, theme_on in (("light", qt.light), ("dark", qt.dark)):
            theme_on(eq_screen.qapp)
            messages.say(message, undo=lambda: None)
            qt.pump(100)
            b, label = messages.bubble, messages.text
            path = str(tmp_path / f"update-message-two-groups-{name}.png")
            host.grab().save(path)
            seen.append((name, label.text() == message, label.heightForWidth(label.width()) <= label.height(),
                         host.rect().contains(b.geometry()), b.undo_btn.isVisible(), path))
    finally:
        qt.light(eq_screen.qapp)
        host.close()
        host.deleteLater()
        qt.pump(50)
    check("update a profile: the longest message (two held groups) shows fully in its bubble in light and dark: all "
          "words, no cut line, in the window, with Undo",
          message.count("Headset (EarPods)") == 2 and message.count("Speakers (Realtek)") == 2
          and all(s[1:5] == (True, True, True, True) for s in seen) and len(seen) == 2, (message, seen))
