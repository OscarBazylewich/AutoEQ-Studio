"""Make an EQ's run and result (a part of EqPage, ui/eq_page.py): Calculate (Calculate from these filters, Cancel) and
its progress, the result shown (its numbers, Number of filters, All results…, Compare…; Queue… on EQ method), the
EQs that you made, the filters being edited (Table, Sliders, Add filter, Sort, Undo all), Save filters, Report, and
Use on device (a new profile of a device; Update a profile: into a profile you have, with Undo; or Use for 5 minutes
on).
Manual (EQ method's second way, set_way: its tab beside Automatic): an EQ of your own, begun empty, from an EQ
file (Equalizer APO's lines, a Room EQ Wizard export, a Peace preset: read as Equalizer APO plays them,
eq\\eqtext.py), from lines pasted in the card's Filters box, from a device's profile or as a copy of the EQ shown
(Start from, then Start; for an EQ file, Import an EQ file…; for an empty EQ, also Add filter). It's a run of its own
("manual", one result), so everything a result has works for it; begun from a profile, Use on device can update that
profile.
EqResult is a plain class (no __init__, no signals); EqPage (ui/eq_page.py) joins it with the other parts.
"""
import os
import tempfile

import numpy as np
import paths
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox

import textfile
from ui import bubble, features, icons
from ui.eq_page_parts import (MESSAGE_NAMES, MODE_SHORT, and_list, count_words, file_base_name, first_names, modal,
                              row_name, skipped_words, update_row_words, use_menu_order)
from ui.search_combo import natural_key

# Manual's Start from: an EQ's sources in the order every such list has (.claude/notes/UI-RULES.md 16), each with the
# whole note behind the ⓘ; then each device's profile ("profile:<id>"; "profile:" when there's none yet)
HAND_SOURCES = (("empty", "An empty EQ", "Double-click the graph or click Add filter to add bands"),
                ("copy", "A copy of the selected EQ", "Edits a copy of the current result; the original stays "
                 "unchanged"),
                ("file", "An EQ file", "Click Import an EQ file… for an Equalizer APO, AutoEq, REW, or Peace file"),
                ("paste", "Pasted filters", "Paste Equalizer APO, REW, or line-by-line filters in the Filters box and "
                 "click Start"))
# (Start with Pasted filters and an empty Filters box: the bubble at Start)
PASTE_FIRST = "Paste filters in the Filters box first"
# (the card's Add filter while a calculated EQ with edits is shown: a new manual EQ there would lose the edits, which
# are kept only in the filters shown, so nothing starts and this bubble at Add filter says why)
EDITS_SHOWN = "Can't start an empty EQ: the EQ shown has edits. Use Add filter in Your result, or Undo all first."
# (a profile selected in Start from while a calculated EQ with edits is shown: nothing starts, as for Add filter)
EDITS_FIRST = "The EQ shown has edits. Click Start to replace it."
# (Start from with no profile: the bubble at Start and the ⓘ say these words)
NO_PROFILES = "No device profiles yet. Add one in Devices first, then select it here."
# (Calculate with no curves: no files, or files that gave no curves, whose cause is in the line below the EQ graph)
NO_FILES = "Add a target and at least one measurement first"
NO_CURVES = "Couldn't calculate curves for these files. See the line below the EQ graph."
# (after Save filters, when the report of that name was kept as it was)
REPORT_KEPT = "Existing report was kept: change the file name to save a new one."


def sentences(parts):
    """Sentences joined with one space. Many of the text survey's words have no period at their end (the owner's
    words, kept as typed): such a part gets one here when another sentence comes after it, so that two sentences never
    run together ("… when you connect it Equalizer APO isn't installed …"); the last part stays as it is. Empty parts
    are left out."""
    parts = [p for p in parts if p]
    return " ".join(p if i == len(parts) - 1 or p.endswith((".", "!", "?")) else p + "."
                    for i, p in enumerate(parts))


def saved_line(written, notes=(), kept=False):
    """The message line after Save filters: the files' names, then each note of the files (eq\\exports.py), then the
    sentence about a report that was kept."""
    return sentences([f"Saved {', '.join(written)} to Saved EQs.", *notes] + ([REPORT_KEPT] if kept else []))


class EqResult:
    # ---------------------------------------------------------------- running
    def run(self, retry=None):
        """Calculate with the settings; retry: retry_from_card's {"filters", "add", "card"} (Best fit from the filters
        shown, this run only)."""
        if not self.curves:
            bubble.tell(None, self.no_curves_words(), near=self.run_btn)
            return
        if retry is not None and not retry["filters"]:
            bubble.tell(None, "No active filters to start from. Add or enable at least one filter.",
                        near=self.retry_btn)
            return
        if self.S["auto"]["enabled"]:
            self.refresh_auto()  # (the values for exactly these settings)
        # (its progress and Cancel are Automatic's: Calculate from these filters on an EQ made by hand)
        self.set_way("auto", remember=False)
        # (site_as_is: an EQ from History shown with its own Website values: the run fits the curves the graph shows)
        body = {"settings": self.S, "mode": "best_fit" if retry else self.S["mode"], "analysis": self.analysis,
                "site_as_is": bool(getattr(self, "site_as_is", False))}
        if retry:
            body["retry"] = retry
        r = self.svc.call("/api/run", body)
        if r.get("error"):
            QMessageBox.warning(self, "Calculate", r["error"])
            return
        # (Cancel first, with the focus when a button that goes off has it: Qt gave the focus of a button it turns off
        # to the next control in the page's order, and the page scrolled to that control, the Target row's Adjust… at
        # its top: 597 px to 0, 2026-11-13. A click on Calculate gives it the focus, as Space does)
        self.cancel_btn.show()
        self.hand_cancel.show()
        had = self.window().focusWidget()
        self._run_focus = had if any(had is b for b in (self.run_btn, self.queue_btn, self.retry_btn)) else None
        if self._run_focus is not None:
            self.cancel_btn.setFocus(Qt.OtherFocusReason)
        self.run_btn.setEnabled(False)
        self.queue_btn.setEnabled(False)  # (a queue started now failed every pair: one run at a time)
        self.retry_btn.setEnabled(False)
        self.progress.setValue(0)
        self.progress.show()
        self.say_progress("In progress…")
        # (the page follows the job, UI-RULES 30: Calculate from these filters is on the result card, its progress
        # under Calculate)
        if retry:
            self._scroll_to(self.progress)
        self._run_view = self._scroll_value()  # (moved from here meanwhile: the result isn't scrolled to after)
        QTimer.singleShot(0, self, self.live_graph_as_a_job_starts)  # (the floating graph never over Cancel)
        self._poll.start()

    def no_curves_words(self):
        """What Calculate says when it has no curves. With a target and a measurement in the app and a cause in the
        line below the EQ graph, the files are there and their curves failed: to tell the person to add files would
        be wrong, so the words name that line."""
        files = bool(self.groups) and bool(self.inputs.get("targets"))
        return NO_CURVES if files and self.graph_note.text() else NO_FILES

    def say_progress(self, text):
        """The line under Calculate: shown only while it says something (empty, it was a band of room under
        Calculate)."""
        self.progress_text.setText(text)
        self.progress_text.setVisible(bool(text))

    def _poll_job(self):
        j = self.svc.call("/api/job")
        total = j.get("total") or 0
        self.progress.setMaximum(max(1, total))
        self.progress.setValue(j.get("done") or 0)
        self.say_progress(f"{j.get('message') or ''}" + (f" · {round(j['elapsed'])} s" if j.get("elapsed") else ""))
        if j.get("status") == "running":
            return
        self._poll.stop()
        self.svc.call("/api/job", {"ack": True})
        self.run_btn.setEnabled(True)
        self.queue_btn.setEnabled(True)
        self.retry_btn.setEnabled(True)
        if self.window().focusWidget() is self.cancel_btn:  # (the focus back before Cancel goes, as in run(): hidden
            back = getattr(self, "_run_focus", None)  # with the focus, Cancel gave it to Adjust… at the page's top)
            usable = back is not None and back.isVisible() and back.isEnabled()
            (back if usable else self.run_btn).setFocus(Qt.OtherFocusReason)
        self._run_focus = None
        if self.window().focusWidget() is self.hand_cancel:  # (as Cancel above: hidden with the focus)
            self.hand_start.setFocus(Qt.OtherFocusReason)
        self.cancel_btn.hide()
        self.hand_cancel.hide()
        self.place_live_graph()  # (the floating graph back, if it made way for Cancel)
        self.progress.hide()
        if j.get("status") == "done":
            self.runs += 1
            shown = self.run_result
            if getattr(self, "way", "auto") == "hand" and shown is not None and shown.get("mode") == "manual":
                # (a manual EQ begun while it was calculated stays on the card: the result took its place while you
                # edited it, the user, 2026-12-02. The result waits in EQs that you made; History gets it when it is
                # first shown (show_run), as an entry is made from the card)
                new = dict(j["result"], n=self.runs, _history_due=True)
                self.keep_run(new)
                self.keep_run(shown)  # (the newest stays the one shown)
                self.render_runs()
                self.say_progress(f"Done in {j['result'].get('seconds')} s")
                self.status(f"EQ #{self.runs} is ready. Your manual EQ stays here: select #{self.runs} in "
                            "“EQs that you made”.", 10000)
                return
            self.run_result = dict(j["result"], n=self.runs)
            self.keep_run(self.run_result)
            self.say_progress(f"Done in {j['result'].get('seconds')} s")
            self.name_edit.clear()
            self.show_result(j["result"]["pick"])
            self.add_to_history(False)
            if self._scroll_value() == getattr(self, "_run_view", None):  # (not if you scrolled meanwhile: a run
                QTimer.singleShot(0, self, self._follow_result)  # takes 7-20 s, UI-RULES 30)
        elif j.get("status") == "error":
            self.say_progress("")
            QMessageBox.warning(self, "Calculate",
                                j.get("message") or f"Couldn't generate an EQ. Check {paths.LOG} for details.")
        elif j.get("status") == "cancelled":
            self.say_progress("Canceled")

    # ---------------------------------------------------------------- the result
    def show_result(self, rid):
        run = self.run_result
        if not run:
            return
        self.sel = run["_sel"] = rid
        r = next(x for x in run["results"] if x["id"] == rid)
        manual = run.get("mode") == "manual"
        # (a filter switched off stays off: an EQ by hand can begin with some, from its file or a copy. An EQ by hand
        # keeps its filters as you left them, shown again from EQs that you made; Undo all goes back to how it began)
        same = lambda fs: [{"enabled": f.get("enabled", True) is not False, "type": f.get("type") or "PK",
                            "freq": f["freq"], "gain": f["gain"], "q": f["q"]} for f in fs]
        self.ORIG = same(r.get("start", r["filters"]) if manual else r["filters"])
        self.EDIT = same(r["filters"])
        made_for = f" · {run.get('device')} → {run.get('target_name')}"  # (the IEM and the target it was made for)
        if manual:
            self.manual_sub(run, r)
        else:
            self.res_sub.setText((f"History ({run['when']})" if run.get("history") else f"#{run.get('n', 1)}")
                                 + f" · {self.run_label(run, r)}" + made_for)
        self.count_lab.setVisible(not manual)  # (one EQ: no other filter counts to choose from)
        self.count_combo.setVisible(not manual)
        self.hand_close.setVisible(manual)
        self.listen.show()  # (an EQ by hand can be heard without a measurement too)
        note = self.pick_note(run, r)
        self.pick_lab.setText(note)
        self.pick_lab.setVisible(bool(note))
        # (the tooltips of these two numbers are set here; their Help lines are empty, so help_window.tag gives
        # none, and Maximum gain and Maximum Q show no tooltip: the text survey, 2026-11-24)
        self.chips["error"].setToolTip("Average difference from the target in the fit range")
        self.chips["preamp"].setToolTip("Highest EQ boost plus More headroom, to prevent clipping")
        # the best result for each filter count (the pick for its own count), as AutoEQ Local's chips (an EQ by hand
        # has one result, and no error worked out by a run: none to list)
        by_n = {}
        for x in [] if manual else run["results"]:
            had = by_n.get(x["n_filters"])
            if not had or x["id"] == run["pick"] or (had["id"] != run["pick"] and x["rms"] < had["rms"]):
                by_n[x["n_filters"]] = x
        shown = next((x for x in run["results"] if x["id"] == rid), None)
        if shown and not manual:  # (one chosen in All results… or Compare: its own count's entry, so the list says what's shown)
            by_n[shown["n_filters"]] = shown
        self.count_combo.clear()
        for n, x in sorted(by_n.items()):
            self.count_combo.addItem(f"{count_words(n, x.get('engine'))}  ·  {x['rms']:.2f} dB"
                                     + ("  ✓ recommended" if x["id"] == run["pick"] else ""), x["id"])
        self.count_combo.setCurrentIndex(max(0, self.count_combo.findData(rid)))
        self.count_combo.sort_items()
        self.count_combo.setEnabled(len(by_n) > 1)
        self.all_btn.setText(f"All {len(run['results'])} results…")
        self.all_btn.setVisible(len(run["results"]) > 1)
        self.result_box.show()
        self.render_runs()
        self.set_view(self.sw.s.get("filters_view", "table"), remember=False)
        self.live_update()

    def manual_sub(self, run, r):
        """The gray line under a manual EQ's title: History's date, where it began and its number of filters, the IEM
        and target. Written again after each edit (live_update): it kept "0 filters" after Add filter."""
        both = run.get("device") and run.get("target_name")
        made_for = f" · {run.get('device')} → {run.get('target_name')}" if both else ""
        self.res_sub.setText((f"History ({run['when']}) · " if run.get("history") else "") + self.run_label(run, r)
                             + made_for)

    @staticmethod
    def pick_note(run, r):
        """Under the result's numbers: how it sounds next to the target (the audible pick, engines.pick)."""
        case, lim = run.get("pick_case"), run.get("ear_db") or 0.25
        hz = lambda v: (f"{v / 1000:.1f} kHz" if v >= 1000 else f"{v:.0f} Hz") if v else ""
        if r.get("ear") is None or not case:
            return ""
        things = "bands" if r.get("engine") == "graphic" else "filters"  # (a graphic EQ's results differ by band count)
        if r["id"] != run.get("pick"):  # (where the largest difference is: only when it is over the limit)
            return f"Within {r['ear']:.2f} dB of target" + (
                f" · Peak deviation near {hz(r['ear_at'])}" if r.get("ear_at") and r["ear"] > lim else "")
        if case == "target":
            return (f"Audibly matches target: within {r['ear']:.2f} dB (limit: {lim:g} dB), using the fewest {things} "
                    "needed")
        # (no EQ reaches the target: the nearest one's difference, and "(fewer filters)" when this EQ is not that one
        # but sounds the same with fewer filters)
        best = min((x for x in run["results"] if x.get("ear") is not None), key=lambda x: x["ear"], default=r)
        where = hz(best.get("ear_at"))
        return (f"Couldn't match target: closest is {best['ear']:.2f} dB off" + (f" near {where}" if where else "")
                + ("" if best["id"] == r["id"] else f" (fewer {things})"))

    # ---------------------------------------------------------------- runs this session (results.js RUNS)
    def use_these_settings(self):
        """A sweep's chosen values into Website AutoEQ: one run (results.js "Use in single run")."""
        run, r = self.current()
        if not r:
            return
        self.S["site_single"].update({k: r[k] for k in ("rows", "freq_low", "freq_high", "gain_min", "gain_max", "q_min",
                                                        "q_max") if r.get(k) is not None})
        manual = self.S["auto"].setdefault("manual", [])
        for k in ("rows", "freq_high", "gain_min", "gain_max", "q_max"):  # (these exact values: yours)
            if "site_single." + k not in manual:
                manual.append("site_single." + k)
        self.S["mode"] = "site_single"
        self.changed()
        self.settings.refresh()
        self.status("Switched to Website AutoEQ (one set)", 6000)

    def open_all_results(self):
        """Every result of the run shown, and the error grid (ui/all_results.py)."""
        from ui.all_results import AllResults
        if self.current()[1]:
            modal(AllResults(self))

    def open_queue(self):
        """Several EQs in one go (ui/queue_window.py)."""
        from ui.queue_window import QueueWindow
        if not self.groups or not self.inputs.get("targets"):
            bubble.tell(None, NO_FILES, near=self.queue_btn)
            return
        modal(QueueWindow(self))

    def open_compare(self):
        from ui.compare_results import CompareResults, options
        if len(options(self)) < 2:  # (what's needed first: a bubble at the button, as Calculate's, UI-RULES 25)
            bubble.tell(None, "No other EQ to compare. Calculate another, pick a different filter count, or load one "
                        "from History.", near=self.cmp_btn)
            return
        modal(CompareResults(self))

    def keep_run(self, run):
        self.session_runs = [x for x in self.session_runs if x is not run][-19:] + [run]

    def render_runs(self):
        c = self.runs_combo
        c.clear()
        for run in reversed(self.session_runs):
            best = min((x["rms"] for x in run["results"] if x.get("rms") is not None), default=None)
            c.addItem((f"From History ({run['when']})" if run.get("history") else f"#{run.get('n', 1)}")
                      + f"  ·  {MODE_SHORT.get(run['mode'], run['mode'])}"
                      + (f"  ·  {best:.2f} dB" if best is not None else "")
                      + f"  ·  {run.get('device')} → {run.get('target_name')}", id(run))
        # (newest first, as made, never sorted A to Z: an EQ opened from History went under every older run,
        # UI-RULES 22)
        c.setCurrentIndex(max(0, c.findData(id(self.run_result))))
        self.runs_row.setVisible(len(self.session_runs) > 1)

    def choose_run(self, key):
        run = next((x for x in self.session_runs if id(x) == key), None)
        if run is None or run is self.run_result:
            return
        self.show_run(run)

    def show_run(self, run):
        """A run of this session on the result card again, or none (run None): the card hidden and the graph and Listen
        without an EQ, as before any run (the card alone was hidden: its EQ stayed on the graph, handles and all, and in
        Listen)."""
        if run is not None:
            self.run_result = run
            self.name_edit.clear()
            self.show_result(run["_sel"] if run.get("_sel") is not None else run["pick"])  # (result 0 is a result)
            if run.pop("_history_due", False):  # (calculated while a manual EQ was on the card: _poll_job)
                self.add_to_history(False)
            return
        self.run_result, self.sel, self.EDIT, self.ORIG = None, None, [], []
        self.name_edit.clear()
        self.result_box.hide()
        self.render_runs()
        if not self.curves:  # (an EQ by hand showed Listen without a measurement; with neither, as the page opened)
            self.listen.stop()
            self.listen.hide()
        self.listen.refresh()
        self.draw()

    def remove_run(self):
        """Remove: the run shown off this session's runs, with Undo in the window's line (UI-RULES 20: an EQ by hand
        you'd changed went with it, for good)."""
        run = self.run_result
        at = next((i for i, x in enumerate(self.session_runs) if x is run), None)
        self.session_runs = [x for x in self.session_runs if x is not run]
        self.show_run(self.session_runs[-1] if self.session_runs else None)
        if run is not None and at is not None:
            what = "From History" if run.get("history") else f"#{run.get('n', 1)}"
            self.status(f"Removed “{what} · {MODE_SHORT.get(run['mode'], run['mode'])}” from the list",
                        undo=lambda: self._put_run_back(run, at))

    def _put_run_back(self, run, at):
        self.session_runs.insert(min(at, len(self.session_runs)), run)
        self.show_run(run)

    def close_manual(self):
        """Close, on an EQ by hand: back to what was shown when it began (that run, else the last one left, else none:
        the page as it was). Changed, it stays in EQs that you made to come back to; empty, it goes (nothing in it to
        lose); as it began (pasted, from a file, a profile or a copy), it goes with Undo in the window's line, as
        Remove's (UI-RULES 20: pasted filters were gone for good)."""
        run, _r = self.current()
        if not run or run.get("mode") != "manual":
            return
        at = next((i for i, x in enumerate(self.session_runs) if x is run), None)
        dropped, had = not self.EDIT or not self.edited(), bool(self.EDIT)
        if dropped:
            self.session_runs = [x for x in self.session_runs if x is not run]
        mine, before = getattr(self, "hand_before", None) or (None, None)
        others = [x for x in self.session_runs if x is not run]
        back = before if mine is run and any(x is before for x in others) else (others[-1] if others else None)
        self.show_run(back)
        if dropped and had and at is not None:
            self.status(f"Closed “#{run.get('n', 1)} · {MODE_SHORT['manual']}”",
                        undo=lambda: self._put_run_back(run, at))

    # ---------------------------------------------------------------- the filters being edited
    def enabled_filters(self):
        """The filters switched on, as the run, Save and Use take them."""
        return [{"type": f.get("type", "PK"), "freq": f["freq"], "gain": f["gain"], "q": f["q"]}
                for f in self.EDIT if f.get("enabled", True) is not False]

    def retry_from_card(self, add):
        """What "Calculate from these filters" sends: the filters switched on (the run starts from them) and "card",
        every filter of the card with its switch. By the frequencies of all of them the run knows the band count of
        a graphic EQ's card (FxSound), also when some bands are switched off."""
        return {"filters": self.enabled_filters(), "add": add,
                "card": [{"type": f.get("type", "PK"), "freq": f["freq"], "gain": f["gain"], "q": f["q"],
                          "enabled": f.get("enabled", True) is not False} for f in self.EDIT]}

    def edited(self):
        key = lambda fl: sorted((f.get("enabled", True) is not False, f.get("type", "PK"), float(f["freq"]),
                                 float(f["gain"]), float(f["q"])) for f in fl)
        return key(self.EDIT) != key(self.ORIG)  # (the same filters in another order, e.g. after Sort, aren't)

    def stats(self):
        """The filters' numbers as AutoEQ Local's plot.js worked them out: the error in the scored range, the pre-amp
        (the EQ's highest point, turned down), the biggest Q and boost."""
        from eq import engines
        act, c = self.enabled_filters(), self.curves
        f = np.asarray(c["f"]) if c else np.geomspace(20, 20000, 480)
        g = engines.eq_gain(f, act, self.S["site"]["sample_rate"])
        rms = ear = None
        if c:
            band = self.S["scoring"]["band_hz"]
            inside = (f >= band[0]) & (f <= band[1])
            full = np.asarray(c["meas"]) + g - np.asarray(c["target"])
            d = full[inside]
            rms = float(np.sqrt(np.mean(d * d))) if d.size else None
            ear = engines.ear_error(f, full, band)[0] if d.size else None  # (how it sounds: the pick's line)
        return {"rms": rms, "ear": ear, "preamp_raw": -float(np.max(g)) if act else 0.0, "n": len(act),
                "max_q": max([0] + [x["q"] for x in act]), "max_boost": max([0] + [x["gain"] for x in act])}

    def preamp_text(self, raw):
        """The pre-amp as saved: less the extra headroom, rounded (safe: down; site: as squiglink)."""
        e = self.S["export"]
        p = raw - float(e.get("extra_headroom") or 0)
        v = round(p * 10) / 10 if e.get("preamp_rounding") == "site" else np.floor(p * 10 + 1e-9) / 10
        return f"{(0.0 if v == 0 else v):.1f}"

    def live_update(self):
        """After an edit (or a new result): the numbers, the title, the file name, the graph."""
        run, r = self.current()
        if not r:
            return
        st, ed = self.stats(), self.edited()
        manual = run.get("mode") == "manual"
        # (the title says "recommended" for the app's pick, as the filter counts' list, All results…, Compare… and
        # the report do: one word for it everywhere, the owner, 2026-11-24)
        tag = "" if manual else "recommended" if r["id"] == run["pick"] else "lowest error" if r["id"] == run["best"] else ""
        self.res_title.setText(MODE_SHORT.get(run["mode"], run["mode"]) + (f"  ·  {tag}" if tag else "")
                               + ("  ·  edited" if ed else ""))
        if manual:  # (its filters as they are now: kept when another run is shown, and on its lines in the lists)
            r["filters"], r["n_filters"] = [dict(f) for f in self.EDIT], st["n"]
            self.manual_sub(run, r)
            note = self.manual_note(st)
        elif ed:  # (the run's line was about the filters before the edit)
            note = (f"Edited: within {st['ear']:.2f} dB of target (limit: {run.get('ear_db') or 0.25:g} dB)"
                    if run.get("pick_case") and st["ear"] is not None else "")
        else:
            note = self.pick_note(run, r)
        self.pick_lab.setText(note)
        self.pick_lab.setVisible(bool(note))
        self.show_numbers(st)
        site = run["mode"].startswith("site") and r.get("rows") is not None
        self.site_row.setVisible(site)
        if site:
            # (the same line after an edit of the filters: the title's "edited" tells that they changed)
            self.site_text.setText(
                "Enter in squig.link AutoEQ: Filter rows <b>{rows}</b> · Frequency Range <b>{freq_low}</b> to "
                "<b>{freq_high}</b> · Gain Range <b>{gain_min}</b> to <b>{gain_max}</b> · Q Range <b>{q_min}</b> to "
                "<b>{q_max}</b> → Pre-amp <b>{pre:.1f} dB</b>".format(
                    pre=float(r.get("preamp") or 0), **{k: r.get(k, "–") for k in ("rows", "freq_low", "freq_high",
                                                                                      "gain_min", "gain_max", "q_min", "q_max")}))
            self.site_use.setVisible(run["mode"] == "site_sweep")
        self.revert_btn.setEnabled(ed)  # (always there, off until an edit: nothing moves when you edit, UI-RULES 25)
        if hasattr(self, "listen"):
            self.listen.refresh()
        if not self.name_edit.text().strip() or self.name_edit.property("auto") is not False:
            self.name_edit.setText(self.auto_name())
            self.name_edit.setCursorPosition(0)  # (the name's start in sight: a long one showed only its end)
            self.name_edit.setProperty("auto", True)
        self.draw()
        self.sync_trial()  # (the EQ shown being tried on a device: the change plays there too)

    def show_numbers(self, st):
        """The result's numbers (its chips) and the sliders' pre-amp, from stats(): after any edit, and while a handle
        on the EQ graph is held (ui/eq_page_handles.py)."""
        self.chips["error"].setText(f"Error  {st['rms']:.2f} dB" if st["rms"] is not None else "Error  –")
        c = self.curves or {}
        self.err_noeq.setText(f"Without EQ: {c['no_eq_rms']:.2f} dB" if c.get("no_eq_rms") is not None else "")
        self.chips["preamp"].setText(f"Pre-amp  {self.preamp_text(st['preamp_raw'])} dB")
        self.chips["boost"].setText(f"Maximum gain  +{st['max_boost']:.1f} dB")
        self.chips["maxq"].setText(f"Maximum Q  {st['max_q']:g}" if st["max_q"] else "Maximum Q  –")
        self.editor.set_preamp_text(self.preamp_text(st["preamp_raw"]))

    def features_changed(self):
        """Settings › Features changed: the parts of the page that are not one control follow (a tab in use that is
        now hidden gives way to the other; the handles are drawn again or go)."""
        if not getattr(self, "ready", False):
            return
        if self.way == "hand" and not features.shown("manual"):
            self.set_way("auto", remember=False)
        if not features.shown("sliders") and self.view_btns["sliders"].isChecked():
            self.set_view("table", remember=False)
        self.draw_handles_again()
        self.kept_changed()

    def set_view(self, view, remember=True):
        if view == "sliders" and not features.shown("sliders"):  # (Sliders is hidden: the table, your choice kept)
            view, remember = "table", False
        for k, b in self.view_btns.items():
            b.setChecked(k == view)
        self.editor.set_filters(self.EDIT, self.preamp_text(self.stats()["preamp_raw"]) if self.current()[1] else "0.0")
        self.editor.set_view(view)
        # (the floating graph's place is another with the sliders: once the page has given the view its place)
        QTimer.singleShot(0, self, self.place_live_graph)
        if remember and self.sw.s.get("filters_view") != view:
            self.sw.set("filters_view", view)

    def add_filter(self):
        self.EDIT.append({"enabled": True, "type": "PK", "freq": 1000, "gain": 0.0, "q": 1.0})
        self.editor.rebuild()
        self.live_update()

    def sort_filters(self):
        self.EDIT.sort(key=lambda f: f["freq"])
        self.editor.rebuild()
        self.live_update()

    def undo_all(self):
        self.EDIT[:] = [dict(f) for f in self.ORIG]
        self.editor.forget_removed()
        self.editor.rebuild()
        self.live_update()

    def auto_name(self):
        run, r = self.current()
        # ("<IEM> to <target> - manual 5f", or what it began from: "KZ ZSN - manual 5f")
        if run.get("mode") == "manual":
            base = (f"{run['device']} to {run['target_name']}" if run.get("device") and run.get("target_name")
                    else run.get("source_name") or "New EQ")
            return f"{base} - manual {len(self.enabled_filters())}f"
        lay = next((l for l in self.meta.get("layouts", []) if l["key"] == r.get("layout") and l["key"] != "any"), None)
        return file_base_name(run.get("device") or "EQ", run.get("target_name") or "target", lay["name"] if lay else "",
                              run["mode"], len(self.enabled_filters()) if self.EDIT else r["n_filters"]) + \
            (" edited" if self.EDIT and self.edited() else "")

    def save_filters(self):
        run, r = self.current()
        if not r:
            return
        if not self.enabled_filters():
            bubble.tell(None, "No filters to save. Enable at least one filter.", near=self.save_btn)
            return
        from eq import exports
        files = any(self.S["export"].get(k) for k in exports.FORMATS)
        if not files and not self.S["export"].get("report"):
            bubble.tell(None, "No file type selected. Choose an EQ app, or pick formats in More settings › Saved files.",
                        near=self.save_btn)
            return
        name = self.name_edit.text().strip() or self.auto_name()
        written, notes, kept = [], [], False
        if files:
            # (switched-off filters go too: an Equalizer APO file keeps them as OFF lines, as AutoEQ Local's did)
            body = {"settings": self.S, "filters": [dict(f) for f in self.EDIT if f.get("freq") and f.get("q")],
                    "preamp": self.stats()["preamp_raw"], "name": name}
            res = self.svc.call("/api/export", body)
            if res.get("exists"):
                if not self._replace_ok(res["exists"], "Save filters"):
                    return
                res = self.svc.call("/api/export", {**body, "replace": True})
            if res.get("error"):
                QMessageBox.warning(self, "Save filters", res["error"])
                return
            written = [os.path.basename(p) for p in (res.get("written") or {}).values()]
            notes = res.get("notes") or []
        if self.S["export"].get("report") and self.curves:  # (by hand, with no measurement: no report to make)
            path = self.report(open_it=False)
            if path:
                written.append(os.path.basename(path))
            else:
                kept = True
        if not written:
            return
        self.add_to_history(True)
        self.status(saved_line(written, notes, kept), 10000)

    def _replace_ok(self, names, command):
        """Replace files already in Saved EQs? Titled by the command asking (Save filters, Report); No the default, as a
        file replaced can't be had back (.claude/notes/UI-RULES.md 17; the tracer's Save .txt asks the same way)."""
        return QMessageBox.question(self, command, "These files already exist in Saved EQs:\n\n" + "\n".join(names)
                                    + "\n\nReplace them? Change the file name to save separately.",
                                    QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes

    def report(self, open_it=True):
        """The HTML report of the result shown (and of up to two of your EQs to compare on the graph), as AutoEQ
        Local's export.js reportBody: its path, or None when one of that name was kept or it failed."""
        run, r = self.current()
        if not r:
            return None
        if not self.curves:  # (an EQ by hand with no measurement chosen: nothing to draw it on)
            bubble.tell(None, "Select a Target and Measurement above to generate a report", near=self.report_btn)
            return None
        title = MODE_SHORT.get(run["mode"], "EQ") + (" (edited)" if self.edited() else "")
        fields = [["Filter rows", r.get("rows")], ["Frequency range", f"{r.get('freq_low')} to {r.get('freq_high')}"],
                  ["Gain range", f"{r.get('gain_min')} to {r.get('gain_max')}"],
                  ["Q range", f"{r.get('q_min')} to {r.get('q_max')}"]] if run["mode"].startswith("site") else []
        # (the report is drawn on the files the EQ was made for, while they're in the app; else on the measurement
        # chosen now, and it says so)
        mf, tf = run.get("meas_files"), run.get("target_file")
        names = {m["name"] for m in self.inputs["measurements"]}
        own_files = bool(mf) and all(n in names for n in mf) and tf in self.inputs["targets"]
        made_for, here = run.get("device"), (self.curves or {}).get("name")
        other = (f" Made for the {made_for}. This report shows it on the {here}." if not own_files and made_for and here
                 and made_for != here else "")
        cards = [{"title": title, "badge": "recommended" if r["id"] == run.get("pick") else "", "fields": fields,
                  "text": self.run_label(run, r) + "." + other, "filters": self.enabled_filters()}]
        for p in [p for p in self.listen.pins if p.get("shown", True)][:2]:
            cards.append({"title": p["name"], "text": "", "filters": [f for f in p["filters"] if f.get("enabled", True) is not False]})
        own = self.name_edit.text().strip() if self.name_edit.property("auto") is False else ""
        body = {"settings": self.S, "cards": cards, "open": open_it, "name": own,
                "site_as_is": bool(getattr(self, "site_as_is", False)),  # (the graph's curves, eq.site_values)
                **({"meas_files": mf, "target_file": tf} if own_files else {})}
        if run["mode"] in ("site_sweep", "best_fit") and len(run["results"]) > 1:
            # ("engine": report.grids_for makes no grid for the results of a graphic EQ, one for each band count)
            body.update(grid_mode=run["mode"], grid_results=[{k: x.get(k) for k in ("rows", "q_max", "rms", "freq_high",
                                                                                     "n_filters", "max_boost", "ear",
                                                                                     "engine")}
                                                             for x in run["results"]])
        res = self.svc.call("/api/report", body)
        if res.get("exists"):
            if not self._replace_ok(res["exists"], "Report"):
                return None
            res = self.svc.call("/api/report", {**body, "replace": True})
        if res.get("error"):
            QMessageBox.warning(self, "Report", res["error"])
            return None
        if open_it:
            self.status(f"Saved report {os.path.basename(res['path'])} to Saved EQs", 8000)
        return res.get("path")

    # ---------------------------------------------------------------- an EQ made by hand
    # ---------------------------------------------------------------- EQ method's two ways
    def set_way(self, way, remember=True):
        """EQ method's way: "auto" (Automatic: Method, Settings to try, Calculate) or "hand" (Manual: Start
        from, Start), its tab marked and only its steps shown. remember: kept for the next start (a tab you click; not
        a switch the app makes as it shows what you did: an EQ by hand begun elsewhere, a run started from the result
        card)."""
        way = way if way in ("auto", "hand") else "auto"
        if way == "hand" and not features.shown("manual"):  # (Manual is hidden: your choice kept for when it shows)
            way, remember = "auto", False
        self.way = way
        for key, b in self.way_btns.items():
            b.setChecked(key == way)
        self.way_stack.setCurrentWidget(self.auto_w if way == "auto" else self.hand_w)
        self.go_stack.setCurrentIndex(0 if way == "auto" else 1)
        if way == "hand":
            # (the time of the last calculation is about Calculate, which Manual doesn't show; a calculation in
            # progress keeps its line)
            if self.progress_text.text().startswith("Done in "):
                self.say_progress("")
            self.fill_manual_sources()  # (the profiles as they are now)
        else:
            self.show_hand_rows()
        if remember and self.sw is not None and self.sw.s.get("make_way") != way:
            self.sw.set("make_way", way, tell=False)

    def fill_manual_sources(self):
        """Manual's Start from: HAND_SOURCES, then each device's profile, A to Z, with the devices that have it (one
        line saying there's none yet when there isn't). The choice stays when it's still there."""
        c = self.hand_source
        keep = c.currentData()
        c.blockSignals(True)
        try:
            c.clear()
            for key, words, _note in HAND_SOURCES:
                c.addItem(words, key)
            profiles = list(self.sw.profiles().items()) if self.sw else []
            for pid, p in profiles:
                used = self.sw.used_by(pid)
                c.addItem(f"Profile: {p['name']}" + (f"  ·  {', '.join(used)}" if used else ""), f"profile:{pid}")
            if not profiles:
                c.addItem("A device's profile (none)", "profile:")
            # (the sources in their order on top, the profiles under them A to Z: as every list pins its special
            # choices, UI-RULES 22)
            c.sort_items(pinned=len(HAND_SOURCES))
            i = c.findData(keep) if keep is not None else -1
            c.setCurrentIndex(i if i >= 0 else 0)
        finally:
            c.blockSignals(False)
        self.manual_source_changed()

    def manual_source_changed(self):
        """The words about the source chosen (behind the ⓘ after Start from), the main button's words ("Import an EQ
        file…" for an EQ file: it asks for the file first, UI-RULES 11; else "Start"), and the parts of the chosen
        source (show_hand_rows)."""
        key = self.hand_source.currentData() or "empty"
        note = next((n for k, _w, n in HAND_SOURCES if k == key), "")
        if key == "profile:":
            note = NO_PROFILES
        elif key.startswith("profile:"):
            # ("click", not "use": "then use Use on device" had the same word 2 times; the user, 2026-11-24)
            note = "Edit a device profile's filters, then click Use on device › Update to save back to it"
        self.hand_src_note.setText(note)
        words = "Import an EQ file…" if key == "file" else "Start"
        self.hand_start.setText(words)
        icons.put(self.hand_start, "import" if key == "file" else "edit")
        self.hand_start.setAccessibleName(f"{words} (Manual)")
        self.show_hand_rows()

    def show_hand_rows(self):
        """Manual's parts for the chosen source: the Name and Filters rows only on Manual with Pasted filters (a
        hidden row takes no height: the card keeps its height on Automatic and with the other sources), Add filter
        only with An empty EQ. A control with the focus that goes is first replaced by the one beside it (UI-RULES 30,
        as forms.RangeRows does: hidden first, Qt gave the focus to the next control of the page).
        hand_rows_held (the Guide's demo of Manual, while it plays): the Name and Filters rows stay as they are, so
        the card keeps its height and the Guide's markers their places."""
        key = self.hand_source.currentData() or "empty"
        hand = getattr(self, "way", "auto") == "hand"  # (fill_manual_sources runs before set_way's first call)
        f = QApplication.focusWidget()
        if not getattr(self, "hand_rows_held", False):
            paste = hand and key == "paste"
            if not paste and hand and f is not None and any(f is w for w in self.hand_paste_rows):
                self.hand_source.setFocus(Qt.OtherFocusReason)
            if any(w.isHidden() == paste for w in self.hand_paste_rows):
                for w in self.hand_paste_rows:
                    w.setVisible(paste)
                # (on Automatic the Manual page is hidden, and Qt doesn't work out a hidden page's height again
                # by itself: the stack, as high as its highest page, kept the rows' height, 126 px, measured)
                self.hand_w.layout().invalidate()
                self.way_stack.layout().invalidate()
                self.way_stack.updateGeometry()
        add = key == "empty"
        if not add and f is self.hand_add:
            self.hand_start.setFocus(Qt.OtherFocusReason)
        self.hand_add.setVisible(add)

    def source_chosen(self):
        """An item that you selected in Start from (the box's activated: not the app's own fills, not the Guide's
        demo). A device's profile, or A copy of the selected EQ with an EQ shown, starts at once: nothing else is
        needed for it, and a profile selected with nothing shown looked like a fault (the user, 2026-12-02). Start
        stays, and begins it again. The other items wait for their button (a file to select, lines to paste, Add
        filter). A calculated EQ shown with edits is not replaced by a selection (its edits are only in the filters
        shown): a bubble at Start says so, and Start replaces it."""
        key = self.hand_source.currentData() or "empty"
        run, r = self.current()
        if key == "copy":
            if r:
                self.manual_from_shown()
        elif key.startswith("profile:") and key != "profile:":
            if r and run.get("mode") != "manual" and self.EDIT and self.edited():
                bubble.tell(None, EDITS_FIRST, near=self.hand_start)
                return
            self.manual_from_profile(key.split(":", 1)[1], at=self.hand_start)

    def start_from_source(self):
        """Start (Manual): an EQ by hand from the source chosen in Start from. What's needed first is said in a
        bubble at Start (UI-RULES 25: no EQ on the result card to copy, no profile yet)."""
        key = self.hand_source.currentData() or "empty"
        if key == "empty":
            self.start_manual([], "from scratch")
        elif key == "copy":
            if not self.current()[1]:
                bubble.tell(None, "No EQ in results yet. Calculate one first or start from a different item.",
                            near=self.hand_start)
                return
            self.manual_from_shown()
        elif key == "file":
            self.manual_from_file()
        elif key == "paste":
            self.manual_from_paste()
        elif key == "profile:":
            bubble.tell(None, NO_PROFILES, near=self.hand_start)
        else:
            self.manual_from_profile(key.split(":", 1)[1], at=self.hand_start)

    def start_manual(self, filters, source, name="", profile=None, left_out=()):
        """An EQ of your own on the result card, made by hand from these filters (none: start empty), as a run of its
        own in this session's runs: Save, Use on device, Listen and the rest take it as they take a run's. It's for
        the measurement and target chosen, if any (its error then shows); source: where it began ("from scratch",
        "from KZ.txt"); profile: the profile it was read from (Use on device can then update it)."""
        c = self.curves or {}
        self.runs += 1
        filters = [{"enabled": f.get("enabled", True) is not False, "type": f.get("type") or "PK", "freq": f["freq"],
                    "gain": f["gain"], "q": f["q"]} for f in filters]
        res = {"id": 1, "filters": filters, "start": [dict(f) for f in filters],
               "n_filters": sum(1 for f in filters if f["enabled"]), "rms": None, "max_boost": 0}
        run = {"mode": "manual", "results": [res], "pick": 1, "best": 1, "n": self.runs, "settings": {}, "seconds": 0,
               "source": source, "source_name": name, "profile": profile, "left_out": list(left_out),
               "device": c.get("name"), "target_name": c.get("target_name")}
        if c:
            run["target_file"] = self.inputs.get("active_target")
            run["meas_files"] = [m["name"] for m in self.inputs["measurements"] if m["included"]]
        self.hand_before = (run, self.run_result)  # (what its Close goes back to)
        self.set_way("hand", remember=False)  # (begun from Profiles or the Guide too: the card shows how it was made)
        self.run_result = run
        self.keep_run(run)
        self.name_edit.clear()
        self.show_result(1)
        # (as after a run, with Start in the place of Calculate: _scroll_to centered a card higher than the view, and
        # Start, with the focus, went out of sight at 768 px and 650 px, the card's top too at 650 px, 2026-11-15)
        QTimer.singleShot(0, self, self._follow_result)

    def _scroll_to(self, w):
        from PySide6.QtWidgets import QScrollArea
        area = next(iter(self.findChildren(QScrollArea)), None)
        if area is not None and w.isVisible():
            area.ensureWidgetVisible(w, 0, 40)

    def _follow_result(self):
        """A run done (UI-RULES 30) or an EQ by hand begun (start_manual): the result card into sight, as much of it
        as the view holds, but never past its top or past the control with the focus when that control is in sight
        (Calculate, Calculate from these filters, or Manual's Start). _scroll_to put the center of a card higher
        than the view at the view's center: the card's top (its title and error) and Calculate, with the focus, out of
        sight in a view of 768 px or less (Calculate at -71 px at 768 px, at -130 px at 650 px; the card 665 to 704 px
        high: measured by the verifier, 2026-11-15).
        The page's last layout comes first: Qt had not yet laid out the page again for the new result, and after the
        scroll the graph above Calculate grew 19 px at a page's first result (Calculate at 29 px, not 10 px) and the
        card moved 10 px up at each result (measured, 2026-11-15). Each pass of the posted layouts can post one more,
        for a parent: two passes of the six made the page final there."""
        from PySide6.QtCore import QEvent, QPoint, QRect
        from PySide6.QtWidgets import QApplication, QScrollArea
        area, box = next(iter(self.findChildren(QScrollArea)), None), self.result_box
        if area is None or not box.isVisible():
            return
        for _ in range(6):
            QApplication.sendPostedEvents(None, QEvent.LayoutRequest)
        inner, bar, vp = area.widget(), area.verticalScrollBar(), area.viewport()
        top = box.mapTo(inner, QPoint(0, 0)).y()
        low = top + box.height() + 40 - vp.height()  # (the least scroll with the card's end in sight)
        high = top - 40  # (the most scroll with the card's top in sight)
        f = self.window().focusWidget()
        if f is not None and inner.isAncestorOf(f) and f.isVisible() \
                and vp.rect().contains(QRect(f.mapTo(vp, QPoint(0, 0)), f.size())):  # (out of sight: not kept)
            high = min(high, f.mapTo(inner, QPoint(0, 0)).y() - 10)
        v = bar.value()
        bar.setValue(max(0, min(low, high) if v < low else min(v, high)))

    def _scroll_value(self):
        from PySide6.QtWidgets import QScrollArea
        area = next(iter(self.findChildren(QScrollArea)), None)
        return area.verticalScrollBar().value() if area is not None else None

    def manual_note(self, st):
        """Under an EQ by hand's numbers: how to add a filter while it has none, and how it sounds next to the target."""
        parts = []
        if not self.EDIT:
            parts.append("No filters yet. Double-click the EQ graph or click Add filter.")
        if st["ear"] is not None:
            parts.append(f"Within {st['ear']:.2f} dB of target")
        return " ".join(parts)

    def manual_from_file(self):
        import paths
        start = paths.SAVED_EQS if os.path.isdir(paths.SAVED_EQS) else os.path.expanduser("~")
        f, _ = QFileDialog.getOpenFileName(self, "An EQ file", start, "EQ files (*.txt *.peace *.cfg *.csv);;All files (*)")
        if not f:
            return
        try:
            text = textfile.read(f)
        except OSError as e:  # (no rights, an offline OneDrive file, one another program holds)
            QMessageBox.warning(self, "Manual", f"Couldn't read the file: {e}")
            return
        self._manual_from_text(text, f"from {os.path.basename(f)}", os.path.splitext(os.path.basename(f))[0],
                               at=self.hand_start)

    def manual_from_paste(self):
        """Start with Pasted filters: the lines of the card's Filters box, named by its Name box ("Pasted EQ" when it's
        empty). An empty box: a bubble at Start, and the focus to the box (UI-RULES 25). A text with no filters: a
        bubble at Start too, and the text stays in the box to be corrected. Started, the two boxes are emptied."""
        text = self.hand_paste.toPlainText()
        if not text.strip():
            bubble.tell(None, PASTE_FIRST, near=self.hand_start)
            self.hand_paste.setFocus(Qt.OtherFocusReason)
            return
        if self._manual_from_text(text, "from pasted filters", self.hand_paste_name.text().strip() or "Pasted EQ",
                                  at=self.hand_start):
            self.hand_paste.clear()
            self.hand_paste_name.clear()
        else:  # (the text stays, to be corrected: the focus there, as with an empty box)
            self.hand_paste.setFocus(Qt.OtherFocusReason)

    def add_filter_here(self):
        """Add filter in EQ method (Manual, An empty EQ): a filter (1 kHz, 0 dB, Q 1) in the manual EQ on the
        result card; with none there, a manual EQ begun empty first (as Start), then the filter. A calculated EQ shown
        with edits is never replaced: its edits are only in the filters shown (live_update keeps a manual EQ's
        filters only), so nothing starts and a bubble says why. The page follows as after Start (_follow_result): the
        result card in sight, the button with the focus kept in sight."""
        run, r = self.current()
        if r and run.get("mode") != "manual" and self.EDIT and self.edited():
            bubble.tell(None, EDITS_SHOWN, near=self.hand_add)
            return
        if not r or run.get("mode") != "manual":
            self.start_manual([], "from scratch")
        else:
            QTimer.singleShot(0, self, self._follow_result)
        self.add_filter()

    def manual_from_profile(self, pid, at=None):
        """A device's profile as an EQ by hand (Profiles' Edit in Make an EQ too); Use on device can update it. at:
        Start, when it was clicked."""
        p = self.sw.profiles().get(pid)
        if not p:
            return
        try:
            text = textfile.read(os.path.join(self.sw.apo.profiles, p["file"]))
        except OSError as e:
            QMessageBox.warning(self, "Manual", f"Couldn't read the profile file: {e}")
            return
        self._manual_from_text(text, f"from “{p['name']}”", p["name"], profile=pid, at=at)

    def manual_from_shown(self):
        run, r = self.current()
        if not r:
            return
        what = "manual EQ" if run.get("mode") == "manual" else \
            f"#{run.get('n', 1)} ({MODE_SHORT.get(run['mode'], 'EQ')})"
        own = self.name_edit.text().strip() if self.name_edit.property("auto") is False else ""
        self.start_manual([dict(f) for f in self.EDIT], f"copy of {what}", own or (run.get("source_name") or ""))

    def _manual_from_text(self, text, source, name, profile=None, at=None):
        """An EQ by hand from a file's or pasted text, read as Equalizer APO plays it (eq\\eqtext.py): what it has that
        an EQ here can't (other filter types, a graphic EQ …) is said, never dropped without a word. True when the EQ
        started (False: a message said why not). at: the button that started it (Start), where a text with no filters
        is said."""
        r = self.svc.call("/api/filters/read", {"text": text, "settings": self.S})
        if r.get("error"):
            QMessageBox.warning(self, "Manual", r["error"])
            return False
        left = r.get("left_out") or []
        if not r.get("filters"):
            words = (f"No editable filters found ({' · '.join(left)})." if left else
                     "No filters found. Supported formats:\n"
                     "• Equalizer APO lines (Filter 1: ON PK Fc 100 Hz Gain 3 dB Q 1)\n"
                     "• Room EQ Wizard filters\n• Peace presets\n"
                     "• One filter per line: frequency, gain, Q") \
                + "\n\nOnly peaking and shelf filters are supported here."
            # (a bubble, not a box that waits for OK: UI-RULES 25. At Start, the button you clicked; from Profiles'
            # Edit in Make an EQ nothing on the page was clicked, so the window's message says it, where you look. A
            # bubble at a button out of sight would not show at all)
            if at is not None and at.isVisible() and bubble.in_view(at, at.window()):
                bubble.tell(at, words)
            else:
                self.status(words)
            return False
        self.start_manual(r["filters"], source, name, profile, left)
        if left:
            QMessageBox.information(self, "Manual", skipped_words(name, left))
        else:
            n = len(r["filters"])
            self.status(f"Loaded “{name}” ({n} filter{'' if n == 1 else 's'}) and calculated pre-amp for "
                        f"{'it' if n == 1 else 'them'}", 8000)
        return True

    # ---------------------------------------------------------------- Use on device
    def _fill_use_menu(self):
        m = self.use_menu
        m.clear()
        run, r = self.current()
        if not r:
            m.addAction("Calculate first").setEnabled(False)
            return
        if not self.sw.apo.found:
            m.addAction("Equalizer APO not installed (see Devices)").setEnabled(False)
            return
        m.setToolTipsVisible(True)
        pid = run.get("profile")
        profiles = self.sw.profiles()
        unused = not self.sw.apo.includes_studio() if profiles else None  # (config.txt read one time for all rows)
        if pid in profiles:  # (an EQ by hand from a profile: back into it, or as a new one below)
            self._update_row(m, pid, unused=unused)
            m.addSeparator()
        from switcher.core import shown
        keys, ups = use_menu_order(self.sw, pid)  # (as the Devices screen lists them; the Guide's picture the same)
        for key in keys:
            rec, d = self.sw.record(key), self.sw.device(key)
            where = "active" if key == self.sw.playing_key else "connected" if d and d.connected else "not connected"
            # (the condition in a column at the right, as a menu's keys: the UI audit, 2026-11-08)
            a = self._device_row(m, shown(rec), where)
            a.triggered.connect(lambda _=False, k=key: self.use_on(k))
        if not keys:
            m.addAction("No playback devices").setEnabled(False)
        if profiles and features.shown("update_profile"):  # (into a profile you have: the ones that are on, one
            # click; all of them, A to Z, in a submenu)
            m.addSeparator()
            for on in ups:  # (every device's, in the device rows' sequence)
                self._update_row(m, on, unused=unused)
            u = m.addMenu("Update a profile")
            u.setToolTipsVisible(True)
            for other, _ in sorted(profiles.items(), key=lambda x: natural_key(x[1]["name"])):  # (UI-RULES 22)
                self._update_row(u, other, quoted=False, unused=unused)
        live = [d.key for d in self.sw.devices if d.connected]
        if live and features.shown("use_5_min"):  # (hear it in every app for a few minutes before keeping it)
            m.addSeparator()
            t = m.addMenu("Use for 5 minutes on")
            t.setToolTipsVisible(True)
            for key in live:
                a = self._device_row(t, shown(self.sw.record(key)), "active" if key == self.sw.playing_key else "",
                                     "Applies this EQ in all apps for 5 minutes. Restores the previous EQ unless you "
                                     "click Keep it.")
                a.triggered.connect(lambda _=False, k=key: self.start_trial(k))

    @staticmethod
    def _device_row(menu, name, where, tip=""):
        """A device's row in Use on device's menu or in Use for 5 minutes on: its name cut in the middle to the room
        of the Update rows (row_name: one way for the two), where in the keys' column, and a tooltip that starts with
        the whole name when it was cut. Qt reads one "&" as a key's mark ("TV (R&D Audio)" showed as "TV (RD
        Audio)")."""
        menu.ensurePolished()  # (the menu's own font, as it shows)
        text, cut = row_name(menu.fontMetrics(), name)
        a = menu.addAction((text + (f"\t{where}" if where else "")).replace("&", "&&"))
        tip = "\n".join(x for x in (name if cut else "", tip) if x)  # (the whole name on a line of its own)
        if tip:
            a.setToolTip(tip)
        return a

    def _update_row(self, menu, pid, quoted=True, unused=None):
        """One row that puts the EQ shown into this profile (Use on device): Update “its name” (quoted; the submenu's
        rows: the name only), where it's on in the keys' column (the two cut to their room: update_row_words), what it
        does in its tooltip (the whole name when it was cut, every device); off for the profile this EQ came from when
        it can't show all of it."""
        from switcher.core import shown
        from ui.window_parts import profile_line
        run, _ = self.current()
        keys = self.sw.on_for(pid)
        name = self.sw.profiles()[pid]["name"]
        menu.ensurePolished()  # (the menu's own font, as it shows)
        text, where, cut = update_row_words(menu.fontMetrics(), name, [shown(self.sw.record(k)) for k in keys], quoted)
        a = menu.addAction(f"{text}\t{where}".replace("&", "&&"))  # (Qt reads one "&" as a key's mark)
        if pid == run.get("profile") and run.get("left_out"):
            a.setEnabled(False)
            why = ("its file has unsupported items (" + " · ".join(run["left_out"]) + "). Click a device in this menu to "
                   "save as a new profile.")
            a.setToolTip(f"Can't update “{name}”: {why}" if cut else f"Can't update; {why}")  # (cut: its whole name)
            return a
        who = self._on_sentences(keys, unused) or "Not active on any device."
        a.setToolTip(sentences([f"Updates “{name}” with this EQ." if cut else "Updates this profile with this EQ.", who,
                                f"Current: {profile_line(self.sw.profiles()[pid], preamp_last=True)}."]))
        a.triggered.connect(lambda _=False, pid=pid: self.update_profile(pid))
        return a

    def _on_sentences(self, keys, unused=None, short=False):
        """What the devices that have a profile on (keys) do after its update, a sentence for each group, true for
        each device (the same words in the message and in the row's tooltip, each sentence with "the new EQ", so no
        "it" can be the EQ or the device): the ones that use it immediately, the one with an EQ for 5 minutes, the one
        with its EQ off to compare (APO's file keeps that EQ for them), the ones not connected, and the ones without
        Equalizer APO (as use_on says). An EQ for 5 minutes and an EQ off to compare are said apart: Keep it makes the
        EQ for 5 minutes a new profile that is on (switcher.core's end_trial), so that device uses the new EQ only if
        you do not keep it; off to compare always ends with the profile on again (a device with both is said as the
        EQ for 5 minutes, which plays under the compare). When Equalizer APO doesn't include the app, no device uses it
        immediately: that comes first, and the others use it "after that" (the ones not connected "after that, when
        you connect it"). "" with no keys. unused: Equalizer APO does not include the app (None: read config.txt now;
        a menu reads it one time for all its rows). short: each group as its first MESSAGE_NAMES names and "and N more
        devices" (first_names), for the message, so 12 devices do not make it long; the tooltip names all of them."""
        from switcher.core import shown
        if not keys:
            return ""
        tried = self.sw.trial["key"] if self.sw.trial else None
        off = self.sw.compare["key"] if self.sw.compare else None
        now, trying, comparing, away, no_apo = [], [], [], [], []
        for k in keys:
            d = self.sw.device(k)
            (trying if k == tried else comparing if k == off else away if not (d and d.connected)
             else no_apo if not d.apo else now).append(shown(self.sw.record(k)))
        out, names = [], (lambda group: first_names(group, MESSAGE_NAMES)) if short else and_list
        if unused is None:
            unused = not self.sw.apo.includes_studio()
        if unused:  # (APO reads none of the app's files: as use_on says it)
            out.append("Equalizer APO isn't linked to AutoEQ Studio. Click Add AutoEQ Studio to APO… in Devices.")
        if now:
            out.append(f"{names(now)} {'uses' if len(now) == 1 else 'use'} the new EQ "
                       f"{'after that' if unused else 'immediately'}.")
        if trying:
            one = len(trying) == 1
            out.append(f"{names(trying)} {'has' if one else 'have'} a 5-minute preview active. Unless you click Keep it, "
                       f"{names(trying)} {'uses' if one else 'use'} the new EQ afterward.")
        if comparing:
            one = len(comparing) == 1
            out.append(f"{names(comparing)} {'has its' if one else 'have their'} EQ bypassed for comparison. "
                       f"{names(comparing)} {'uses' if one else 'use'} the new EQ afterward.")
        if away:
            one = len(away) == 1
            out.append(f"{names(away)} {'uses' if one else 'use'} the new EQ {'after that, ' if unused else ''}"
                       f"when you connect {'it' if one else 'them'}")
        if no_apo:
            out.append(f"Equalizer APO isn't installed on {names(no_apo)} (see Devices)")
        # (the last two have no period of their own, the owner's words: sentences() gives one when more comes after)
        return sentences(out)

    def _apo_text(self, title):
        """The EQ shown, as Equalizer APO text (as edited, with its pre-amp), or None (said)."""
        res = self.svc.call("/api/text", {"settings": self.S, "filters": self.enabled_filters(),
                                          "preamp": self.stats()["preamp_raw"]})
        if res.get("error"):
            QMessageBox.warning(self, title, res["error"])
            return None
        return res["apo"]

    def start_trial(self, key, minutes=5):
        """The EQ shown plays on a device for a few minutes, in every app (Devices' trial: switcher/core.py); while it
        does, your changes to it play there at once (ui/eq_page_handles.py's sync_trial)."""
        from switcher.core import shown
        run, r = self.current()
        text = self._apo_text("Use for 5 minutes")
        if text is None:
            return
        name = (self.name_edit.text().strip() or self.auto_name())[:80]
        try:
            self.sw.try_eq(key, text, name, minutes)
        except OSError as e:
            QMessageBox.warning(self, "Use for 5 minutes", str(e))
            return
        self._trying = {"key": key, "run": id(run), "rid": r["id"]}
        extra = "" if self.sw.apo.includes_studio() else (" Equalizer APO isn't linked to AutoEQ Studio. Click Add "
                                                          "AutoEQ Studio to APO… in Devices.")
        self.window().render_all() if hasattr(self.window(), "render_trial") else None
        self.status(f"Previewing “{name}” on {shown(self.sw.record(key))} for {minutes} minutes (updates live as you "
                    f"edit). Choose Keep it or Don't keep it in the top bar or tray menu.{extra}", 10000)

    def use_on(self, key):
        """The EQ shown becomes a profile of this device, switched on (APO applies it while the device plays)."""
        from switcher.core import shown
        run, r = self.current()
        text = self._apo_text("Use on device")
        if text is None:
            return
        name = (self.name_edit.text().strip() or self.auto_name())[:80]
        try:
            pid = self._with_temp_file(text, name, lambda path: self.sw.import_profile(path, name))
        except (OSError, ValueError) as e:
            QMessageBox.warning(self, "Use on device", str(e))
            return
        self.sw.add_to_device(key, pid, switch_on=True)
        rec, d = self.sw.record(key), self.sw.device(key)
        extra = ""
        if not self.sw.apo.includes_studio():
            extra = " Equalizer APO isn't linked to AutoEQ Studio. Click Add AutoEQ Studio to APO… in Devices."
        elif d and not d.apo:
            extra = " Equalizer APO isn't installed on this device (see Devices)."
        self.status(f"“{self.sw.profile_name(pid)}” is now active on {shown(rec)}.{extra}", 10000)

    def update_profile(self, pid):
        """The EQ shown (a result, or an EQ by hand begun from this profile) written into a profile that you have: its
        name, its file's name and its devices stay, and the devices that have it switched on hear it at once (Equalizer
        APO reads the file again). No question first: the message has Undo (20 s, Ctrl+Z), which puts the old file and
        record back. From a different result, the profile's From becomes that result's name (as Use on device's new
        profiles); its own EQ by hand keeps it. The message says what each device that has it on does
        (_on_sentences)."""
        run, _ = self.current()
        text = self._apo_text("Update the profile")
        if text is None:
            return
        name = self.sw.profile_name(pid) or "EQ"
        own = pid == run.get("profile")  # (this EQ came from the profile: its From stays)
        file_name = name if own else (self.name_edit.text().strip() or self.auto_name())[:80]
        try:
            before = self._with_temp_file(text, file_name, lambda path: self.sw.update_profile(
                pid, path, source=None if own else os.path.abspath(path)))
        except (OSError, ValueError) as e:
            QMessageBox.warning(self, "Update the profile", str(e))
            return
        words = f"Updated “{name}”. " + (self._on_sentences(self.sw.on_for(pid), short=True)
                                         or "Not active on any device.")

        def undo():
            now = self.sw.profile_name(pid) or name  # (renamed meanwhile: its name now)
            try:
                why = self.sw.restore_profile(pid, before)
            except OSError as e:
                QMessageBox.warning(self, "Update the profile", str(e))
                return
            self.status({"": f"Restored previous EQ for “{now}”",
                         "deleted": f"Can't undo: “{now}” was deleted from Profiles",
                         "changed": f"Can't undo: “{now}” was modified externally after the update"}[why])
        self.status(words, undo=undo)

    @staticmethod
    def _with_temp_file(text, name, fn):
        """fn(path) with the EQ's text in a file of its own for a moment (a profile is made from a file)."""
        file = textfile.safe_name(name, "EQ", 80, keep_ext=False) + ".txt"
        path = os.path.join(tempfile.mkdtemp(prefix="autoeq-studio-"), file)
        try:
            textfile.write_atomic(path, text, newline="")  # (its own CRLF: text mode wrote CR CR LF into profiles)
            return fn(path)
        finally:
            try:
                os.remove(path)
                os.rmdir(os.path.dirname(path))
            except OSError:
                pass
