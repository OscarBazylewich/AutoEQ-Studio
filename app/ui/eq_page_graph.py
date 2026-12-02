"""Make an EQ's curves and graph (a part of EqPage, ui/eq_page.py): the curves for the settings now (worked out off
the window's thread: an older answer arriving late is dropped), the analysis and the automatic settings (Settings to
try's line), the graph drawn in its views (View, Y range, Channels) with the values under the pointer, the curves shown
from Find… (dotted: not in use) and Listen's marker.
EqGraph is a plain class (no __init__, no signals); EqPage (ui/eq_page.py) joins it with the other parts.
"""
import json

import numpy as np
import paths
import pyqtgraph as pg
from PySide6.QtCore import QEvent, QObject, QRect, Qt, QTimer
from PySide6.QtGui import QColor, QFontMetrics
from PySide6.QtWidgets import QLabel

from ui import tasks, theme
from ui.eq_page_parts import set_note

# Settings to try's room for a message, in average characters: its label does not wrap, so a long message from
# /api/auto made the whole page wider. A longer one ends in "…" there, its whole text in the tooltip.
ESTIMATE_CHARS = 60
# The graph with no curves because nothing is selected (eq\inputs.py's selected() raises these two): the usual axes and
# one gray line in their middle (UI-RULES 21); the line under the graph keeps its cause (Calculate's bubble names that
# line). With no curves, the graph was pyqtgraph's bare 0 to 1 axis (Gemini's finding 10, 2026-11-27).
NOT_SELECTED = ("No target selected", "No measurement selected")
EMPTY_GRAPH = "No curves yet. Select a target and a measurement."
EMPTY_DB = (-15, 15)  # (the dB scale of the empty graph: as a levelled IEM's curves span it)


class HoverEnd(QObject):
    """The pointer left the graph: the line of the values under it is emptied (the user, 2026-12-02: the last values
    stayed there, and read as something about the graph). The graph's scene tells only moves inside the graph."""

    def __init__(self, graph, label):
        super().__init__(graph)
        self.label = label
        graph.installEventFilter(self)
        graph.viewport().installEventFilter(self)

    def eventFilter(self, obj, e):
        if e.type() == QEvent.Leave:
            self.label.setText("")
        return False


class _Centred(QObject):
    """Keeps a label in the middle of a graph's plotting area (inside its axes), only as large as its words."""

    def __init__(self, label, graph):
        super().__init__(graph)
        self.label, self.graph = label, graph
        graph.getPlotItem().vb.sigResized.connect(self.place)
        graph.installEventFilter(self)

    def eventFilter(self, obj, e):
        if e.type() in (QEvent.Resize, QEvent.Show):
            QTimer.singleShot(0, self, self.place)  # (after the graph has laid out its axes)
        return False

    def place(self, *_):
        lab, g = self.label, self.graph
        area = g.mapFromScene(g.getPlotItem().vb.sceneBoundingRect()).boundingRect()
        lab.ensurePolished()
        m = lab.contentsMargins()
        w = min(lab.fontMetrics().horizontalAdvance(lab.text()) + m.left() + m.right() + 2, max(1, area.width() - 8))
        h = lab.heightForWidth(w)
        lab.setGeometry(QRect(area.center().x() - w // 2, area.center().y() - h // 2, w, h))


class EqGraph:
    # ---------------------------------------------------------------- the curves and the graph
    def load_curves(self):
        """The curves for the settings now, worked out off the window's thread (an older answer arriving after a
        newer request is dropped, as plot.js curveSeq)."""
        s = json.loads(json.dumps(self.S))  # (a copy: the settings may change while it's worked out)
        self._curves_seq = getattr(self, "_curves_seq", 0) + 1
        seq = self._curves_seq
        self.site_as_is = False  # (an EQ from History shown with its own Website values: until the curves change)

        def done(c, err):
            if seq == self._curves_seq:
                self.curves_loaded({"error": str(err)} if err else c)
        tasks.background(lambda: self.svc.call("/api/curves", {"settings": s}), done, owner=self)

    def curves_loaded(self, c):
        # (which Website values the curves have and why: the gray line under Which website to copy, the automatic
        # values, the fixed boxes; eq.site_values)
        self.site_info = c.get("site_values") if isinstance(c, dict) and not c.get("error") else None
        if not c or c.get("error"):
            self.curves, self.rig_note = None, ""
            self.graph_title.setText("")
            # (with no cause from the EQ part: the full path of the app's log, as the other messages that name it)
            set_note(self.graph_note, str((c or {}).get("error")
                                          or f"Couldn't calculate curves. Check {paths.LOG} for details."))
            self.chip_noeq.hide()
            self.draw()
            # (Settings to try for the settings as they are, with no curves to analyse: with no measurement the line
            # stayed empty, or kept what it said for the curves before; a code review, 2026-11-10)
            self.analysis = None
            self.refresh_auto()
            return
        self.curves = c
        self.graph_title.set_pair(c["name"], c["target_name"])  # ("A  →  B", or B under A on a narrow window)
        self.rig_note = ((c.get("rig") or {}).get("text") or "") if isinstance(c.get("rig"), dict) else ""
        set_note(self.graph_note, self.rig_note)
        self.chip_noeq.setVisible(c.get("no_eq_rms") is not None)
        if c.get("no_eq_rms") is not None:
            self.chip_noeq.setText(f"Error without EQ  {c['no_eq_rms']:.2f} dB")
        self.draw()
        self.refresh_previews()
        self.history_note()
        self.listen.show()
        self.listen.load_pins(c["name"])
        if self.current()[1]:
            self.live_update()  # (the error and pre-amp over these curves)
        self.load_analysis()

    def site_shown(self):
        """{path: value}: the Website values the curves were made with where they are not the settings' own (the
        database's, or the app's own for Best fit; eq.site_values): never written into the settings, so Best fit, Other
        and Automatic settings off use the saved values as before. A value that you typed is the settings' own."""
        info = getattr(self, "site_info", None) or {}
        if not info.get("applied") or not isinstance(info.get("values"), dict):
            return {}
        manual = set(self.S["auto"].get("manual") or [])
        return {p: v for p, v in info["values"].items() if p.startswith("site.") and p not in manual}

    def site_now(self):
        """The Website settings as the curves have them: the settings' own with site_shown() over them."""
        return dict(self.S["site"], **{p.split(".", 1)[1]: v for p, v in self.site_shown().items()})

    def load_analysis(self):
        s = json.loads(json.dumps(self.S))
        seq = getattr(self, "_curves_seq", 0)

        def done(an, err):
            if seq != getattr(self, "_curves_seq", 0):  # (other curves meanwhile: their own analysis follows)
                return
            self.analysis = None if err or (an or {}).get("error") else an
            self.refresh_auto()
        as_is = bool(getattr(self, "site_as_is", False))  # (the curves' own Website values: as /api/curves had them)
        tasks.background(lambda: self.svc.call("/api/analysis", {"settings": s, "site_as_is": as_is}), done, owner=self)

    def show_estimate_error(self, text):
        """A message from /api/auto in Settings to try (self.estimate), cut to ESTIMATE_CHARS."""
        self.estimate.ensurePolished()  # (the theme's text size)
        fm = QFontMetrics(self.estimate.font())
        self.estimate.setText(fm.elidedText(text, Qt.ElideRight, fm.averageCharWidth() * ESTIMATE_CHARS))
        self.estimate.setToolTip(text)

    def refresh_auto(self):
        """The automatic settings for these curves: their values go into the settings (not yours), and Settings
        to try's line says what a run tries and how long it takes."""
        if self.svc is None:
            return
        a = self.svc.call("/api/auto", {"settings": self.S, "analysis": self.analysis,
                                        "site_values": getattr(self, "site_info", None)})
        if a.get("error"):
            self.show_estimate_error(str(a["error"]))
            return
        self.auto = a
        from eq import settings as eq_settings
        moved = []
        if self.S["auto"]["enabled"]:
            manual = set(self.S["auto"].get("manual") or [])
            for p, v in (a.get("values") or {}).items():
                if p not in manual and eq_settings.get_path(self.S, p) != v:
                    eq_settings.set_path(self.S, p, v)
                    moved.append(p)
        # (a Website value moved needs no new curves: they were made with it, /api/curves)
        if moved:  # (kept, and as auto.js applyValues: a new scored range is a new "Error without EQ")
            self._save_timer.start()
            if any(p.startswith("scoring.band_hz") for p in moved):
                self.load_curves()
        # (one short line, its whole text in the tooltip: the UI audit, 2026-11-08)
        search, short = a.get("search") or "", a.get("short") or ""
        self.estimate.setText(" · ".join(x for x in (short, a.get("time") or "") if x))
        self.estimate.setToolTip(" · ".join(x for x in (search,  # (as autoset.describe gives it: it can start with
                                                        # the name of an app, "foobar2000", which keeps its letters)
                                                        f"Est. time: {a['time']}" if a.get("time") else "") if x))
        if hasattr(self, "settings"):
            self.settings.refresh()  # (the values filled in, "About these settings")

    def _recolour(self, draw=True):
        """The theme changed (light or dark, Windows' accent): what the page draws in its own colours, again."""
        if not hasattr(self, "plot"):  # (the EQ part still opening: the page is built in the colours then in use)
            return
        col = theme.graph_colours()
        for p in (self.plot, self.eqplot):
            p.setBackground(col["bg"])
            for ax in ("left", "bottom"):
                p.getAxis(ax).setPen(pg.mkPen(col["axis"]))
                p.getAxis(ax).setTextPen(pg.mkPen(col["axis"]))
            p.showGrid(x=True, y=True, alpha=0.25)
        # (the empty EQ graph's words on the graph's own colour: the 0 dB line went through them)
        self.eq_empty.setStyleSheet(f"background: {col['bg']}; padding: 2px 10px;")
        self.empty_words().setStyleSheet(f"background: {col['bg']}; padding: 2px 10px;")
        self.legend.setLabelTextColor(col["axis"])  # (pyqtgraph's own grey was 2.9:1 on the light card: the axes')
        if getattr(self, "live_graph", None) is not None:
            self.live_graph.recolour()
        if draw:
            self.draw()
            if hasattr(self, "listen"):
                self.listen.refresh()
            if hasattr(self, "editor"):
                self.editor.rebuild()
            if hasattr(self, "settings"):
                self.settings.refresh()

    def your_filters(self):
        """Best fit's “Start from your filters”, read (for the graph's “With your filters”): [] when none."""
        if self.S["mode"] != "best_fit" or not self.S["best_fit"].get("start_filters", "").strip():
            return []
        text = self.S["best_fit"]["start_filters"]
        if getattr(self, "_own", (None,))[0] != text:
            r = self.svc.call("/api/filters/parse", {"text": text})
            self._own = (text, [x for x in r.get("filters") or [] if x.get("enabled", True) is not False])
        return self._own[1]

    def current(self):
        """The result shown: (its run, the result) or (None, None)."""
        if not self.run_result or self.sel is None:
            return None, None
        return self.run_result, next((r for r in self.run_result["results"] if r["id"] == self.sel), None)

    def set_graph_option(self, **kw):
        """A view of the graph chosen (View, Y range, Target, Measurement, Channels): kept, without redrawing the
        other screens."""
        sw = self.sw
        sw.s["graph"] = dict(sw.s.get("graph") or {}, **kw)
        if not hasattr(self, "_graph_timer"):
            self._graph_timer = QTimer(self, singleShot=True, interval=500, timeout=sw.save)
        self._graph_timer.start()
        self.draw()

    def demo_graph(self, **kw):
        """A Guide demo shows a view of the graph (View, Y range, Channels), not kept: the function it returns puts
        the graph and its controls back."""
        from PySide6.QtCore import QSignalBlocker
        was = getattr(self, "_graph_demo", None)
        g = self._graph_demo = dict(was or self.sw.s.get("graph") or {}, **kw)

        def show(g):
            with QSignalBlocker(self.view_combo), QSignalBlocker(self.yrange_combo), QSignalBlocker(self.channels_chk), \
                    QSignalBlocker(self.target_chk), QSignalBlocker(self.meas_chk):
                self.view_combo.setCurrentIndex(max(0, self.view_combo.findData(g.get("view", "abs"))))
                self.yrange_combo.setCurrentIndex(max(0, self.yrange_combo.findData(g.get("y", "auto"))))
                self.channels_chk.setChecked(bool(g.get("channels")))
                self.target_chk.setChecked(g.get("target", True) is not False)
                self.meas_chk.setChecked(g.get("meas", True) is not False)
            self.draw()
        show(g)

        def undo():
            self._graph_demo = was
            show(was or self.sw.s.get("graph") or {})
        return undo

    def _hover(self, pos):
        """The values under the pointer (frequency, then each curve's dB), as plot.js's tooltip."""
        c = getattr(self, "_drawn", None)
        if not c or not self.plot.sceneBoundingRect().contains(pos):
            self.hover_lab.setText("")
            return
        x = self.plot.getPlotItem().vb.mapSceneToView(pos).x()
        f = 10 ** x
        i = int(np.argmin(np.abs(np.asarray(c["f"]) - f)))
        hz = c["f"][i]
        parts = [f"{hz / 1000:.2f} kHz" if hz >= 1000 else f"{hz:.0f} Hz"]
        for name, vals in c["series"]:
            parts.append(f"{name} {vals[i]:+.1f} dB" if c["rel"] else f"{name} {vals[i]:.1f} dB")
        self.hover_lab.setText("  ·  ".join(parts))

    def empty_words(self):
        """The graph's gray line with no curves (EMPTY_GRAPH), made when first needed."""
        lab = getattr(self, "graph_empty", None)
        if lab is None:
            lab = self.graph_empty = QLabel(EMPTY_GRAPH, self.plot)
            lab.setAlignment(Qt.AlignCenter)
            lab.setWordWrap(True)
            lab.setAttribute(Qt.WA_TransparentForMouseEvents)
            theme.mark(lab, role="muted")
            lab.hide()
            self._empty_place = _Centred(lab, self.plot)
        return lab

    def _after_draw(self):
        self.curve_names.from_legend(self.legend)
        self.eq_empty.setVisible(not self.current()[1])
        nothing = not self.curves and self.graph_note.text() in NOT_SELECTED
        self.empty_words().setVisible(nothing)
        if nothing:
            self._empty_place.place()

    def draw(self):
        if self.holding_handle():  # (a filter's handle in hand: drawn when it's let go, or it would vanish mid-drag)
            self.draw_after_drag()
            return
        col = theme.graph_colours()
        self.plot.clear()
        self.eqplot.clear()
        self.legend.clear()
        c = self.curves
        # (the curves' names in their line, and the EQ graph's words, once this drawing is done)
        QTimer.singleShot(0, self, self._after_draw)
        self._drawn = self._eq_drawn = self._live_series = None  # (the floating graph's curves: eq_page_live)
        self._target_item = None  # (the target's curve on the graph: the Guide's demo of Adjust… moves it)
        if not c:
            # (the usual empty axes, not pyqtgraph's 0 to 1: 20 Hz to 20 kHz, and a dB scale as with curves)
            self.plot.setXRange(np.log10(20), np.log10(20000), padding=0)
            self.plot.setYRange(*EMPTY_DB, padding=0)
            self.plot.getAxis("left").setLabel("dB")
            if self.current()[1]:  # (an EQ by hand with no measurement chosen: the EQ itself, under the empty graph)
                from eq import engines
                from ui.eq_page_handles import eq_grid
                f = eq_grid()
                item = self._draw_eq(f, engines.eq_gain(f, self.enabled_filters(), self.S["site"]["sample_rate"]), col)
                self._eq_drawn = {"f": f, "eq": item, "with": None}
            else:
                self.eqplot.setYRange(-12, 12, padding=0)  # (as with curves and no EQ yet)
                self.eqplot.addLine(y=0, pen=pg.mkPen(col["axis"], width=1))
            self.draw_handles()  # (with no EQ shown: none, the old ones gone)
            self.hide_live_graph()  # (no graph to show while editing)
            return
        g = getattr(self, "_graph_demo", None) or self.sw.s.get("graph") or {}
        rel = g.get("view") == "rel"
        # (the graph's Target and Measurement tick boxes: a curve out of the graph, its name and its values too; the
        # other curves, the error and the automatic scale's middle stay as they are)
        show_t, show_m = g.get("target", True) is not False, g.get("meas", True) is not False
        f = np.asarray(c["f"])
        meas, tgt = np.asarray(c["meas"]), np.asarray(c["target"])
        base = tgt if rel else np.zeros_like(tgt)  # (relative to target: what's left to correct, 0 dB = on target)
        sub = lambda vals: np.asarray(vals, dtype=float) - base
        series = []  # (name, values as drawn): for the Y range and the readout
        t = theme.tokens()
        band = self.S["scoring"]["band_hz"]  # (outside the scored range: shaded, "not scored")
        for lo, hi in ((20, band[0]), (band[1], 20000)):
            if hi > lo:
                self.plot.addItem(pg.LinearRegionItem((np.log10(lo), np.log10(hi)), movable=False,
                                                      brush=pg.mkBrush(QColor(t["shade"])), pen=pg.mkPen(None)))
        chans = c.get("channels") or []
        self.channels_chk.setVisible(len(chans) > 1)
        if g.get("channels") and len(chans) > 1:
            for ch in chans:
                self.plot.plot(f, sub(ch), pen=pg.mkPen(t["muted"], width=1))
        rig = c.get("rig") if isinstance(c.get("rig"), dict) else {}
        if show_t and rig.get("applied") and rig.get("uncertainty") and len(rig["uncertainty"]) == len(f):
            u = np.asarray(rig["uncertainty"], dtype=float)  # (a converted target: how far off it may be)
            up = self.plot.plot(f, sub(tgt) + u, pen=pg.mkPen(None))
            dn = self.plot.plot(f, sub(tgt) - u, pen=pg.mkPen(None))
            tc = QColor(col["target"])
            tc.setAlpha(40)
            self.plot.addItem(pg.FillBetweenItem(up, dn, brush=pg.mkBrush(tc)))
        tname = (f"Target (for {rig['unit']})" if rig.get("unit") else f"Target (for the {rig.get('meas_rig')})") \
            if rig.get("applied") else "Target"
        if show_t:
            self._target_item = self.plot.plot(f, sub(tgt), pen=pg.mkPen(col["target"], width=2, style=Qt.DashLine),
                                               name=tname)
            series.append(("Target", sub(tgt)))
        if show_m:
            self.plot.plot(f, sub(meas), pen=pg.mkPen(col["meas"], width=2), name="Measurement")
            series.append(("Measurement", sub(meas)))
        # (the floating graph's curves: with no EQ yet too, for Adjust…'s window; "with" comes with a result below)
        self._live_series = {"f": f, "target": sub(tgt) if show_t else None, "meas": sub(meas) if show_m else None,
                             "with": None}
        self.clear_prev_btn.setVisible(bool(self.previews))
        for i, (_, name, vals) in enumerate(self.previews):  # (from the search: shown, not in use)
            if len(vals) == len(f):
                self.plot.plot(f, sub(vals), name=f"{name} (preview)",
                               pen=pg.mkPen(t[("c3", "c5", "c4", "c2")[i % 4]], width=1.6, style=Qt.DotLine))
        if hasattr(self, "listen"):
            from eq import engines
            from ui.listen import COLOURS
            for i, pin in enumerate(self.listen.pins):
                if pin.get("shown", True):
                    pg_ = engines.eq_gain(f, [x for x in pin["filters"] if x.get("enabled", True) is not False],
                                          self.S["site"]["sample_rate"])
                    self.plot.plot(f, sub(meas + pg_), name=pin["name"],
                                   pen=pg.mkPen(t[COLOURS[pin.get("color", i) % len(COLOURS)]], width=1.6, style=Qt.DashLine))
        mine = self.your_filters()
        if mine:
            from eq import engines
            self.plot.plot(f, sub(meas + engines.eq_gain(f, mine, self.S["site"]["sample_rate"])), name="With your filters",
                           pen=pg.mkPen(col["with_eq"], width=1.8, style=Qt.DashDotLine))
        self.marker = pg.InfiniteLine(angle=90, movable=False, pen=pg.mkPen(t["c4"], width=1.5))
        self.marker.hide()
        self.plot.addItem(self.marker)
        _, r = self.current()
        if r:
            from eq import engines
            gain = engines.eq_gain(f, self.enabled_filters(), self.S["site"]["sample_rate"])
            with_eq = self.plot.plot(f, sub(meas + gain), pen=pg.mkPen(col["with_eq"], width=2.5), name="With the EQ")
            series.append(("With the EQ", sub(meas + gain)))
            # (the curves a held handle moves: EqHandles.follow sets their data, nothing drawn again)
            self._eq_drawn = {"f": f, "eq": self._draw_eq(f, gain, col), "with": with_eq, "meas": meas, "base": base}
            self._live_series["with"] = sub(meas + gain)
        else:
            self.eqplot.setYRange(-12, 12, padding=0)  # (no EQ yet: a sensible scale, not a line's own)
            self.eqplot.addLine(y=0, pen=pg.mkPen(col["axis"], width=1))
        self.plot.setXRange(np.log10(20), np.log10(20000), padding=0)
        # the Y range (plot.js): auto from the curves (60 dB at most), or a span around the target's 100 Hz-10 kHz
        ys = g.get("y", "auto")
        if ys == "auto":
            # (both tick boxes cleared and no EQ: the scale of the two curves, as if they showed)
            allv = np.concatenate([v for _n, v in series] or [sub(tgt), sub(meas)])
            hi = np.ceil((np.nanmax(allv) + 2) / 5) * 5
            lo = max(np.floor((np.nanmin(allv) - 2) / 5) * 5, hi - 60)
        else:
            span = float(ys)
            mid = (f >= 100) & (f <= 10000)
            centre = 0.0 if rel else float(np.mean(tgt[mid]))
            lo = round((centre - span / 2) / 5) * 5
            hi = lo + span
        self.plot.setYRange(lo, hi, padding=0)
        self.plot.getAxis("left").setLabel("Δ dB" if rel else "dB")
        self._drawn = {"f": list(f), "rel": rel, "series": series}
        self.draw_handles()
        self.place_live_graph()  # (the floating graph: shown if it's due now, with the curves and scale just drawn)

    def _draw_eq(self, f, gain, col):
        """The EQ graph (under the graph): the EQ shown, filled from 0 dB, on a scale that fits it (±6 dB at least, and
        room for its handles: ui/eq_page_handles.py). Its curve."""
        item = self.eqplot.plot(f, gain, pen=pg.mkPen(col["eq"], width=2), fillLevel=0, brush=pg.mkBrush(col["eq"] + "33"))
        from ui.eq_page_handles import handle_y
        tops = [abs(handle_y(x)) for x in self.EDIT if x.get("freq")] if self.current()[1] else []
        top = max(6.0, float(np.max(np.abs(gain))) * 1.15, max(tops, default=0) * 1.25)
        self.eqplot.setYRange(-top, top, padding=0)
        self.eqplot.addLine(y=0, pen=pg.mkPen(col["axis"], width=1))
        return item

    # ---------------------------------------------------------------- the curves shown from Find… (dotted: not in use)
    def has_preview(self, key):
        return any(k == key for k, _, _ in self.previews)

    def add_preview(self, key, name, vals, body=None):
        self.previews = [p for p in self.previews if p[0] != key] + [(key, name, vals)]
        self.previews = self.previews[-4:]  # (a few at a time)
        if body is not None:
            self.preview_bodies[key] = body
        self.preview_bodies = {k: b for k, b in self.preview_bodies.items() if self.has_preview(k)}
        self.draw()

    def remove_preview(self, key):
        self.previews = [p for p in self.previews if p[0] != key]
        self.preview_bodies.pop(key, None)
        self.draw()

    def clear_previews(self):
        self.previews, self.preview_bodies = [], {}
        self.draw()

    def refresh_previews(self):
        """The shown curves worked out again with the settings now (smoothing, levelling, rig conversion …)."""
        for key, body in list(self.preview_bodies.items()):
            req = dict(body, settings=self.S)

            def done(res, err, key=key):
                if err or (res or {}).get("error") or not self.has_preview(key):
                    return
                self.previews = [(k, n, res["vals"] if k == key else v) for k, n, v in self.previews]
                self.draw()
            tasks.background(lambda req=req: self.svc.call("/api/preview", req), done, owner=self)

    # ---------------------------------------------------------------- Listen (ui/listen.py): its marker on the graph
    def draw_marker(self):
        """The frequency Listen plays now (a tone, the sweep) as a line on the graph."""
        m = getattr(self, "marker", None)
        if m is None:
            return
        hz = self.listen.marker_hz() if hasattr(self, "listen") else None
        if hz:
            m.setValue(np.log10(hz))
            m.show()
        else:
            m.hide()
