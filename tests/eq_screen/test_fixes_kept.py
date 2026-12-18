"""Make an EQ and its windows: small corrections that no other test holds. Each test here failed with its correction
taken out of the app (reports of 2026-12-17: every correction of the year taken out in turn)."""
from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QPushButton

from helpers import qt


def _enter_on(window, button):
    """How many times `button` was clicked by Enter with the focus on it (the window gets the key, as it does when
    the button leaves it: a footer's buttons do not take Enter themselves)."""
    clicks = []
    button.clicked.connect(lambda *_a: clicks.append(1))
    button.setFocus()
    on_it = window.focusWidget() is button
    window.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Return, Qt.NoModifier))
    return on_it, len(clicks)


def test_enter_presses_the_focused_button(eq_screen, monkeypatch, check):
    # (as in Windows: in Find… and in Which measurement to use, Enter on Close, Sources… or Search did nothing)
    from ui import compare_window
    from ui.picker import Picker
    page = eq_screen.page
    monkeypatch.setattr(compare_window.CompareWindow, "search_measurements", lambda self, auto=False: None)
    pk, cw = Picker(page, "measurement"), compare_window.CompareWindow(page)
    seen = {}
    try:
        for name, w, text in (("Find…", pk, "Sources…"), ("Which measurement", cw, "Search")):
            monkeypatch.setattr(type(w), "open_sources", lambda self: None, raising=False)
            w.show()
            qt.pump(50)
            button = next(b for b in w.findChildren(QPushButton) if b.text() == text and b.isVisible())
            button.setEnabled(True)
            seen[name] = _enter_on(w, button)
    finally:
        for w in (pk, cw):
            w.reject()
            w.deleteLater()
        qt.pump(50)
    check("ui: Enter presses the button that has the focus, in Find… and in Which measurement to use",
          seen == {"Find…": (True, 1), "Which measurement": (True, 1)}, seen)


def test_find_says_a_file_problem_in_its_own_line(eq_screen, monkeypatch, check):
    # (a file's tick in Find…: a problem was said in the page's line, behind the window)
    from ui.picker import Picker
    page = eq_screen.page
    pk = Picker(page, "measurement")
    asked = []
    was = list(page.S["files"]["excluded"])
    monkeypatch.setattr(page, "save_files", lambda **k: asked.append(k))
    try:
        pk.toggle_file("A file of the test.csv", False)
        said = [(sorted(k), k.get("say") == pk.footer.say, k.get("after") == pk.render) for k in asked]
    finally:
        page.S["files"]["excluded"] = was
        pk.reject()
        pk.deleteLater()
        qt.pump(50)
    check("ui: a file's tick in Find… saves the files with Find…'s own line for a problem",
          said == [(["after", "say"], True, True)], said)


def test_an_answer_for_a_page_that_has_gone_is_dropped(eq_screen, monkeypatch, check):
    # (the saved files' and the shown curves' answers come from a thread: after the page was closed and deleted, they
    # ran on it. Each such call names the page as its owner, ui.tasks.background)
    from ui import tasks
    page = eq_screen.page
    owners = []
    monkeypatch.setattr(tasks, "background", lambda fn, done, owner=None: owners.append(owner))
    was = dict(page.preview_bodies)
    try:
        page.save_files()
        page.preview_bodies = {"a curve of the test": {"src": "app", "kind": "target", "names": ["x.csv"]}}
        page.refresh_previews()
    finally:
        page.preview_bodies = was
    check("ui: the saving of the files in use and the curves worked out again are the page's: their answers are "
          "dropped when the page has gone", owners == [page, page], owners)


def test_the_names_of_devices_can_come_one_at_a_time(check):
    # (first_names measures and cuts the names: a caller gives them as they come, not always as a list)
    from ui.eq_page_parts import first_names
    said = [first_names((n for n in names), 3) for names in (("A", "B"), ("A", "B", "C", "D", "E"))]
    check("Make an EQ: the names of devices given one at a time read as a list does",
          said == [first_names(["A", "B"], 3), first_names(["A", "B", "C", "D", "E"], 3)] and "2 more devices" in said[1],
          said)


def test_small_things_of_the_page_that_a_correction_set(eq_screen, check):
    # (the words in the middle of the empty EQ graph in two lines on a narrow graph, never cut; the words of each
    # tick box of Limits in the box itself, where a screen reader reads them)
    from PySide6.QtWidgets import QCheckBox
    page = eq_screen.page
    boxes = page.settings.adv_form.findChildren(QCheckBox)
    check("Make an EQ: the empty graph's words wrap; every tick box of Limits has its words",
          page.eq_empty.wordWrap() and boxes and all(b.text() for b in boxes),
          (page.eq_empty.wordWrap(), [b.text() for b in boxes]))


def test_a_look_at_the_folder_before_its_files_are_known(tmp_path, check):
    # (the wait for a picture looks at the folder in a thread: before the first look has told which files were
    # there, or when the folder cannot be read, nothing is new)
    from PySide6.QtGui import QImage
    from ui import picture_wait
    img = QImage(8, 8, QImage.Format_RGB32)
    img.fill(0xFFFFFF)
    img.save(str(tmp_path / "graph.png"))
    seen = [picture_wait.new_picture(str(tmp_path), None, {}, {}),
            picture_wait.new_picture(str(tmp_path / "no such folder"), {}, {}, {})]
    check("picture wait: no picture is new while the folder's files are not known, or the folder cannot be read",
          seen == [(None, False), (None, False)], seen)


def test_the_wait_for_a_picture_without_a_folder(eq_screen, monkeypatch, check):
    # (with no folder to look at, the window has no line for the folder's path: its description for a screen reader
    # is made without it. And the window gets its height when it shows)
    from ui import picture_wait
    from ui.picker import Picker
    monkeypatch.setattr(picture_wait, "downloads_folder", lambda: "")
    fits = []
    real = picture_wait.PictureWait.fit_height
    monkeypatch.setattr(picture_wait.PictureWait, "fit_height", lambda self: (fits.append(1), real(self))[1])
    pk = Picker(eq_screen.page, "measurement")
    pk.show()
    wait = None
    try:
        wait = picture_wait.PictureWait(pk, {"name": "Truthear Gate", "site": "Hangout.Audio 5128"})
        wait._started = True  # (no wait started: only the window)
        wait.show()
        qt.pump(100)
        seen = (wait.path, bool(wait.accessibleDescription()), len(fits) >= 1)
    finally:
        if wait is not None:
            wait.close()
        pk.close()
        qt.pump(50)
    check("picture wait: with no folder to look at, the window has no path line and is made whole; it gets its "
          "height when it shows", seen == (None, True, True), seen)


def test_the_line_of_a_best_fit_result(eq_screen, check):
    # (what a result is, in a line: its filters, the largest Q and gain; from your filters, how many are yours)
    page = eq_screen.page
    run = {"mode": "best_fit"}
    said = [page.run_label(run, {"n_filters": 5, "q_max": 2, "gain_max": 6, **more})
            for more in ({}, {"yours": 2, "keep": True, "rows": 3}, {"n_filters": 1})]
    check("Make an EQ: a Best fit result's line names its filters, Q and gain, and your filters first",
          said == ["5 filters, Q ≤ 2, gain ≤ +6 dB", "your 2 + 3 added · 5 filters, Q ≤ 2, gain ≤ +6 dB",
                   "1 filter, Q ≤ 2, gain ≤ +6 dB"], said)


def test_the_automatic_settings_switched_load_the_curves_again(eq_screen, check):
    # (the end of the fit range depends on the automatic settings: switched on or off, the curves and their analysis
    # are made again, as for a change of a setting that the curves use)
    page = eq_screen.page
    asked = []
    real = page.changed
    page.changed = lambda *a, **k: (asked.append(k.get("curves")), real(*a, **k))[1]
    was = page.S["auto"]["enabled"]
    try:
        page.settings.auto_switched(not was)
        page.settings.auto_switched(was)
    finally:
        del page.changed
        qt.pump(100)
    check("Make an EQ: the automatic settings switched on or off load the curves again",
          asked.count(True) >= 2 and page.S["auto"]["enabled"] == was, (asked, was))
