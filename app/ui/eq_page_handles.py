"""Make an EQ's EQ graph (under the graph) as a place to edit the filters (a part of EqPage, ui/eq_page.py,
2026-10-26): a handle for each filter of the EQ shown, on its own curve at its frequency (a peak's top, a shelf's
middle: half its gain), with its number (over it; under it at the graph's top). Drag one: left and right its
frequency, up and down its gain; the mouse wheel over it: its Q; right-click it: its type, Remove.
Double-click the graph where there's no handle: a new peak there (with no EQ shown, it starts one by hand). While a
handle is held only what follows it changes (the EQ's curves, the numbers, the table's values, Listen's sound) and the
graph's scale stays as it was until it's let go: a scale that moved under the pointer made the handle run away from
it. A full draw asked for meanwhile (curves loaded in the background, a timer) waits for the let-go too: it would take
the handle away from under the pointer. An EQ being tried on a device (Use for 5 minutes on) plays each change there
too, in every app. The table and the sliders stay the way in by keyboard.
EqHandles is a plain class (no __init__, no signals); EqPage (ui/eq_page.py) joins it with the other parts.
"""
import math

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import QPoint, QPointF, Qt, QTimer
from PySide6.QtWidgets import QMenu, QMessageBox

from ui import features, theme

LIGHT_MS = 30     # (the curves, numbers and sound follow a held handle at most this often)
SETTLE_MS = 400   # (after the mouse wheel stops: the whole page again, its scales fitted)
TRY_MS = 200      # (an EQ tried on a device: written for Equalizer APO at most this often while it changes)
KINDS = {"PK": "Peak", "LSQ": "Low shelf", "HSQ": "High shelf"}
NUMBER_GAP = 9    # (px between a handle's middle and its number)


def handle_y(f):
    """Where a filter's handle sits up and down: on its own curve at its frequency (a shelf is half way there)."""
    return f["gain"] if f.get("type", "PK") == "PK" else f["gain"] / 2


class FilterHandle(pg.TargetItem):
    """One filter's handle on the EQ graph: a dot in the EQ's colour with a ring of the graph's (switched off:
    hollow, in the axes' grey), its number over it (under it when the graph's top would cut it off)."""

    def __init__(self, page, i, f, col):
        off = f.get("enabled", True) is False
        ring = pg.mkPen(col["axis"] if off else col["bg"], width=2)
        super().__init__(pos=(math.log10(f["freq"]), handle_y(f)), size=13, symbol="o", pen=ring,
                         brush=pg.mkBrush(col["bg"] if off else col["eq"]), hoverPen=pg.mkPen(col["axis"], width=2),
                         hoverBrush=pg.mkBrush(col["eq"]), movable=True, label=str(i + 1),
                         # (its number over it: the offset is in pixels, up being +)
                         labelOpts={"offset": (0, NUMBER_GAP), "anchor": (0.5, 1), "color": col["axis"]})
        self.page, self.i = page, i
        self.sigPositionChanged.connect(lambda _h: self.place_number())
        self.sigPositionChanged.connect(lambda _h: page.handle_moved(self))
        self.sigPositionChangeFinished.connect(lambda _h: page.handle_let_go())

    def viewTransformChanged(self):
        super().viewTransformChanged()
        self.place_number()

    def place_number(self):
        """Its number over it, or under it when there's no room over it: the EQ graph is short (130 px), and its
        scale's room over the highest filter is for the handle, not always for its number too (it was cut off)."""
        lab, vb = self.label(), self.getViewBox()
        if lab is None or not isinstance(vb, pg.ViewBox):  # (while it's added: the plot widget, not yet its graph)
            return
        per_px = vb.viewPixelSize()[1]
        room = (vb.viewRange()[1][1] - self.pos().y()) / per_px if per_px else 1e9  # (pixels over its middle)
        text = lab.boundingRect().height() - lab.textItem.document().documentMargin()  # (the margin over it is empty)
        over = room >= NUMBER_GAP + text
        lab.offset = QPointF(0, NUMBER_GAP if over else -NUMBER_GAP)
        lab.setAnchor((0.5, 1 if over else 0))
        lab.viewTransformChanged()

    def wheelEvent(self, ev):
        ev.accept()
        self.page.handle_wheel(self.i, ev.delta())

    def mouseClickEvent(self, ev):
        if ev.button() == Qt.RightButton and not self.moving:
            ev.accept()
            self.page.handle_menu(self.i, ev.screenPos())
            return
        if ev.double():  # (not a new filter on top of this one)
            ev.accept()
            return
        super().mouseClickEvent(ev)


class EqHandles:
    def draw_handles(self):
        """The handles of the EQ shown, drawn again with the EQ graph (draw)."""
        self._handles = []
        if not self.current()[1] or not features.shown("handles"):
            return
        col = theme.graph_colours()
        for i, f in enumerate(self.EDIT):
            h = FilterHandle(self, i, f, col)
            h.setToolTip(self.handle_tip(i))
            self.eqplot.addItem(h)
            self._handles.append(h)

    def draw_handles_again(self):
        """Settings › Features showed or hid the handles: the ones on the EQ graph go, then the ones to show."""
        for h in getattr(self, "_handles", []):
            self.eqplot.removeItem(h)
        self.draw_handles()

    def handle_tip(self, i):
        f = self.EDIT[i]
        hz = f"{f['freq'] / 1000:.2f} kHz" if f["freq"] >= 1000 else f"{f['freq']:g} Hz"
        return (f"Filter {i + 1}: {KINDS.get(f.get('type', 'PK'), 'Peak')}, {hz}, {f['gain']:+.1f} dB, Q {f['q']:g}"
                + (" (off)" if f.get("enabled", True) is False else "")
                + "\nDrag: freq & gain · Scroll: Q · Right-click: filter type or remove")

    def _limited(self, key, v):
        return self.editor.limits.clamp("edit." + key, v)

    def handle_moved(self, h):
        """A handle held and moved: its filter's frequency and gain, within the filter table's limits (the handle kept
        there), then what follows it, soon (LIGHT_MS)."""
        if getattr(self, "_placing", False) or h.i >= len(self.EDIT):
            return
        f, p = self.EDIT[h.i], h.pos()
        shelf = f.get("type", "PK") != "PK"
        freq = self._limited("freq", 10 ** p.x())
        f["freq"] = round(freq) if freq >= 100 else round(freq, 1)
        f["gain"] = round(self._limited("gain", p.y() * 2 if shelf else p.y()), 1)
        x, y = math.log10(f["freq"]), handle_y(f)
        if abs(x - p.x()) > 0.01 or abs(y - p.y()) > 0.15:  # (past a limit: the handle stays at it)
            self._placing = True
            try:
                h.setPos(x, y)
            finally:
                self._placing = False
        h.setToolTip(self.handle_tip(h.i))
        self.follow_soon()

    def follow_soon(self):
        if not hasattr(self, "_light_timer"):
            self._light_timer = QTimer(self, singleShot=True, interval=LIGHT_MS, timeout=self.follow)
        if not self._light_timer.isActive():
            self._light_timer.start()

    def follow(self):
        """What follows a held handle (or the mouse wheel): the EQ's curves, the numbers, the table's values and
        Listen's sound; nothing drawn again, so the handle in hand stays and the scale doesn't move."""
        run, r = self.current()
        if not r:
            return
        from eq import engines
        d = getattr(self, "_eq_drawn", None)
        if d is not None:
            f = d["f"]
            gain = engines.eq_gain(f, self.enabled_filters(), self.S["site"]["sample_rate"])
            d["eq"].setData(f, gain)
            if d.get("with") is not None:
                d["with"].setData(f, d["meas"] + gain - d["base"])
                if getattr(self, "_live_series", None):  # (the floating graph too, while it's shown)
                    self._live_series["with"] = d["meas"] + gain - d["base"]
                    self.update_live_graph()
        st = self.stats()
        self.show_numbers(st)
        self.editor.show_values()
        if run.get("mode") == "manual":
            r["filters"], r["n_filters"] = [dict(x) for x in self.EDIT], st["n"]
        if hasattr(self, "listen"):
            self.listen.update_sound()
        self.sync_trial()
        self.sync_applied()

    def handle_let_go(self):
        """The handle let go: the whole page again (the graph drawn, its scale fitted to the EQ now)."""
        if hasattr(self, "_light_timer"):
            self._light_timer.stop()
        self.live_update()

    def holding_handle(self):
        return any(h.moving for h in getattr(self, "_handles", ()))

    def draw_after_drag(self):
        """The graph asked to be drawn again while a handle is held (curves loaded in the background, a timer): it
        waits, as drawing would take the handle away from under the pointer; letting go draws it (handle_let_go). In
        case the let-go never comes (the button let go where the window didn't see it), it's drawn once no mouse
        button is down."""
        if not hasattr(self, "_drag_watch"):
            self._drag_watch = QTimer(self, interval=500, timeout=self._drag_watched)
        self._drag_watch.start()

    def _drag_watched(self):
        from PySide6.QtWidgets import QApplication
        if self.holding_handle() and QApplication.mouseButtons() != Qt.NoButton:
            return
        self._drag_watch.stop()
        if self.holding_handle():
            for h in self._handles:
                h.moving = False
            self.live_update()

    def handle_wheel(self, i, delta):
        """The mouse wheel over a handle: its Q, 10 % a notch (up: narrower), within the limits."""
        if i >= len(self.EDIT) or not delta:
            return
        f = self.EDIT[i]
        q = self._limited("q", f["q"] * 1.1 ** (delta / 120))
        f["q"] = round(q, 3) if q < 1 else round(q, 2)
        if i < len(getattr(self, "_handles", [])):
            self._handles[i].setToolTip(self.handle_tip(i))
        self.follow()
        if not hasattr(self, "_settle_timer"):
            self._settle_timer = QTimer(self, singleShot=True, interval=SETTLE_MS, timeout=self.live_update)
        self._settle_timer.start()

    def handle_menu(self, i, screen_pos):
        """Right-click on a handle: Peak, Low shelf, High shelf (its type with the check mark), then Remove. No On (the
        user's answer, 2026-11-08: the On tick box of the table and of Sliders turns a filter off)."""
        if i >= len(self.EDIT):
            return
        import shiboken6
        was = getattr(self, "handle_menu_now", None)
        if was is not None and shiboken6.isValid(was):  # (one at a time)
            was.close()
        f = self.EDIT[i]
        m = QMenu(self.eqplot)
        for k, name in KINDS.items():
            a = m.addAction(name)
            a.setCheckable(True)
            a.setChecked(f.get("type", "PK") == k)
            a.triggered.connect(lambda _=False, k=k: self._change_filter(i, type=k))
        m.addSeparator()  # (set apart: UI-RULES 14; "Remove": the filter off the EQ, not a file gone, UI-RULES 16)
        m.addAction("Remove", lambda: self._remove_filter(i))
        m.aboutToHide.connect(m.deleteLater)
        self.handle_menu_now = m
        m.popup(QPoint(int(screen_pos.x()), int(screen_pos.y())))

    def _change_filter(self, i, **kw):
        if i < len(self.EDIT):
            self.EDIT[i].update(kw)
            self.editor.rebuild()
            self.live_update()

    def _remove_filter(self, i):
        if i < len(self.EDIT):
            self.editor.delete(i, x=False)  # (as the table's ✕: said with Undo)

    def eq_graph_clicked(self, ev):
        """A double-click on the EQ graph where there's no handle: a new peak there."""
        if not ev.double() or ev.button() != Qt.LeftButton or ev.isAccepted():
            return
        # (a hidden feature does nothing by accident: no manual EQ begun with Manual hidden, and no filter added
        # to an EQ with the handles and Manual both hidden; the graph's words promise it while Manual shows)
        if not features.shown("manual") and not (self.current()[1] and features.shown("handles")):
            return
        vb = self.eqplot.getPlotItem().vb
        if not vb.sceneBoundingRect().contains(ev.scenePos()):
            return
        p = vb.mapSceneToView(ev.scenePos())
        self.add_filter_at(10 ** p.x(), p.y())

    def add_filter_at(self, freq, gain):
        """A new peak (Q 1) at this frequency and gain; with no EQ shown, an EQ by hand begun with it."""
        freq = self._limited("freq", freq)
        f = {"enabled": True, "type": "PK", "freq": round(freq) if freq >= 100 else round(freq, 1),
             "gain": round(self._limited("gain", gain), 1), "q": 1.0}
        if not self.current()[1]:
            self.start_manual([], "from EQ graph")
        self.EDIT.append(f)
        self.editor.rebuild()
        self.live_update()

    # ---------------------------------------------------------------- an EQ tried on a device follows the edits
    def sync_trial(self):
        """The EQ shown is the one being tried on a device (Use for 5 minutes on): each change written for Equalizer
        APO there too (TRY_MS at most), so it plays in every app as you edit."""
        t, sw = getattr(self, "_trying", None), self.sw
        if getattr(self, "no_trial", False):  # (the Guide's demo dragging a handle: never heard on a device)
            return
        run, r = self.current()
        if not t or not sw.trial or sw.trial["key"] != t["key"] or not r or id(run) != t["run"] or r["id"] != t["rid"]:
            return
        if not hasattr(self, "_try_timer"):
            self._try_timer = QTimer(self, singleShot=True, interval=TRY_MS, timeout=self._write_trial)
        if not self._try_timer.isActive():
            self._try_timer.start()

    def _write_trial(self):
        t = getattr(self, "_trying", None)
        if not t or not self.sw.trial or self.sw.trial["key"] != t["key"]:
            return
        res = self.svc.call("/api/text", {"settings": self.S, "filters": self.enabled_filters(),
                                          "preamp": self.stats()["preamp_raw"]})
        if res.get("apo"):
            try:
                self.sw.trial_update(res["apo"])
            except OSError as e:
                self.status(f"Couldn't update the 5-minute preview EQ: {e}", 6000)

    # ---------------------------------------------------------------- an EQ that a device has on follows the edits
    def applied_pid(self):
        """The profile that holds the EQ shown and that a device has switched on, or None. The EQ is in a profile when
        Use on device put it there (a device's row, or an Update row: `_applied`), or when it is an EQ by hand begun
        from the profile (not one with items that an EQ here can't show: its file stays as it is)."""
        run, r = self.current()
        if not r:
            return None
        a = getattr(self, "_applied", None)
        if a and a["run"] is run and a["rid"] == r["id"]:
            pid = a["pid"]
        elif run.get("profile") and not run.get("left_out"):
            pid = run["profile"]
        else:
            return None
        return pid if pid in self.sw.profiles() and self.sw.on_for(pid) else None

    def live_shown(self):
        """The changes written so far for the EQ shown (`_live`), or None."""
        run, r = self.current()
        live = getattr(self, "_live", None)
        return live if live and r and live["run"] is run and live["rid"] == r["id"] else None

    def sync_applied(self):
        """The EQ shown is in a profile that a device has on: each change written into the profile's file (TRY_MS at
        most), so the device plays it as you edit, with no time limit. Undo changes (shown from the first written
        change) puts the file and the filters back."""
        self.live_undo_btn.setVisible(self.live_shown() is not None)
        if getattr(self, "no_trial", False) or self.applied_pid() is None:  # (no_trial: the Guide's demo)
            return
        if not hasattr(self, "_live_timer"):
            self._live_timer = QTimer(self, singleShot=True, interval=TRY_MS, timeout=self._write_applied)
        if not self._live_timer.isActive():
            self._live_timer.start()

    def _write_applied(self):
        from ui.eq_page_result import filters_key, sentences
        pid, live = self.applied_pid(), self.live_shown()
        if pid is None or (live and live["pid"] != pid) or getattr(self, "no_trial", False):
            return  # (no_trial: the Guide's demo began after an edit started the wait)
        # (`_calm`: the filters when the EQ was shown, or when Use on device took it. Nothing is written until an edit
        # after that: an EQ that is only shown never changes a file. Undo changes puts these filters back)
        start = getattr(self, "_calm", self.ORIG)
        if not live and filters_key(self.EDIT) == filters_key(start):
            return
        res = self.svc.call("/api/text", {"settings": self.S, "filters": self.enabled_filters(),
                                          "preamp": self.stats()["preamp_raw"]})
        text = res.get("apo")
        if not text or (live and text == live["text"]):
            return
        name = self.sw.profile_name(pid) or "EQ"
        try:
            before = self._with_temp_file(text, name, lambda path: self.sw.update_profile(pid, path))
        except (OSError, ValueError) as e:
            self.status(f"Couldn't update “{name}”: {e}", 6000)
            return
        told = getattr(self, "_update_undo", None)
        if told and told["pid"] == pid:  # (an Update row's message: its Undo still puts back the EQ before it)
            told["before"]["written"] = before["written"]
        if live:
            live.update(text=text, before=dict(live["before"], written=before["written"]))
            return
        run, r = self.current()
        old = getattr(self, "_live", None)
        if old and old["pid"] == pid and filters_key(old["start"]) == filters_key(start):
            # (the same profile opened a second time, edited in the first: one Undo changes for the two, to the
            # file that both began from)
            before = dict(before, raw=old["before"]["raw"], rec=old["before"]["rec"])
        self._live = {"pid": pid, "run": run, "rid": r["id"], "before": before, "text": text,
                      "start": [dict(f) for f in start]}
        self.live_undo_btn.show()
        who = self._on_sentences(self.sw.on_for(pid), short=True)
        self.status(sentences([f"“{name}” updates live as you edit", who,
                               "Click Undo changes to restore the previous EQ."]), 10000)

    def undo_applied(self):
        """Undo changes: the profile's file as it was before the first change written (byte for byte), and the
        editor's filters as they were then."""
        live = self.live_shown()
        if not live:
            return
        if hasattr(self, "_live_timer"):
            self._live_timer.stop()
        name = self.sw.profile_name(live["pid"]) or "EQ"
        try:
            why = self.sw.restore_profile(live["pid"], live["before"])
        except OSError as e:
            QMessageBox.warning(self, "Undo changes", str(e))
            return
        self._live = None
        if not why:
            self.EDIT[:] = [dict(f) for f in live["start"]]
            self._calm = [dict(f) for f in live["start"]]
            self.editor.forget_removed()
            self.editor.rebuild()
            self.live_update()
        self.status({"": f"Restored previous EQ for “{name}”",
                     "deleted": f"Can't undo: “{name}” was deleted from Profiles",
                     "changed": f"Can't undo: “{name}” was modified externally"}[why])
        self.live_undo_btn.setVisible(self.live_shown() is not None)

    def shown_now(self, manual):
        """An EQ is shown (ui/eq_page_result.py's show_result): its filters now are what the next edit is a change
        of. A calculated result is shown from its own filters (its edits are not kept): what its profile got stays,
        with nothing of it to undo."""
        self._calm = [dict(f) for f in self.EDIT]
        if not manual and self.live_shown():
            self._live = None

    def applied_now(self, pid, before=None, text=None):
        """Use on device put the EQ shown into this profile: from now on it follows the edits (sync_applied). before,
        text: an Update row wrote the file (what switcher.core's update_profile returned, and the text): changes
        written before it stay undone by one Undo changes."""
        run, r = self.current()
        live = self.live_shown()
        if live and live["pid"] == pid and before:
            live.update(text=text, before=dict(live["before"], written=before["written"]))
            return
        old = getattr(self, "_live", None)
        if old and (live or old["pid"] == pid):
            # (the EQ shown goes to another profile, which keeps the changes it got; or this profile gets another
            # EQ than the one whose changes it had: nothing of that to undo any more)
            self._live = None
        self._applied = {"pid": pid, "run": run, "rid": r["id"]}
        self._calm = [dict(f) for f in self.EDIT]
        self.live_undo_btn.setVisible(self.live_shown() is not None)


def eq_grid():
    """The frequencies the EQ graph is drawn at when there's no measurement (an EQ by hand on its own)."""
    return np.geomspace(20, 20000, 480)
