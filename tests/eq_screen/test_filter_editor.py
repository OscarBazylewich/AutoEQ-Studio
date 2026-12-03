"""Editing the result's filters on Make an EQ (ui\\filter_editor.py under ui\\eq_page.py): a typed value changes the
error, the title, the file name and the line on how it sounds at once; a value past the edit limits is red and not
used; Revert gives the run's filters back and Sort alone isn't an edit; the Sliders view edits the same filters.
Moved from eq_checks.py's ui_checks: one page for the file (the eq_screen fixture), a quick run of its own (the
result the old checks edited), then the edits one after another in the old order. Then the editor's look
(Windows 11's, 2026-10-23) on an editor of its own in a window, as Your own filters has it: as tall as the view
shown, its colours the theme's, light and dark (read from what's drawn), and its table's headings over their words
(Type's at the left); and Your own filters itself (Settings › Edit as a table…), its Sliders view whole as the window
opens and at its smallest."""
import pytest
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QSlider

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
    # (lines 1537-1541: filter 1's gain box in the table typed 3 dB higher, as a person types it)
    before = (page.chips["error"].text(), page.name_edit.text())
    box = page.editor.table.cellWidget(0, 4)
    box.setText(str(page.EDIT[0]["gain"] + 3))
    box.textEdited.emit(box.text())
    after = (page.chips["error"].text(), page.res_title.text(), page.name_edit.text(), page.pick_lab.text())
    chain.update(before=before, box=box)
    # was eq_checks.py:1542
    check("ui: editing a filter: the error, the title (edited), the file name (… edited) and the line on how it sounds "
          "follow at once",
          after[0] != before[0] and after[1].endswith("edited") and after[2] == before[1] + " edited"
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
    # (lines 1555-1559: a new filter, then the Sliders view, the last slider dragged to +2.5 dB)
    page.add_filter()
    n = len(page.enabled_filters())
    page.set_view("sliders")
    sl = page.editor.sliders_scroll.widget().findChildren(QSlider)
    sl[-1].setValue(25)
    # was eq_checks.py:1560
    check("ui: the sliders edit the same filters (a new one at 1 kHz, its gain dragged to +2.5 dB)",
          n == len(r["filters"]) + 1 and page.EDIT[-1]["freq"] == 1000 and page.EDIT[-1]["gain"] == 2.5, page.EDIT[-1])
    page.set_view("table")  # (lines 1562-1563: the Table view again, the run's own filters)
    page.undo_all()


# ---------------------------------------------------------------- the look (the restyle's stage 2, 2026-10-23)
FILTERS = [{"enabled": True, "type": "LSQ", "freq": 105, "gain": 3.5, "q": 0.7},
           {"enabled": False, "type": "PK", "freq": 1000, "gain": -2.0, "q": 1.4},  # (switched off)
           {"enabled": True, "type": "HSQ", "freq": 8000, "gain": -1.5, "q": 0.7}]


def test_remove_said_with_undo(eq_screen, check):
    # (the control audit, 2026-11-27, 2-2: ✕ took the filter with no word, and only Undo all brought it back, which
    # also lost every other edit: for an EQ begun empty, every filter)
    from PySide6.QtWidgets import QToolButton
    page = eq_screen.page
    page.start_manual([dict(f) for f in FILTERS], "pasted", "Removed")
    page.set_view("table", remember=False)
    page.EDIT[0]["gain"] = 5.0  # (an edit of another filter: Undo keeps it)
    page.live_update()
    was = [dict(f) for f in page.EDIT]
    found = {}
    for view in ("table", "sliders"):
        page.set_view(view, remember=False)
        n = len(eq_screen.said)
        x = next(w for w in page.editor.findChildren(QToolButton) if w.accessibleName() == "Remove filter 2"
                 and w.isVisibleTo(page.editor))
        page.name_edit.setFocus()  # (the focus far from the filters, as after typing the file name)
        x.click()
        fw = page.window().focusWidget()
        found[view] = (eq_screen.said[n:], eq_screen.undo_offered(), [f["freq"] for f in page.EDIT],
                       fw is not None and fw.accessibleName() == "Remove filter 2")
        eq_screen.undo()
        found[view] += ([dict(f) for f in page.EDIT] == was,)
    page.set_view("table", remember=False)
    rows = page.editor.table.rowCount()
    page.editor.delete(0)
    stale = eq_screen.undos[-1]
    page.start_manual([], "from scratch")  # (another EQ shown before Undo)
    stale()
    check("filters: ✕ in the table and in Sliders says “Removed filter 2” with Undo; Undo puts that filter back in its "
          "place, as it was, and keeps the edits of the others",
          all(v[:3] == (["Removed filter 2"], True, [105, 8000]) and v[4] for v in found.values()) and rows == 3,
          found)
    check("filters: after a click on ✕ the focus is on the ✕ now in that row (a click gives a tool button none), so "
          "the message shows at the filters, not at the control used before",
          all(v[3] for v in found.values()), found)
    check("filters: Undo of a filter removed from an EQ that's no longer shown adds nothing to the EQ shown",
          page.EDIT == [] and page.editor.table.rowCount() == 0, page.EDIT)


def test_undo_of_a_removed_filter_after_undo_all_and_sort(eq_screen, check):
    # (a review of 2026-11-27: Undo all refills the same list, so a later Undo of a removed filter showed it twice;
    # after Sort it came back at its old number, between other filters)
    page = eq_screen.page
    page.start_manual([dict(f) for f in FILTERS], "pasted", "Removed")
    page.set_view("table", remember=False)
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
          after_undo_all == [105, 1000, 8000] and page.editor.table.rowCount() == 3, after_undo_all)
    check("filters: Undo of a filter removed before Sort puts it after the filter that was before it",
          after_sort == [8000, 9000, 1000], after_sort)


def _near(a, b, by=8):
    """Two colours the same but for a little rounding (each of red, green and blue within `by`)."""
    a, b = QColor(a), QColor(b)
    return max(abs(a.red() - b.red()), abs(a.green() - b.green()), abs(a.blue() - b.blue())) <= by


@pytest.fixture
def own_editor(eq_screen):
    """A filter editor of its own (three filters, the second switched off) in a window taller than it, as Your own
    filters has it; closed after."""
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
    ed = own_editor
    table = (ed.sizeHint().height(), ed.table.height(), ed.stack.y())
    ed.set_view("sliders")
    qt.pump(100)
    sliders = (ed.sizeHint().height(), ed.stack.y(), ed.sliders_scroll.height())
    ed.set_view("table")
    check("filters: the editor is as tall as the view shown, at the top of a taller window (a short table had an "
          "empty band under it, as tall as the Sliders view)",
          table[0] == table[1] < sliders[2] and table[2] == 0 and sliders[:2] == (sliders[2], 0), (table, sliders))


def test_no_filters_said_in_both_views(eq_screen, check):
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
        table = said(ed.table)
        ed.set_view("sliders")
        qt.pump(100)
        sliders = said(ed.sliders_scroll)
        line = ed.sliders_empty.label if ed.sliders_empty else None
        pre = ed.pre_meter.mapTo(ed, ed.pre_meter.rect().topRight()).x()
        right_of_pre = line is not None and line.mapTo(ed, line.rect().topLeft()).x() > pre
        ed.set_filters([dict(f) for f in FILTERS])
        qt.pump(50)
        after = said(ed.sliders_scroll)
    finally:
        qt.close(dlg)
    check("filters: with no filters both views say “No filters. Click Add filter.” (the Sliders view right "
          "of the pre-amp's column), and the line goes with the first filter",
          len(table) == 1 and len(sliders) == 1 and right_of_pre and after == [], (table, sliders, right_of_pre, after))


def test_editor_colours_are_the_themes(own_editor, eq_screen, check):
    from PySide6.QtCore import QPoint
    from ui import theme
    ed, qapp = own_editor, eq_screen.qapp

    def drawn():
        """(the pre-amp's bar, the card under a ✕, the longest run of the thumb's grey dot down a switched-off
        slider's middle) as drawn now, with the theme's colours for them."""
        t = theme.tokens()
        ed.set_view("table")
        qt.pump(100)
        x = ed.table.cellWidget(0, 6)
        img = qt.picture(ed.table.viewport())
        p = x.mapTo(ed.table.viewport(), QPoint(3, x.height() // 2))
        under_x = img.pixelColor(p).name()
        ed.set_view("sliders")
        qt.pump(100)
        holder = ed.sliders_scroll.widget()
        bar = ed.pre_meter  # (the pre-amp's: its track above 0 dB, where a pre-amp's cut never reaches)
        bar_colour = qt.picture(bar).pixelColor(bar.width() // 2, bar.height() // 4).name()
        off = holder.findChildren(QSlider)[1]
        pic = qt.picture(off)
        run = best = 0
        for y in range(pic.height()):
            run = run + 1 if _near(pic.pixelColor(pic.width() // 2, y), t["disabled"]) else 0
            best = max(best, run)
        return {"bar": (bar_colour, t["track"]), "under ✕": (under_x, t["card"]), "dot": best,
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
    ed.set_view("sliders")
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


def _ink_span(img, rect):
    """(first, last): the columns of rect in a picture with words in them (far from the colour at its left), from
    rect's left, read along its middle band (clear of a box's borders); None without words."""
    back = img.pixelColor(rect.left() + 1, rect.center().y())
    far = lambda c: max(abs(c.red() - back.red()), abs(c.green() - back.green()), abs(c.blue() - back.blue())) > 80
    cols = [x for x in range(rect.left(), rect.right() + 1)
            if any(far(img.pixelColor(x, y)) for y in range(rect.center().y() - 5, rect.center().y() + 6))]
    return (cols[0] - rect.left(), cols[-1] - rect.left()) if cols else None


def test_editor_headings_over_their_words(own_editor, check):
    # (2026-10-23, the restyle's recheck: the table's headings were all centred, so “Type” sat in the middle of its
    # column while its drop-downs' words start at their left; the result card and Your own filters both show it)
    from PySide6.QtCore import QPoint, QRect
    t = own_editor.table
    h = t.horizontalHeader()
    head, cells = qt.picture(h), qt.picture(t.viewport())
    spans = {}
    for c, name in ((0, "On"), (2, "Type"), (3, "Frequency (Hz)"), (4, "Gain (dB)"), (5, "Q")):
        x = h.sectionViewportPosition(c)
        w = t.cellWidget(0, c)
        at = w.mapTo(t.viewport(), QPoint(0, 0))
        words = _ink_span(cells, QRect(at, w.size()))
        spans[name] = (_ink_span(head, QRect(x, 0, h.sectionSize(c), h.height())),
                       words and (words[0] + at.x() - x, words[1] + at.x() - x))  # (both from the column's left)
    whole = all(a is not None and b is not None for a, b in spans.values())
    middle = lambda s: (s[0] + s[1]) / 2
    check("filters: the table's Type heading starts at the left, over its drop-downs' words (it sat in the middle of "
          "its column); the other headings stay centred over their values and ticks (the result card's and Your own "
          "filters' table)",
          whole and abs(spans["Type"][0][0] - spans["Type"][1][0]) <= 2
          and all(abs(middle(spans[k][0]) - middle(spans[k][1])) <= 3
                  for k in ("On", "Frequency (Hz)", "Gain (dB)", "Q")), spans)


def test_own_filters_sliders_whole(eq_screen, check, monkeypatch):
    # (found by the restyle's checkers, 2026-10-23: Your own filters with ten filters opened at its smallest height,
    # 820 x 573, and its Sliders view, 440 px tall, got 421: Qt works out a window's smallest height with the note's
    # wrapped second line counted as none, so the editor lost that line. Its bottom, the sideways scroll bar, was
    # under OK and Cancel, and the filters past the fifth couldn't be reached)
    from PySide6.QtCore import QPoint
    from PySide6.QtWidgets import QDialog, QPushButton
    from ui.filter_editor import FilterEditor
    from ui.window_parts import Footer
    page = eq_screen.page
    ten = "\n".join(f"Filter {i}: ON PK Fc {100 * i} Hz Gain 1 dB Q 1" for i in range(1, 11))
    seen = {}

    def where(dlg):
        """The sliders' scroll bar (its top, its bottom, shown, how far it scrolls), the editor's bottom and the
        buttons' top, in the window, as it is now."""
        ed = dlg.findChild(FilterEditor)
        bar = ed.sliders_scroll.horizontalScrollBar()
        top = bar.mapTo(dlg, QPoint(0, 0)).y()
        return {"window": (dlg.width(), dlg.height()), "bar": (top, top + bar.height(), bar.isVisible(), bar.maximum()),
                "editor ends": ed.mapTo(dlg, QPoint(0, ed.height())).y(),
                "buttons start": dlg.findChild(Footer).geometry().y()}

    def shown(dlg):  # (the window's exec: shown as it opens, its Sliders view chosen, then made as small as it goes)
        dlg.show()
        qt.pump(200)
        next(b for b in dlg.findChildren(QPushButton) if b.text() == "Sliders").click()
        qt.pump(200)
        seen["as it opens"] = where(dlg)
        dlg.resize(dlg.minimumSize())
        qt.pump(200)
        seen["at its smallest"] = where(dlg)
        dlg.hide()
        return QDialog.Rejected  # (Cancel: your own filters stay as they were)
    kept = page.S["best_fit"]["start_filters"]
    monkeypatch.setattr(QDialog, "exec", shown)
    try:
        page.S["best_fit"]["start_filters"] = ten
        page.settings.edit_your_filters()
    finally:
        page.S["best_fit"]["start_filters"] = kept
    whole = lambda s: s["bar"][2] and s["bar"][3] > 0 and s["bar"][1] <= s["editor ends"] <= s["buttons start"]
    check("filters: Your own filters' Sliders view is whole, its sideways scroll bar in sight above OK and Cancel, as "
          "the window opens and at its smallest (the window's smallest height counted the note's second line as none: "
          "the bar was under the buttons, the filters past the fifth out of reach)",
          len(seen) == 2 and all(whole(s) for s in seen.values()), seen)


def test_own_filters_one_filter_says_filter(eq_screen, check, monkeypatch, tmp_path):
    # (2026-11-10: Best fit's line said "starts from 1 filters" after Load a file… or OK in Your own filters)
    from PySide6.QtWidgets import QDialog, QFileDialog
    page = eq_screen.page
    said = []
    monkeypatch.setattr(page, "status", lambda text, *a, **k: said.append(text))
    monkeypatch.setattr(QDialog, "exec", lambda dlg, *a: QDialog.Accepted)
    kept = page.S["best_fit"]["start_filters"]
    one, two = tmp_path / "one.txt", tmp_path / "two.txt"
    one.write_text("Filter 1: ON PK Fc 1000 Hz Gain 2 dB Q 1\n", encoding="utf-8")
    two.write_text("Filter 1: ON PK Fc 1000 Hz Gain 2 dB Q 1\nFilter 2: ON PK Fc 3000 Hz Gain -2 dB Q 2\n",
                   encoding="utf-8")
    try:
        for path in (one, two):
            monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, p=path, **k: (str(p), ""))
            page.settings.load_your_filters()
        page.S["best_fit"]["start_filters"] = "Filter 1: ON PK Fc 1000 Hz Gain 2 dB Q 1"
        page.settings.edit_your_filters()
    finally:
        page.S["best_fit"]["start_filters"] = kept
        page.changed()
    said = [s for s in said if s.startswith(("Loaded ", "Best fit starts"))]
    check("filters: Best fit's line says “1 filter” for one of your own filters (from a file, or OK in Your own "
          "filters; it said “1 filters”), and “2 filters” for two",
          said[:3] == ["Loaded 1 starting filter for Best fit.", "Loaded 2 starting filters for Best fit.",
                       "Best fit starts from 1 filter."], said)


def test_own_filters_ok_with_no_filter_never_says_0_filters(eq_screen, check, monkeypatch):
    # (the text survey, 2026-11-23: OK in Your filters with no filter on said "Best fit starts from 0 filters.")
    from PySide6.QtWidgets import QDialog
    page = eq_screen.page
    said = []
    monkeypatch.setattr(page, "status", lambda text, *a, **k: said.append(text))
    monkeypatch.setattr(QDialog, "exec", lambda dlg, *a: QDialog.Accepted)
    kept = page.S["best_fit"]["start_filters"]
    try:
        page.S["best_fit"]["start_filters"] = "Preamp: -3 dB"  # (text, but no filter: OK empties the box)
        page.settings.edit_your_filters()
        emptied = (list(said), page.S["best_fit"]["start_filters"])
        del said[:]
        page.settings.edit_your_filters()  # (an empty box that stays empty)
        empty = list(said)
    finally:
        page.S["best_fit"]["start_filters"] = kept
        page.changed()
    check("filters: OK in Your filters with no filter says that the starting filters are cleared (it said “0 filters”); "
          "with an empty box it says nothing",
          emptied == (["Cleared starting filters for Best fit."], "") and empty == [], (emptied, empty))


def test_own_filters_window_ends_as_every_window(eq_screen, check, monkeypatch):
    # (2026-10-27, the rules' review: Enter in one of its boxes pressed OK and closed the window, and what the editor
    # changed ("Changed to …") was said in the main window's line, behind it)
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QKeyEvent
    from PySide6.QtWidgets import QApplication, QDialog, QLineEdit, QPushButton
    from ui.filter_editor import FilterEditor
    from ui.window_parts import Footer
    page = eq_screen.page
    seen = {}

    def shown(dlg):
        dlg.show()
        qt.pump(200)
        box = next(b for b in dlg.findChild(FilterEditor).findChildren(QLineEdit) if b.isVisible())  # (a cell)
        box.setFocus()
        qt.pump(50)
        QApplication.sendEvent(box, QKeyEvent(QEvent.KeyPress, Qt.Key_Return, Qt.NoModifier))
        qt.pump(50)
        seen["open after Enter in a box"] = dlg.isVisible()
        dlg.findChild(FilterEditor).say("Changed to 20000 Hz.")
        footer = dlg.findChild(Footer)
        seen["said"] = (footer.line.text.text() if footer else None, page.window_status_said[-1:]
                        if hasattr(page, "window_status_said") else [])
        seen["buttons"] = [b.text() for b in footer.findChildren(QPushButton) if b.isVisible()] if footer else None
        dlg.hide()
        return QDialog.Rejected
    kept = page.S["best_fit"]["start_filters"]
    monkeypatch.setattr(QDialog, "exec", shown)
    try:
        page.S["best_fit"]["start_filters"] = "Filter 1: ON PK Fc 1000 Hz Gain 2 dB Q 1"
        page.settings.edit_your_filters()
    finally:
        page.S["best_fit"]["start_filters"] = kept
    check("filters: Your own filters ends as every window: Enter in one of its boxes stays the box's (the window stays "
          "open), what the editor changed is said in its own line, then OK and Cancel",
          seen.get("open after Enter in a box") is True and (seen.get("said") or (None,))[0] == "Changed to 20000 Hz."
          and seen.get("buttons") == ["OK", "Cancel"], seen)


# ---------------------------------------------------------------- the Sliders view as a graphic EQ (2026-10-27)
def _sliders(ed):
    ed.set_view("sliders")
    qt.pump(150)
    return ed.sliders_scroll.widget().findChildren(QSlider)


def test_sliders_drawn_as_a_graphic_eq(own_editor, check):
    # (the user's ask: the sliders more polished. Each filled from 0 dB to its gain in the accent, its track in the
    # theme's, the dB marked at the left with a line across at each, each filter's number as on the EQ graph. The
    # columns start at the left, each as wide as its parts: the user, 2026-12-02; they shared the card's width)
    from PySide6.QtWidgets import QLabel
    from ui import filter_editor, theme
    ed = own_editor
    try:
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
        from PySide6.QtWidgets import QCheckBox, QToolButton
        holder = ed.sliders_scroll.widget()
        tick = next(w for w in holder.findChildren(QCheckBox) if w.accessibleName() == "Filter 1 on")
        x = next(w for w in holder.findChildren(QToolButton) if w.accessibleName() == "Remove filter 1")
        pair = (tick.mapTo(ed, tick.rect().center()).x() + x.mapTo(ed, x.rect().center()).x()) / 2
    finally:
        ed.set_view("table")
    check("filters: the Sliders view is a graphic EQ's: a slider filled from 0 dB to its gain in the accent (its track "
          "the theme's), the dB marked at the left (every 6 dB, 0 among them), each filter numbered as its handle on "
          "the EQ graph, the columns side by side from the left, the room left over after the last",
          _near(between, t["accent"]) and _near(above, t["strong"]) and filter_editor.ticks(12) == [-12, -6, 0, 6, 12]
          and filter_editor.ticks(30) == [-24, -12, 0, 12, 24] and len(numbers) == 3 and "1" in numbers[0]
          and "○" in numbers[1] and even and at_left, (between, above, numbers, xs, ed.width()))
    check("filters: a column's tick box and ✕ are in the middle under its slider (the tick box kept room for words, and the ✕ is in a wider button: "
          "the two were 9 px to the left)", abs(pair - xs[0]) <= 2, (pair, xs[0]))


def test_slider_moves_where_it_is_clicked_and_dragged(own_editor, check):
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    from ui import filter_editor
    ed = own_editor
    try:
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
    finally:
        ed.set_view("table")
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
    try:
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
        ed.show_values()  # (a filter dragged on the EQ graph)
        followed = (knobs[5].number(), box("Filter 3 Q").text())
        f1.setValue(f1.maximum())
        top = ed.filters[0]["freq"]
        f1.setValue(f1.minimum())
        ends = (top, ed.filters[0]["freq"])
        lim = {k: ed.limits.of("edit." + k) for k in ("freq", "q")}
    finally:
        ed.set_view("table")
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
    check("knobs: a knob's ends are the limits of an edit", ends == (lim["freq"]["max"], lim["freq"]["min"]),
          (ends, lim))


def test_table_has_room_for_its_columns_and_scroll_bar(eq_screen, check):
    # (a code review, 2026-11-10: the table's width was read before Qt had sized its columns, and had no room for the
    # scroll bar up and down: a scroll bar across showed and the ✕ column was cut; the corner between the two bars was
    # white in light)
    from PySide6.QtWidgets import QDialog, QVBoxLayout
    from ui import theme
    from ui.filter_editor import FilterEditor
    found = {}
    for dark in (False, True):
        theme.apply(qt.app(), dark=dark)
        for n in (3, 20):
            dlg = QDialog(eq_screen.page)
            dlg.resize(820, 700)
            v = QVBoxLayout(dlg)
            ed = FilterEditor(eq_screen.page.meta.get("limits", {}))
            ed.set_filters([{"enabled": True, "type": "PK", "freq": 100 * (i + 1), "gain": -3.5, "q": 1.41}
                            for i in range(n)])
            v.addWidget(ed, 1)
            dlg.show()
            qt.pump(150)
            t = ed.table
            found[("dark" if dark else "light", n)] = {
                "bar across": (t.horizontalScrollBar().isVisible(), t.horizontalScrollBar().maximum()),
                "bar up and down": t.verticalScrollBar().isVisible(),
                "columns": t.horizontalHeader().length(), "room": t.viewport().width(),
                "corner": t.cornerWidget() is not None}
            qt.close(dlg)
    theme.apply(qt.app(), dark=False)
    check("filters: the table is as wide as its columns, with room for the scroll bar up and down when its rows need "
          "one (a scroll bar across showed, and ✕ was cut), and a corner of its own (white in light), light and dark",
          all(f["bar across"] == (False, 0) and f["columns"] <= f["room"] and f["corner"]
              and f["bar up and down"] == (n == 20) for (_d, n), f in found.items()), found)


def test_tooltips_of_the_filter_controls(own_editor, check):
    # (the text survey, 2026-11-24: the ✕ of a row and the type, the tick box and the ✕ of a slider column show no
    # tooltip; a screen reader still reads their names. The slider and the frequency and Q boxes keep a tooltip)
    from PySide6.QtWidgets import QCheckBox, QLineEdit, QToolButton
    from ui.search_combo import SearchCombo
    ed = own_editor
    row_x = ed.table.cellWidget(0, 6)
    table = (row_x.toolTip(), row_x.accessibleName())
    try:
        sl = _sliders(ed)
        holder = ed.sliders_scroll.widget()
        named = lambda kind, name: next(w for w in holder.findChildren(kind) if w.accessibleName() == name)
        quiet = [named(SearchCombo, "Filter 1 type"), named(QCheckBox, "Filter 1 on"),
                 named(QToolButton, "Remove filter 1")]
        tips = [w.toolTip() for w in quiet]
        slider = sl[0].toolTip()
        freq = named(QLineEdit, "Filter 3 frequency (Hz)").toolTip()
        q = named(QLineEdit, "Filter 3 Q").toolTip()
        lim_f, lim_q = ed.limits.text("edit.freq"), ed.limits.text("edit.q")
    finally:
        ed.set_view("table")
    check("filters: the ✕ of a table row has no tooltip and keeps its name for a screen reader",
          table == ("", "Remove filter 1"), table)
    check("filters: the type, the tick box and the ✕ of a slider column have no tooltip (their names stay)",
          tips == ["", "", ""], tips)
    check("filters: the tooltip of a slider gives its filter, the keys and the double-click",
          slider == "Filter 1 gain · double-click: 0 dB · arrow keys: ±0.1 dB", slider)
    check("filters: the tooltip of a frequency or Q box of the sliders is its filter and value, then the limits in ( )",
          bool(lim_f) and bool(lim_q) and freq == f"Filter 3 frequency ({lim_f})" and q == f"Filter 3 Q ({lim_q})",
          (freq, q))


def test_tooltip_back_after_a_value_that_is_not_permitted(own_editor, check):
    # (2026-11-24: the box kept the problem message as its tooltip after a correct value was typed)
    ed = own_editor
    seen = {}
    try:
        for view in ("table", "sliders"):
            ed.set_view(view)
            qt.pump(50)
            if view == "table":
                box = ed.table.cellWidget(0, 5)
            else:
                from PySide6.QtWidgets import QLineEdit
                box = next(w for w in ed.sliders_scroll.widget().findChildren(QLineEdit)
                           if w.accessibleName() == "Filter 1 Q")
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
            seen[view] = (usual, problem, typed, (box.toolTip(), box.property("bad")))
    finally:
        ed.set_view("table")
    check("filters: a Q box shows the problem as its tooltip while its value is not permitted, and its usual tooltip "
          "again after a correct value is typed or the value is adjusted (the table and the sliders)",
          all(usual and problem == ("Enter a number", True) and typed == (usual, None)
              and done == (usual, None) for usual, problem, typed, done in seen.values()), seen)
