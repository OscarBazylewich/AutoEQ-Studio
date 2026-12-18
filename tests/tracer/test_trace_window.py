"""The tracer's window (ui\\trace_window.py) on Make an EQ, with the app's sample graph: two fingers zooming and
dragging the picture (made-up touch events: no touch screen needed), a curve's name box selected without its rows
rebuilt, saving without a dB value, and Add as measurement.

The last two end the chain on one picture that test_trace_core.py has: each test
here traces the sample again and takes the chain's steps up to it (tracing it takes about half a second). Add as
measurement changes the studio's Measurements: the studio is new again after it (fresh_studio)."""
import os

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, Qt
from PySide6.QtGui import QFocusEvent, QKeyEvent, QMouseEvent
from PySide6.QtWidgets import QApplication, QGestureEvent, QLineEdit, QMessageBox, QPinchGesture

from helpers import eqpage
from ui.trace_window import sample_image

# (what the window reaches through Make an EQ: for app\tools\relevant_tests.py)
COVERS = ("ui.trace_core", "ui.ocr", "ui.eq_page", "eq.service", "eq.inputs")
# (the key of Limits of each value box, as the window makes them)
BOX_LIMITS = {"d1": "trace.db", "d2": "trace.db", "f1": "trace.hz", "f2": "trace.hz", "fmin": "trace.save",
              "fmax": "trace.save"}


def test_two_fingers_zoom_and_drag(eq_screen, monkeypatch, check):
    page = eq_screen.page
    page.open_trace()
    tw = page.tracer
    img, _s = sample_image()
    tw.load_image(img, "Sample IEM")
    eq_screen.wait_for(lambda: not tw.reading, 60)
    st = tw.stage
    st.resize(900, 600)
    v0 = dict(st.view)
    g = QPinchGesture()  # (two fingers, made up)
    g.setScaleFactor(1.5)
    centre = st.mapToGlobal(QPoint(450, 300))
    g.setCenterPoint(QPointF(centre))
    g.setLastCenterPoint(QPointF(centre) - QPointF(10, 0))
    st.event(QGestureEvent([g]))
    v1 = dict(st.view)
    tw.set_tool("trace")
    monkeypatch.setattr(st, "line_at", lambda *_a: None)  # (a finger here, not on a calibration line)
    v_before = dict(st.view)

    def finger(kind, x, y):
        p = QPointF(x, y)
        st.event(QMouseEvent(kind, p, p, QPointF(st.mapToGlobal(p.toPoint())), Qt.LeftButton,
                             Qt.LeftButton if kind != QEvent.MouseButtonRelease else Qt.NoButton, Qt.NoModifier,
                             Qt.MouseEventSynthesizedBySystem))
    finger(QEvent.MouseButtonPress, 300, 300)
    finger(QEvent.MouseMove, 340, 320)
    finger(QEvent.MouseButtonRelease, 340, 320)
    panned = (st.view["ox"] - v_before["ox"], st.view["oy"] - v_before["oy"])
    monkeypatch.undo()  # (the stand-in gone before the window closes)
    tw.close()
    check("tracer: two fingers zoom about their centre and drag the picture; a finger that moves drags it (a tap "
          "would trace)", abs(v1["s"] / v0["s"] - 1.5) < 0.01 and v1["ox"] != v0["ox"]
          and panned == (40, 20), (v0, v1, panned))


def test_name_box_selected_without_rebuilding(eq_screen, check):
    page = eq_screen.page
    page.open_trace()
    tw = page.tracer
    img, _s = sample_image()
    tw.load_image(img, "Sample IEM")
    eq_screen.wait_for(lambda: not tw.reading, 60)
    tw.t.v.update(d1="90", d2="40")
    tw.auto_trace()
    tw.auto_trace()
    rows = list(tw.curve_rows)
    box = rows[0].findChild(QLineEdit)
    QApplication.sendEvent(box, QFocusEvent(QEvent.FocusIn, Qt.MouseFocusReason))
    eq_screen.qapp.processEvents()
    same = tw.curve_rows == rows and tw.t.cur == 0 and not box.isHidden()
    tw.t.v["dashed"] = not tw.dashed.isChecked()
    tw.changed()
    check("review: the tracer: a curve's name box is selected without rebuilding the rows; values it sets show",
          same and tw.dashed.isChecked() == tw.t.v["dashed"], (same, tw.dashed.isChecked(), tw.t.v["dashed"]))
    tw.close()


def test_saving_without_db_value(eq_screen, check):
    # (the sample traced as in the chain: opened, its labels read or the dB values typed, Auto trace three
    # times; then its steps before this check: erased beside the
    # picture, all erased, Undo, Smooth, Undo, Redo. test_trace_core.py checks those)
    tw, _truth, _msgs = eqpage.open_traced_sample(eq_screen)
    t = tw.t
    tw.changed()
    t.erase(-50, 0, -10, t.H)
    t.erase(0, 0, t.W, t.H)
    t.undo()
    t.smooth()
    t.undo()
    t.redo()
    t.undo()
    t.cur = 0
    t.v["d1"] = ""
    tw.update_ui()
    try:
        t.outputs()
        missing = ""
    except ValueError as e:
        missing = str(e)
    check("trace: saving without a dB value says to type it", "Enter all 4 axis line values first" in missing
          and "enter the red dB line values" in tw.save_note.text(), (missing, tw.save_note.text()))
    tw.close()


def test_add_as_measurement(eq_screen, fresh_studio, monkeypatch, check):
    page = eq_screen.page
    # (the two curves the chain's check before this one has: the sample loaded again, its labels' reading waited
    # for, the dB values typed, Auto trace twice: L and R. test_trace_core.py checks
    # their files)
    img, _s = sample_image()
    page.open_trace()
    tw = page.tracer
    t = tw.t
    tw.load_image(img, "Sample IEM")
    eq_screen.wait_for(lambda: not tw.reading, 60)
    t.v.update(d1="90", d2="40")
    t.auto_trace()
    t.auto_trace()
    tw.save("measurement")  # (the gaps of the sample's curves: a bubble at the add button, no box to answer)
    loaded = eq_screen.wait_for(lambda: page.curves is not None and page.curves.get("name") == "Sample IEM", 60)
    check("trace: Add as measurement puts the curves in the app as one device, in use (on the graph)",
          loaded and "Added 2-curve measurement" in tw.save_note.text()
          and [m["name"] for m in page.inputs["measurements"] if m["included"]] == ["Sample IEM L.txt", "Sample IEM R.txt"],
          (tw.save_note.text(), page.graph_title.text()))
    tw.close()


def test_fits_a_small_screen(eq_screen, monkeypatch, check):
    # (it opened 1320 x 860, bigger than a 1920 x 1080 laptop's screen at 150 %
    # (1280 x 672 above the taskbar) and 175 %)
    from helpers import qt
    from ui.trace_window import TraceWindow
    seen = qt.on_screens(monkeypatch, lambda: TraceWindow(eq_screen.page))
    big = seen[qt.BIG_SCREEN]
    check("trace: the tracer's window opens within a laptop's screen at 150 % and 175 % (above the taskbar, its "
          "smallest size too), its parts not squeezed; on a big screen as before (1320 x 860)",
          all(seen[s]["fits"] for s in qt.SMALL_SCREENS) and big["fits"] and big["opens"] == (1320, 860), seen)


def _sample_open(eq_screen, name="Sample IEM"):
    """The tracer on the sample graph, its labels' reading waited for."""
    page = eq_screen.page
    page.open_trace()
    tw = page.tracer
    img, _s = sample_image()
    tw.load_image(img, name)
    eq_screen.wait_for(lambda: not tw.reading, 60)
    return tw


def _key(tw, key, mods=Qt.NoModifier):
    tw.keyPressEvent(QKeyEvent(QEvent.KeyPress, key, mods))


def test_messages_in_sight_on_every_tab(eq_screen, monkeypatch, check):
    # (the message line was in 2 Trace's card, so a value moved to its limit on 1 Axes,
    # an empty clipboard or Remove image said nothing on the other tabs)
    tw = _sample_open(eq_screen)
    eq_screen.qapp.processEvents()
    seen = []
    tw.show_tab(0)
    box = tw.boxes["f2"]
    box.setText("99999999")
    tw.value_left("f2", "trace.hz")
    seen.append(("1 Axes, a value moved to its limit", tw.status.isVisibleTo(tw), tw.status.text()))
    tw.show_tab(2)
    QApplication.clipboard().clear()  # (the off-screen clipboard: Windows' is not touched)
    tw.paste()
    seen.append(("3 Save, an empty clipboard", tw.status.isVisibleTo(tw), tw.status.text()))
    tw.show_tab(1)
    tw.say("A message on 2 Trace.")
    seen.append(("2 Trace", tw.status.isVisibleTo(tw), tw.status.text()))
    tw.show_tab(2)
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.Yes))
    tw.remove_image()
    seen.append(("3 Save, Remove image", tw.status.isVisibleTo(tw), tw.status.text()))
    inside = tw.rect().contains(QRect(tw.status.mapTo(tw, QPoint(0, 0)), tw.status.size()))
    tw.close()
    check("trace: the tracer's messages show on every tab (1 Axes, 2 Trace, 3 Save), inside the window",
          all(shown and text for _w, shown, text in seen) and "Adjusted to" in seen[0][2]
          and "clipboard" in seen[1][2] and "Image removed" in seen[3][2] and inside, (seen, inside))


def test_message_line_words_of_the_tools_and_of_a_wait(eq_screen, check):
    # (the message line does not show the words of the selected tool ("Click a curve to
    # follow it." and the 3 others). A message with no end period is joined to the words of a wait with " · ", one
    # with a period with a space: no period before " · ")
    tw = _sample_open(eq_screen)
    tools = {}
    for key in ("draw", "erase", "pan", "trace"):
        tw.say("A message.")
        tw.set_tool(key)
        tools[key] = tw.status.text()
    joined = []
    tw.reading_graph = True  # (as while the automatic read operates: say() adds its words)
    try:
        for text in ("Image loaded", "No image on clipboard. Copy a graph image first."):
            tw.say(text)
            joined.append(tw.status.text())
    finally:
        tw.reading_graph = False
    tw.close()
    check("trace: a tool selected leaves the message line empty; a message during the automatic read ends with "
          "“Analyzing graph…”, after “ · ” or after the message's period",
          tools == dict.fromkeys(tools, "") and joined == [
              "Image loaded · Analyzing graph…",
              "No image on clipboard. Copy a graph image first. Analyzing graph…"], (tools, joined))


def test_keys_show_their_tab(eq_screen, check):
    # (Ctrl+Z and the arrows changed the curves or a line while another tab showed)
    tw = _sample_open(eq_screen)
    if QApplication.focusWidget() is not None:
        QApplication.focusWidget().clearFocus()  # (a key typed in a box is the box's own)
    tabs = {}
    tw.show_tab(0)
    _key(tw, Qt.Key_Z, Qt.ControlModifier)
    tabs["Ctrl+Z on 1 Axes"] = tw.pages.currentIndex()
    tw.show_tab(2)
    _key(tw, Qt.Key_Y, Qt.ControlModifier)
    tabs["Ctrl+Y on 3 Save"] = tw.pages.currentIndex()
    tw.show_tab(2)
    line = next(k for k in tw.t.cal if k[0] == "y")
    tw.stage.sel_line = line
    was = tw.t.cal[line]
    _key(tw, Qt.Key_Down)
    tabs["Down on 3 Save, a red line selected"] = tw.pages.currentIndex()
    moved = tw.t.cal[line] != was
    tw.stage.sel_line = None
    tw.show_tab(2)
    _key(tw, Qt.Key_F)
    tabs["F on 3 Save (the picture's own)"] = tw.pages.currentIndex()
    tw.close()
    check("trace: a key shows the tab of what it changes (Ctrl+Z, Ctrl+Y: 2 Trace; an arrow on a selected line: "
          "1 Axes); F, the picture's own key, keeps the tab", tabs == {"Ctrl+Z on 1 Axes": 1, "Ctrl+Y on 3 Save": 1,
                                                                   "Down on 3 Save, a red line selected": 0,
                                                                   "F on 3 Save (the picture's own)": 2} and moved,
          (tabs, moved))


def test_long_file_name_cut(eq_screen, check):
    # (a long file name widened the tracer past the screen)
    name = "A very long name of a picture of a graph from a review website " * 5
    tw = _sample_open(eq_screen, name.strip())
    eq_screen.qapp.processEvents()
    lab = tw.file_lab
    least = tw.minimumSizeHint().width()
    shown, tip, reader = lab.text(), lab.toolTip(), lab.accessibleName()
    tw.close()
    check("trace: a long picture name is cut in its middle (…), its whole name in its tooltip and for a screen "
          "reader, and it does not make the window wider", "…" in shown and len(shown) < len(name.strip())
          and tip == name.strip() and reader == name.strip() and least < 1320, (shown, tip, least))


def test_guide_puts_the_tab_back(eq_screen, check):
    # (the Guide's steps show their tabs, and the tracer stayed on 3 Save after it)
    from ui import guide
    tw = _sample_open(eq_screen)
    tw.show_tab(1)
    t = guide.start_trace(tw)
    t.all_chk.setChecked(False)
    t.go_to_step(next(n for n, st in enumerate(t.steps) if st["title"] == "Save"))
    during = tw.pages.currentIndex()
    t.end()
    yours = tw.pages.currentIndex()
    tw.show_tab(0)
    with pytest.MonkeyPatch.context() as m:  # (no picture: the Guide opens the sample graph and closes it after)
        m.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.Yes))
        tw.remove_image()
    tw.show_tab(2)
    t = guide.start_trace(tw)
    t.all_chk.setChecked(False)
    t.go_to_step(next(n for n, st in enumerate(t.steps) if st["title"] == "Check the axes"))
    during_sample = tw.pages.currentIndex()
    t.end()
    sample_yours = tw.pages.currentIndex()
    tw.close()
    check("trace: the tracer's Guide shows a step's tab, and the tab that you had comes back when it closes (with "
          "your picture, and on the sample graph)", (during, yours, during_sample, sample_yours) == (2, 1, 0, 2),
          (during, yours, during_sample, sample_yours))


def test_picture_with_no_entry(eq_screen, monkeypatch, check):
    # (the picture from a website: a picture of yours does what it did before, no automatic read)
    from ui import trace_core
    calls = []
    monkeypatch.setattr(trace_core, "auto_read", lambda *a, **k: calls.append(a))
    page = eq_screen.page
    page.open_trace()
    tw = page.tracer
    img, _s = sample_image()
    tw.load_image(img, "Sample IEM")
    started = (tw.pages.currentIndex(), tw.reading, tw.reading_graph, tw.entry)
    eq_screen.wait_for(lambda: not tw.reading, 60)
    tw.close()
    check("tracer: a picture with no entry does what it did (tab 1 Axes, the labels read, no automatic read)",
          started == (0, True, False, None) and not calls and tw.t.src_name == "Sample IEM", (started, calls))


# (the window's outputs with a name, and a target line left out of the measurement's files: the website flow's
# tests\eq_screen\test_picture_wait.py test_target_line)


def test_value_box_tooltip_after_a_bad_value(eq_screen, check):
    # (a value box that said "Enter a number" kept that tooltip after it was
    # emptied; the boxes of Save from … to made their Help key in two ways. A screen reader reads the tooltip of the
    # moment: helpers.qt.description)
    from helpers import qt
    tw, _truth, _msgs = eqpage.open_traced_sample(eq_screen)
    seen = {}
    try:
        for key in ("d1", "f2", "fmin", "fmax"):
            b = tw.boxes[key]
            made = b.toolTip()
            kept = b.text()
            steps = {}
            for name, text in (("made", None), ("bad", "x"), ("emptied", ""), ("good", kept)):
                if text is not None:
                    b.setText(text)
                    tw.value_typed(key, BOX_LIMITS[key])
                steps[name] = (b.toolTip(), qt.description(b))
            seen[key] = (made, steps)
    finally:
        tw.close()
    check("tracer: a value box shows “Enter a number” for a bad value, and its own tooltip again when it is emptied or "
          "has a good value; a screen reader reads the tooltip each time",
          all(made and steps["made"] == (made, made) and steps["bad"] == ("Enter a number",) * 2
              and steps["emptied"] == (made, made) and steps["good"] == (made, made)
              for made, steps in seen.values()), seen)
    check("tracer: the two boxes of Save from … to have one tooltip", seen["fmin"][0] == seen["fmax"][0],
          (seen["fmin"][0], seen["fmax"][0]))


def test_range_custom_when_only_its_end_is_set(eq_screen, check):
    # (with only the "to" box of Save from … to set by hand, the range
    # read as automatic. The note of a default value is the tooltip of its "default")
    tw, _truth, _msgs = eqpage.open_traced_sample(eq_screen)
    t = tw.t
    try:
        b = tw.boxes["fmax"]
        b.setText("15000")
        tw.value_typed("fmax", BOX_LIMITS["fmax"])
        seen = {"yours": sorted(t.ta["manual"]), "to": (tw.tags["fmax"].text(), tw.tags["fmax"].toolTip()),
                "from": (tw.tags["fmin"].text(), tw.tags["fmin"].isHidden())}
        t.make_auto()
        tw.render_auto_settings()
        seen["default"] = (tw.tags["fmax"].text(), tw.tags["fmax"].toolTip(), tw.tags["fmin"].isHidden(),
                           tw.tags["tol"].toolTip(), hasattr(tw, "why"), tw.revert_btn.isEnabled())
    finally:
        tw.close()
    # (the words of the range note: test_trace_messages.py's test_range_note_follows_the_range)
    d = seen["default"]
    check("tracer: with only the “to” box of the range set by hand, its tag says “custom ↺” and the “from” box "
          "shows its “default”; with both default, one “default” whose tooltip says how the range was set (no "
          "list About these settings); Revert to defaults is then off",
          seen["yours"] == ["fmax"] and seen["to"] == ("custom ↺", "Click to revert to default")
          and seen["from"] == ("default", False) and d[0] == "default" and d[1].startswith("Save ") and d[2]
          and d[3] and not d[4] and not d[5], seen)


def test_remove_image_takes_the_pictures_default_values(eq_screen, monkeypatch, check):
    # (a value set back to its default is default again, 2026-12-06: with the picture removed its default values
    # stayed, so its colour tolerance typed with no picture said default)
    tw, _truth, _msgs = eqpage.open_traced_sample(eq_screen)
    t = tw.t
    try:
        t.make_auto()
        had = dict(t.ta["auto"])
        monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.Yes))
        tw.remove_image()
        left = dict(t.ta["auto"])
        tw.tol_moved(int(had["tol"]))
        tag = tw.tags["tol"].text()
        yours = t.is_your_value("tol")
    finally:
        t.make_auto()
        tw.close()
    check("tracer: Remove image takes the picture's default values with it: its colour tolerance set with no "
          "picture is your value", {"tol", "ppo", "fmin", "fmax"} <= set(had) and left == {} and yours,
          (had, left, yours, tag))


def test_a_value_set_back_to_its_default_is_default_again(eq_screen, check):
    # (as Make an EQ's settings: a value changed and set back still said "custom ↺")
    tw, _truth, _msgs = eqpage.open_traced_sample(eq_screen)
    t = tw.t
    seen = {}
    try:
        t.make_auto()
        tw.render_auto_settings()
        was = {k: t.v[k] for k in ("tol", "ppo", "fmax", "dashed")}
        tw.tol_moved(int(was["tol"]) + 7)
        seen["tol"] = [tw.tags["tol"].text()]
        tw.tol_moved(int(was["tol"]))
        seen["tol"].append(tw.tags["tol"].text())
        tw.dashed_changed(not was["dashed"])
        seen["dashed"] = [tw.tags["dashed"].text()]
        tw.dashed_changed(was["dashed"])
        seen["dashed"].append(tw.tags["dashed"].text())
        b = tw.boxes["fmax"]
        b.setText("15000")
        tw.value_typed("fmax", BOX_LIMITS["fmax"])
        seen["fmax"] = [tw.tags["fmax"].text()]
        b.setText(str(was["fmax"]))
        tw.value_typed("fmax", BOX_LIMITS["fmax"])
        seen["fmax"].append(tw.tags["fmax"].text())
        seen["left"] = sorted(t.ta["manual"])
    finally:
        t.make_auto()
        tw.close()
    check("tracer: color tolerance, dashed or dotted line and the range's “to” say “custom ↺” when changed, and "
          "“default” again when set back to the default value",
          seen == {"tol": ["custom ↺", "default"], "dashed": ["custom ↺", "default"],
                   "fmax": ["custom ↺", "default"], "left": []}, seen)


def test_find_axes_again_off_with_no_picture(eq_screen, monkeypatch, check):
    # (with no picture, Find axes again was on and a click did nothing, while Read
    # labels beside it and the rest of the side were off)
    page = eq_screen.page
    page.open_trace()
    tw = page.tracer
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.Yes))
    tw.remove_image()
    eq_screen.qapp.processEvents()
    empty = (tw.detect_btn.isEnabled(), tw.ocr_btn.isEnabled())
    img, _s = sample_image()
    tw.load_image(img, "Sample IEM")
    eq_screen.wait_for(lambda: not tw.reading, 60)
    loaded = (tw.detect_btn.isEnabled(), tw.ocr_btn.isEnabled())
    tw.close()
    check("tracer: with no picture, Find axes again is off, as Read labels beside it; with a picture, both are on",
          empty == (False, False) and loaded == (True, True), (empty, loaded))


def test_do_this_first_and_gaps_in_a_bubble(eq_screen, monkeypatch, tmp_path, check):
    # ("Trace a curve first", "Enter all 4 axis line values first" and the gaps
    # after a save came in message boxes that waited for OK; now in a bubble at the button that was clicked)
    from ui import bubble
    boxes = []
    for kind in ("warning", "information"):
        monkeypatch.setattr(QMessageBox, kind, staticmethod(lambda *a, kind=kind, **k: boxes.append((kind, a[2]))))
    from PySide6.QtWidgets import QFileDialog
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", staticmethod(lambda *a, **k: str(tmp_path)))
    monkeypatch.setattr(QFileDialog, "getSaveFileName",
                        staticmethod(lambda *a, **k: (str(tmp_path / "one.txt"), "")))
    tw = _sample_open(eq_screen)
    t = tw.t
    seen = {}

    def shown(button):
        b = bubble.last("tell")
        return (b is not None and b.isVisible() and b.anchor is button, b.text.text() if b else None)
    try:
        t.v.update(d1="90", d2="40")
        tw.update_ui()
        tw.show_tab(2)
        eq_screen.qapp.processEvents()
        for name, button in (("add", tw.save_btn), ("save", tw.download_btn)):
            button.click()
            eq_screen.qapp.processEvents()
            seen[f"{name}, no curve"] = shown(button)
        t.auto_trace()
        t.auto_trace()
        t.v["d1"] = ""
        tw.update_ui()
        tw.download_btn.click()
        eq_screen.qapp.processEvents()
        seen["save, a dB value missing"] = shown(tw.download_btn)
        t.v["d1"] = "90"
        tw.update_ui()
        gaps = t.gaps_text(tw.outputs())
        tw.download_btn.click()
        eq_screen.qapp.processEvents()
        seen["save, the gaps"] = shown(tw.download_btn)
        seen["files"] = sorted(os.listdir(tmp_path))
    finally:
        tw.close()
    check("tracer: Add as measurement and Save .txt… with no curve say “Trace a curve first” in a bubble at the "
          "button that was clicked, with no message box",
          seen["add, no curve"] == seen["save, no curve"] == (True, "Trace a curve first") and not boxes, (seen, boxes))
    check("tracer: Save .txt… with a dB value missing says “Enter all 4 axis line values first” in a bubble at it, "
          "and the gaps that a save drew straight are in a bubble at it too, with no message box",
          seen["save, a dB value missing"][0]
          and "Enter all 4 axis line values first" in (seen["save, a dB value missing"][1] or "")
          and bool(gaps) and seen["save, the gaps"] == (True, gaps) and len(seen["files"]) == 2 and not boxes,
          (seen, gaps, boxes))


def test_a_value_box_has_its_own_tooltip_again_after_a_bad_value(eq_screen, check):
    # (a bad value's message is the box's tooltip while the value is bad; after it, the box's own tooltip came back
    # with another Help line for Save … to, and not at all when the app put a value into the box)
    tw, _truth, _msgs = eqpage.open_traced_sample(eq_screen)
    seen = {}
    try:
        b = tw.boxes["fmax"]
        own = b.toolTip()
        good = tw.t.v["fmax"]
        b.setText("abc")
        tw.value_typed("fmax", BOX_LIMITS["fmax"])
        bad = b.toolTip()
        b.setText(str(good))
        tw.value_typed("fmax", BOX_LIMITS["fmax"])
        seen["typed again"] = (bad, b.toolTip() == own)
        b.setText("abc")
        tw.value_typed("fmax", BOX_LIMITS["fmax"])
        tw.name.setFocus()
        tw.show_values()
        seen["the app's value"] = (b.text() == str(good), b.toolTip() == own, bool(b.property("bad")))
    finally:
        tw.t.make_auto()
        tw.close()
    check("tracer: a value box says its problem in its tooltip while its value is bad, and has its own tooltip again "
          "once the value is good: typed, or put in by the app",
          own == tw.box_tip("fmax") and own != "" and seen == {"typed again": ("Enter a number", True),
                                                             "the app's value": (True, True, False)}, (own, seen))


def test_the_target_of_the_graph_is_part_of_what_the_graph_shows(eq_screen, check):
    # (for both types that are a difference from a target: the second one, a target line as the difference, saved
    # its value without the target, so a change of the target was no change of the user's)
    tw, _truth, _msgs = eqpage.open_traced_sample(eq_screen)
    seen = {}
    try:
        tw.fill_comp()
        if tw.comp.count() == 0:
            tw.comp.addItem("A target of the test", "A target of the test.csv")
        tw.comp.setCurrentIndex(0)
        target = tw.comp.currentData()
        for kind in ("difference", "target_difference", "target"):
            tw.shows.setCurrentIndex(tw.shows.findData(kind))
            seen[kind] = tw.save_value("shows")
    finally:
        tw.shows.setCurrentIndex(0)
        tw.close()
    check("tracer: what the graph shows has the target of the graph for each type that is a difference from a "
          "target, and none for the other types",
          bool(target) and seen == {"difference": ("difference", target),
                                    "target_difference": ("target_difference", target), "target": ("target", "")},
          (target, seen))


def test_remove_image_is_apart_from_open_image(eq_screen, check):
    # (Remove last in its row and set apart, as in every row: 12 px more than the row's own spacing)
    tw, _truth, _msgs = eqpage.open_traced_sample(eq_screen)
    gap = tw.remove_btn.x() - (tw.open_btn.x() + tw.open_btn.width())
    own = tw.open_btn.parentWidget().layout().spacing() if tw.open_btn.parentWidget().layout() else None
    check("tracer: Remove image is 12 px more than the row's spacing from Open image…", gap >= 16, (gap, own))
