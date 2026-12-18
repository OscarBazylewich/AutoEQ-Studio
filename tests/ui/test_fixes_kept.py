"""The window (ui\\window.py and its screens): small corrections that no other test holds. Each test here failed with
its correction taken out of the app (reports of 2026-12-17: every correction of the year taken out in turn)."""
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QWidget

from helpers import qt


def test_a_screens_cards_start_14_px_under_the_top_bar(qapp, check):
    from ui.window import Window
    holder = Window._padded(QWidget())
    m = holder.layout().contentsMargins()
    got = (m.left(), m.top(), m.right(), m.bottom())
    holder.deleteLater()
    check("window: a screen's room round its cards is 14 px on each side, the top too (as Make an EQ's page)",
          got == (14, 14, 14, 14), got)


def test_windows_asks_the_title_bars_native_part(devices_window, check):
    # (off the screen the window has no native part, so no test went through this call: it named a function that
    # the native part does not have)
    win = devices_window.win
    asked = []

    class Native:
        def handle(self, message):
            asked.append(message)
            return True, 7
    was = win._native
    win._native = Native()
    try:
        answer = win.nativeEvent(b"windows_generic_MSG", 123)
    finally:
        win._native = was
    check("window: a message of Windows goes to the title bar's native part, and its answer is the window's",
          tuple(answer) == (True, 7) and asked == [123], (answer, asked))


def test_make_an_eq_ahead_waits_its_whole_time_again(devices_window, check):
    # (the timer that makes Make an EQ ahead is also started for 200 ms, while the PC is in use: started again with
    # no time given, it kept the 200 ms)
    win = devices_window.win
    timer = win._ahead_timer
    was = (win._ahead_ok, win.eq_page)
    try:
        timer.start(200)
        timer.stop()
        win.eq_page = None
        win.allow_preload(lambda: False)
        got = (timer.isActive(), timer.interval())
    finally:
        timer.stop()
        timer.setInterval(win.AHEAD_MS)
        win.nav["eq"].removeEventFilter(win)
        win._ahead_ok, win.eq_page = was
    check("window: Make an EQ is made ahead a whole second after the window shows, also after a shorter wait",
          got == (True, win.AHEAD_MS) and win.AHEAD_MS == 1000, got)


def test_rename_in_profiles_asks_in_the_apps_window(devices_window, monkeypatch, check, tmp_path):
    from ui import window_parts
    win, sw = devices_window.win, devices_window.sw
    path = tmp_path / "To rename.txt"
    path.write_text("Preamp: -2 dB\nFilter 1: ON PK Fc 900 Hz Gain 2 dB Q 1\n", encoding="utf-8")
    pid = sw.import_profile(str(path))
    asked = []
    monkeypatch.setattr(window_parts, "ask_text", lambda *a, **k: asked.append(a[1:5]) or ("Evening", True))
    monkeypatch.setattr(win, "_selected_profile", lambda: pid)
    try:
        win._rename_profile()
        name = sw.profile_name(pid)
    finally:
        sw.remove_profile(pid)
        win.render_all()
        qt.pump(20)
    check("window: Rename in Profiles asks for the name in the app's own window (its box, the profile's name in it, "
          "the button Rename) and gives the profile the name typed",
          asked == [("Rename the profile", "Its name", "To rename", "Rename")] and name == "Evening", (asked, name))


def test_a_devices_dot_is_in_the_themes_colour(qapp, check):
    from ui import icons, theme
    seen = {}
    try:
        for look, dark in (("light", False), ("dark", True)):
            theme.apply(qapp, dark=dark)
            for kind in icons.DOTS:
                image = icons.dot(kind, 12).pixmap(12, 12).toImage()
                seen[look, kind] = (image.pixelColor(6, 6).name(), QColor(icons.dot_colour(kind, theme.tokens())).name())
    finally:
        qt.light(qapp)
    check("icons: a device's dot as an icon has the colour of its kind in the theme of the moment, light and dark",
          len(seen) == 6 and all(a == b for a, b in seen.values())
          and seen["light", "playing"] != seen["dark", "playing"], seen)


def test_a_hotkey_box_emptied_after_typing_asks_for_no_hotkey(devices_window, qapp, check):
    # (the box is watched while a key is typed: Qt empties it at the first key press, and that is no change. When
    # the typing has ended, the box emptied again asks for no hotkey; the watch stayed on "typing" after a key)
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QKeyEvent, QKeySequence
    win, sw = devices_window.win, devices_window.sw
    e = win.hotkey_edit
    was = sw.s.get("hotkey")
    got = []
    win.hotkey_changed.connect(got.append)
    try:
        win._show_key(e, "Ctrl+Alt+7")
        qapp.sendEvent(e, QKeyEvent(QEvent.KeyPress, Qt.Key_Control, Qt.ControlModifier))
        qapp.sendEvent(e, QKeyEvent(QEvent.KeyRelease, Qt.Key_Control, Qt.NoModifier))
        e.editingFinished.emit()  # (the typing ended with no key: the key before stays)
        kept = (e.keySequence().toString(QKeySequence.PortableText), list(got))
        e.clear()
        asked = list(got)
    finally:
        win.hotkey_changed.disconnect(got.append)
        sw.s["hotkey"] = was
        win._show_key(e, was or "")
    check("settings: a hotkey box emptied when the typing has ended asks for no hotkey",
          kept == ("Ctrl+Alt+7", []) and asked == [""], (kept, asked))


def test_a_section_heading_in_a_card_is_bold(qapp, check):
    # (a card's rule gives its labels the weight 400: the heading of a section in a card was plain. A rule of the
    # same kind, for a section in a card, gives it 600 again)
    import re
    from ui import theme
    sheet = " ".join(theme._stylesheet(theme.tokens()).split())
    plain = re.search(r"QGroupBox QLabel, QFrame\[card\] QLabel \{[^}]*font-weight: 400", sheet)
    bold = re.search(r'QGroupBox QLabel\[role="section"\], QFrame\[card\] QLabel\[role="section"\] \{ font-weight: 600', sheet)
    check("theme: a section's heading in a card has the weight 600, after the rule that makes a card's labels plain",
          plain and bold and plain.start() < bold.start(), (bool(plain), bool(bold), len(sheet)))
