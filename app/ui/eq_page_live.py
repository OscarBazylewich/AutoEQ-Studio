"""Make an EQ's graph while you edit the filters (a part of EqPage, ui/eq_page.py; the user's ask, 2026-10-27: changing
a slider or a table's value far below the graph, its result couldn't be seen): a copy of the graph (the target, your
IEM, with the EQ) floating over the page while the graph itself is out of sight, out of the way of what you're
changing: in the empty part at the right of the filters' table when it fits there, else at the top of what the page
shows, or at its bottom when the control in use is up there.

It shows as soon as the filters are in sight and the graph is not (the user's ask, 2026-11-30: it waited for an edit
of the filters), and follows each edit (the page's draw, and a handle held on the EQ graph: follow); it goes when the
graph comes back into sight, when the filters scroll out of it, or with its ✕. While a job runs it makes way for Cancel: hidden while its place is over Cancel, back at the
job's end. The tick box "Show the graph while you edit" (in the filters' tools row) turns it off and on,
kept for the next start (the switcher's "live_graph"); its ✕ turns it off too, with Undo in the message. Drawn as the graph is (its colours,
log frequency axis) on a card with Windows 11's flyout border.

It also shows while Adjust…'s window is open and the graph is out of sight or under that window, clear of the window
when it can be (the user, 2026-12-02: the window had a graph of its own; with no EQ yet the copy has the target and
the measurement only). A click on a curve's name hides or shows that curve, here and on the graph (the same names,
the same choice: the page's toggle_curve).

You can move it (drag it by its head) and give it a size (drag an edge or a corner): the user's ask, 2026-12-02. That
place and size are kept (the switcher's "live_graph_place": x, y, width, height in the page's view) and used from
then on, kept inside the view; a double-click on its head gives it back to the app."""
import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import QEvent, QObject, QPoint, QRect, Qt
from PySide6.QtWidgets import QApplication, QFrame, QHBoxLayout, QLabel, QToolButton, QVBoxLayout

from ui import help_window, placed, theme
from ui.eq_page_parts import TICKS, CurveNames, Elided, hz

LIVE_W, LIVE_H = 560, 250  # (its size: the graph's shape at a glance, over the result card's head)
MIN_W, MIN_H = 320, 180    # (the smallest size you can give it: the curves and the numbers still read)
EDGE = 12                  # (from the edges of what the page shows)
GRIP = 8                   # (px at each edge that give it a size: the card's own margin, no part of it is there)
BESIDE_MIN_W = 400         # (beside the filters' table it may be this narrow: the curves still read)
MOVE_TIP = "Drag: move · Drag edge: resize · Double-click: automatic place and size"
_CURSORS = {"l": Qt.SizeHorCursor, "r": Qt.SizeHorCursor, "t": Qt.SizeVerCursor, "b": Qt.SizeVerCursor,
            "lt": Qt.SizeFDiagCursor, "rb": Qt.SizeFDiagCursor, "rt": Qt.SizeBDiagCursor, "lb": Qt.SizeBDiagCursor}


class LiveGraph(QFrame):
    """The floating card: its title and the result's numbers, ✕, and the graph's curves. on_placed(rect): you moved
    it or gave it a size; on_reset(): a double-click on its head; on_curve(key): a click on a curve's name."""

    def __init__(self, parent, on_close, on_placed=None, on_reset=None, on_curve=None):
        super().__init__(parent)
        self.setObjectName("liveGraph")  # (its card and border: theme_sheet's eq_screen part)
        self.on_placed, self.on_reset = on_placed, on_reset
        self._drag = None  # (while a mouse button holds it: the edges held ("" = moved), where, its place then)
        self._has, self._off = (True, True, True), set()
        v = QVBoxLayout(self)
        v.setContentsMargins(12, GRIP, GRIP, GRIP)
        v.setSpacing(2)
        head = placed(v, QHBoxLayout())
        head.setSpacing(12)
        title = self.title = QLabel("The graph while you edit")
        title.setObjectName("liveTitle")
        title.setToolTip(MOVE_TIP)
        head.addWidget(title)
        # (the numbers end in "…" on a card made narrow, and the title stays whole: both were cut at 380 px)
        self.numbers = Elided("")
        theme.mark(self.numbers, role="muted")
        head.addWidget(self.numbers, 1)
        x = self.close_btn = QToolButton()
        theme.mark(x, quiet=True)  # (as every ✕)
        x.setText("✕")
        x.setToolTip("Hide graph")
        x.setAccessibleName("Hide the graph while you edit")
        x.clicked.connect(on_close)
        head.addWidget(x)
        # (its curves' names in their colours, as the page's graph has them: the UI audit, 2026-11-08)
        self.names = CurveNames()
        if on_curve is not None:
            self.names.clicked.connect(on_curve)
        v.addWidget(self.names)
        self.plot = pg.PlotWidget()
        self.plot.setAccessibleName("The graph while you edit")
        self.plot.setLogMode(x=True, y=False)
        self.plot.setMenuEnabled(False)
        self.plot.setMouseEnabled(x=False, y=False)
        self.plot.hideButtons()
        self.plot.getAxis("bottom").setTicks([[(np.log10(t), hz(t).replace(" Hz", "").replace(" kHz", "k"))
                                                for t in TICKS]])
        self.plot.setXRange(np.log10(20), np.log10(20000), padding=0)
        self.c_target = self.plot.plot()
        self.c_meas = self.plot.plot()
        self.c_with = self.plot.plot()
        v.addWidget(self.plot, 1)
        # (the edges' cursors: the card hears the pointer with no button held, and its parts keep the arrow, or
        # they would show the cursor of the edge the pointer came in by)
        self.setMouseTracking(True)
        for w in (title, self.numbers, x, self.plot):
            w.setCursor(Qt.ArrowCursor)
        self.recolour()
        self.hide()

    def recolour(self):
        """The graph's own colours (light, dark, a contrast theme): as the page's graph is drawn."""
        col = theme.graph_colours()
        self.plot.setBackground(col["bg"])
        for ax in ("left", "bottom"):
            self.plot.getAxis(ax).setPen(pg.mkPen(col["axis"]))
            self.plot.getAxis(ax).setTextPen(pg.mkPen(col["axis"]))
        self.plot.showGrid(x=True, y=True, alpha=0.25)
        self.c_target.setPen(pg.mkPen(col["target"], width=2, style=Qt.DashLine))
        self.c_meas.setPen(pg.mkPen(col["meas"], width=1.6))
        self.c_with.setPen(pg.mkPen(col["with_eq"], width=2.5))
        items = (("Target", pg.mkPen(col["target"], width=2, style=Qt.DashLine)),
                 ("Measurement", pg.mkPen(col["meas"], width=1.6)),
                 ("With the EQ", pg.mkPen(col["with_eq"], width=2.5)))
        keys = ("target", "meas", "with")
        there = [i for i, has in enumerate(self._has) if has]
        self.names.set_items([items[i] for i in there], [keys[i] for i in there], self._off)

    def show_curves(self, f, target, meas, with_eq, yrange, numbers, off=()):
        """Its curves (None: one that the graph has not got now, so its name goes too), scale and numbers. off: the
        keys ("target", "meas", "with") of the curves hidden by a click on their names: not drawn, their names
        struck through."""
        off = set(off)
        self.shown = (f, target, meas, with_eq)  # (as given: what the checks compare with the page's graph)
        for key, curve, vals in (("target", self.c_target, target), ("meas", self.c_meas, meas),
                                 ("with", self.c_with, with_eq)):
            if vals is None or key in off:
                curve.setData([], [])
            else:
                curve.setData(f, vals)
        has = (target is not None, meas is not None, with_eq is not None)
        if has != self._has or off != self._off:
            self._has, self._off = has, off
            self.recolour()
        if yrange:
            self.plot.setYRange(*yrange, padding=0)
        self.numbers.setText(numbers)

    # ---------------------------------------------------------------- moved, and given a size, with the mouse
    def dragging(self):
        return self._drag is not None

    def _edges(self, pos):
        """The edges under a point of the card: "" (none: its head moves it), or of "l" or "r", then "t" or "b"."""
        e = "l" if pos.x() < GRIP else "r" if pos.x() >= self.width() - GRIP else ""
        return e + ("t" if pos.y() < GRIP else "b" if pos.y() >= self.height() - GRIP else "")

    def dragged_to(self, edges, by):
        """Its place after a drag by `by` (a QPoint) from the place the drag began at: moved (edges ""), or those
        edges moved; never out of the page's view, never smaller than MIN_W x MIN_H."""
        g, area = self._drag[2], self.parentWidget().rect()
        if not edges:
            x = min(max(g.x() + by.x(), 0), max(0, area.width() - g.width()))
            y = min(max(g.y() + by.y(), 0), max(0, area.height() - g.height()))
            return QRect(x, y, g.width(), g.height())
        left, top, right, bottom = g.x(), g.y(), g.x() + g.width(), g.y() + g.height()
        if "l" in edges:
            left = min(max(left + by.x(), 0), right - MIN_W)
        if "r" in edges:
            right = max(min(right + by.x(), area.width()), left + MIN_W)
        if "t" in edges:
            top = min(max(top + by.y(), 0), bottom - MIN_H)
        if "b" in edges:
            bottom = max(min(bottom + by.y(), area.height()), top + MIN_H)
        return QRect(left, top, right - left, bottom - top)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag = (self._edges(e.position().toPoint()), e.globalPosition().toPoint(), self.geometry())
            e.accept()
            return
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._drag is None:
            shape = _CURSORS.get(self._edges(e.position().toPoint()))
            if shape is None:
                self.unsetCursor()
            else:
                self.setCursor(shape)
            return
        self.setGeometry(self.dragged_to(self._drag[0], e.globalPosition().toPoint() - self._drag[1]))

    def mouseReleaseEvent(self, e):
        drag, self._drag = self._drag, None
        if drag is not None and e.button() == Qt.LeftButton and self.geometry() != drag[2] and self.on_placed:
            self.on_placed(self.geometry())

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.LeftButton and not self._edges(e.position().toPoint()) and self.on_reset:
            self.on_reset()

    def leaveEvent(self, e):
        if self._drag is None:
            self.unsetCursor()
        super().leaveEvent(e)


class _Watch(QObject):
    """The page's scroll area's view, and the filters: when one changes size, the floating graph's place again."""

    def __init__(self, page):
        super().__init__(page)
        self.page = page

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.Resize:
            self.page.place_live_graph()
        return False


class EqLive:
    """The page's part for its floating graph (a plain class: EqPage joins it with its other parts)."""

    def live_graph_on(self):
        return self.sw is None or self.sw.s.get("live_graph", True) is not False

    def set_live_graph_on(self, on):
        """The tick box (or the card's ✕): the floating graph on or off, kept for the next start."""
        if self.sw is not None and self.sw.s.get("live_graph", True) != bool(on):
            self.sw.set("live_graph", bool(on), tell=False)
        if getattr(self, "live_check", None) is not None and self.live_check.isChecked() != bool(on):
            self.live_check.blockSignals(True)
            self.live_check.setChecked(bool(on))
            self.live_check.blockSignals(False)
        if on:
            self.place_live_graph()
        else:
            self.hide_live_graph()

    def close_live_graph(self):
        """The card's ✕: off, as the tick box, kept; said with Undo, which turns it on and shows it again (UI-RULES 24:
        the ✕ of one card turned it off for good without a word)."""
        self.set_live_graph_on(False)

        self.status("Graph hidden", undo=lambda: self.set_live_graph_on(True))

    def live_graph_place(self):
        """The place and size that you gave it, [x, y, width, height] in the page's view, or None: the app's."""
        p = self.sw.s.get("live_graph_place") if self.sw is not None else None
        ok = isinstance(p, (list, tuple)) and len(p) == 4 and all(isinstance(v, (int, float)) for v in p)
        return [int(v) for v in p] if ok else None

    def live_graph_placed(self, rect):
        """You moved it or gave it a size: kept, and used from now on."""
        if self.sw is not None:
            self.sw.set("live_graph_place", [rect.x(), rect.y(), rect.width(), rect.height()], tell=False)
        self.place_live_graph()

    def live_graph_reset(self):
        """A double-click on its head: the app's place and size again."""
        if self.sw is not None and self.sw.s.get("live_graph_place") is not None:
            self.sw.set("live_graph_place", None, tell=False)
        self.place_live_graph()

    def watch_for_live_graph(self):
        """The page's filters are made: from now each scroll and each new size of the page's view or of the filters (a
        filter added: the part beside the table is then tall enough) gives the floating graph its place, or shows
        that it goes."""
        area = self.page_area
        area.verticalScrollBar().valueChanged.connect(lambda _v: self.place_live_graph())
        watch = _Watch(self)
        area.viewport().installEventFilter(watch)
        self.editor.installEventFilter(watch)

    def _live_graph_card(self):
        """The floating card, made the first time it's wanted (on the page's scroll area's view, over the page)."""
        lg = getattr(self, "live_graph", None)
        if lg is None:
            lg = self.live_graph = LiveGraph(self.page_area.viewport(), self.close_live_graph,
                                             self.live_graph_placed, self.live_graph_reset, self.toggle_curve)
            help_window.tag(lg, "#live-graph")
        return lg

    def live_graph_wanted(self):
        """It's on, there are curves on the graph, and the page's filters are made."""
        return (self.live_graph_on() and bool(getattr(self, "_live_series", None))
                and getattr(self, "editor", None) is not None)

    def hide_live_graph(self):
        lg = getattr(self, "live_graph", None)
        if lg is not None:
            lg.hide()

    def _in_view(self, w, vp):
        """How much of w is in what the page shows (0 to 1 of its height)."""
        if w is None or not w.isVisible():
            return 0.0
        r = QRect(w.mapTo(vp, QPoint(0, 0)), w.size()).intersected(vp.rect())
        return r.height() / max(1, w.height()) if r.isValid() else 0.0

    def _adjust_rect(self, vp):
        """Adjust…'s window while it is open: its place in the page's view (it floats over the page), else None."""
        st = getattr(self, "settings", None)
        if st is None or not st.adjust_open():
            return None
        g = st.adjust_window.frameGeometry()
        return QRect(vp.mapFromGlobal(g.topLeft()), g.size())

    def _graph_seen(self, vp, over):
        """The page's graph is in sight: half of it or more in what the page shows, and (over: Adjust…'s window's
        place) not half of that part under the window."""
        if self._in_view(self.plot, vp) < 0.5:
            return False
        if over is None:
            return True
        seen = QRect(self.plot.mapTo(vp, QPoint(0, 0)), self.plot.size()).intersected(vp.rect())
        under = seen.intersected(over)
        return under.width() * under.height() * 2 < seen.width() * seen.height()

    def _beside_the_table(self, vp, r, w, h):
        """The floating graph's place in the empty part at the right of the filters' table, as far up as that part and
        what the page shows let it be, narrower than w if that part is (to BESIDE_MIN_W); None if it does not fit there
        (a narrow window, few filters, the Sliders view).
        Shown without an edit, at the top of what the page shows it stayed over Compare… and the result's line."""
        ed = self.editor
        if ed.view() != "table" or not ed.isVisible():
            return None
        e = QRect(ed.mapTo(vp, QPoint(0, 0)), ed.size())
        table_right = ed.table.mapTo(vp, QPoint(0, 0)).x() + ed.table.width()
        w = min(w, e.right() - table_right - EDGE)
        top, bottom = max(e.top(), r.top() + EDGE), min(e.bottom(), r.bottom() - EDGE)
        if w < BESIDE_MIN_W or bottom - top + 1 < h:
            return None
        return QRect(e.right() - w + 1, top, w, h)

    def place_live_graph(self):
        """Where the floating graph goes now, or that it goes: none while the graph is in sight, or with the filters
        out of sight and Adjust…'s window closed, or no room. Its place: the one you gave it (live_graph_place), kept
        inside what the page shows; else beside the filters' table if it fits there; else at the top of what the
        page shows, right-aligned, or at its bottom when the control in use (or, with none, the filters) is under the
        top place; with Adjust…'s window open, a corner clear of that window if there is one.
        None while a job runs if that place is over Cancel."""
        lg = getattr(self, "live_graph", None)
        if lg is not None and lg.dragging():  # (in your hand: its place is the drag's)
            return
        if not self.live_graph_wanted():
            if lg is not None:
                lg.hide()
            return
        vp = self.page_area.viewport()
        r = vp.rect()
        over = self._adjust_rect(vp)
        mine = self.live_graph_place()
        if mine:
            w, h = min(max(mine[2], MIN_W), r.width()), min(max(mine[3], MIN_H), r.height())
            room = r.width() >= MIN_W and r.height() >= MIN_H
        else:
            w, h = min(LIVE_W, r.width() - 2 * EDGE), LIVE_H
            room = w >= MIN_W and r.height() >= h + 3 * EDGE
        editor_seen = self._in_view(self.editor, vp)
        if self._graph_seen(vp, over) or (editor_seen <= 0.0 and over is None) or not room:
            if lg is not None:
                lg.hide()
            return
        lg = self._live_graph_card()
        rect_of = lambda wd: QRect(wd.mapTo(vp, QPoint(0, 0)), wd.size()).intersected(r)
        if mine:
            pick = QRect(min(max(mine[0], 0), r.width() - w), min(max(mine[1], 0), r.height() - h), w, h)
        else:
            focus = QApplication.focusWidget()
            held = rect_of(focus) if focus is not None and self.editor.isAncestorOf(focus) else None
            x = r.right() - EDGE - w + 1
            places = [QRect(x, EDGE, w, h), QRect(x, r.bottom() - EDGE - h + 1, w, h)]
            beside = self._beside_the_table(vp, r, w, h)
            if over is not None:  # (clear of Adjust…'s window: the left corners too; else where the least is under it)
                places += [QRect(EDGE, EDGE, w, h), QRect(EDGE, r.bottom() - EDGE - h + 1, w, h)]
                under = lambda p: p.intersected(over).width() * p.intersected(over).height()
                places = [p for p in places if not p.intersects(over)] or [min(places, key=under)]
                beside = beside if beside is not None and not beside.intersects(over) else None
            # (clear of the filters if it can be, the top first; else clear of the control in use; else where it
            # covers the least of them: with the filters at the top of what's shown, it went over the sliders beside
            # the one held)
            editor = rect_of(self.editor) if editor_seen > 0.0 else QRect()
            clear = ([p for p in places if not p.intersects(editor)]
                     or [p for p in places if held is not None and not p.intersects(held)])
            pick = beside or (clear[0] if clear else
                              min(places, key=lambda p: (p.intersected(editor).height(), places.index(p))))
        # (never over Cancel while a job runs: in a window 841 px wide the top place covered all 90 px of Cancel, and
        # no click could stop the job: measured, 2026-11-16. run() and _poll_job place it again)
        if self.cancel_btn.isVisible() and pick.intersects(rect_of(self.cancel_btn)):
            lg.hide()
            return
        lg.setGeometry(pick)
        if not lg.isVisible():
            lg.show()
            lg.raise_()
        self.update_live_graph()

    def live_graph_as_a_job_starts(self):
        """Cancel has just been shown: the floating graph's place again, once the page has given Cancel its place
        (a Cancel never shown before has none yet). Each pass of the posted layouts can post one more, for a parent."""
        if not self.live_graph_wanted():
            return
        for _ in range(6):
            QApplication.sendPostedEvents(None, QEvent.LayoutRequest)
        self.place_live_graph()

    def update_live_graph(self):
        """The floating graph's curves as the page's graph has them now (its scale too), and the result's numbers."""
        lg = getattr(self, "live_graph", None)
        s = getattr(self, "_live_series", None)
        if lg is None or not s or not lg.isVisible():
            return
        yr = self.plot.getViewBox().viewRange()[1] if hasattr(self, "plot") else None
        st = self.stats() if self.current()[1] else None
        numbers = (f"Error {st['rms']:.2f} dB  ·  Pre-amp {self.preamp_text(st['preamp_raw'])} dB"
                   if st and st["rms"] is not None else "")
        lg.show_curves(s["f"], s["target"], s["meas"], s["with"], yr, numbers, s.get("off") or ())
