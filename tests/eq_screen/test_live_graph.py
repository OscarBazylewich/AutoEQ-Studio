"""Make an EQ's graph while you edit the filters (ui\\eq_page_live.py; the user's ask, 2026-10-27: changing a slider
or a table's value far below the graph, its result couldn't be seen): it floats over the page while the filters are
in sight and the graph is not, with no edit needed (the user's ask, 2026-11-30), clear of the filters (or of the
control in use), following each edit with the page's own curves; it goes when the graph comes back into sight; the tick box beside the filters' tools, or its ✕, turns it off
and that's kept. One page for the file (the eq_screen fixture), a run's result on its card."""
import numpy as np
from PySide6.QtCore import QPoint, QRect
from PySide6.QtWidgets import QSlider, QToolButton

from helpers import eqpage, qt


def _rect(page, w):
    vp = page.page_area.viewport()
    return QRect(w.mapTo(vp, QPoint(0, 0)), w.size())


def _ready(eq_screen):
    """A result on the card, the Sliders view, the floating graph on; its sliders."""
    page = eq_screen.page
    if not page.current()[1]:
        eqpage.quick_run(eq_screen)
    page.set_live_graph_on(True)
    page.set_view("sliders", remember=False)
    qt.pump(100)
    return page.editor.sliders_scroll.widget().findChildren(QSlider)


def _nudge(page, s, by=5):
    s.setFocus()
    s.setValue(s.value() + by)
    qt.pump(80)


def test_floats_over_the_page_while_the_graph_is_out_of_sight(eq_screen, check):
    page = eq_screen.page
    sl = _ready(eq_screen)
    area = page.page_area
    try:
        area.verticalScrollBar().setValue(0)  # (the graph in sight)
        qt.pump(80)
        _nudge(page, sl[0])
        lg = getattr(page, "live_graph", None)
        with_graph = lg is not None and lg.isVisible()
        area.ensureWidgetVisible(page.editor, 0, 20)  # (the filters in sight, the graph scrolled away)
        qt.pump(80)
        lg = getattr(page, "live_graph", None)
        at_once = lg is not None and lg.isVisible() and np.allclose(lg.shown[3], page._live_series["with"])
        _nudge(page, sl[0])
        lg = page.live_graph
        shown = lg.isVisible()
        clear = not _rect(page, lg).intersects(_rect(page, sl[0]))
        first = np.array(lg.shown[3])
        same = np.allclose(first, page._live_series["with"])
        _nudge(page, sl[0], 30)
        follows = not np.allclose(np.array(lg.shown[3]), first) and np.allclose(lg.shown[3], page._live_series["with"])
        area.verticalScrollBar().setValue(0)  # (back to the graph)
        qt.pump(80)
        gone = not lg.isVisible()
        page.live_check.setChecked(False)
        area.ensureWidgetVisible(page.editor, 0, 20)
        qt.pump(80)
        unticked = not lg.isVisible()
        page.live_check.setChecked(True)  # (ticked with the graph out of sight: no scroll and no edit after it)
        qt.pump(80)
        ticked = lg.isVisible()
    finally:
        page.set_live_graph_on(True)
        page.set_view("table", remember=False)
        page.undo_all()
    check("live graph: scrolled to the filters with the graph out of sight, the graph floats over the page at once, "
          "with no edit, and has the page's own curves", at_once, at_once)
    check("live graph: unticked, a scroll to the filters shows nothing; ticked there, it floats at once",
          unticked and ticked, (unticked, ticked))
    check("live graph: an edit while the graph is in sight shows nothing more; with the graph scrolled away, the graph "
          "floats over the page clear of the slider in use, with the page's own curves, and follows the next edit; "
          "scrolled back to the graph, it goes",
          not with_graph and shown and clear and same and follows and gone,
          (with_graph, shown, clear, same, follows, gone))


def test_clear_of_the_filters_at_the_top(eq_screen, check):
    # (the filters at the top of what's shown: at the top it went over the sliders beside the one held)
    page = eq_screen.page
    sl = _ready(eq_screen)
    area = page.page_area
    try:
        y = page.editor.mapTo(area.widget(), QPoint(0, 0)).y()
        area.verticalScrollBar().setValue(y)  # (the filters' top at the top of what's shown)
        qt.pump(80)
        _nudge(page, sl[0])
        lg = page.live_graph
        r, vp = _rect(page, lg), area.viewport().rect()
        place = (lg.isVisible(), r.bottom() > vp.center().y(), r.intersects(_rect(page, page.editor).intersected(vp)))
    finally:
        page.set_view("table", remember=False)
        page.undo_all()
        page.hide_live_graph()
    check("live graph: with the filters at the top of what's shown, it floats at the bottom, clear of them",
          place[0] and place[1] and not place[2], place)


def test_beside_the_table_in_a_wide_window(eq_screen, check):
    # (shown without an edit, at the top of what's shown it stayed over All results… and the result's line)
    page = eq_screen.page
    _ready(eq_screen)
    area = page.page_area
    size = page.size()
    try:
        page.set_view("table", remember=False)
        page.resize(1500, 900)
        qt.pump(200)
        for _ in range(12):  # (the part beside the table as tall as the floating graph)
            if page.editor.height() >= 300:
                break
            page.add_filter()
            qt.pump(60)
        area.ensureWidgetVisible(page.editor, 0, 20)
        qt.pump(120)
        lg = getattr(page, "live_graph", None)
        shown = lg is not None and lg.isVisible()
        r = _rect(page, lg) if shown else QRect()
        e = _rect(page, page.editor)
        place = {"it floats": shown,
                 "clear of the table": shown and not r.intersects(_rect(page, page.editor.table)),
                 "clear of All results…": shown and not r.intersects(_rect(page, page.all_btn)),
                 "at the right of the filters' part": shown and r.right() == e.right() and r.top() >= e.top(),
                 "all in what the page shows": shown and area.viewport().rect().contains(r)}
        page.set_view("sliders", remember=False)  # (the sliders fill that part: the usual places)
        qt.pump(120)
        sliders = shown and (not lg.isVisible() or _rect(page, lg) != r)
    finally:
        page.set_view("table", remember=False)
        page.undo_all()
        page.resize(size)
        qt.pump(200)
    check("live graph: in a window 1500 px wide with the table of the filters in sight, it floats in the empty part "
          "at the table's right, over nothing: not the table, not All results…", all(place.values()), place)
    check("live graph: in the Sliders view, which fills that part, it has left that place", sliders, sliders)


def test_turned_off_and_kept(eq_screen, check):
    page, sw = eq_screen.page, eq_screen.sw
    sl = _ready(eq_screen)
    area = page.page_area
    try:
        area.ensureWidgetVisible(page.editor, 0, 20)
        qt.pump(80)
        page.live_check.setChecked(False)
        _nudge(page, sl[0])
        off = (getattr(page, "live_graph", None) is None or not page.live_graph.isVisible(), sw.s.get("live_graph"))
        page.live_check.setChecked(True)
        _nudge(page, sl[0])
        on = page.live_graph.isVisible()
        x = next(b for b in page.live_graph.findChildren(QToolButton) if b.text() == "✕")
        n = len(eq_screen.said)
        x.click()
        qt.pump(50)
        closed = (not page.live_graph.isVisible(), page.live_check.isChecked(), sw.s.get("live_graph"))
        said = (eq_screen.said[n:], eq_screen.undo_offered())
        eq_screen.undo()
        qt.pump(50)
        back = (page.live_graph.isVisible(), page.live_check.isChecked(), sw.s.get("live_graph"))
    finally:
        page.set_live_graph_on(True)
        page.set_view("table", remember=False)
        page.undo_all()
    check("live graph: unticked, an edit shows nothing and that's kept; ticked again it floats; "
          "its ✕ hides it and turns it off (the tick box unticked, kept)",
          off == (True, False) and on and closed == (True, False, False), (off, on, closed))
    # (the control audit, 2026-11-27, 2-8: the ✕ turned it off for good without a word)
    check("live graph: its ✕ says “Graph hidden” with Undo; Undo turns it on again (the tick box ticked, kept) and "
          "shows it again", said == (["Graph hidden"], True) and back == (True, True, True), (said, back))
