"""Two EQs side by side (the result card's Compare…): the result shown now (as edited), this session's runs (the best
for each filter count) and this IEM's History, any two of them: on one graph with the measurement and the target,
their numbers (the error in the scored range, filters, pre-amp, biggest boost and Q, how far apart they are) and their
filters in two tables. Nothing is changed; Show A / Show B put one back on the result card: a result of this session,
or a History EQ as History's Show does.
The graph is drawn as Make an EQ's (in a card, the graph's own colours, never the accent): A in its blue (with the
EQ), B in its pink, the three told apart from the orange measurement by colour-blind eyes too (the dataviz checks;
the graph's green failed them beside the orange); the curves' names in a line above it, and a short line in each
EQ's colour beside A and B and the titles of their filter tables (the UI audit, 2026-11-08). Redrawn when Windows switches light/dark or its accent colour.
The numbers and both filter tables in Windows 11's table look, as Profiles and Run several (2026-10-23): no grid
lines, each heading at the left over its words (the cells' room at the left: ui\\theme_sheet.py's eq_windows,
#eqwNumbers and #eqwCmpFilters), rows told apart by their shade.
Its size kept within the screen's room (window_parts.fit_to_screen): on a short screen (a laptop at 150 %) its parts
scroll as a page, its footer under them in sight: every window's (window_parts.Footer: its own message line, where
Show A / Show B say what they did, and Close). The lists are A to Z, as every list (the user's ask), the result shown
now pinned on top (it sorted last); Enter presses nothing (Qt made "Show A" Enter's).
"""
import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QDialog, QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLabel,
                               QPushButton, QScrollArea, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from ui import placed, theme
from ui.eq_page_parts import CurveNames, count_words
from ui.history_window import follow_theme
from ui.search_combo import SearchCombo, natural_key
from ui.theme_sheet import CARD
from ui.window_parts import Footer, enter_presses, fit_to_screen

TYPES = {"PK": "Peak", "LSQ": "Low shelf", "HSQ": "High shelf", "LSC": "Low shelf", "HSC": "High shelf"}
TICKS = [20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000]  # (as the EQ screen's graph)
PLOT_LOW, PLOT_HIGH = 260, 480  # (px: the graph's height, as the page's visible room allows)
LEFT = Qt.AlignLeft | Qt.AlignVCenter  # (Windows 11's tables: words at the left, under their heading)


def _line_mark(colour):
    """A short line in a curve's colour (beside A and B, and their tables' titles)."""
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QPainter, QPen, QPixmap
    pm = QPixmap(40, 16)
    pm.setDevicePixelRatio(2)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(QColor(colour), 3, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(QPointF(2, 4), QPointF(18, 4))
    p.end()
    return pm


def _table_look(t):
    t.setShowGrid(False)
    t.setAlternatingRowColors(True)
    t.horizontalHeader().setDefaultAlignment(LEFT)
    t.horizontalHeader().setHighlightSections(False)


def _filters(fs):
    return [{"enabled": f.get("enabled", True) is not False, "type": f.get("type") or "PK", "freq": f["freq"],
             "gain": f["gain"], "q": f["q"]} for f in fs if f.get("freq") and f.get("q")]


def options(page):
    """[{"label", "filters", "run", "rid"}]: what can be compared, the result shown now first."""
    out = []
    run, r = page.current()
    if r:
        out.append({"label": "Shown: " + page.run_label(run, r) + (" (edited)" if page.edited() else ""),
                    "filters": page.enabled_filters(), "run": run, "rid": r["id"]})
    name = (page.curves or {}).get("name")
    for rn in reversed(page.session_runs):
        if rn.get("device") not in (None, name):
            continue
        if rn.get("mode") == "manual":  # (an EQ by hand: one EQ, its filters as you left them, no run's error)
            x = rn["results"][0]
            if rn is not run:
                on = [f for f in x["filters"] if f.get("enabled", True) is not False]
                out.append({"label": f"#{rn.get('n', '?')} · manual · {len(on)} filter{'' if len(on) == 1 else 's'}",
                            "filters": _filters(x["filters"]), "run": rn, "rid": x["id"]})
            continue
        by_n = {}
        for x in rn["results"]:
            had = by_n.get(x["n_filters"])
            if not had or x["id"] == rn["pick"] or (had["id"] != rn["pick"] and x["rms"] < had["rms"]):
                by_n[x["n_filters"]] = x
        for k, x in sorted(by_n.items()):
            if r and rn is run and x["id"] == r["id"] and not page.edited():
                continue
            out.append({"label": f"#{rn.get('n', '?')} · {count_words(k, x.get('engine'))} · {x['rms']:.2f} dB"
                                 + ("  ✓ recommended" if x["id"] == rn["pick"] else ""),
                        "filters": _filters(x["filters"]), "run": rn, "rid": x["id"]})
    from ui.history_window import day_of, time_of
    for e in sorted((e for e in page.history if e.get("device") == name), key=lambda e: e["when"], reverse=True):
        out.append({"label": f"History · {day_of(e['when'])} {time_of(e['when'])} · "
                             + count_words(e.get("n_filters", "?"), (e.get("result") or {}).get("engine")),
                    "filters": _filters(e.get("filters") or []), "run": None, "rid": None, "entry": e})
    return out


class CompareResults(QDialog):
    def __init__(self, page):
        super().__init__(page)
        self.page = page
        self.opts = options(page)
        self.setWindowTitle("Compare two EQs")
        # (narrower than 760, the tables' words were cut. Within the screen's room: its parts need about 764 px of
        # height, more than a laptop's screen at 150 % has above the taskbar (672), so they're on a page that scrolls
        # there, as Windows 11's Settings, with Close under it in sight; on a big screen it opens as before)
        fit_to_screen(self, (1000, 820), (760, 440))
        outer = QVBoxLayout(self)
        outer.setContentsMargins(CARD, CARD, CARD, CARD)  # (Windows 11's roomier edges, as a card's)
        page_w = QWidget()
        v = QVBoxLayout(page_w)
        v.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)  # (only up and down: its parts fit its width)
        scroll.setWidget(page_w)
        outer.addWidget(scroll, 1)
        self.scroll = scroll
        scroll.viewport().installEventFilter(self)  # (the graph's height follows the room in sight: fit_plot)
        # (no line above A and B: the owner removed it in the text survey, 2026-11-24; the items of the lists tell
        # what A and B can be)
        pick = placed(v, QGridLayout())
        self.combos = []
        # (A to Z, as every list, the result shown now on top: UI-RULES 22; A and B start as the first two options
        # were: this EQ and the one beside it)
        first = self.opts[:2]
        shown = [o for o in self.opts if o["run"] is not None and o["label"].startswith("Shown: ")]
        self.opts = shown + sorted((o for o in self.opts if o not in shown), key=lambda o: natural_key(o["label"]))
        self.marks = []  # (a short line in the colour of A and of B, beside their names: the UI audit, 2026-11-08)
        for i, side in enumerate("AB"):
            mark = QLabel()
            mark.setAccessibleName(f"The color of {side} on the graph")
            self.marks.append(mark)
            name = QWidget()
            nl = QHBoxLayout(name)
            nl.setContentsMargins(0, 0, 0, 0)
            nl.setSpacing(6)
            nl.addWidget(mark)
            nl.addWidget(QLabel(side))
            pick.addWidget(name, i, 0)
            c = SearchCombo()
            c.setAccessibleName(f"EQ {side}")
            for o in self.opts:
                c.addItem(o["label"])
            c.pinned = len(shown)  # (kept on top: search_combo's own sort would say so)
            c.setCurrentIndex(self.opts.index(first[min(i, len(first) - 1)]) if first else -1)
            c.currentIndexChanged.connect(self.render)
            pick.addWidget(c, i, 1)
            b = QPushButton(f"Show {side}")  # (no tooltip: the owner removed it in the text survey, 2026-11-24)
            b.clicked.connect(lambda _=False, i=i: self.show_on_card(i))
            pick.addWidget(b, i, 2)
            self.combos.append(c)
        pick.setColumnStretch(1, 1)
        self.plot = pg.PlotWidget()
        self.plot.setLogMode(x=True, y=False)
        self.plot.setMenuEnabled(False)
        self.plot.setMouseEnabled(x=False, y=False)
        self.plot.hideButtons()
        self.plot.getAxis("bottom").setTicks([[(np.log10(t), f"{t // 1000}k" if t >= 1000 else str(t)) for t in TICKS]])
        self.plot.getAxis("left").setLabel("dB")
        self.plot.setFixedHeight(PLOT_HIGH)  # (less on a short window: fit_plot)
        self.plot.showGrid(x=True, y=True, alpha=0.25)
        # (pyqtgraph's legend gathers the curves' names, hidden: they're in a line above the graph, UI-RULES 32)
        self.legend = self.plot.addLegend(offset=(10, -10))
        self.legend.setVisible(False)
        card = self.card = QFrame()  # (the graph in a card, as Make an EQ's)
        theme.mark(card, card=True)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(0, 6, 0, 0)
        # (the curves' names above the graph, as Make an EQ's and every graph of the app (UI-RULES 32): they were
        # under it, 2026-11-27)
        self.names = CurveNames()
        cl.addWidget(self.names)
        cl.addWidget(self.plot)
        v.addWidget(card)
        self.numbers = QTableWidget(0, 3)
        self.numbers.setObjectName("eqwNumbers")  # (room at the left of its cells: ui\theme_sheet.py)
        self.numbers.setAccessibleName("Values")
        self.numbers.setHorizontalHeaderLabels(["", "A", "B"])
        _table_look(self.numbers)
        self.numbers.verticalHeader().hide()
        self.numbers.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.numbers.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.numbers.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)  # (the names whole)
        v.addWidget(self.numbers)
        # (the maximum difference is about the 2 EQs: a line of its own under their values)
        self.apart = QLabel()
        theme.mark(self.apart, role="muted")
        v.addWidget(self.apart)
        tables = placed(v, QHBoxLayout())
        self.tables, self.table_marks = [], []
        for side in "AB":
            box = placed(tables, QVBoxLayout())
            head = placed(box, QHBoxLayout())
            head.setSpacing(6)
            mark = QLabel()
            self.table_marks.append(mark)
            head.addWidget(mark)
            title = QLabel(f"Filters of {side}")
            theme.mark(title, role="section")
            head.addWidget(title)
            head.addStretch(1)
            t = QTableWidget(0, 4)
            t.setObjectName("eqwCmpFilters")  # (its cells' room at the left: ui\theme_sheet.py's eq_windows)
            t.setAccessibleName(f"Filters of {side}")
            t.setHorizontalHeaderLabels(["Type", "Hz", "Gain (dB)", "Q"])
            _table_look(t)
            t.verticalHeader().hide()
            t.setEditTriggers(QAbstractItemView.NoEditTriggers)
            t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
            t.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)  # ("High shelf (off)" whole)
            t.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)  # (as tall as its rows: render)
            box.addWidget(t)
            box.addStretch(1)  # (a shorter table at the top, level with the other: not in the middle of the row)
            self.tables.append(t)
        v.addStretch(1)  # (on a tall window: the room left over under the tables)
        self.footer = Footer(self)
        outer.addWidget(self.footer)
        enter_presses(self)
        self.render()
        follow_theme(self, lambda w: w.render())

    def eventFilter(self, obj, e):
        if e.type() == QEvent.Resize and obj is self.scroll.viewport():
            self.fit_plot()
        return super().eventFilter(obj, e)

    def fit_plot(self):
        """The graph as tall as the page's room in sight allows (from PLOT_LOW to PLOT_HIGH px), so its card, the
        scale and the curves' names included, can be seen whole: at the window's smallest (760 x 440) the graph was
        480 px high in 360 px of room, its frequency scale always under the edge (the code's review, 2026-11-10)."""
        room = self.scroll.viewport().height()
        frame = self.card.height() - self.card.contentsRect().height()
        cl = self.card.layout()
        m = cl.contentsMargins()
        names = self.names.heightForWidth(max(1, self.scroll.viewport().width() - frame))
        other = frame + m.top() + m.bottom() + (cl.spacing() if names else 0) + names + 2
        h = max(PLOT_LOW, min(PLOT_HIGH, room - other))
        if self.plot.height() != h:
            self.plot.setFixedHeight(h)

    def chosen(self):
        return [self.opts[c.currentIndex()] for c in self.combos] if self.opts else []

    def numbers_of(self, filters):
        """(with the EQ, the EQ, the error in the scored range, the pre-amp, max boost, max Q) on the curves now."""
        from eq import engines
        page, c = self.page, self.page.curves
        f = np.asarray(c["f"])
        on = [x for x in filters if x.get("enabled", True)]
        g = engines.eq_gain(f, on, page.S["site"]["sample_rate"])
        band = page.S["scoring"]["band_hz"]
        inside = (f >= band[0]) & (f <= band[1])
        d = (np.asarray(c["meas"]) + g - np.asarray(c["target"]))[inside]
        return {"with": np.asarray(c["meas"]) + g, "eq": g, "rms": float(np.sqrt(np.mean(d * d))) if d.size else None,
                "preamp": -float(np.max(g)) if on else 0.0, "n": len(on),
                "boost": max([0] + [x["gain"] for x in on]), "q": max([0] + [x["q"] for x in on]), "inside": inside}

    def render(self):
        page = self.page
        self.plot.clear()
        if not self.opts or not page.curves:
            return
        col = theme.graph_colours()
        self.plot.setBackground(col["bg"])
        for ax in ("left", "bottom"):  # (as Make an EQ's graph)
            self.plot.getAxis(ax).setPen(pg.mkPen(col["axis"]))
            self.plot.getAxis(ax).setTextPen(pg.mkPen(col["axis"]))
        for marks in (self.marks, self.table_marks):  # (A's blue, B's pink: their curves' colours)
            for m, colour in zip(marks, (col["with_eq"], col["eq"])):
                m.setPixmap(_line_mark(colour))
        c = page.curves
        f = np.asarray(c["f"])
        self.plot.plot(f, np.asarray(c["meas"]), pen=pg.mkPen(QColor(col["meas"]), width=1.2, style=Qt.DotLine),
                       name="Measurement")
        self.plot.plot(f, np.asarray(c["target"]), pen=pg.mkPen(col["target"], width=2, style=Qt.DashLine), name="Target")
        nums = []
        # A in the graph's blue for "with the EQ", B over it in its pink (the EQ's on Make an EQ, free here: no EQ
        # curve is drawn), a little thinner, so where they're the same the blue shows at its edges
        for side, o, colour, width in zip("AB", self.chosen(), (col["with_eq"], col["eq"]), (2.6, 1.8)):
            n = self.numbers_of(o["filters"])
            nums.append(n)
            self.plot.plot(f, n["with"], pen=pg.mkPen(colour, width=width), name=f"{side}: with the EQ")
        self.plot.setXRange(np.log10(20), np.log10(20000), padding=0)
        apart = float(np.max(np.abs(nums[0]["with"] - nums[1]["with"])[nums[0]["inside"]])) if nums[0]["inside"].any() else 0
        rows = [("Error in the range (dB)", lambda n: f"{n['rms']:.2f}" if n["rms"] is not None else "–"),
                ("Filters", lambda n: str(n["n"])), ("Pre-amp (dB)", lambda n: page.preamp_text(n["preamp"])),
                ("Maximum gain (dB)", lambda n: f"+{n['boost']:.1f}"), ("Maximum Q", lambda n: f"{n['q']:g}")]
        self.names.from_legend(self.legend)
        self.numbers.setRowCount(len(rows))
        for i, (name, fn) in enumerate(rows):
            self.numbers.setItem(i, 0, QTableWidgetItem(name))
            for j, n in enumerate(nums):
                it = QTableWidgetItem(fn(n))
                it.setTextAlignment(LEFT)
                self.numbers.setItem(i, j + 1, it)
        self.apart.setText(f"Max difference in the range (A vs. B): {apart:.1f} dB")
        self.numbers.setFixedHeight(self.numbers.horizontalHeader().height()
                                    + sum(self.numbers.rowHeight(i) for i in range(len(rows))) + 4)
        for tbl, o in zip(self.tables, self.chosen()):
            fs = sorted(o["filters"], key=lambda x: x["freq"])
            tbl.setRowCount(len(fs))
            for i, x in enumerate(fs):
                for j, text in enumerate((TYPES.get(x["type"], x["type"]) + ("" if x.get("enabled", True) else " (off)"),
                                          f"{x['freq']:g}", f"{x['gain']:+.1f}", f"{x['q']:g}")):
                    it = QTableWidgetItem(text)
                    it.setTextAlignment(LEFT)
                    tbl.setItem(i, j, it)
            # (as tall as its rows, as the values' table: the page scrolls as one. Each table was squeezed into the
            # room left at the window's foot, its rows in a scroll of their own: the code's review, 2026-11-10)
            tbl.resizeColumnToContents(0)
            tbl.setFixedHeight(tbl.horizontalHeader().height() + sum(tbl.rowHeight(i) for i in range(len(fs)))
                               + 2 * tbl.frameWidth() + 2)

    def show_on_card(self, i):
        """A result of this session back on the result card; a History EQ as History's Show puts it there (its files,
        target adjustments and curve settings too, when the app still has them), said in this window's line."""
        o = self.chosen()[i]
        if o["label"].startswith("Shown: "):
            self.footer.say("Already in Your result")
            return
        if o["run"] is None:
            self.page.show_history_entry(o["entry"], say=self.footer.say)
            self.render()  # (the curves can change with the entry's own target)
            return
        if o["run"] is not self.page.run_result:
            self.page.run_result = o["run"]
            self.page.name_edit.clear()
        self.page.show_result(o["rid"])
        self.footer.say(f"Shown in Your result: {o['label']}")
