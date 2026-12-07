"""The layout of Devices, Profiles and Settings after the UI audit (2026-11-08, the user's selections): the device's
name, condition and Rename… in one card; each profile on two lines; Make an EQ in Add a profile's menu; Profiles'
general commands first, a line, then those for a profile, and a gray line in its empty table; Settings' cards in two
columns on a wide window (2026-12-06), the APO card's condition first with its symbol, Add AutoEQ Studio to APO… in the accent."""
import os

from helpers import qt

KEY = "Headset|EarPods"


def _profile(w, name):
    path = os.path.join(w.top, name + ".txt")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("Preamp: -3 dB\nFilter 1: ON PK Fc 1000 Hz Gain 3 dB Q 1\n")
    return w.sw.import_profile(path, name)


def test_the_device_card_and_its_rows(devices_window, check):
    from PySide6.QtCore import QPoint
    from PySide6.QtWidgets import QFrame, QLabel, QPushButton, QRadioButton
    w = devices_window
    win, sw = w.win, w.sw
    pid = _profile(w, "Layout check")
    sw.add_to_device(KEY, pid, switch_on=True)
    try:
        win.show()
        win.show_page("devices", remember=False)
        win.selected = KEY
        win.render_all()
        qt.pump(10)
        panel = win.dev_panel
        title = next(lab for lab in panel.findChildren(QLabel) if lab.property("role") == "heading")
        ren = next(b for b in panel.findChildren(QPushButton) if b.text() == "Rename…")
        card = title.parentWidget()
        same_card = isinstance(card, QFrame) and card.property("card") == "true" and ren.parentWidget() is card
        rb = next(b for b in panel.findChildren(QRadioButton) if b.text() == "Layout check")
        data = next(lab for lab in panel.findChildren(QLabel) if lab.text().startswith("1 filter"))
        below = data.mapTo(panel, QPoint(0, 0)).y() >= rb.mapTo(panel, QPoint(0, 0)).y() + rb.height() - 2
        small = data.property("small") == "true"
        add = next(b for b in panel.findChildren(QPushButton) if b.text() == "Add a profile")
        items = [a.text() for a in add.menu().actions() if not a.isSeparator()]
    finally:
        sw.remove_profile(pid)
        win.render_all()
    check("devices: the name, its condition and Rename… are in one card; a profile's data is under its name in small "
          "gray text; Add a profile's menu ends with Import EQ files… and Make an EQ",
          same_card and below and small and items[-2:] == ["Import EQ files…", "Make an EQ"],
          (same_card, below, small, items))


def test_the_card_texts_that_the_text_survey_removed_or_changed(devices_window, check):
    # (the text survey, area 27, 2026-11-24: the Make an EQ row of Add a profile has no tooltip, and the last line of
    # the card has the owner's words, with each hotkey only when it is set)
    from PySide6.QtWidgets import QLabel, QPushButton
    w = devices_window
    win, sw = w.win, w.sw
    kept = {k: sw.s.get(k) for k in ("hotkey", "onoff_hotkey")}
    lines = {}
    try:
        win.show()
        win.show_page("devices", remember=False)
        win.selected = KEY
        win.render_all()
        qt.pump(10)
        add = next(b for b in win.dev_panel.findChildren(QPushButton) if b.text() == "Add a profile")
        make = next(a for a in add.menu().actions() if a.text() == "Make an EQ")
        # (QAction gives its text as its tooltip when none is set; the menu shows no tooltips at all)
        tip = (make.toolTip(), add.menu().toolTipsVisible())
        for hk, onoff in (("Ctrl+Alt+E", "Ctrl+Alt+Space"), ("Ctrl+Alt+E", ""), ("", "")):
            sw.s["hotkey"], sw.s["onoff_hotkey"] = hk, onoff
            win.render_device_panel()
            lines[(hk, onoff)] = next((lab.text() for lab in win.dev_panel.findChildren(QLabel)
                                       if lab.text().startswith("Switch profiles")), None)
    finally:
        sw.s.update(kept)
        win.render_all()
    check("devices: the Make an EQ row has no tooltip; the card's last line has the hotkeys that are set",
          tip == ("Make an EQ", False)
          and lines == {("Ctrl+Alt+E", "Ctrl+Alt+Space"): "Switch profiles in the tray menu or with Ctrl+Alt+E while "
                                                          "active. Ctrl+Alt+Space: EQ off/on.",
                        ("Ctrl+Alt+E", ""): "Switch profiles in the tray menu or with Ctrl+Alt+E while active.",
                        ("", ""): "Switch profiles in the tray menu."}, (tip, lines))


def test_profiles_commands_and_its_empty_table(devices_window, check):
    from PySide6.QtWidgets import QFrame, QPushButton
    w = devices_window
    win = w.win
    win.show()
    win.show_page("profiles", remember=False)
    win.render_profiles()
    qt.pump(10)
    page = win.pages["profiles"]
    row = [b for b in page.findChildren(QPushButton) if b.isVisibleTo(win)] +         [f for f in page.findChildren(QFrame) if f.property("vline") == "true"]
    order = sorted(row, key=lambda b: b.mapTo(win, b.rect().topLeft()).x())
    names = ["|" if not isinstance(b, QPushButton) else b.text() for b in order]
    empty = (win.prof_table.rowCount() == 0, win.prof_empty.label.isVisibleTo(win), win.prof_empty.label.text())
    win.show_page("devices", remember=False)
    check("profiles: Import EQ files… and Open the profiles folder first, a line, then Edit in Make an EQ, Rename… and "
          "Delete… last; an empty table tells the next step in one gray line",
          names == ["Import EQ files…", "Open the profiles folder", "|", "Edit in Make an EQ", "Rename…", "Delete…"]
          and empty[0] and empty[1] and "Import EQ files" in empty[2], (names, empty))


def test_settings_width_and_the_apo_card(devices_window, check):
    w = devices_window
    win = w.win
    win.show()
    win.resize(1500, 800)
    win.show_page("settings", remember=False)
    win.render_settings()
    qt.pump(10)
    cards = win.chk_autostart.parentWidget()
    width, left = cards.width(), cards.mapTo(win, cards.rect().topLeft()).x()
    from PySide6.QtWidgets import QGroupBox
    apo, keys = win.apo_state.parentWidget(), win.hotkey_edit.parentWidget()
    titles = [b.title() for b in win.pages["settings"].findChildren(QGroupBox)]
    place = lambda c: (c.mapTo(win, c.rect().topLeft()).x(), c.mapTo(win, c.rect().topLeft()).y(), c.width(),
                       c.height())
    seen = {}
    for name, wide in (("wide", 1500), ("very wide", 2400), ("narrow", 900)):
        win.resize(wide, 800)
        qt.pump(30)
        seen[name] = (place(cards), place(keys), place(apo))
    win.resize(1500, 800)
    qt.pump(30)
    state = (win.apo_state.text(), win.apo_state.property("role"), win.apo_mark.isVisibleTo(win),
             win.btn_setup.property("primary"), win.apo_path.text())
    win.resize(1040, 760)
    win.show_page("devices", remember=False)
    (a, k, o), (a2, _k2, o2), (a1, k1, o1) = seen["wide"], seen["very wide"], seen["narrow"]
    # (the user, 2026-12-06: one column of 900 px left the right half of a wide window empty)
    check("settings: four cards (Backup is in Your files, the version in AutoEQ Studio: each had a card)",
          titles == ["AutoEQ Studio", "Hotkeys", "Equalizer APO", "Your files"]
          and win.btn_backup.parentWidget() is win.btn_files_open.parentWidget(), titles)
    check("settings: on a wide window the cards are in rows of two that fill it, the two of a row equally wide and "
          "high (AutoEQ Studio and Hotkeys, then Equalizer APO under AutoEQ Studio); on a very wide one a column is "
          "at most 900 px; on a narrow one all cards are in one column",
          a[0] == o[0] <= 20 and k[1] == a[1] and k[0] == a[0] + a[2] + 12 and a[2:] == k[2:] and o[1] > a[1] + a[3]
          and 1500 - 40 <= k[0] + k[2] <= 1500 and a2[2] == o2[2] == 900
          and a1[0] == k1[0] == o1[0] and a1[1] < k1[1] < o1[1] and a1[2] == o1[2] <= 900, seen)
    check("settings: the cards are at the left; the APO card says its condition "
          "first (a warning while APO does not use AutoEQ Studio), the folder under it, Add… in the accent",
          width <= 900 and left <= 20 and state[0] == "Not connected to Equalizer APO" and state[1] == "warn"
          and state[2] and state[3] == "true" and state[4].startswith("Config folder:"), (width, left, state))
