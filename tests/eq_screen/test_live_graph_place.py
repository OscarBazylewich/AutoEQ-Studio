"""The floating graph (ui\\eq_page_live.py) with Adjust…'s window, moved and given a size, the names that hide and
show their curves, and Files (the user, 2026-12-02): Adjust…'s window has no graph of its own, so the copy shows with
it while the page's graph is out of sight or under the window, clear of the window; the copy is moved by its head
and sized by its edges with the mouse, kept, and a double-click on its head gives its place back to the app; a click
on a curve's name, on the graph or on the copy, takes that curve out of both; Files selects which files Channels
shows. One page for the file (the eq_screen fixture), a run's result on its card."""
import numpy as np
from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtTest import QTest

from helpers import eqpage, qt
from ui import eq_page_live as L


def _rect(page, w):
    vp = page.page_area.viewport()
    return QRect(w.mapTo(vp, QPoint(0, 0)), w.size())


def _ready(eq_screen):
    """A result on the card, the floating graph on and at the app's place, the filters in sight (the graph not)."""
    page = eq_screen.page
    if not page.current()[1]:
        eqpage.quick_run(eq_screen)
    page.set_live_graph_on(True)
    page.live_graph_reset()
    page.page_area.ensureWidgetVisible(page.editor, 0, 20)
    qt.pump(120)
    return page


def _click_name(names, key):
    """A click with the mouse on the name of the curve `key` in a line of names."""
    x, y, w = names._places(names.width())[0][names.keys.index(key)][:3]
    QTest.mouseClick(names, Qt.LeftButton, Qt.NoModifier, QPoint(int(x + w / 2), int(y + 6)))
    qt.pump(120)


def test_a_click_on_a_name_hides_and_shows_its_curve(eq_screen, check):
    page = _ready(eq_screen)
    seen = {}

    def look(name):
        lg = page.live_graph
        seen[name] = ([n for n, _v in page._drawn["series"]], [n for n, _p in page.curve_names.items],
                      sorted(page.curve_names.off), [n for n, _p in lg.names.items], sorted(lg.names.off),
                      [len(c.getData()[0] if c.getData()[0] is not None else ()) > 0
                       for c in (lg.c_target, lg.c_meas, lg.c_with)],
                      (page.sw.s.get("graph") or {}).get("hidden") or [])
    try:
        err = page.chips["error"].text()
        look("all")
        _click_name(page.curve_names, "meas")
        look("no measurement")
        _click_name(page.live_graph.names, "target")
        look("two hidden")
        same_error = page.chips["error"].text() == err
        _click_name(page.live_graph.names, "meas")
        _click_name(page.curve_names, "target")
        look("back")
    finally:
        page.set_graph_option(hidden=[])
        qt.pump(80)
    t, m, w = "Target", "Measurement", "With the EQ"
    full = [t, m, w]
    check("graph: a click on a curve's name (above the graph, or on the copy of the graph) takes that curve out of "
          "both, and a second click puts it back; the name stays in both lines, marked as hidden; kept; the error "
          "stays as it was",
          seen == {"all": (full, full, [], full, [], [True, True, True], []),
                   "no measurement": ([t, w], full, ["meas"], full, ["meas"], [True, False, True], ["meas"]),
                   "two hidden": ([w], full, ["meas", "target"], full, ["meas", "target"], [False, False, True],
                                  ["meas", "target"]),
                   "back": (full, full, [], full, [], [True, True, True], [])} and same_error,
          (seen, same_error))
    tips = (page.curve_names.key_at(QPoint(page.curve_names.width() - 2, 2)), page.curve_names.cursor().shape())
    check("graph: the space of the line that has no name does nothing when clicked", tips[0] is None, tips)


def test_files_selects_which_files_channels_shows(eq_screen, check):
    page = _ready(eq_screen)
    was, opts = page.curves, dict(page.sw.s.get("graph") or {})
    seen = {}
    try:
        c = dict(was)
        meas = np.asarray(c["meas"], dtype=float)
        c["channels"], c["channel_names"] = [list(meas - 1), list(meas + 1), list(meas + 2)], ["L.txt", "R.txt", "R2.txt"]
        page.curves = c
        page.set_graph_option(channels=False)
        seen["channels off"] = (page.files_btn.isVisibleTo(page), len(page.plot.listDataItems()))
        page.set_graph_option(channels=True)
        seen["channels on"] = (page.files_btn.isVisibleTo(page), len(page.plot.listDataItems()))
        page.fill_files_menu()
        rows = [(a.text(), a.isChecked()) for a in page.files_menu.actions()]
        page.files_menu.actions()[1].setChecked(False)
        seen["one file out"] = (page.files_btn.isVisibleTo(page), len(page.plot.listDataItems()))
        page.fill_files_menu()
        rows2 = [(a.text(), a.isChecked()) for a in page.files_menu.actions()]
        page.files_menu.actions()[1].setChecked(True)
        seen["in again"] = (page.files_btn.isVisibleTo(page), len(page.plot.listDataItems()))
    finally:
        page.curves = was
        page.sw.s["graph"] = opts
        page.draw()
        qt.pump(80)
    n = seen["channels off"][1]
    check("graph: Files shows only with Channels ticked and more than one file; its menu has a ticked row for each "
          "file, and a row with its tick cleared takes that file's curve out of the graph",
          seen == {"channels off": (False, n), "channels on": (True, n + 3), "one file out": (True, n + 2), "in again": (True, n + 3)}
          and rows == [("L.txt", True), ("R.txt", True), ("R2.txt", True)]
          and rows2 == [("L.txt", True), ("R.txt", False), ("R2.txt", True)], (seen, rows, rows2))


def test_the_copy_shows_with_adjust(eq_screen, check):
    page = _ready(eq_screen)
    st, area, vp = page.settings, page.page_area, page.page_area.viewport()
    try:
        area.ensureWidgetVisible(st.adjust_btn, 0, 20)
        qt.pump(120)
        plot_seen = page._in_view(page.plot, vp)
        before = page.live_graph.isVisible()
        st.open_adjust()
        qt.pump(150)
        dlg = st.adjust_window
        # (the window over the graph: the copy shows, clear of the window when a corner is)
        dlg.move(vp.mapToGlobal(_rect(page, page.plot).topLeft()))
        dlg.resize(max(dlg.width(), page.plot.width()), dlg.height())
        qt.pump(150)
        over = page._adjust_rect(vp)
        covered = (page.live_graph.isVisible(), page._graph_seen(vp, over), page._graph_seen(vp, None))
        # (the window away from the graph, the graph in sight: no copy)
        dlg.resize(dlg.minimumWidth(), dlg.height())
        dlg.move(vp.mapToGlobal(QPoint(0, vp.height() + 400)))
        qt.pump(150)
        away = (page.live_graph.isVisible(), plot_seen >= 0.5)
        # (the graph scrolled out of sight, no filters in sight either: the copy shows while the window is open)
        area.verticalScrollBar().setValue(0)
        qt.pump(120)
        top = (page._in_view(page.plot, vp), page._in_view(page.editor, vp), page.live_graph.isVisible())
        dlg.close()
        qt.pump(150)
        closed = page.live_graph.isVisible()
    finally:
        st.adjust_window.close()
        qt.pump(80)
    check("adjust: with the page's graph in sight and the filters not, no copy of the graph shows; Adjust…'s window "
          "over the graph brings the copy; the window away from the graph takes it away", not before
          and covered == (True, False, True) and away == (False, True), (before, covered, away, plot_seen))
    # (at the page's top the graph may be in sight on a tall view: then no copy is due, open or closed)
    check("adjust: with the graph and the filters out of sight, the copy shows while Adjust…'s window is open, and "
          "goes when it closes", (top[2] == (top[0] < 0.5)) and not closed, (top, closed))


def test_no_eq_yet_the_copy_has_the_target_and_the_measurement(eq_screen, check):
    page = _ready(eq_screen)
    st, vp = page.settings, page.page_area.viewport()
    shown_run = page.run_result
    try:
        page.show_run(None)
        qt.pump(120)
        st.open_adjust()
        dlg = st.adjust_window
        page.page_area.ensureWidgetVisible(page.plot, 0, 20)
        qt.pump(120)
        dlg.move(vp.mapToGlobal(_rect(page, page.plot).topLeft()))
        dlg.resize(max(dlg.width(), page.plot.width()), dlg.height())
        qt.pump(150)
        lg = page.live_graph
        got = (lg.isVisible(), [n for n, _p in lg.names.items], [v is not None for v in lg.shown[1:]],
               lg.numbers.text(), np.allclose(lg.shown[1], page._live_series["target"]))
    finally:
        st.adjust_window.close()
        page.show_run(shown_run)
        qt.pump(120)
    check("adjust: before an EQ is made, the copy of the graph that shows with Adjust…'s window has the target and "
          "the measurement only, and no numbers",
          got == (True, ["Target", "Measurement"], [True, True, False], "", True), got)


def test_moved_and_sized_with_the_mouse_and_kept(eq_screen, check):
    page, sw = _ready(eq_screen), eq_screen.sw
    lg, vp = page.live_graph, page.page_area.viewport()
    try:
        auto = QRect(lg.geometry())
        shown = lg.isVisible() and sw.s.get("live_graph_place") is None
        head = lg.title.mapTo(lg, QPoint(20, lg.title.height() // 2))
        QTest.mousePress(lg, Qt.LeftButton, Qt.NoModifier, head)
        QTest.mouseMove(lg, head + QPoint(-150, 60))
        QTest.mouseRelease(lg, Qt.LeftButton, Qt.NoModifier, head + QPoint(-150, 60))
        qt.pump(80)
        moved = QRect(lg.geometry())
        kept = sw.s.get("live_graph_place")
        corner = QPoint(lg.width() - 2, lg.height() - 2)
        QTest.mousePress(lg, Qt.LeftButton, Qt.NoModifier, corner)
        QTest.mouseMove(lg, corner + QPoint(-90, 70))
        QTest.mouseRelease(lg, Qt.LeftButton, Qt.NoModifier, corner + QPoint(-90, 70))
        qt.pump(80)
        sized = QRect(lg.geometry())
        left = QPoint(2, lg.height() // 2)
        QTest.mousePress(lg, Qt.LeftButton, Qt.NoModifier, left)
        QTest.mouseMove(lg, left + QPoint(2000, 0))
        QTest.mouseRelease(lg, Qt.LeftButton, Qt.NoModifier, left + QPoint(2000, 0))
        qt.pump(80)
        smallest = lg.width()
        place = sw.s.get("live_graph_place")
        # (stays where you put it at each new placing, and inside a view that is smaller)
        page.place_live_graph()
        stays = lg.geometry() == QRect(*place)
        sw.s["live_graph_place"] = [5000, 5000, 9000, 9000]
        page.place_live_graph()
        inside = vp.rect().contains(lg.geometry()) and sw.s["live_graph_place"] == [5000, 5000, 9000, 9000]
        sw.s["live_graph_place"] = place
        page.place_live_graph()
        QTest.mouseDClick(lg, Qt.LeftButton, Qt.NoModifier, head)
        qt.pump(80)
        back = (lg.geometry() == auto, sw.s.get("live_graph_place"))
    finally:
        page.live_graph_reset()
        qt.pump(80)
    check("live graph: dragged by its head it moves (the same size), and the place is kept",
          shown and moved.size() == auto.size() and moved.topLeft() == auto.topLeft() + QPoint(-150, 60)
          and kept == [moved.x(), moved.y(), moved.width(), moved.height()], (shown, auto, moved, kept))
    check("live graph: dragged by its corner it gets that size (its top left stays), never narrower than its "
          "smallest width; the size is kept, and it stays there at each new placing",
          sized.topLeft() == moved.topLeft()
          and (sized.width(), sized.height()) == (moved.width() - 90, moved.height() + 70)
          and smallest == L.MIN_W and stays, (moved, sized, smallest, place, stays))
    check("live graph: a kept place outside a smaller view is used inside the view (the kept place stays); a "
          "double-click on its head gives the app's place and size again, and nothing is kept",
          inside and back == (True, None), (inside, back))


def test_no_with_the_eq_curve_for_an_eq_that_changes_nothing(eq_screen, check):
    """Last in the file: it puts a manual EQ on the card."""
    page = _ready(eq_screen)
    way = page.way
    full = [n for n, _p in page.curve_names.items]
    try:
        page.set_way("hand", remember=False)
        page.fill_manual_sources()
        page.hand_source.setCurrentIndex(page.hand_source.findData("empty"))
        page.hand_start.click()
        qt.pump(200)
        empty = (page.current()[1] is not None, len(page.enabled_filters()), [n for n, _v in page._drawn["series"]],
                 [n for n, _p in page.curve_names.items], page._live_series["with"] is None)
        page.add_filter_at(1000.0, 4.0)
        qt.pump(200)
        one = (len(page.enabled_filters()), [n for n, _v in page._drawn["series"]],
               [n for n, _p in page.curve_names.items], page._live_series["with"] is not None)
    finally:
        page.set_way(way, remember=False)
    t, m, w = "Target", "Measurement", "With the EQ"
    check("graph: a manual EQ with no filters changes nothing, so the graph has no \"With the EQ\" curve, name or "
          "values (it would be the measurement's own curve); the first filter brings them",
          full == [t, m, w] and empty == (True, 0, [t, m], [t, m], True) and one == (1, [t, m, w], [t, m, w], True),
          (full, empty, one))
