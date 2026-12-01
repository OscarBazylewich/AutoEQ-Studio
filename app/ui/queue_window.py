"""Several EQs in one go (Make an EQ › Queue…): tick IEMs (measurements in the app) and targets, and each pair is
run in turn with the settings and method you have now (the automatic settings worked out for each pair), the picked
result kept in History and in "EQs that you made", and saved into your Saved EQs folder under its automatic name when
More settings › Saved files has a file type (never over a file: " (2)" …). Stop (beside Start, there all along and
off until it runs: nothing moves) stops the run going on and the rest; closing the window does too. Your own choice
of files is put back after: the runs use their own copy of the settings. Its buttons are every window's footer
(window_parts.Footer: its own message line, where it says how many it completed, then how many are queued, Start in
the accent with Stop, and Close at the bottom right).
"""
import copy
import os

import numpy as np
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QAbstractItemView, QDialog, QHBoxLayout, QHeaderView, QLabel, QListWidget,
                               QListWidgetItem, QPushButton, QStyle, QStyledItemDelegate, QStyleOptionViewItem,
                               QTableWidget, QTableWidgetItem, QVBoxLayout)

from ui import icons, placed, theme
from ui.eq_page_parts import count_words
from ui.search_combo import natural_key
from ui.theme_sheet import CARD
from ui.window_parts import Footer, enter_presses, fit_to_screen


class _WrapInRoom(QStyledItemDelegate):
    """A list row's height for its words in the room they have: Qt's own leaves out the tick box's width, so a name
    a little longer than its room stayed on one line and ended in "…" (the words are drawn after the tick box)."""

    def sizeHint(self, option, index):
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        view = self.parent()
        style = view.style()
        tick = style.subElementRect(QStyle.SE_ItemViewItemCheckIndicator, opt, view)
        opt.rect.setWidth(view.viewport().width() - tick.width() - 2 * style.pixelMetric(QStyle.PM_FocusFrameHMargin,
                                                                                       opt, view) - 2)
        return super().sizeHint(opt, index)


def _checklist(items, on):
    """A list of names with a tick box each. A long name goes on to a second line (one long word ends in "…", its
    whole name in its tooltip), never past the list's edge: a code review, 2026-11-10, found a scroll bar across that
    the list does not need (Qt's lists with that bar off make each row as wide as the list)."""
    lst = QListWidget()
    lst.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    lst.setWordWrap(True)
    lst.setTextElideMode(Qt.ElideRight)
    lst.setItemDelegate(_WrapInRoom(lst))
    lst.setResizeMode(QListWidget.Adjust)  # (its rows laid out again as the window changes size: else a name kept
    # the lines it had at the first width)
    for name in items:
        shown = os.path.splitext(name)[0] if name.lower().endswith((".txt", ".csv")) else name
        it = QListWidgetItem(shown)
        it.setToolTip(shown)
        it.setData(Qt.UserRole, name)
        it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
        it.setCheckState(Qt.Checked if name in on else Qt.Unchecked)
        lst.addItem(it)
    return lst


def _ticked(lst):
    return [lst.item(i).data(Qt.UserRole) for i in range(lst.count()) if lst.item(i).checkState() == Qt.Checked]


class QueueWindow(QDialog):
    def __init__(self, page):
        super().__init__(page)
        self.page = page
        self.setWindowTitle("Queue")
        # (smaller than 640 x 520, the lists showed a row and the words ran over each other; both within the screen's
        # room: 720 high was under the taskbar of a laptop at 150 %)
        fit_to_screen(self, (900, 720), (640, 520))
        self.jobs, self.i, self.running, self.stop = [], -1, False, False
        self._run_focus, self._table_focus = None, False  # (where the focus goes back to when the queue is done)
        v = QVBoxLayout(self)
        v.setContentsMargins(CARD, CARD, CARD, CARD)  # (Windows 11's roomier edges, as a card's)
        lead = QLabel("Each EQ goes to History, and to Saved EQs if a file type other than An HTML report is on (More "
                      "settings › Saved files). "
                      "Closing this window stops the queue.")
        lead.setWordWrap(True)
        theme.mark(lead, role="muted")
        v.addWidget(lead)
        cols = placed(v, QHBoxLayout(), 1)
        now_dev = page.measurement_combo.currentData()
        # (the target that the page's Target box shows: the saved one is "" until a target is picked, and then none
        # was ticked)
        now_tgt = page.target_combo.currentData()
        left, right = placed(cols, QVBoxLayout()), placed(cols, QVBoxLayout())
        left.addWidget(theme.mark(QLabel("IEMs and headphones"), role="section"))
        # (both A to Z, numbers as numbers, as every list: "IEM 10" came before "IEM 2", UI-RULES 22)
        self.devs = _checklist(sorted(page.groups, key=natural_key), {now_dev})
        self.devs.setAccessibleName("IEMs and headphones")
        left.addWidget(self.devs)
        right.addWidget(theme.mark(QLabel("Targets"), role="section"))
        self.tgts = _checklist(sorted(page.inputs.get("targets") or [], key=natural_key), {now_tgt})
        self.tgts.setAccessibleName("Targets")
        right.addWidget(self.tgts)
        for lst in (self.devs, self.tgts):
            lst.itemChanged.connect(lambda _it: self.update_count())
        self.count_lab = QLabel()
        self.start_btn = QPushButton("Start")
        theme.mark(self.start_btn, primary=True)
        icons.put(self.start_btn, "run")  # (Windows 11's symbol beside the words)
        self.start_btn.clicked.connect(self.start)
        self.cancel_btn = QPushButton("Stop")  # (beside Start, off until it runs: UI-RULES 13; no symbol, as every
        # footer's Cancel and Close: UI-RULES 9)
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.clicked.connect(self.cancel)
        for b in (self.start_btn, self.cancel_btn):
            b.setAutoDefault(False)
        self.table = QTableWidget(0, 3)
        self.table.setObjectName("eqwQueue")  # (room at the left of its cells: ui\theme_sheet.py's eq_windows)
        self.table.setAccessibleName("Result of each EQ")
        self.table.setHorizontalHeaderLabels(["Measurement", "Target", "Result"])
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setShowGrid(False)  # (rows told apart by their shade, as Windows 11's lists)
        self.table.setAlternatingRowColors(True)
        h = self.table.horizontalHeader()
        h.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)  # (each heading over its words)
        h.setSectionResizeMode(QHeaderView.Interactive)
        h.setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.setColumnWidth(0, 220)
        self.table.setColumnWidth(1, 220)
        v.addWidget(self.table, 1)
        # (the table only once there are results: before Start the lists have the window, and no empty box shows; the
        # count immediately before Start, UI-RULES 25. The UI audit, 2026-11-08)
        self.table.hide()
        self.footer = Footer(self, [], main=[self.count_lab, self.start_btn, self.cancel_btn])
        v.addWidget(self.footer)
        enter_presses(self, self.start_btn)
        self.timer = QTimer(self, interval=400, timeout=self.poll)
        self.update_count()

    def update_count(self):
        n = len(_ticked(self.devs)) * len(_ticked(self.tgts))
        self.count_lab.setText(f"{n} EQ{'s' if n != 1 else ''} queued" if n else "Select a measurement and a target")
        self.start_btn.setEnabled(bool(n) and not self.running)

    # ---------------------------------------------------------------- running
    def start(self):
        page = self.page
        self.jobs = [(d, t) for d in _ticked(self.devs) for t in _ticked(self.tgts)]
        if not self.jobs:
            return
        self.table.setRowCount(len(self.jobs))
        self.table.show()  # (the lists shorter now: the table under them)
        for i, (d, t) in enumerate(self.jobs):
            for j, text in enumerate((d, os.path.splitext(t)[0], "Queued")):
                self.table.setItem(i, j, QTableWidgetItem(text))
        self.running, self.stop, self.i = True, False, -1
        self.before = copy.deepcopy(page.S)  # (your choice of files: put back at the end)
        # (Stop on first, with the focus when a control that goes off has it, as Calculate's Cancel: Start, off with
        # the focus, gave it to Close, and a second Space closed the window and stopped the queue, 2026-11-15)
        self.cancel_btn.setEnabled(True)
        had = self.focusWidget()
        self._run_focus = had if any(had is w for w in (self.devs, self.tgts, self.start_btn)) else None
        if self._run_focus is not None:
            self.cancel_btn.setFocus(Qt.OtherFocusReason)
        for w in (self.devs, self.tgts, self.start_btn):
            w.setEnabled(False)
        self.next_job()

    def show_row_result(self, i, text):
        self.table.setItem(i, 2, QTableWidgetItem(text))

    def next_job(self):
        page = self.page
        self.i += 1
        if self.stop or self.i >= len(self.jobs):
            return self.finish()
        dev, tgt = self.jobs[self.i]
        cfg = copy.deepcopy(self.before)
        mine = {f["name"] for f in page.groups.get(dev, [])}
        cfg["files"]["active_target"] = tgt
        cfg["files"]["excluded"] = [m["name"] for m in page.inputs["measurements"] if m["name"] not in mine]
        r = page.svc.call("/api/run", {"settings": cfg, "mode": cfg["mode"]})
        if r.get("error"):
            self.show_row_result(self.i, "Not started: " + r["error"])
            return QTimer.singleShot(0, self.next_job)
        self.show_row_result(self.i, "In progress…")
        self.table.scrollToItem(self.table.item(self.i, 0))
        self.timer.start()

    def poll(self):
        page = self.page
        j = page.svc.call("/api/job")
        if j.get("status") == "running":
            # (the job's message and the time, as the line below Calculate; only the parts there are, so no
            # " · " at the start when the job has no message yet)
            parts = [j.get("message") or "", f"{round(j['elapsed'])} s" if j.get("elapsed") else ""]
            self.show_row_result(self.i, " · ".join(p for p in parts if p) or "In progress…")
            return
        self.timer.stop()
        page.svc.call("/api/job", {"ack": True})
        if j.get("status") == "done":
            try:
                self.show_row_result(self.i, self.save_queued_result(j["result"]))
            except Exception as e:  # noqa: BLE001 - said in the row, the queue goes on
                self.show_row_result(self.i, f"Save failed (not added to History): {e}")
        elif j.get("status") == "cancelled":
            self.show_row_result(self.i, "Stopped")  # (the button's word: Stop)
        else:
            self.show_row_result(self.i, ("Failed: " + j["message"]) if j.get("message") else "Failed")
        self.next_job()

    def save_queued_result(self, payload):
        """The picked result: saved (EQ files under its automatic name, never over a file), in History and in Runs
        this session. Returns what to say."""
        from eq import engines
        from ui.eq_page import file_base_name
        page = self.page
        cfg = payload["settings"]
        r = next(x for x in payload["results"] if x["id"] == payload["pick"])
        filters = [{"enabled": True, "type": f.get("type") or "PK", "freq": f["freq"], "gain": f["gain"], "q": f["q"]}
                   for f in r["filters"]]
        g = engines.eq_gain(np.geomspace(20, 20000, 480), filters, cfg["site"]["sample_rate"])
        preamp = -float(np.max(g)) if filters else 0.0
        lay = next((l for l in page.meta.get("layouts", []) if l["key"] == r.get("layout") and l["key"] != "any"), None)
        base_name = file_base_name(payload.get("device") or "EQ", payload.get("target_name") or "target",
                                   lay["name"] if lay else "", payload["mode"], r["n_filters"])
        written = []
        from eq import exports
        if any(cfg["export"].get(k) for k in exports.FORMATS):
            for k in range(1, 50):
                name = base_name if k == 1 else f"{base_name} ({k})"
                res = page.svc.call("/api/export", {"settings": cfg, "filters": filters, "preamp": preamp, "name": name})
                if not res.get("exists"):
                    break
            if res.get("error"):
                raise ValueError(res["error"])
            written = [os.path.basename(p) for p in (res.get("written") or {}).values()]
        page.runs += 1
        run = dict(payload, n=page.runs)
        page.keep_run(run)
        page.render_runs()
        base = f"{page.session}-{run['n']}-{r['id']}"
        entry = {"key": f"{base}-{page.filters_fingerprint(filters)}", "base": base, "saved": bool(written),
                 "device": payload.get("device"), "target": payload.get("target_name"),
                 "target_file": payload.get("target_file"), "meas_files": payload.get("meas_files"),
                 "adjust": cfg["target_adjust"], "mode": payload["mode"], "label": page.run_label(run, r),
                 "result": {k: v for k, v in r.items() if k != "filters"}, "filters": filters, "rms": r["rms"],
                 "preamp": preamp, "n_filters": len(filters),
                 "site": cfg["site"], "rig_convert": cfg["rig_convert"]["enabled"], "band": cfg["scoring"]["band_hz"]}
        h = page.svc.call("/api/history/add", {"entry": entry})
        if h.get("error"):  # (said in the row by poll: "Save failed (not added to History): …", not "Done")
            raise ValueError(h["error"])
        page.history = [e for e in page.history if e.get("key") != h["entry"]["key"]] + [h["entry"]]
        return (f"Done · {count_words(r['n_filters'], r.get('engine'))} · {r['rms']:.2f} dB · "
                + (f"saved as {written[0]}" if written else "not saved (set a file type other than An HTML report in More settings › Saved files)"))

    def cancel(self):
        self.stop = True
        self.page.svc.call("/api/cancel")
        if self.focusWidget() is self.cancel_btn and self.table.isVisible():  # (Stop goes off with the focus: the
            self.table.setFocus(Qt.OtherFocusReason)  # results have it until the queue stops, then Start, in finish)
            self._table_focus = True
        self.cancel_btn.setEnabled(False)

    def finish(self):
        """The queue done: your settings back as they were (the runs saved theirs), the screen as it was."""
        page = self.page
        self.running = False
        page.svc.call("/api/settings", {"settings": page.S})
        page.history_note()
        for w in (self.devs, self.tgts):
            w.setEnabled(True)
        self.update_count()
        # (the focus back where the queue began, else on Start, before Stop goes off: Qt gave it to Close)
        f = self.focusWidget()
        if f is self.cancel_btn or (f is self.table and self._table_focus):
            back = self._run_focus
            back = back if back is not None and back.isEnabled() else self.start_btn
            if back.isEnabled():
                back.setFocus(Qt.OtherFocusReason)
        self._run_focus, self._table_focus = None, False
        self.cancel_btn.setEnabled(False)
        done = sum(1 for i in range(self.table.rowCount())
                   if (self.table.item(i, 2) or QTableWidgetItem("")).text().startswith("Done"))
        self.footer.say(f"Completed {done} of {len(self.jobs)} EQ{'' if len(self.jobs) == 1 else 's'}", 0)  # (its own line, kept until the next)
        if page.run_result is None and page.session_runs:  # (result card hidden: EQs that you made out of reach)
            page.choose_run(id(page.session_runs[-1]))

    def _stop_if_running(self):
        if self.running:
            self.cancel()
            self.timer.stop()
            self.page.svc.call("/api/settings", {"settings": self.page.S})
            self.running = False

    def closeEvent(self, e):
        self._stop_if_running()
        super().closeEvent(e)

    def reject(self):  # (Esc: Qt hides the window without a closeEvent; the queue went on out of sight)
        self._stop_if_running()
        super().reject()
