"""The window's screens by the UI rules (2026-10-27; the rules are .claude\\notes\\UI-RULES.md, on the developer's
PC): the tray menu's order (Open first, Quit last, a trial's words as its bar's), a profile taken off a device with
Undo (back in its place, on only if it was), Online / Offline one width either way, the banner's website asked for
while offline said in the window's line, Settings' hotkeys lined up as a form, and deleting a profile asked with No
the default. On the ui folder's window (tests\\ui\\conftest.py's devices_window: a stand-in APO folder and
devices)."""
import os
import time
import types

from helpers import qt

KEY = "Headset|EarPods"


def _profile(w, name):
    path = os.path.join(w.top, name + ".txt")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("Preamp: -3 dB\nFilter 1: ON PK Fc 1000 Hz Gain 3 dB Q 1\n")
    return w.sw.import_profile(path, name)


def test_the_tray_menu_open_first_quit_last(devices_window, check):
    from PySide6.QtCore import QCoreApplication, QEvent
    from PySide6.QtWidgets import QMenu
    from ui.app import App
    w = devices_window
    fake = types.SimpleNamespace(sw=w.sw, menu=QMenu(), win=w.win, on_onoff=lambda: None,
                                 end_trial=lambda keep=False: None, switch=lambda key, pid: None, quit=lambda: None)
    try:
        App.build_menu(fake)
        items = [a.text() for a in fake.menu.actions() if not a.isSeparator()]
        default = fake.menu.defaultAction().text() if fake.menu.defaultAction() else None
        w.sw.trial = {"key": KEY, "name": "Bright", "until": time.time() + 200}
        App.build_menu(fake)
        trial = [a.text() for a in fake.menu.actions() if not a.isSeparator()]
    finally:
        w.sw.trial = None
        fake.menu.deleteLater()  # (now: its actions' call-backs hold the stand-in, a loop the collector would find)
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    check("tray: Open AutoEQ Studio first and in bold (the icon's own click, as Windows' tray menus), Quit alone at the "
          "end; a trial's items say Keep it and Stop now, as its bar does",
          items[:1] == ["Open AutoEQ Studio"] and default == "Open AutoEQ Studio" and items[-1:] == ["Exit AutoEQ Studio"]
          and "Keep it" in trial and "Don't keep it" in trial and "Stop trying" not in trial, (items, default, trial))


def test_the_tray_texts(devices_window, check):
    """The words of the tray (the text survey, 2026-11-24): the 5-minute line of the menu (the time left; the device's
    name when it isn't the active one), the 5-minute item with no tooltip of its own, the icon's tooltip on 3 lines,
    and the notices after Keep it and after the 5 minutes."""
    import re

    from PySide6.QtCore import QCoreApplication, QEvent
    from PySide6.QtWidgets import QMenu
    from ui.app import App, trial_words
    w = devices_window
    sw = w.sw
    tips = []
    fake = types.SimpleNamespace(sw=sw, menu=QMenu(), win=w.win, on_onoff=lambda: None,
                                 end_trial=lambda keep=False: None, switch=lambda key, pid: None, quit=lambda: None,
                                 tray=types.SimpleNamespace(setIcon=lambda icon: None, setToolTip=tips.append))
    fake.eq_text = lambda rec: App.eq_text(fake, rec)
    try:
        sw.trial = {"key": KEY, "name": "Bright", "until": time.time() + 200}
        App.build_menu(fake)
        item = next(a for a in fake.menu.actions() if a.text() == "5-min preview: Bright")
        own_tip = item.toolTip() != item.text()  # (Qt gives an action with no tooltip of its own its text)
        line, elsewhere = trial_words(sw, KEY), trial_words(sw, "Other|Device")
        App.update_tray_icon(fake)
        sw.trial = None
        sw.compare = {"key": KEY, "matched": True, "db": -2.0, "louder": False, "complete": True}
        App.update_tray_icon(fake)
        sw.compare["matched"] = False
        plain = App.eq_text(fake, sw.record(KEY))
    finally:
        sw.trial = sw.compare = None
        fake.menu.deleteLater()  # (now: its actions' call-backs hold the stand-in, a loop the collector would find)
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    # (Keep it and the time up, on a stand-in switcher: the real one needs APO on the device)
    said, rec = [], {"label": "Headset", "profiles": ["p"], "active": "p"}
    stand_in = types.SimpleNamespace(compare=None, record=lambda key: rec, profile_name=lambda pid: "Daily" if pid else None,
                                     s={"notify": True})
    stand_in.end_trial = lambda keep: setattr(stand_in, "trial", None)
    notices = types.SimpleNamespace(sw=stand_in, tray_message=lambda title, text: said.append(text))
    notices.eq_text = lambda r: App.eq_text(notices, r)
    for keep in (True, False):
        stand_in.trial = {"key": KEY, "name": "Bright"}
        App.end_trial(notices, keep)
    # (the wording audit, 2026-11-30: with "Show a notification when the EQ changes" cleared, these two still showed)
    stand_in.s["notify"], told = False, len(said)
    for keep in (True, False):
        stand_in.trial = {"key": KEY, "name": "Bright"}
        App.end_trial(notices, keep)
    quiet = (len(said) == told, stand_in.trial)
    check("tray: the 5-minute line says the time left (and the device when it isn't the active one), the 5-minute "
          "item has no tooltip of its own, the icon's tooltip has the device and its EQ on lines of their own, and "
          "the notices after Keep it and after the 5 minutes use the survey's words",
          re.fullmatch(r"5-min preview: [0-3]:[0-5]\d left", line) is not None
          and re.fullmatch(r"5-min preview on Headset \(EarPods\): [0-3]:[0-5]\d left", elsewhere) is not None
          and not own_tip
          and tips == ["AutoEQ Studio\nHeadset (EarPods)\n5-min preview: Bright",
                       "AutoEQ Studio\nHeadset (EarPods)\nCompare: EQ off (same level)"]
          and plain == "Compare: EQ off"
          and said == ["Saved “Bright” as a profile", "5-min preview “Bright” ended. EQ: Daily."],
          (line, elsewhere, own_tip, tips, plain, said))
    check("tray: with the notifications off, the end of an EQ used for 5 minutes shows none either (and the EQ's "
          "5 minutes do end)", quiet == (True, None), quiet)


def test_a_level_match_that_was_skipped_is_not_called_the_same_level(devices_window, check):
    # (the wording audit, 2026-11-30: an EQ louder than no EQ is not matched, "off" is never turned up; the compare
    # bar and the tray said "same level" then)
    from ui.app import App
    w = devices_window
    sw = w.sw
    fake = types.SimpleNamespace(sw=sw)
    try:
        sw.compare = {"key": KEY, "matched": True, "db": 0.0, "louder": True, "complete": True}
        w.win.render_compare()
        skipped = (w.win.compare_text.text(), App.eq_text(fake, sw.record(KEY)))
        sw.compare = {"key": KEY, "matched": True, "db": 0.0, "louder": False, "complete": True}
        w.win.render_compare()
        same = (w.win.compare_text.text(), App.eq_text(fake, sw.record(KEY)))
    finally:
        sw.compare = None
        w.win.render_compare()
    check("compare: an EQ louder than no EQ (the level match skipped) is said so in the bar and in the tray, not "
          "“same level”", "level match skipped to avoid clipping" in skipped[0] and "same level" not in skipped[0]
          and skipped[1] == "Compare: EQ off (level match skipped)", skipped)
    check("compare: an EQ as loud as no EQ still says “same level”",
          "same level" in same[0] and same[1] == "Compare: EQ off (same level)", same)


def test_the_trays_add_a_profile_opens_devices_on_the_playing_device(devices_window, check):
    # (the wording audit, 2026-11-30: the item is under the playing device's name, and Devices opened on the device
    # clicked last)
    from PySide6.QtCore import QCoreApplication, QEvent
    from PySide6.QtWidgets import QMenu
    from ui.app import App
    w = devices_window
    sw, rec = w.sw, w.sw.record(KEY)
    other = next(d.key for d in sw.devices if d.key != KEY)
    asked, had, was = [], list(rec["profiles"]), w.win.selected
    fake = types.SimpleNamespace(sw=sw, menu=QMenu(), win=w.win, on_onoff=lambda: None,
                                 end_trial=lambda keep=False: None, switch=lambda key, pid: None, quit=lambda: None,
                                 add_profile_for=asked.append)
    try:
        rec["profiles"] = []  # (the item shows for a playing device with no profile)
        App.build_menu(fake)
        item = next((a for a in fake.menu.actions() if a.text() == "Add a profile…"), None)
        if item is not None:
            item.trigger()
        w.win.selected = other
        App.add_profile_for(types.SimpleNamespace(win=w.win), KEY)
        qt.pump(50)
        on = w.win.selected
    finally:
        rec["profiles"] = had
        w.win.selected = was
        w.win.render_all()
        fake.menu.deleteLater()  # (now: its actions' call-backs hold the stand-in, a loop the collector would find)
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    check("tray: Add a profile…, under the playing device, asks for Devices on that device, and Devices then shows "
          "it, not the device clicked last", item is not None and asked == [KEY] and on == KEY, (asked, on, other))


def _ink_box(img, x0, x1, y0, y1, ink):
    """The box around the pixels near the colour `ink` in that part of the picture, from (x0, y0), or None."""
    from PySide6.QtGui import QColor
    near = lambda c: sum(abs(a - b) for a, b in zip(c.getRgb()[:3], ink.getRgb()[:3])) < 120
    pts = [(x, y) for x in range(x0, x1) for y in range(y0, y1) if near(QColor(img.pixel(x, y)))]
    if not pts:
        return None
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs) - x0, max(xs) - x0, min(ys) - y0, max(ys) - y0


def test_the_tray_marks_its_eq_with_a_dot(devices_window, qapp, check):
    # (UI-RULES 33: in a menu, one of a group (a device's EQs in the tray) has a dot; a type or an on/off item has a
    # check mark. The tray's EQ in use had the check mark of "EQ off, to compare": faults-seen.md, 2026-11-27)
    from PySide6.QtCore import QCoreApplication, QEvent
    from PySide6.QtGui import QAction, QActionGroup, QColor
    from PySide6.QtWidgets import QMenu
    from ui import theme_sheet, theme_tokens
    from ui.app import App
    w = devices_window
    fake = types.SimpleNamespace(sw=w.sw, menu=QMenu(), win=w.win, on_onoff=lambda: None,
                                 end_trial=lambda keep=False: None, switch=lambda key, pid: None, quit=lambda: None)
    m = QMenu()
    try:
        App.build_menu(fake)
        eqs = [a for a in fake.menu.actions() if a.text() == "Off" or a.text() in
               [w.sw.profile_name(p) for p in w.sw.record(KEY)["profiles"]]]
        grouped = bool(eqs) and all(a.actionGroup() is not None and a.actionGroup().isExclusive() for a in eqs)
        # (a menu as the tray's: an item of an exclusive group, and an on/off item, both ticked)
        one = QAction("One of a group", m, checkable=True)
        group = QActionGroup(m)
        group.setExclusive(True)
        one.setActionGroup(group)
        one.setChecked(True)
        on = QAction("On or off", m, checkable=True)
        on.setChecked(True)
        m.addAction(one)
        m.addAction(on)
        # (the menus' part of the app's stylesheet on this menu only: this process's window has no theme. Without a
        # stylesheet, Qt's Fusion draws the dot itself; the stylesheet's menus drew a check mark for both)
        t = theme_tokens.build(False, theme_tokens.DEFAULT_ACCENT)
        m.setStyleSheet(theme_sheet.scroll_areas_and_menus(t, {"chevron_right": ""}))
        m.adjustSize()
        img = m.grab().toImage()
        rows = [m.actionGeometry(a) for a in (one, on)]
        marks = [_ink_box(img, 2, 26, r.top() + 2, r.bottom() - 1, QColor(t["ink"])) for r in rows]
    finally:
        for menu in (fake.menu, m):
            menu.deleteLater()  # (now: its actions' call-backs hold the stand-in, a loop the collector would find)
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    dot, tick = marks
    round_dot = dot is not None and abs((dot[1] - dot[0]) - (dot[3] - dot[2])) <= 1 and 4 <= dot[1] - dot[0] <= 9
    check("tray: the device's EQs are one group, and its chosen one has a round dot, not the check mark of an on/off "
          "item (UI-RULES 33)", grouped and round_dot and tick is not None and dot != tick, (grouped, marks))


def test_a_profile_taken_off_a_device_comes_back_with_undo(devices_window, qapp, check):
    from PySide6.QtWidgets import QToolButton
    w = devices_window
    win, sw = w.win, w.sw
    first, second = _profile(w, "First"), _profile(w, "Second")
    sw.add_to_device(KEY, first, switch_on=False)
    sw.add_to_device(KEY, second, switch_on=False)
    sw.set_active(KEY, None)
    before = list(sw.record(KEY)["profiles"])
    try:
        win.show_page("devices", remember=False)
        win.render_all()
        qapp.processEvents()

        def cross(name):
            return next((b for b in win.dev_panel.findChildren(QToolButton)
                         if b.accessibleName() == f"Remove {name} from this device"), None)
        cross("First").click()
        off = (first in sw.record(KEY)["profiles"], win.message.text.text(), win.message.undo_btn.isVisibleTo(win))
        win.message.undo_btn.click()
        back = (sw.record(KEY)["profiles"] == before, sw.record(KEY)["active"], win.message.text.text())
        # (a profile deleted in Profiles meanwhile: Undo says so, and puts nothing back)
        win.render_all()
        qapp.processEvents()
        cross("Second").click()
        sw.remove_profile(second)
        win.message.undo_btn.click()
        gone = win.message.text.text()
    finally:
        for pid in (first, second):
            sw.remove_profile(pid)
        win.render_all()
    check("devices: a profile's ✕ removes it from the device and says so with Undo in a bubble; Undo puts it "
          "back in its place, the device's EQ as it was (Off stays off); deleted meanwhile, Undo says so",
          off == (False, "Removed “First” from this device", True) and back == (True, None, "")
          and "Can't undo" in gone, (off, back, before, gone))


def test_online_offline_one_width(devices_window, online, check):
    import net
    win = devices_window.win
    qt.pump(30)
    on = win.online_btn.geometry()
    win.online_btn.click()
    qt.pump(30)
    off = (win.online_btn.geometry(), net.offline())
    win.online_btn.click()
    qt.pump(30)
    check("window: Online / Offline is as wide either way, its words whole (the buttons beside it stay put as it's "
          "switched)", off == (on, True) and win.online_btn.width() >= win.online_btn.sizeHint().width(), (on, off))


def test_the_banners_website_offline_said_in_the_line(devices_window, monkeypatch, check):
    import net
    from PySide6.QtGui import QDesktopServices
    from switcher.apo import Apo
    win = devices_window.win
    opened = []
    monkeypatch.setattr(QDesktopServices, "openUrl", staticmethod(lambda url: opened.append(url)))
    monkeypatch.setattr(Apo, "found", property(lambda self: False))
    win.show_page("devices", remember=False)
    win.render_banner()
    b = win.banner_btn
    look = (b.text(), b.isEnabled(), b.icon().isNull(), b.property("primary"))
    b.click()
    said = win.message.text.text()
    monkeypatch.undo()
    win.render_all()
    check("window: the banner's Get Equalizer APO is plain, with its symbol (a notice's action), and stays on while "
          "offline: clicked, it says so in a bubble, nothing opened",
          net.offline() and look == ("Get Equalizer APO", True, False, None) and opened == []
          and said == "Offline: switch to Online to open websites", (look, said, opened))


def test_settings_hotkeys_lined_up_as_a_form(devices_window, check):
    from PySide6.QtCore import QPoint
    from PySide6.QtWidgets import QPushButton
    win = devices_window.win
    win.show_page("settings", remember=False)
    qt.pump(30)
    try:
        boxes = [e.mapTo(win, QPoint(0, 0)).x() for e in (win.hotkey_edit, win.onoff_edit, win.chk_matched)]
        clears = [b.text() for b in win.pages["settings"].findChildren(QPushButton) if b.text() == "Clear"]
        in_box = [e.isClearButtonEnabled() for e in (win.hotkey_edit, win.onoff_edit)]
    finally:
        win.show_page("devices", remember=False)
    # (the UI audit, 2026-11-08: Clear is a ✕ in each box, as the search boxes have; the Clear buttons went)
    check("settings: the two hotkeys as a form, their boxes lined up in one column (Level-matched under them), each "
          "with its ✕ in the box and no Clear button",
          len(set(boxes)) == 1 and clears == [] and in_box == [True, True], (boxes, clears, in_box))


def test_deleting_a_profile_asks_with_no_the_default(devices_window, monkeypatch, check):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QMessageBox
    w = devices_window
    win = w.win
    pid = _profile(w, "Delete me")
    asked = []
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: asked.append(a) or QMessageBox.No))
    try:
        win.render_all()
        t = win.prof_table
        t.selectRow(next(r for r in range(t.rowCount()) if t.item(r, 0).data(Qt.UserRole) == pid))
        next(b for b in win.prof_needs_one if b.text() == "Delete…").click()
        kept = pid in w.sw.profiles()
    finally:
        w.sw.remove_profile(pid)
        win.render_all()
    a = asked[0] if asked else (None,) * 5
    check("profiles: Delete… asks first, the question titled by its command and No its default (the file goes for "
          "good); No keeps the profile",
          len(asked) == 1 and a[1] == "Delete" and "and its file?" in a[2] and a[4] == QMessageBox.No and kept,
          (a[1:], kept))


def test_a_devices_profile_has_rename(devices_window, monkeypatch, check):
    # (the user, 2026-12-01: Rename… for each EQ in Devices, not only in Profiles)
    from PySide6.QtWidgets import QRadioButton, QToolButton
    from ui import help_window, window_parts
    w = devices_window
    win, sw = w.win, w.sw
    path = os.path.join(w.top, "For a rename.txt")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("Preamp: -2 dB\nFilter 1: ON PK Fc 900 Hz Gain 2 dB Q 1\n")
    pid = sw.import_profile(path)
    asked = []
    monkeypatch.setattr(window_parts, "ask_text", lambda *a, **k: asked.append(a[1:5]) or ("Night", True))
    find = lambda kind, place: [b for b in win.findChildren(kind) if b.property("card_place") == place]
    try:
        sw.add_to_device(KEY, pid, switch_on=False)
        win.selected = KEY
        win.render_all()
        qt.pump(20)
        btn = find(QToolButton, f"rename:{pid}")
        first = (len(btn), btn and btn[0].accessibleName(), btn and btn[0].toolTip(), btn and not btn[0].icon().isNull(),
                 bool(btn and help_window.entry_of_widget(btn[0])))
        btn[0].click()
        qt.pump(20)
        row = find(QRadioButton, f"profile:{pid}")
        after = (sw.profile_name(pid), row and row[0].text(), sw.profiles()[pid]["file"])
        again = find(QToolButton, f"rename:{pid}")
        named = again and again[0].accessibleName()
    finally:
        sw.remove_profile(pid)
        win.render_all()
    check("devices: each profile's row on a device's card has Rename… (its symbol, with its name, tooltip and Help "
          "entry); it asks as Profiles' Rename… does",
          first == (1, "Rename For a rename", "Rename…", True, True)
          and asked == [("Rename the profile", "Its name", "For a rename", "Rename")], (first, asked))
    check("devices: the answer renames the profile and its file, and the card shows the new name",
          after == ("Night", "Night", "Night.txt") and named == "Rename Night", (after, named))


def test_dialogs_ask_with_windows_11s_band(devices_window, monkeypatch, check):
    # (2026-10-27, the rules' review: the name boxes (Rename…, Save as…) were Qt's own, OK and Cancel at their right,
    # while Paste filters and Set up had Windows 11's band; Set up's words were 18 px from its edges, the others' 24)
    from PySide6.QtWidgets import QDialog, QFrame, QPushButton, QWidget
    from ui import window_parts
    from ui.setup_dialog import SetUpDialog
    seen = {}

    def look(dlg, *a, **k):
        band = dlg.findChild(QFrame, "dialogFooter")
        btns = band.findChildren(QPushButton) if band is not None else []
        body = next(w for w in dlg.findChildren(QWidget) if w.parentWidget() is dlg and w is not band)
        m = body.layout().contentsMargins()
        seen[dlg.windowTitle()] = ([b.text() for b in btns], btns[0].property("primary") if btns else None,
                                   (m.left(), m.top(), m.right()))
        return QDialog.Rejected
    monkeypatch.setattr(QDialog, "exec", look)
    w = devices_window
    w.win.rename_device(KEY)
    window_parts.ask_text(w.win, "Save as a preset", "Name of the preset", "My settings", "Save")
    d = SetUpDialog(w.sw, w.win)
    m = next(x for x in d.findChildren(QWidget) if x.parentWidget() is d and x.objectName() != "dialogFooter")
    setup = (m.layout().contentsMargins().left(), m.layout().contentsMargins().top())
    d.deleteLater()
    check("dialogs: a name asked for (Rename the device, Save as a preset) ends with Windows 11's band, its verb first "
          "in the accent, then Cancel, its words 24 px from the edges, as Paste filters' and Set up's",
          seen.get("Rename the device") == (["Rename", "Cancel"], "true", (24, 24, 24))
          and seen.get("Save as a preset") == (["Save", "Cancel"], "true", (24, 24, 24)) and setup == (24, 24),
          (seen, setup))
