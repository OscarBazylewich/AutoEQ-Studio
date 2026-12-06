"""Editing the result's filters on Make an EQ (ui\\filter_editor.py under ui\\eq_page.py): a typed value changes the
error, the title, the file name and the line on how it sounds at once; a value past the edit limits is red and not
used; Revert gives the run's filters back and Sort alone isn't an edit; the sliders edit the same filters.
Moved from eq_checks.py's ui_checks: one page for the file (the eq_screen fixture), a quick run of its own (the
result the old checks edited), then the edits one after another in the old order. Then the editor's look
(Windows 11's, 2026-10-23) on an editor of its own in a window taller than it: as tall as its sliders, its colours
the theme's, light and dark (read from what's drawn). Then each filter's gain box (2026-12-04, the user: the table
went, and the sliders got a box for the gain)."""
import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QSlider, QWidget

from helpers import eqpage, qt


@pytest.fixture(scope="module")
def chain(eq_screen):
    """The Run button's result on the card (eq_checks.py lines 1528-1532), and what each edit leaves for the next."""
    page = eq_screen.page
    page.choose_app("apo")  # (your EQ app as the old checks had chosen it before their run, line 1491)
    eqpage.quick_run(eq_screen)  # (raises when the run makes no result)
    run, r = page.current()
    return {"run": run, "r": r}


def test_editing_a_filter(eq_screen, chain, check):
    page, run = eq_screen.page, chain["run"]
    # (lines 1537-1541: filter 1's gain box typed 3 dB higher, as a person types it; in the table until 2026-12-04)
    before = (page.chips["error"].text(), page.name_edit.text())
    box = page.editor.control("Filter 1 gain (dB)")
    box.setText(str(page.EDIT[0]["gain"] + 3))
    box.textEdited.emit(box.text())
    after = (page.chips["error"].text(), page.res_title.text(), page.name_edit.text(), page.pick_lab.text())
    chain.update(before=before, box=box)
    # was eq_checks.py:1542
    check("ui: editing a filter: the error, the title (edited), the file name (…, edited) and the line on how it sounds "
          "follow at once",
          after[0] != before[0] and after[1].endswith("edited") and after[2] == before[1] + ", edited"
          and (after[3].startswith("Edited: within ") and after[3].endswith(" dB)") or not run.get("pick_case")), (before, after))


def test_value_past_the_edit_limits(eq_screen, chain, check):
    page, box = eq_screen.page, chain["box"]
    box.setText("99999")  # (lines 1546-1547: the same box)
    box.textEdited.emit(box.text())
    # was eq_checks.py:1548
    check("ui: editing: a value past the edit limits is red and not used", box.property("bad") is True
          and page.EDIT[0]["gain"] != 99999)


def test_revert_and_sort(eq_screen, chain, check):
    page, before = eq_screen.page, chain["before"]
    page.undo_all()  # (lines 1550-1551)
    page.sort_filters()
    # was eq_checks.py:1552
    check("ui: Revert gives the run's filters back; Sort alone isn't an edit",
          page.chips["error"].text() == before[0] and not page.edited() and page.name_edit.text() == before[1],
          page.chips["error"].text())


def test_sliders_edit_the_same_filters(eq_screen, chain, check):
    page, r = eq_screen.page, chain["r"]
    # (lines 1555-1559: a new filter, the last slider dragged to +2.5 dB)
    page.add_filter()
    n = len(page.enabled_filters())
    sl = page.editor.sliders_scroll.widget().findChildren(QSlider)
    sl[-1].setValue(25)
    # was eq_checks.py:1560
    check("ui: the sliders edit the same filters (a new one at 1 kHz, its gain dragged to +2.5 dB)",
          n == len(r["filters"]) + 1 and page.EDIT[-1]["freq"] == 1000 and page.EDIT[-1]["gain"] == 2.5, page.EDIT[-1])
    page.undo_all()  # (lines 1562-1563: the run's own filters)


# ---------------------------------------------------------------- the look (the restyle's stage 2, 2026-10-23)
def _columns(ed):
    """How many filter columns the editor shows (a gain slider each)."""
    return len(ed.sliders_scroll.widget().findChildren(QSlider))


FILTERS = [{"enabled": True, "type": "LSQ", "freq": 105, "gain": 3.5, "q": 0.7},
           {"enabled": False, "type": "PK", "freq": 1000, "gain": -2.0, "q": 1.4},  # (switched off)
           {"enabled": True, "type": "HSQ", "freq": 8000, "gain": -1.5, "q": 0.7}]


def test_remove_said_with_undo(eq_screen, check):
    # (the control audit, 2026-11-27, 2-2: ✕ took the filter with no word, and only Undo all brought it back, which
    # also lost every other edit: for an EQ begun empty, every filter)
    page = eq_screen.page
    page.start_manual([dict(f) for f in FILTERS], "pasted", "Removed")
    page.EDIT[0]["gain"] = 5.0  # (an edit of another filter: Undo keeps it)
    page.live_update()
    was = [dict(f) for f in page.EDIT]
    n = len(eq_screen.said)
    x = page.editor.control("Remove filter 2")
    page.name_edit.setFocus()  # (the focus far from the filters, as after typing the file name)
    x.click()
    fw = page.window().focusWidget()
    found = (eq_screen.said[n:], eq_screen.undo_offered(), [f["freq"] for f in page.EDIT],
             fw is not None and fw.accessibleName() == "Remove filter 2")
    eq_screen.undo()
    found += ([dict(f) for f in page.EDIT] == was,)
    rows = _columns(page.editor)
    page.editor.delete(0)
    stale = eq_screen.undos[-1]
    page.start_manual([], "from scratch")  # (another EQ shown before Undo)
    stale()
    check("filters: ✕ says “Removed filter 2” with Undo; Undo puts that filter back in its place, as it was, and keeps "
          "the edits of the others",
          found[:3] == (["Removed filter 2"], True, [105, 8000]) and found[4] and rows == 3, found)
    check("filters: after a click on ✕ the focus is on the ✕ now in that column (a click gives a tool button none), "
          "so the message shows at the filters, not at the control used before", found[3], found)
    check("filters: Undo of a filter removed from an EQ that's no longer shown adds nothing to the EQ shown",
          page.EDIT == [] and _columns(page.editor) == 0, page.EDIT)


def test_undo_of_a_removed_filter_after_undo_all_and_sort(eq_screen, check):
    # (a review of 2026-11-27: Undo all refills the same list, so a later Undo of a removed filter showed it twice;
    # after Sort it came back at its old number, between other filters)
    page = eq_screen.page
    page.start_manual([dict(f) for f in FILTERS], "pasted", "Removed")
    page.editor.delete(1, x=False)
    stale = eq_screen.undos[-1]
    page.undo_all()
    stale()
    after_undo_all = [f["freq"] for f in page.EDIT]
    page.EDIT[0]["freq"] = 9000  # (105 Hz now 9 kHz: Sort puts it last)
    page.editor.delete(1, x=False)  # (1 kHz, after 9 kHz; at its old number it would come back before 9 kHz)
    late = eq_screen.undos[-1]
    page.sort_filters()
    late()
    after_sort = [f["freq"] for f in page.EDIT]
    page.undo_all()
    check("filters: Undo of a filter removed before Undo all adds nothing (no filter twice)",
          after_undo_all == [105, 1000, 8000] and _columns(page.editor) == 3, after_undo_all)
    check("filters: Undo of a filter removed before Sort puts it after the filter that was before it",
          after_sort == [8000, 9000, 1000], after_sort)


def _near(a, b, by=8):
    """Two colours the same but for a little rounding (each of red, green and blue within `by`)."""
    a, b = QColor(a), QColor(b)
    return max(abs(a.red() - b.red()), abs(a.green() - b.green()), abs(a.blue() - b.blue())) <= by


@pytest.fixture
def own_editor(eq_screen):
    """A filter editor of its own (three filters, the second switched off) in a window taller than it; closed
    after."""
    from PySide6.QtWidgets import QDialog, QVBoxLayout
    from ui.filter_editor import FilterEditor
    dlg = QDialog(eq_screen.page)
    dlg.resize(820, 600)
    v = QVBoxLayout(dlg)
    ed = FilterEditor(eq_screen.page.meta.get("limits", {}))
    ed.set_filters([dict(f) for f in FILTERS])
    v.addWidget(ed, 1)
    dlg.show()
    qt.pump(150)
    yield ed
    qt.close(dlg)


def test_editor_as_tall_as_its_view(own_editor, check):
    from ui.filter_editor import SLIDERS_HEIGHT
    ed = own_editor
    qt.pump(100)
    holder = ed.sliders_scroll.widget()
    sliders = (ed.sizeHint().height(), ed.sliders_scroll.y(), ed.sliders_scroll.height())
    need = holder.sizeHint().height() + 2 * ed.sliders_scroll.frameWidth()
    check("filters: the editor is as tall as its sliders, at the top of a taller window (an empty band was under them)",
          sliders == (sliders[2], 0, sliders[2]) and sliders[2] == min(need, SLIDERS_HEIGHT)
          and ed.window().height() > sliders[2] + 50, (sliders, need))


def test_no_filters_said(eq_screen, check):
    # (Gemini's UI review, 2026-11-27: with no filters the Sliders view was blank right of the pre-amp, while the
    # table said what to do. UI-RULES 21: an empty list shows one gray line that tells the next step)
    from PySide6.QtWidgets import QDialog, QLabel, QVBoxLayout
    from ui.filter_editor import FilterEditor
    dlg = QDialog(eq_screen.page)
    dlg.resize(820, 600)
    ed = FilterEditor(eq_screen.page.meta.get("limits", {}))
    QVBoxLayout(dlg).addWidget(ed, 1)
    ed.set_filters([])
    dlg.show()
    qt.pump(150)
    try:
        def said(where):
            return [lab.text() for lab in where.findChildren(QLabel) if lab.isVisibleTo(dlg)
                    and lab.text() == "No filters. Click Add filter."]
        sliders = said(ed.sliders_scroll)
        line = ed.sliders_empty.label if ed.sliders_empty else None
        pre = ed.pre_meter.mapTo(ed, ed.pre_meter.rect().topRight()).x()
        right_of_pre = line is not None and line.mapTo(ed, line.rect().topLeft()).x() > pre
        ed.set_filters([dict(f) for f in FILTERS])
        qt.pump(50)
        after = said(ed.sliders_scroll)
    finally:
        qt.close(dlg)
    check("filters: with no filters the sliders say “No filters. Click Add filter.” (right of the pre-amp's column), "
          "and the line goes with the first filter",
          len(sliders) == 1 and right_of_pre and after == [], (sliders, right_of_pre, after))


def test_editor_colours_are_the_themes(own_editor, eq_screen, check):
    from PySide6.QtCore import QPoint
    from ui import theme
    ed, qapp = own_editor, eq_screen.qapp

    def drawn():
        """(the pre-amp's bar, the card under a ✕, the longest run of the thumb's grey dot down a switched-off
        slider's middle) as drawn now, with the theme's colours for them."""
        t = theme.tokens()
        qt.pump(100)
        holder = ed.sliders_scroll.widget()
        x = ed.control("Remove filter 1")
        win = ed.window()
        img = qt.picture(win)  # (the card under the ✕: in this window, the window's own background)
        under_x = img.pixelColor(x.mapTo(win, QPoint(3, x.height() // 2))).name()
        beside_x = img.pixelColor(x.mapTo(win, QPoint(x.width() + 4, x.height() // 2))).name()
        bar = ed.pre_meter  # (the pre-amp's: its track above 0 dB, where a pre-amp's cut never reaches)
        bar_colour = qt.picture(bar).pixelColor(bar.width() // 2, bar.height() // 4).name()
        off = holder.findChildren(QSlider)[1]
        pic = qt.picture(off)
        run = best = 0
        for y in range(pic.height()):
            run = run + 1 if _near(pic.pixelColor(pic.width() // 2, y), t["disabled"]) else 0
            best = max(best, run)
        return {"bar": (bar_colour, t["track"]), "under ✕": (under_x, beside_x), "dot": best,
                "set in code": bar.styleSheet() + x.styleSheet() + off.styleSheet()}
    try:
        light = drawn()
        theme.apply(qapp, dark=True)
        qt.pump(200)
        dark = drawn()
    finally:
        qt.light(qapp)  # (the light theme back, whatever happened: every later test runs light)
        qt.pump(100)
    ok = all(_near(*d["bar"]) and _near(*d["under ✕"]) and d["dot"] >= 4 and not d["set in code"] for d in (light, dark))
    check("filters: the pre-amp's bar (a slider's empty track), ✕ (a subtle button: the card shows through it) and a "
          "switched-off filter's thumb (its ring with a grey dot, not a flat square) in the theme's colours, light and "
          "dark, none set in the code", ok and light["bar"][1] != dark["bar"][1], {"light": light, "dark": dark})


def test_pre_amp_set_apart_from_the_sliders(own_editor, check):
    # (Gemini's finding 19, 2026-11-27: the pre-amp's bar sat in the strip of sliders on their scale, and could look
    # like one to drag. A line down and room on its sides set it apart)
    from PySide6.QtCore import QPoint
    from ui import theme
    from ui.filter_editor import PRE_ROOM
    ed = own_editor
    qt.pump(100)
    holder = ed.sliders_scroll.widget()
    left = lambda w: w.mapTo(holder, QPoint(0, 0)).x()
    sliders = sorted(holder.findChildren(QSlider), key=left)
    bar_right = left(ed.pre_meter) + ed.pre_meter.width()
    x = holder.divider_x()
    seen = {"line at": x, "bar's right": bar_right, "first slider": left(sliders[0]) if sliders else None}
    if x is not None and sliders:
        img = qt.picture(holder)
        y = ed.pre_meter.mapTo(holder, QPoint(0, 0)).y() + 4  # (above the dB lines' first)
        seen["drawn"] = img.pixelColor(int(x), y).name()
        seen["stroke"] = theme.tokens()["stroke"]
        seen["column, bar"] = (holder.layout().cellRect(0, 1).width(), ed.pre_meter.width())
    check("filters: Sliders has a line down between the pre-amp's bar and the first slider, in the theme's line colour, "
          "and its column wider than the bar by room at each side",
          x is not None and bool(sliders) and bar_right < x < seen["first slider"]
          and _near(QColor(seen["drawn"]), seen["stroke"])
          and seen["column, bar"][0] >= seen["column, bar"][1] + 2 * PRE_ROOM, seen)


# ---------------------------------------------------------------- the sliders as a graphic EQ (2026-10-27)
def _sliders(ed):
    qt.pump(150)
    return ed.sliders_scroll.widget().findChildren(QSlider)


def test_sliders_drawn_as_a_graphic_eq(own_editor, check):
    # (the user's ask: the sliders more polished. Each filled from 0 dB to its gain in the accent, its track in the
    # theme's, the dB marked at the left with a line across at each, each filter's number as on the EQ graph. The
    # columns start at the left, each as wide as its parts: the user, 2026-12-02; they shared the card's width)
    from PySide6.QtWidgets import QLabel
    from ui import filter_editor, theme
    ed = own_editor
    sl = _sliders(ed)
    t = theme.tokens()
    s = sl[0]  # (+3.5 dB, on)
    pic = qt.picture(s)
    cx = s.width() // 2
    y0, yv = s._y(0), s._y(s.value())
    between = pic.pixelColor(cx, int((y0 + yv) / 2)).name()
    above = pic.pixelColor(cx, int(filter_editor.TRACK_PAD + 2)).name()
    numbers = [lab.text() for lab in ed.sliders_scroll.widget().findChildren(QLabel) if "&nbsp;" in lab.text()]
    xs = [w.mapTo(ed, w.rect().center()).x() for w in sl]
    even = max(xs[1] - xs[0], xs[2] - xs[1]) - min(xs[1] - xs[0], xs[2] - xs[1]) <= 2
    at_left = xs[1] - xs[0] <= 150 and xs[-1] < ed.width() * 0.7  # (three columns in a window of 820 px)
    tick, x = ed.control("Filter 1 on"), ed.control("Remove filter 1")
    pair = (tick.mapTo(ed, tick.rect().center()).x() + x.mapTo(ed, x.rect().center()).x()) / 2
    gbox = ed.control("Filter 1 gain (dB)")
    box_x = gbox.mapTo(ed, gbox.rect().center()).x()
    check("filters: the Sliders view is a graphic EQ's: a slider filled from 0 dB to its gain in the accent (its track "
          "the theme's), the dB marked at the left (every 6 dB, 0 among them), each filter numbered as its handle on "
          "the EQ graph, the columns side by side from the left, the room left over after the last",
          _near(between, t["accent"]) and _near(above, t["strong"]) and filter_editor.ticks(12) == [-12, -6, 0, 6, 12]
          and filter_editor.ticks(30) == [-24, -12, 0, 12, 24] and len(numbers) == 3 and "1" in numbers[0]
          and "○" in numbers[1] and even and at_left, (between, above, numbers, xs, ed.width()))
    check("filters: a column's tick box and ✕ are in the middle under its slider (the tick box kept room for words, and the ✕ is in a wider button: "
          "the two were 9 px to the left)", abs(pair - xs[0]) <= 2, (pair, xs[0]))
    check("filters: a column's gain box is in the middle above its slider", abs(box_x - xs[0]) <= 2, (box_x, xs[0]))


def test_slider_moves_where_it_is_clicked_and_dragged(own_editor, check):
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    from ui import filter_editor
    ed = own_editor
    s = _sliders(ed)[0]
    cx = s.width() // 2
    top, bot = filter_editor.TRACK_PAD, s.height() - filter_editor.TRACK_PAD
    QTest.mouseClick(s, Qt.LeftButton, Qt.NoModifier, QPoint(cx, top))
    at_top = s.value()
    QTest.mouseClick(s, Qt.LeftButton, Qt.NoModifier, QPoint(cx, (top + bot) // 2))
    at_middle = s.value()
    y = round(s._y(s.value()))
    QTest.mousePress(s, Qt.LeftButton, Qt.NoModifier, QPoint(cx, y + 3))  # (on the thumb, off its middle)
    held = s.value()
    QTest.mouseMove(s, QPoint(cx, y + 3 - 40))
    QTest.mouseRelease(s, Qt.LeftButton, Qt.NoModifier, QPoint(cx, y + 3 - 40))
    dragged = s.value()
    QTest.mouseDClick(s, Qt.LeftButton, Qt.NoModifier, QPoint(cx, top + 5))
    # (mouseDClick sends only the double-click, its button down: the let-go that ends a real one is sent here)
    QTest.mouseRelease(s, Qt.LeftButton, Qt.NoModifier, QPoint(cx, top + 5))
    double = s.value()
    gain = ed.filters[0]["gain"]
    from PySide6.QtWidgets import QApplication
    left_down = QApplication.mouseButtons()
    per_px = (s.maximum() - s.minimum()) / (bot - top)
    check("filters: a click on a slider's track puts its thumb there (the top: its highest gain; the middle: 0 dB); "
          "pressed on the thumb it stays under the pointer as it's dragged; double-click: 0 dB; the filter's gain follows",
          at_top == s.maximum() and abs(at_middle) <= 1 and held == 0 and abs(dragged - 40 * per_px) <= 2
          and double == 0 and gain == 0.0, (at_top, at_middle, held, dragged, double, gain))
    # (Qt keeps the buttons of the last mouse event for the whole process: left down here, the EQ graph of a later
    # file took a filter's handle as still held and never drew, tests\eq_screen\test_eq_graph_handles.py)
    check("filters: the test of the sliders leaves no mouse button down for the tests after it",
          left_down == Qt.NoButton, left_down)


def test_knobs_set_frequency_and_q(own_editor, check):
    # (the user, 2026-12-02: the Sliders view had a slider for the gain only; frequency and Q were boxes)
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QLineEdit
    ed = own_editor
    said = []
    ed.changed.connect(lambda *a: said.append(1))
    _sliders(ed)
    knobs = ed.knobs()
    names = [k.accessibleName() for k in knobs]
    tip = knobs[0].toolTip()
    holder = ed.sliders_scroll.widget()
    box = lambda name: next(w for w in holder.findChildren(QLineEdit) if w.accessibleName() == name)
    up_scroll = ed.sliders_scroll.verticalScrollBar().maximum()
    f1, q1, f2 = knobs[0], knobs[1], knobs[2]
    start = (f1.number(), q1.number(), f2.isEnabled())
    QTest.keyClick(f1, Qt.Key_Up)
    key = (ed.filters[0]["freq"], box("Filter 1 frequency (Hz)").text(), len(said))
    QTest.mousePress(q1, Qt.LeftButton, Qt.NoModifier, QPoint(10, 40))
    QTest.mouseMove(q1, QPoint(10, -10))  # (50 px up: 100 of its 600 steps)
    QTest.mouseRelease(q1, Qt.LeftButton, Qt.NoModifier, QPoint(10, -10))
    drag = (ed.filters[0]["q"], box("Filter 1 Q").text(), len(said))
    left_down = QApplication.mouseButtons()
    b = box("Filter 3 frequency (Hz)")
    b.setText("2000")
    b.textEdited.emit(b.text())
    typed = (ed.filters[2]["freq"], knobs[4].number())
    ed.filters[2]["q"] = 5.0
    ed.filters[2]["gain"] = -4.0
    ed.show_values()  # (a filter dragged on the EQ graph)
    followed = (knobs[5].number(), box("Filter 3 Q").text(), box("Filter 3 gain (dB)").text(),
                ed.control("Filter 3 gain slider").value())
    f1.setValue(f1.maximum())
    top = ed.filters[0]["freq"]
    f1.setValue(f1.minimum())
    ends = (top, ed.filters[0]["freq"])
    lim = {k: ed.limits.of("edit." + k) for k in ("freq", "q")}
    check("knobs: each filter of the Sliders view has a knob for its frequency and one for its Q, named for a screen "
          "reader, with what to do as its tooltip; a switched-off filter's can't be turned; the view has no scroll "
          "bar up and down",
          names == [f"Filter {i} {what} knob" for i in (1, 2, 3) for what in ("frequency", "Q")]
          and tip == "Filter 1 frequency · drag up or down · arrow keys: 1 step" and abs(start[0] / 105 - 1) < 0.012 and abs(start[1] / 0.7 - 1) < 0.012 and start[2] is False
          and up_scroll == 0, (names, tip, start, up_scroll))
    check("knobs: an arrow key turns a frequency one step (about 1.2 %): the filter, its box and the page follow",
          105 < key[0] <= 105 * 1.02 and key[1] == str(key[0]) and key[2] == 1, key)
    check("knobs: dragged 50 px up, a Q is a sixth of its turn higher (in ratio); the filter and its box follow, and "
          "no mouse button is left down",
          drag[0] > 0.7 and abs(drag[0] / (0.7 * (lim["q"]["max"] / lim["q"]["min"]) ** (1 / 6)) - 1) < 0.02
          and drag[1] == str(drag[0]) and drag[2] > key[2] and left_down == Qt.NoButton, (drag, left_down))
    check("knobs: a knob follows a value typed in its box and one changed elsewhere, and the typed value stays exact",
          typed[0] == 2000 and abs(typed[1] / 2000 - 1) < 0.012 and abs(followed[0] / 5 - 1) < 0.012
          and followed[1] == "5", (typed, followed))
    check("gain box: a gain changed elsewhere (the EQ graph) shows in the gain box and on the slider",
          followed[2:] == ("-4.0", -40), followed)
    check("knobs: a knob's ends are the limits of an edit", ends == (lim["freq"]["max"], lim["freq"]["min"]),
          (ends, lim))


def test_tooltips_of_the_filter_controls(own_editor, check):
    # (the text survey, 2026-11-24: the type, the tick box and the ✕ of a slider column show no tooltip; a screen
    # reader still reads their names. The slider and the gain, frequency and Q boxes keep a tooltip)
    from PySide6.QtWidgets import QCheckBox, QLineEdit, QToolButton
    from ui.search_combo import SearchCombo
    ed = own_editor
    sl = _sliders(ed)
    holder = ed.sliders_scroll.widget()
    named = lambda kind, name: next(w for w in holder.findChildren(kind) if w.accessibleName() == name)
    quiet = [named(SearchCombo, "Filter 1 type"), named(QCheckBox, "Filter 1 on"),
             named(QToolButton, "Remove filter 1")]
    tips = [w.toolTip() for w in quiet]
    slider = sl[0].toolTip()
    freq = named(QLineEdit, "Filter 3 frequency (Hz)").toolTip()
    q = named(QLineEdit, "Filter 3 Q").toolTip()
    gain = named(QLineEdit, "Filter 3 gain (dB)").toolTip()
    lim_f, lim_q, lim_g = ed.limits.text("edit.freq"), ed.limits.text("edit.q"), ed.limits.text("edit.gain")
    check("filters: the type, the tick box and the ✕ of a slider column have no tooltip (their names stay)",
          tips == ["", "", ""], tips)
    check("filters: the tooltip of a slider gives its filter, the keys and the double-click",
          slider == "Filter 1 gain · double-click: 0 dB · arrow keys: ±0.1 dB", slider)
    check("filters: the tooltip of a frequency or Q box of the sliders is its filter and value, then the limits in ( )",
          bool(lim_f) and bool(lim_q) and freq == f"Filter 3 frequency ({lim_f})" and q == f"Filter 3 Q ({lim_q})",
          (freq, q))
    check("filters: the tooltip of a gain box is its filter, then the limits in ( )",
          lim_g == "-36 to 35 dB" and gain == f"Filter 3 gain ({lim_g})", (gain, lim_g))


def test_tooltip_back_after_a_value_that_is_not_permitted(own_editor, check):
    # (2026-11-24: the box kept the problem message as its tooltip after a correct value was typed)
    ed = own_editor
    seen = {}
    qt.pump(50)
    for name in ("Filter 1 Q", "Filter 1 gain (dB)"):
        box = ed.control(name)
        usual = box.toolTip()
        box.setText("abc")
        box.textEdited.emit(box.text())
        problem = (box.toolTip(), box.property("bad"))
        box.setText("1.2")
        box.textEdited.emit(box.text())
        typed = (box.toolTip(), box.property("bad"))
        box.setText("99999")
        box.textEdited.emit(box.text())
        box.editingFinished.emit()  # (Enter or the focus gone: the value is adjusted to the limit)
        qt.pump(50)  # (a gain at its limit is past the scale's top: the columns are made again)
        box = ed.control(name)
        seen[name] = (usual, problem, typed, (box.toolTip(), box.property("bad")))
    check("filters: a Q box shows the problem as its tooltip while its value is not permitted, and its usual tooltip "
          "again after a correct value is typed or the value is adjusted (a Q box and a gain box)",
          all(usual and problem == ("Enter a number", True) and typed == (usual, None)
              and done == (usual, None) for usual, problem, typed, done in seen.values()), seen)


# ---------------------------------------------------------------- the gain boxes (the user, 2026-12-04)
def test_gain_box_typed_moves_its_slider(own_editor, check):
    ed = own_editor
    said = []
    ed.changed.connect(lambda *a: said.append(1))
    holder = ed.sliders_scroll.widget()
    box, s = ed.control("Filter 1 gain (dB)"), ed.control("Filter 1 gain slider")
    shown = box.text()
    seen = []
    for text in ("-3", "3", "+3.2", "3,5"):
        box.setText(text)
        box.textEdited.emit(text)
        seen.append((text, ed.filters[0]["gain"], s.value(), box.text(), box.property("bad")))
    box.editingFinished.emit()
    qt.pump(50)
    done = (ed.filters[0]["gain"], s.value(), box.text(), ed.control("Filter 1 gain (dB)") is box)
    check("gain box: a filter's gain shows in its box with its sign and one decimal (“+3.5”)", shown == "+3.5", shown)
    check("gain box: typing “-3”, “3”, “+3.2” or “3,5” sets the filter's gain and moves its slider at once, and the "
          "box keeps the words being typed",
          seen == [("-3", -3.0, -30, "-3", None), ("3", 3.0, 30, "3", None), ("+3.2", 3.2, 32, "+3.2", None),
                   ("3,5", 3.5, 35, "3,5", None)] and len(said) == 4, (seen, len(said)))
    check("gain box: Enter (or the box left) shows the gain as usual (“+3.5”), and a gain inside the scale makes "
          "nothing again", done == (3.5, 35, "+3.5", True) and ed.sliders_scroll.widget() is holder, done)


def test_slider_shows_its_gain_in_the_box(own_editor, check):
    from PySide6.QtTest import QTest
    ed = own_editor
    holder = ed.sliders_scroll.widget()
    box, s = ed.control("Filter 1 gain (dB)"), ed.control("Filter 1 gain slider")
    box.setText("x")
    box.textEdited.emit("x")
    bad = box.property("bad")
    for v in range(35, -60, -5):  # (a drag down, step after step)
        s.setValue(v)
    dragged = (ed.filters[0]["gain"], box.text(), box.property("bad"))
    s.setFocus()
    QTest.keyClick(s, Qt.Key_Up)
    key = (ed.filters[0]["gain"], box.text())
    check("gain box: the box shows the slider's gain while it is dragged or moved by a key, a red box is red no more, "
          "and the columns are not made again during the drag",
          bad is True and dragged == (-5.5, "-5.5", None) and key == (-5.4, "-5.4")
          and ed.sliders_scroll.widget() is holder, (bad, dragged, key))


def test_gain_out_of_the_limits(own_editor, check):
    ed = own_editor
    said = []
    ed.say = lambda t, undo=None: said.append(t)
    box, s = ed.control("Filter 1 gain (dB)"), ed.control("Filter 1 gain slider")
    box.setText("-40")
    box.textEdited.emit("-40")
    typed = (box.property("bad"), box.toolTip(), ed.filters[0]["gain"], s.value())
    box.editingFinished.emit()
    qt.pump(50)
    box, s = ed.control("Filter 1 gain (dB)"), ed.control("Filter 1 gain slider")
    done = (ed.filters[0]["gain"], box.text(), box.property("bad"), s.value(), said)
    check("gain box: a gain out of the limits (-40 dB) is red, with the limits as its tooltip, and isn't used",
          typed == (True, "Allowed: -36 to 35 dB", 3.5, 35), typed)
    check("gain box: left with it, the gain moves to the limit (-36 dB) and says so; the slider shows it",
          done == (-36, "-36.0", None, -360, ["Adjusted to -36 (allowed: -36 to 35 dB)"]), done)


def test_gain_past_the_scale_keeps_the_focus(own_editor, check):
    ed = own_editor
    box, s = ed.control("Filter 1 gain (dB)"), ed.control("Filter 1 gain slider")
    top = s.maximum()
    box.setFocus()
    box.setText("20")
    box.textEdited.emit("20")
    typing = s.value()
    box.editingFinished.emit()  # (Enter)
    qt.pump(50)
    new_box, new_s = ed.control("Filter 1 gain (dB)"), ed.control("Filter 1 gain slider")
    fw = ed.window().focusWidget()
    check("gain box: a gain typed past the scale's top (+20 dB on a scale to +12) puts the slider at its top while "
          "typed; Enter makes the columns again with a taller scale, the slider at +20 dB, the focus in the new box",
          top == 120 and typing == 120 and new_box is not box and new_s.maximum() == 240 and new_s.value() == 200
          and new_box.text() == "+20.0" and ed.filters[0]["gain"] == 20.0 and fw is new_box,
          (top, typing, new_s.maximum(), new_s.value(), new_box.text(), fw and fw.accessibleName()))


def test_gain_box_of_a_filter_that_is_off(own_editor, check):
    ed = own_editor
    parts = {name: ed.control(f"Filter 2 {name}") for name in ("gain (dB)", "frequency (Hz)", "Q", "gain slider")}
    on = {name: ed.control(f"Filter 1 {name}").isEnabled() for name in parts}
    off = {name: w.isEnabled() for name, w in parts.items()}
    check("gain box: a filter that is off has its gain box gray, as its frequency and Q boxes and its slider (on: all "
          "can be used); it still shows its gain",
          not any(off.values()) and all(on.values()) and parts["gain (dB)"].text() == "-2.0", (on, off))


def test_names_of_the_column_controls_unique(own_editor, check):
    from PySide6.QtWidgets import QLineEdit
    ed = own_editor
    names = [w.accessibleName() for w in ed.sliders_scroll.widget().findChildren(QWidget)
             if w.accessibleName() and w.focusPolicy() != Qt.NoFocus]
    twice = sorted({n for n in names if names.count(n) > 1})
    kinds = (type(ed.control("Filter 1 gain (dB)")) is QLineEdit, isinstance(ed.control("Filter 1 gain slider"),
                                                                                QSlider))
    check("gain box: each control of the columns has a name of its own for a screen reader (the gain box “Filter 1 "
          "gain (dB)”, as the frequency's box; the slider “Filter 1 gain slider”, as the knobs)",
          not twice and kinds == (True, True) and len(names) == 3 * 9, (twice, kinds, len(names)))


def test_nan_typed_in_a_box_is_no_number(own_editor, check):
    # (the separate check, 2026-12-05: float("nan") passed the limits, the filter's gain became nan, and the slider
    # and every later rebuild raised ValueError)
    ed = own_editor
    seen = {}
    for name, key in (("Filter 1 gain (dB)", "gain"), ("Filter 1 frequency (Hz)", "freq"), ("Filter 1 Q", "q")):
        box = ed.control(name)
        if box is None:
            continue
        was = ed.filters[0][key]
        for text in ("nan", "inf", "-inf"):
            box.setText(text)
            box.textEdited.emit(text)
            seen[(key, text)] = (ed.filters[0][key] == was, box.property("bad"))
        box.editingFinished.emit()
        qt.pump(30)
        seen[(key, "left")] = (ed.filters[0][key] == was, ed.control(name).property("bad"))
    ed.rebuild()
    check("filter editor: “nan” and “inf” typed in a box are marked and change no filter; the columns are made "
          "again without an error", len(seen) >= 4 and all(same for same, _bad in seen.values())
          and all(bad is True for (k, text), (_s, bad) in seen.items() if text != "left"), seen)
