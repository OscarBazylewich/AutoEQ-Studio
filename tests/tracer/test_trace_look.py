"""The tracer's window in Windows 11's look (ui\\trace_window.py and theme_sheet.py's tracer part: the restyle's
stage 2, 2026-10-23): the picture's card drawn in the theme's colours and following a change, no control with a style
of its own (the traced colour's swatch: only that colour; a drop-down's search list neither), the chosen curve's row
marked as a chosen list row (and the mark moved without rebuilding the rows), its dot and ✕ filled when pointed at,
the Automatic settings card's content at a card's inset, nothing cut or squeezed at the new sizes, Windows 11's symbols
beside the main actions' words, each curve's dot and ✕ named with the curve's name for a screen reader, and the notes
and the zoom bar taking no room while they've nothing to show.

On Make an EQ (the eq_screen fixture), each test with a tracer's window of its own (deleted at its end) and the app's
sample graph, its dB values typed whatever Windows' text reader read (as test_trace_window.py does)."""
from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QFocusEvent, QPalette
from PySide6.QtWidgets import (QApplication, QCheckBox, QLabel, QLineEdit, QPushButton, QStyle, QStyleOptionComboBox,
                               QToolButton, QWidget)

from helpers import qt
from ui.search_combo import SEARCH_FROM
from ui.trace_window import TOOLS, TraceWindow, sample_image

COVERS = ("ui.eq_page",)  # (the window is opened for Make an EQ's page)


def _new(eq_screen):
    """A tracer's window of this test's own, at its usual size, as Make an EQ opens it (qt.close deletes it)."""
    tw = TraceWindow(eq_screen.page)
    tw.fill_comp()
    tw.resize(1320, 860)
    tw.show()
    qt.pump(100)
    return tw


def _sample(eq_screen, tw, curves):
    """The sample graph in the window, its dB values typed, Auto trace `curves` times."""
    img, _s = sample_image()
    tw.load_image(img, "Sample IEM")
    eq_screen.wait_for(lambda: not tw.reading, 60)
    tw.t.v.update(d1="90", d2="40")
    for _ in range(curves):
        tw.auto_trace()
    qt.pump(100)


def _near(colour, want, by=6):
    """A QColor within `by` of the colour `want` (#rrggbb) in each of red, green and blue."""
    w = [int(want[i:i + 2], 16) for i in (1, 3, 5)]
    return all(abs(a - b) <= by for a, b in zip((colour.red(), colour.green(), colour.blue()), w))


def test_picture_card_follows_the_theme(eq_screen, check):
    from ui import theme
    qapp = eq_screen.qapp
    tw = _new(eq_screen)
    seen = {}
    try:
        for dark in (True, False):
            theme.apply(qapp, dark=dark)
            qt.pump(100)
            t = theme.tokens()
            img = tw.stage.grab().toImage()
            h = img.height()
            seen["dark" if dark else "light"] = (img.pixelColor(6, h // 2).name(), t["card"].lower(),
                                                 _near(img.pixelColor(0, h // 2), t["line"]))
    finally:
        qt.light(qapp)  # (the light theme back, whatever happened: every later test runs light)
        qt.pump(50)
    # (a drop-down's long list, with its search box, opened once so it's looked at too: "Target of the graph" (in
    # sight for a difference from a target; until 2026-11-16 "The graph shows" had the targets) given more choices
    # than open without it. It had a style of its own until 2026-10-23, and this check let it off)
    tw.show_tab(2)
    tw.set_shows("difference")
    for k in range(SEARCH_FROM + 1):
        tw.comp.addItem(f"target {k}", f"target {k}.csv")
    tw.comp.showPopup()
    qt.pump(50)
    tw.comp.hidePopup()
    own = sorted(w.objectName() or type(w).__name__ for w in tw.findChildren(QWidget) if w.styleSheet())
    qt.close(tw)
    check("tracer: the picture's card is drawn in the theme's card colour and border, dark and light (it follows a "
          "change), and no control of the window has a style of its own",
          all(px == card and line for px, card, line in seen.values()) and seen["dark"][0] != seen["light"][0]
          and not own, (seen, own))


def test_chosen_curve_row(eq_screen, check):
    from ui import theme
    tw = _new(eq_screen)
    _sample(eq_screen, tw, 2)
    tw.show_tab(1)  # (the curves' rows are on 2 Trace)
    tw.select_curve(0)
    qt.pump(50)
    first = [r.property("trRow") for r in tw.curve_rows]
    rows = list(tw.curve_rows)
    QApplication.sendEvent(rows[1].findChild(QLineEdit), QFocusEvent(QEvent.FocusIn, Qt.MouseFocusReason))
    qt.pump(50)
    moved = ([r.property("trRow") for r in tw.curve_rows], tw.curve_rows == rows)
    img = rows[1].grab().toImage()
    fill, want = img.pixelColor(img.width() // 2, 1).name(), theme.tokens()["subtle_sel"].lower()
    swatch = tw.swatch.styleSheet()
    # a contrast theme (a stand-in, as tests\\ui\\test_theme.py's): the chosen row in Windows' highlight colour, its
    # words in the highlight's text colour (not the theme's white text on it)
    qapp = eq_screen.qapp
    try:
        theme.apply(qapp, dark=False, contrast=dict(theme.LIGHT, bg="#000000", card="#000000", ink="#ffffff",
                                                    muted="#ffffff", field="#000000", subtle_sel="#1aebff",
                                                    sel_ink="#000000"))
        qt.pump(50)
        words = rows[1].findChild(QLabel)
        img = rows[1].grab().toImage()
        contrast = (img.pixelColor(img.width() // 2, 1).name(), words.palette().color(QPalette.WindowText).name())
    finally:
        qt.light(qapp)  # (the light theme back, whatever happened: every later test runs light)
        qt.pump(50)
    qt.close(tw)
    check("tracer: the chosen curve's row is marked as a chosen list row (a quiet fill, the accent's bar; in a contrast "
          "theme Windows' highlight, its words in the highlight's text colour), and typing in another curve's name "
          "moves the mark there without rebuilding the rows; the traced colour's swatch sets only that colour (its "
          "frame follows the theme)",
          first == ["chosen", ""] and moved == (["", "chosen"], True) and fill == want
          and contrast == ("#1aebff", "#000000") and swatch.startswith("background: rgb(") and "border" not in swatch,
          (first, moved, fill, want, contrast, swatch))



def test_traced_colour_has_its_words(eq_screen, check):
    # (2026-11-27, faults seen in the pictures: beside Trace automatically an empty gray square showed: the swatch of
    # the traced colour, gray for the sample's gray target line, with no words; it read as an empty control)
    tw = _new(eq_screen)
    seen = {}
    try:
        tw.show_tab(1)
        qt.pump(50)
        seen["no image"] = (tw.swatch_lab.isVisible(), tw.swatch.isVisible())
        _sample(eq_screen, tw, 1)
        tw.show_tab(1)
        qt.pump(50)
        seen["traced"] = (tw.swatch_lab.isVisible(), tw.swatch.isVisible())
        seen["words"] = tw.swatch_lab.text()
        lab, sw = tw.swatch_lab.geometry(), tw.swatch.geometry()
        seen["before the swatch, on its line"] = lab.right() < sw.left() and abs(lab.center().y() - sw.center().y()) <= 2
    finally:
        qt.close(tw)
    check("tracer: the traced colour's swatch has its words before it (“Traced color”), both shown only with a traced "
          "curve", seen.get("no image") == (False, False) and seen.get("traced") == (True, True)
          and seen.get("words") == "Traced color" and seen.get("before the swatch, on its line"), seen)


def test_open_image_once(eq_screen, check):
    # (Gemini's finding 15, 2026-11-27: with no picture, Open image… showed twice, in the top row and in the drop
    # zone; the top row's now shows only with a picture, beside Remove image)
    tw = _new(eq_screen)
    seen = {}
    shown = lambda: {"top row": tw.open_btn.isVisible(), "drop zone": tw.stage.choose_btn.isVisible(),
                     "Remove image": tw.remove_btn.isVisible()}
    try:
        seen["no image"] = shown()
        _sample(eq_screen, tw, 0)
        seen["a picture"] = shown()
        tw.remove_image()  # (no curve traced: no question)
        qt.pump(100)
        seen["removed"] = shown()
        seen["focus after Remove image"] = tw.focusWidget() is tw.stage.choose_btn
    finally:
        qt.close(tw)
    check("tracer: Open image… shows once: in the drop zone with no picture, in the top row beside Remove image with "
          "one; after Remove image the drop zone's has the focus",
          seen.get("no image") == {"top row": False, "drop zone": True, "Remove image": False}
          and seen.get("a picture") == {"top row": True, "drop zone": False, "Remove image": True}
          and seen.get("removed") == seen.get("no image") and seen.get("focus after Remove image"), seen)

def test_chosen_rows_buttons_pointed_at(eq_screen, check):
    # (2026-10-23: pointed at, the chosen curve's dot and ✕ showed almost no fill: the quiet buttons' own fill on the
    # chosen row's, #eaeaea on #ececec in light, #383838 on #3a3a3a in dark. Now as Find…'s row's ✕: Windows 11 lays
    # a quiet button's fill, the text's colour at 6 % (4 % pressed), over the row's)
    from PySide6.QtCore import QPoint, QPointF
    from PySide6.QtGui import QMouseEvent
    from ui import theme
    qapp = eq_screen.qapp
    tw = _new(eq_screen)
    _sample(eq_screen, tw, 2)
    tw.select_curve(0)
    qt.pump(50)

    def laid_over(under, ink, alpha):
        return [round(u * (1 - alpha / 255) + int(ink[k:k + 2], 16) * alpha / 255) for u, k in zip(under, (1, 3, 5))]
    seen = {}
    try:
        for dark in (True, False):
            theme.apply(qapp, dark=dark)
            qt.pump(100)
            row, ink = tw.curve_rows[0], theme.tokens()["sel_ink"]
            for name, b in zip(("dot", "✕"), row.findChildren(QPushButton)):
                b.setAttribute(Qt.WA_UnderMouse, True)  # (the mouse on it, as Qt tells a button)
                mid = QPointF(b.rect().center())
                QApplication.sendEvent(b, QMouseEvent(QEvent.MouseMove, mid, QPointF(b.mapToGlobal(mid)), Qt.NoButton,
                                                      Qt.NoButton, Qt.NoModifier))
                for state, alpha in (("pointed at", 15), ("pressed", 10)):
                    b.setDown(state == "pressed")
                    b.update()
                    qt.pump(50)
                    img = row.grab().toImage()
                    under = img.pixelColor(img.width() // 2, 1)  # (the row's own fill, above its name's box)
                    fill = img.pixelColor(b.mapTo(row, QPoint(3, b.height() // 2)))  # (inside it, beside its symbol)
                    want = laid_over((under.red(), under.green(), under.blue()), ink, alpha)
                    seen[f"{'dark' if dark else 'light'}, {name} {state}"] = (
                        fill.name(), under.name(), all(abs(a - w) <= 2 for a, w in zip(fill.getRgb()[:3], want)))
                b.setDown(False)
                b.setAttribute(Qt.WA_UnderMouse, False)
                b.update()
    finally:
        qt.light(qapp)  # (the light theme back, whatever happened: every later test runs light)
        qt.pump(50)
    qt.close(tw)
    check("tracer: the chosen curve's dot and ✕, pointed at or pressed, show a fill of their own over the chosen row's "
          "(its text colour at 6 %, 4 % pressed, as Find…'s row's ✕ and Windows 11's quiet buttons), dark and light",
          len(seen) == 8 and all(fill != under and ok for fill, under, ok in seen.values()), seen)


def test_cards_content_at_one_inset(eq_screen, check):
    # (2026-10-23: a card frame kept Qt's own 9 px layout margin on top of the card's padding, so its content
    # started 5 px further in)
    from PySide6.QtCore import QPoint
    from ui import theme_sheet
    tw = _new(eq_screen)
    axes = tw.boxes["d1"].parentWidget()
    red = next(lab for lab in axes.findChildren(QLabel) if lab.text() == "Red lines (dB)")

    def sides(w, card):  # (how far in from the card's left edge, and from its right edge)
        at = w.mapTo(card, QPoint(0, 0)).x()
        return at, card.width() - at - w.width()
    got = {"1 Axes": sides(red, axes)[0], "1 Axes' right": sides(tw.boxes["d2"], axes)[1]}
    row = tw.tab_btns[0].parentWidget()
    ends = row.width() - tw.revert_btn.mapTo(row, QPoint(0, 0)).x() - tw.revert_btn.width()
    after = tw.revert_btn.mapTo(row, QPoint(0, 0)).x() - tw.tab_btns[2].mapTo(row, QPoint(0, 0)).x() \
        - tw.tab_btns[2].width()
    qt.close(tw)
    inset = theme_sheet.CARD + 1  # (inside its 1 px border)
    check("tracer: the content of the card 1 Axes starts and ends at a card's inset; Revert to defaults is at the "
          "end of the tabs' row, clear of 3 Save", set(got.values()) == {inset} and 0 <= ends <= 12 and after >= 8,
          (got, inset, ends, after))


def test_nothing_cut_at_the_new_sizes(eq_screen, check):
    tw = _new(eq_screen)
    _sample(eq_screen, tw, 3)

    def cut():
        """Buttons, tick boxes and one-line labels narrower than their words; the settings' side wider than its
        room (it would be cut at the right: it can't scroll sideways)."""
        out = [(type(w).__name__, w.text() or w.toolTip()[:24], w.width(), w.sizeHint().width())
               for w in tw.findChildren(QWidget) if w.isVisible()
               and (isinstance(w, (QPushButton, QToolButton, QCheckBox)) or isinstance(w, QLabel) and not w.wordWrap()
                    and w.text()) and w.width() < w.sizeHint().width()]
        side, room = tw.side_scroll.widget(), tw.side_scroll.viewport().width()
        if max(side.width(), side.minimumSizeHint().width()) > room:
            out.append(("the side", side.width(), side.minimumSizeHint().width(), room))
        return out
    def each_card():
        """cut() for each step's card (the side shows one at a time, the UI audit 2026-11-08); 3 Save also with a
        difference from a target, which shows the row "Target of the graph" (2026-11-16)."""
        out = []
        for i in range(3):
            tw.show_tab(i)
            qt.pump(50)
            out += cut()
        tw.set_shows("difference")
        qt.pump(50)
        out += cut() if tw.comp.isVisible() else [("Target of the graph", "not in sight")]
        tw.set_shows("measurement")
        return out

    def longest_choice():
        """(the room for the words in "The graph shows", its longest choice, the width of that choice); 3 Save is in
        sight."""
        combo = tw.shows
        opt = QStyleOptionComboBox()
        combo.initStyleOption(opt)
        field = combo.style().subControlRect(QStyle.CC_ComboBox, opt, QStyle.SC_ComboBoxEditField, combo).width()
        words = max((combo.itemText(k) for k in range(combo.count())), key=combo.fontMetrics().horizontalAdvance)
        return field, words, combo.fontMetrics().horizontalAdvance(words)
    at_default = each_card()
    field, words, width = longest_choice()
    slider = tw.tol.width()
    tw.resize(tw.minimumSizeHint())
    qt.pump(100)
    at_least = each_card()
    field_least = longest_choice()[0]  # (there, the side has its scroll bar)
    qt.close(tw)
    check("tracer: nothing is cut or squeezed at Windows 11's sizes (10.5 pt text, symbols beside the words): every "
          "button, tick box and label as wide as its words, the settings' side within its room, “A measurement as the "
          "difference from a target” whole in its drop-down, the colour tolerance slider at least 150 px; at the usual "
          "size and the window's smallest",
          not at_default and not at_least and words == "A measurement as the difference from a target"
          and field >= width and field_least >= width and slider >= 150,
          (at_default, at_least, field, field_least, words, width, slider))


def test_symbols_beside_the_words(eq_screen, check):
    tw = _new(eq_screen)
    _sample(eq_screen, tw, 0)  # (a picture: the zoom bar shows)
    # (the header's Open image… and the empty page's: one act, one name, 2026-10-27)
    words = [("Open image…", tw.open_btn), ("Remove image", tw.remove_btn), ("Guide", tw.guide_btn),
             ("Open image…", tw.stage.choose_btn), ("Add a curve", tw.add_btn), ("Trace automatically", tw.auto_btn),
             ("Add as measurement", tw.save_btn),
             ("Save .txt…", tw.download_btn), ("Show all", tw.stage.zoom_btns["fit"]),
             *[(text, tw.tool_btns[key]) for key, text, _tip in TOOLS]]
    wrong = [w for w, b in words if b.text() != w or b.icon().isNull()]
    # (2026-10-27, UI-RULES 9: in one row every button has its symbol or none does: Smooth and Clear had none, so the
    # edit row has none now; Add as target has Add as measurement's: since 2026-11-16 it is the same button)
    tw.set_shows("target")
    if tw.save_btn.text() != "Add as target" or tw.save_btn.icon().isNull():
        wrong.append(tw.save_btn.text())
    wrong += [b.text() for b in tw.edit_btns.values() if not b.icon().isNull()]
    alone = {k: (b.text(), b.icon().isNull(), b.accessibleName()) for k, b in tw.stage.zoom_btns.items() if k != "fit"}
    qt.close(tw)
    check("tracer: Windows 11's symbols beside the main actions' and the tools' words (the words kept; Guide and "
          "Add a curve without their old “? ” and “+ ”), every button of a row alike (the edit row with none), zoom "
          "in and out as symbols alone, named for a screen reader",
          not wrong and alone == {"out": ("", False, "Zoom out (-)"), "in": ("", False, "Zoom in (+)")},
          (wrong, alone))


def test_buttons_without_a_tooltip(eq_screen, check):
    # (the text survey, 2026-11-24: the owner removed the tooltips of the zoom bar, of Click curve, Draw and
    # Erase, of Open image… and of Remove image; Move keeps one, in the owner's words. Zoom out and Zoom in show only a
    # symbol: they keep their names for a screen reader, which came from their tooltips before)
    tw = _new(eq_screen)
    _sample(eq_screen, tw, 0)
    zoom = tw.stage.zoom_btns
    tips = {"zoom out": zoom["out"].toolTip(), "show all": zoom["fit"].toolTip(), "zoom in": zoom["in"].toolTip(),
            **{key: tw.tool_btns[key].toolTip() for key in ("trace", "draw", "erase", "pan")},
            "Open image…": tw.open_btn.toolTip(), "Remove image": tw.remove_btn.toolTip()}
    names = (zoom["out"].accessibleName(), zoom["in"].accessibleName())
    qt.close(tw)
    want = dict.fromkeys(tips, "")
    want["pan"] = "Pan image: drag, Space+drag, or right-drag (H)"
    check("tracer: no tooltip on the zoom bar, Click curve, Make a line, Erase, Open image… and Remove image; Move's "
          "tooltip in the owner's words; Zoom out and Zoom in keep their names for a screen reader",
          tips == want and names == ("Zoom out (-)", "Zoom in (+)"), (tips, names))


def test_curve_rows_named_for_a_screen_reader(eq_screen, check):
    # (2026-10-23: every curve's dot was read as “Trace into this curve” and every ✕ as “Delete this curve”, so a
    # screen reader couldn't tell the curves apart; the row's buttons now the shared quiet ones, as the zoom bar's)
    tw = _new(eq_screen)
    _sample(eq_screen, tw, 2)
    names = [[b.accessibleName() for b in r.findChildren(QPushButton)] for r in tw.curve_rows]
    box = tw.curve_rows[1].findChild(QLineEdit)
    box.setText("Right")
    box.textEdited.emit("Right")  # (as typing it does)
    renamed = [b.accessibleName() for b in tw.curve_rows[1].findChildren(QPushButton)]
    quiet = sorted({b.property("quiet") for r in tw.curve_rows for b in r.findChildren(QPushButton)}
                   | {b.property("quiet") for b in tw.stage.zoom_btns.values()})
    qt.close(tw)
    check("tracer: each curve's dot and ✕ are named with the curve's name for a screen reader (“Select curve L”, "
          "“Remove curve L”), again when it's renamed; they and the zoom bar's buttons are the shared quiet buttons",
          names == [["Select curve L", "Remove curve L"], ["Select curve R", "Remove curve R"]]
          and renamed == ["Select curve Right", "Remove curve Right"] and quiet == ["true"], (names, renamed, quiet))


def test_notes_and_zoom_bar_take_no_room_when_empty(eq_screen, check):
    tw = _new(eq_screen)
    fresh = (tw.axis_note.isVisible(), tw.save_note.isVisible(), tw.stage.zoom_box.isVisible())
    _sample(eq_screen, tw, 0)
    loaded = (tw.axis_note.isVisible() and bool(tw.axis_note.text()), tw.stage.zoom_box.isVisible(),
              tw.save_note.isVisibleTo(tw.save_note.parentWidget()) == bool(tw.save_note.text()))  # (on 3 Save)
    tw.remove_image()  # (nothing traced: removed without asking)
    qt.pump(50)
    removed = (tw.axis_note.isVisible(), tw.save_note.isVisible(), tw.stage.zoom_box.isVisible())
    qt.close(tw)
    check("tracer: a note with nothing to say takes no room (no empty row at a card's foot), and the zoom bar shows "
          "only with a picture (on a new window too)",
          fresh == (False, False, False) and loaded == (True, True, True) and removed == (False, False, False),
          (fresh, loaded, removed))


def test_one_step_at_a_time(eq_screen, check):
    # (the UI audit, 2026-11-08: no large title, the picture's name in bold at the top, its size in gray, or "No
    # picture"; the side's Automatic settings card, then the tabs 1 Axes, 2 Trace and 3 Save with one card at a time; a
    # new picture shows 1 Axes, a key of the Trace step (A, T…) shows 2 Trace; 1 Axes in two rows, its labels at the
    # left; 2 Trace with Trace automatically first and "Trace manually" over the tools and the edit row. The user,
    # 2026-12-03: "Curves" over the curves, and the two line settings last under "Line settings", since Click curve
    # uses them too)
    from PySide6.QtGui import QKeyEvent
    tw = _new(eq_screen)
    empty = (tw.file_lab.text(), tw.size_lab.text(), tw.file_lab.property("role"),
             [lab.text() for lab in tw.findChildren(QLabel) if lab.text() == "Trace a graph image"])
    _sample(eq_screen, tw, 0)
    loaded = (tw.file_lab.text(), bool(tw.size_lab.text()), tw.pages.currentIndex(),
              [b.isChecked() for b in tw.tab_btns], [b.text() for b in tw.tab_btns])
    shown = []
    for i in range(3):
        tw.show_tab(i)
        qt.pump(30)
        shown.append([w.isVisible() for w in (tw.boxes["d1"], tw.auto_btn, tw.save_btn)] + [tw.revert_btn.isVisible()])
    tw.show_tab(0)
    tw.activateWindow()
    tw.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_T, Qt.NoModifier))
    after_key = tw.pages.currentIndex()
    axes = tw.boxes["d1"].parentWidget()
    rows = [lab.text() for lab in axes.findChildren(QLabel) if lab.text() in ("Red lines (dB)", "Blue lines (Hz)",
                                                                               "Top", "Bottom", "Left", "Right")]
    names = [tw.boxes[k].accessibleName() for k in ("d1", "d2", "f1", "f2")]
    card = tw.auto_btn.parentWidget()
    order = sorted((w.mapTo(card, w.rect().topLeft()).y(), name) for name, w in
                   (("auto", tw.auto_btn), ("curves head", tw.curves_head), ("curves", tw.curves_box),
                    ("add", tw.add_btn), ("manual", tw.manual_head), ("tools", tw.tool_btns["trace"]),
                    ("edit", tw.edit_btns["undo"]), ("lines head", tw.lines_head), ("lines note", tw.lines_note),
                    ("tol", tw.tol), ("dashed", tw.dashed)))
    heads = [(lab.text(), lab.property("role")) for lab in (tw.curves_head, tw.manual_head, tw.lines_head)]
    heads.append((tw.lines_note.text(), tw.lines_note.property("role")))
    clear_apart = tw.edit_btns["clear"].x() - tw.edit_btns["redo"].geometry().right()
    qt.close(tw)
    check("tracer: no large title; the top shows No picture, then the picture's name in bold (a heading) with its "
          "size in gray; the side has the tabs 1 Axes, 2 Trace and 3 Save, one card at a time under the Automatic "
          "settings card; a new picture shows 1 Axes, the key T shows 2 Trace",
          empty == ("No image", "", "heading", []) and loaded[0] == "Sample IEM" and loaded[1]
          and loaded[2:] == (0, [True, False, False], ["1  Axes", "2  Trace", "3  Save"])
          and shown == [[True, False, False, True], [False, True, False, True], [False, False, True, True]]
          and after_key == 1, (empty, loaded, shown, after_key))
    check("tracer: 1 Axes has two rows, Red lines (dB) with Top and Bottom, Blue lines (Hz) with Left and Right (the "
          "boxes' full names for a screen reader); 2 Trace has Trace automatically first, then Curves with the "
          "curves and Add a curve, then Trace manually with its tools and the edit row, Clear set apart, then Line "
          "settings with its gray line, Color tolerance and Dashed or dotted line",
          rows == ["Red lines (dB)", "Top", "Bottom", "Blue lines (Hz)", "Left", "Right"]
          and names == ["Top red line (dB)", "Bottom red line (dB)", "Left blue line (Hz)", "Right blue line (Hz)"]
          and [n for _y, n in order] == ["auto", "curves head", "curves", "add", "manual", "tools", "edit",
                                         "lines head", "lines note", "tol", "dashed"] and clear_apart >= 12
          and heads == [("Curves", "section"), ("Trace manually", "section"), ("Line settings", "section"),
                        ("For Trace automatically and Click curve", "muted")], (rows, names, order, clear_apart, heads))
