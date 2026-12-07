"""The Make an EQ screen's settings (AutoEQ Local's Settings fold and Settings › Advanced, natively): one row that
opens in the EQ method card, above Calculate and Start (the UI audit, 2026-11-08: Calculate was above the settings
that it uses, and the result 2,000 px below it). One row since 2026-12-06 (the user): it was Settings and More
settings.

Settings, in sections with a heading each:
- Revert to defaults in the row's head: every setting of the row back to its default (revert_all), gray with
  none changed. A value that the app sets for your files has a tag: "default" (its tooltip: how it was set), or
  "custom ↺", which makes that one default again (no tick box "Automatic settings" since 1.7.15: the user,
  2026-12-03)
- Fit: the range the match is judged over, how a result is picked, Best fit's filter counts and shelves
- Limits: a graphic EQ's bands and sliders, or the filters' frequency, gain and Q ranges (not on Manual; the layout
  has no row: Your EQ app sets it, 2026-12-05)
- Saved files: the file types
- Computer: the sample rate, CPU cores (not on Manual)
Six settings went in 1.7.16 (the user, 2026-12-05): eq.settings.FIXED.
The Target's Adjust… (AutoEQ Local's Adjust): a window with tilt, bass, half-tilt, ear gain, treble and air, each
with two small arrows (the user, 2026-12-02: less room than − and +), Clear adjustments and Save as a target…
(the UI audit: in the page, the graph was out of view while you adjusted). The window has no graph of its own (the user, 2026-12-02: it had a small one of the target): the
page's graph shows each change, and while it is out of sight or under the window, its floating copy
(ui/eq_page_live.py; _AdjustWatch tells the page when the window shows, goes or moves). Rig change (the rig conversion) is a row of the Target and
Measurement card, under the Target's rows: it changes the target on the graph at once.

A value the automatic settings fill in becomes "yours" once you change it (kept through new files
until made default again); with them off nothing changes by itself. Settings that change the curves (target adjustments,
the scored range, the sample rate, the rig conversion) draw the graph again.

EqSettings(page) keeps what the settings need; build_parts(slot, above, target_row, target_under, rig_slot) makes
them in four parts, one per step of the page's build (ui/eq_page_cards.py: each a few ms, so the window answers in
between): Adjust… (its button on the Target row) with Rig change, the Settings row with Fit, its Limits, its Saved
files and Computer (Form.add_sections). Each part goes into its place in the step that makes it, on the page and in the Tab sequence
(tab_order: Qt puts a part made later at the sequence's end). Adjust…'s window is made at its first use (adjust()),
not in the build: it was most of the build's "adjust" step (34 ms, now under 1 ms, offscreen, 2026-11-10).
"""
from PySide6.QtCore import QEvent, QObject, QTimer
from PySide6.QtWidgets import (QDialog, QGridLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget)

from ui import features, help_window, icons, placed, theme
from ui.bubble import InfoMark
from ui.eq_page_parts import tab_order
from ui.forms import Field, Fold, Form, Limits, help_of

ADJUST_GAINS = ("tilt", "bass_gain", "halftilt_gain", "ear_gain", "treble_gain", "air_gain")  # (eq.service's)
ADJUST_SIZE = (410, 365)  # (Adjust…'s window as it opens, no wider or taller than its six rows, its two buttons
#                           and its message line need: the user, 2026-12-02; it was 560 x 380)
CURVE_KEYS = ("target_adjust.","site.", "scoring.band_hz", "files.", "rig_convert.")  # (settings.js)
FORMATS = [("apo", "Equalizer APO / squig.link filters (.txt)"), ("graphic", "GraphicEQ for Wavelet (.txt)"),
           ("poweramp", "Poweramp / Poweramp Equalizer preset (.json)"),
           ("uapp", "USB Audio Player PRO parametric EQ preset (.xml)"),
           ("soundsource", "SoundSource headphone EQ, macOS (.txt)"), ("voicemeeter", "Voicemeeter bus EQ, Windows (.xml)"),
           ("rockbox", "Rockbox EQ preset, music devices (.cfg)"),
           # (Help's title for it; the apps that use it are in Help: with them, the words were cut at every width)
           ("convolution", "Convolution impulse response (.wav)")]
# ("all": the result shown after each run, not the run's other results)
HISTORY_KEEPS = [("saved", "Saved or copied EQs"),
                 ("all", "The result of every run, and the EQs that you save")]
# (a tick box's words: beside it, in its box)
CHECK_WORDS = {"best_fit.low_shelf": "Low shelf",
               "rig_convert.enabled": "Change the target for the measurement's rig",
               "history.eqd_before": "Show “Previously EQ'd” below Measurement",
               **{"export." + k: n for k, n in FORMATS}}


# (the step of ↑ ↓ and of the wheel in each number box of Settings: no − and +, the debate's T44,
# 2026-11-28. Frequencies: 10 Hz near the bass end, 500 Hz near the treble end; gains whole dB; Q 0.1)
KEY_STEPS = {"scoring.band_hz.0": 10, "scoring.band_hz.1": 500, "scoring.ear_db": 0.05,
             "best_fit.bands.q": 0.1, "best_fit.bands.gain_min": 1, "best_fit.bands.gain_max": 1,
             "best_fit.freq_range.0": 10, "best_fit.freq_range.1": 500, "best_fit.gain_min": 1, "best_fit.q_min": 0.1,
             "performance.cores": 1}


def label_checks(form):
    """A form's tick boxes with their words beside them (the form's rows have them as the label: moved into the
    box)."""
    for path, f in form.fields.items():
        if f.kind == "check" and path in CHECK_WORDS:
            f.box.setText(CHECK_WORDS[path])


def _muted_label(text):
    lab = QLabel(text)
    theme.mark(lab, role="muted")
    return lab


def _section_label(text):
    lab = QLabel(text)
    theme.mark(lab, role="section")
    return lab


def _opts(values, names=None):
    return [(v, (names or {}).get(v, f"{v:g}" if isinstance(v, float) else str(v))) for v in values]


def _adjust_part(part):
    """One part of Adjust…'s window (make_adjust_window's namespace) by its old attribute name: the window is made at
    the first use of one (EqSettings.adjust)."""
    return property(lambda self: getattr(self.adjust(), part), doc=f"Adjust…'s window's {part} (made when first used)")


class _AdjustWatch(QObject):
    """Adjust…'s window shown, hidden, moved or given a size: the page's floating graph gets its place again (it
    shows with the window while the graph is out of sight or under it, clear of the window)."""

    def __init__(self, dlg, page):
        super().__init__(dlg)
        self.page = page
        dlg.installEventFilter(self)

    def eventFilter(self, obj, ev):
        if ev.type() in (QEvent.Show, QEvent.Hide, QEvent.Move, QEvent.Resize):
            QTimer.singleShot(0, self.page, self.page.place_live_graph)  # (once the window has its new place)
        return False


class EqSettings:
    # Adjust…'s window and its parts, made at their first use (EqSettings.adjust); adjust_panel is the Guide's name
    adjust_window = adjust_panel = _adjust_part("dlg")
    adjust_form, adjust_rows, adjust_footer = _adjust_part("form"), _adjust_part("rows"), _adjust_part("footer")
    reset_adjust_btn, save_target_btn = _adjust_part("reset_btn"), _adjust_part("save_btn")

    def __init__(self, page):
        self.page = page
        self._adjust = None
        m = page.meta
        self.limits = Limits(m.get("limits", {}), m.get("limit_pairs", []))
        self.auto_paths = [p for ps in (m.get("auto_paths") or {}).values() for p in ps]
        from eq import settings as eq_settings
        self.eq_settings = eq_settings

    def build_parts(self, slot, above, target_row, target_under, rig_slot):
        """The settings made in four parts, each put in its place in the same step (yield: the step ends there):
        Adjust… on the Target row (target_row; its summary in target_under, its window) and Rig change's tick box
        under it (rig_slot: its row in the Target and Measurement card), the Settings row into slot (the EQ method
        card's) with its first section, then its other sections in two steps.
        above: the part of the card directly above slot (Tab goes from its last control to Settings)."""
        page, m = self.page, self.page.meta
        C = self.eq_settings.CHOICES
        S = lambda: page.S
        # (the method whose rows show: on Manual none, method())
        mode = lambda *ms: lambda: self.method() in ms
        lay = lambda: next((l for l in m.get("layouts", []) if l["key"] == S()["best_fit"]["layout"]), {})
        fixed = lambda: self.method() == "best_fit" and bool(lay().get("fixed"))
        free = lambda: self.method() == "best_fit" and not lay().get("fixed")
        shelves = lambda: free() and lay().get("shelves", True)
        best = mode("best_fit")
        audible = lambda: best() and S()["scoring"]["pick"] == "audible"
        get, changed, make_auto, say = self.get, self.changed, self.make_auto, lambda t: page.status(t, 6000)

        # ---------------------------------------------------------------- Adjust…, on the Target row: Tab reaches
        # it after the row's Find… and Add… (made after the cards under the row, it came after Calculate in the Tab
        # sequence: Tab on the last button there gave it the focus, and the page scrolled to its top, 2026-11-16)
        self._adjust_panel(C, get, changed, make_auto, say, target_row, target_under)
        # (Rig change in the Target and Measurement card, as it changes the target on the graph at once: it was
        # Settings › Target, the control audit, 2026-11-27. A form of its own: its box's tooltip, Help and value)
        self.rig_form = Form([("", [("", [("rig_convert.enabled", "check")])])], self.limits, get, changed, make_auto,
                             say)
        self._label_checks(self.rig_form)
        self.rig_box = self.rig_form.fields["rig_convert.enabled"].box
        rig_slot.addWidget(self.rig_form)
        if getattr(page, "rig_label", None) is not None:  # (the card's label: the setting's Help line, as a form's)
            page.rig_label.setToolTip(help_of("rig_convert.enabled"))
        tab_order(target_row.parentWidget(), self.rig_form)  # (after Adjust…, before the Measurement row)
        yield "adjust"

        # ---------------------------------------------------------------- Settings (the row that opens, in EQ method)
        # (one row since 2026-12-06, the user: it was Settings and More settings, with Best fit's settings in both
        # and no reason in sight for the split. Its sections, the ones used most first: Fit, Limits, Saved files,
        # Computer)
        self.fold = Fold("Settings", sub=True)
        # (Revert to defaults in the Settings row after its summary, in sight while Settings is open: the user,
        # 2026-12-03. It sets every setting of the row back, tagged or not: revert_all)
        self.revert_btn = QPushButton("Revert to defaults")
        self.revert_btn.clicked.connect(lambda: self.revert_all())
        help_window.tag(self.revert_btn, "#auto-on")
        self.fold.add_to_head(self.revert_btn)
        self.revert_btn.setVisible(self.fold.btn.isChecked())
        self.fold.toggled.connect(self.revert_btn.setVisible)
        # (the row's fit range only while Settings is closed: open, the Fit range boxes under it say it (the user,
        # 2026-12-03))
        self.fold.summary.setVisible(not self.fold.btn.isChecked())
        self.fold.toggled.connect(lambda on: self.fold.summary.setVisible(not on))
        self.fixed_note = QLabel()
        self.fixed_note.setWordWrap(True)
        theme.mark(self.fixed_note, role="muted")
        self.method_title = QLabel()
        self.form = Form([
            ("Fit", [
                ("Fit range (Hz)", [("scoring.band_hz.0", "num"), ("scoring.band_hz.1", "num")]),
                ("Best result", [("scoring.pick", "choice",
                                  [("audible", "Fewest filters for the same sound"),
                                   ("lowest", "Lowest error")])], best),
                ("Same sound below (dB)", [("scoring.ear_db", "num")], audible),
                ("Filter counts to try", [("best_fit.filter_counts", "intlist", None, "e.g. 1-10")], free),
                ("Shelf", [("best_fit.low_shelf", "check")], shelves),
                (self.fixed_note, [], fixed)]),
        ], self.limits, get, changed, make_auto, say, key_steps=KEY_STEPS)
        self.fold.add(self.form)
        self._label_checks()
        slot.addWidget(self.fold)
        features.gate(self.fold, "settings")
        # (the rows and the automatic values follow the tab Automatic or Manual: method())
        above.currentChanged.connect(lambda _i: self.way_changed())
        # (before Calculate and Start, which are under it: it came after them. Revert to defaults, in the row, before
        # the row's settings: put into the row after the row was made, it came after them)
        tab_order(above, self.fold.btn, self.revert_btn, self.form)
        yield "settings"

        # ---------------------------------------------------------------- its other sections, in two more steps
        bands = lambda: fixed() and S()["best_fit"]["layout"] == "bands"
        sections = [
            # (no Layout row since 2026-12-05, the user: Your EQ app sets the layout, and the rows below follow it)
            ("Limits", [
                ("Band frequencies (Hz)", [("best_fit.bands.freqs", "numlist", None, "e.g. 31, 62, 125, 250…")], bands),
                ("Q of each band", [("best_fit.bands.q", "num")], bands),
                ("Sliders from (dB)", [("best_fit.bands.gain_min", "num"), ("best_fit.bands.gain_max", "num")], fixed),
                ("Slider step (dB)", [("best_fit.bands.step", "choice", _opts(C["best_fit.bands.step"]))], fixed),
                ("Filters from (Hz)", [("best_fit.freq_range.0", "num"), ("best_fit.freq_range.1", "num")], free),
                # (a "from" and its list of "to" values in one cell, as every range: the control audit, 2026-11-27)
                ("Gain from (dB)", [("best_fit.gain_min", "num"), ("best_fit.gain_max", "numlist")], free),
                ("Q from", [("best_fit.q_min", "num"), ("best_fit.q_max", "numlist")], free)]),
            # (the file types; made in the last step, which places it)
            ("Saved files", lambda: [("", [("export." + k, "check")], None, {"ends_row": k == FORMATS[-1][0]})
                                     for k, name in FORMATS]),
            ("Computer", lambda: [
                # (the rate of the device that plays the EQ: a narrow filter near 10 kHz has another shape at another
                # rate, BENCHMARKS.md, the curve values, 2026-12-04)
                ("Sample rate", [("site.sample_rate", "choice", _opts(C["site.sample_rate"]))], best),
                ("CPU cores (0 = all but 1)", [("performance.cores", "num")], best)]),
            # (History's two settings, History keeps and its tick box, are at the top of the History window: the
            # control audit, 2026-11-27)
        ]
        # (adv_form: the form of the sections after Fit, under it in the same row; "More settings" had it)
        self.adv_form = Form(sections[:1], self.limits, get, changed, make_auto, say, key_steps=KEY_STEPS)  # (Limits)
        # (a tick box's words in the step that makes it: a screen reader's name is its words, and a box without words
        # when Qt first draws it is named by its tooltip, theme._Names)
        self._label_checks(self.adv_form)
        self.fold.add(self.adv_form)
        tab_order(self.form, self.adv_form)  # (after Fit's boxes, before Calculate and Start)
        yield "settings, limits"
        self.adv_form.add_sections([(t, rows()) for t, rows in sections[1:]])  # (Saved files, Computer)
        self._label_checks(self.adv_form)
        tab_order(self.adv_form)  # (the new boxes after Limits', before Calculate and Start)
        # (no refresh() here: the page's next step, the result card's, shows the settings (show_settings), which
        # refreshes all of them: the same work done twice, a few ms, 2026-11-10)
        yield "settings, files and computer"

    # ---------------------------------------------------------------- the Target card's Adjust (AutoEQ Local's)
    def _adjust_panel(self, C, get, changed, make_auto, say, target_row, target_under):
        """Adjust… on the Target row (target_row) and its summary under it (target_under): a button after Add… that
        opens the window (the UI audit, 2026-11-08), the target's adjustments as listener800's Custom DF has them. The
        window is made at its first use (adjust(), make_adjust_window)."""
        self.adjust_btn = QPushButton("Adjust…")
        icons.put(self.adjust_btn, "eq")  # (every button in the row with its symbol, UI-RULES 9)
        self.adjust_btn.setToolTip("Adjust target tilt, bass, half-tilt, ear gain, treble, and air")
        help_window.tag(self.adjust_btn, "#target-adjust")
        self.adjust_btn.clicked.connect(self.open_adjust)
        target_row.addWidget(self.adjust_btn)
        features.gate(self.adjust_btn, "adjust")
        self.adjust_summary = QLabel()
        theme.mark(self.adjust_summary, role="muted")
        self.adjust_summary.hide()
        target_under.addWidget(self.adjust_summary)
        self.adjust_row = self.adjust_btn  # (the Guide's name for what opens it)

    def adjust(self):
        """Adjust…'s window (make_adjust_window's parts), made the first time it is needed (a click on Adjust…, or
        code that uses one of its parts), with the values as they are then; the same window after that."""
        if self._adjust is None:
            self._adjust = self.make_adjust_window()
            _AdjustWatch(self._adjust.dlg, self.page)
            self._show_adjust_values()
        return self._adjust

    def adjust_open(self):
        """Adjust…'s window shows (never made by the question)."""
        return self._adjust is not None and self._adjust.dlg.isVisible()

    def make_adjust_window(self):
        """Adjust…'s window, its parts in a namespace (dlg, form, rows, footer, reset_btn, save_btn): the
        page's own (adjust(): made at its first use), or one for the Guide's demo (shown in the Guide's frame, then
        thrown away)."""
        import types
        from ui.window_parts import Footer, fit_to_screen
        C, get, changed, make_auto = self.eq_settings.CHOICES, self.get, self.changed, self.make_auto
        dlg = QDialog(self.page)
        out = types.SimpleNamespace(dlg=dlg)
        dlg.setWindowTitle("Adjust the target")
        dlg.setModal(False)
        fit_to_screen(dlg, ADJUST_SIZE, (ADJUST_SIZE[0], None))
        v = QVBoxLayout(dlg)
        v.setContentsMargins(16, 16, 16, 16)  # (a card's room around it, as Windows 11's own windows have)
        say = lambda *a, **k: out.footer.say(*a, **k)  # (what its boxes say, in its own message line: UI-RULES 7)
        # a table: one row each, Value (with its two small arrows), Hz and Q always in their columns (gray while the
        # value is 0),
        # so nothing appears or moves as you type
        out.form = form = Form([], self.limits, get, changed, make_auto, say,
                               steps={"target_adjust.tilt": 0.1, **{f"target_adjust.{k}": 0.5 for k in ADJUST_GAINS[1:]}})
        grid_w = QWidget()
        g = QGridLayout(grid_w)
        g.setContentsMargins(0, 0, 0, 0)
        g.setHorizontalSpacing(10)
        g.setVerticalSpacing(6)
        # (Value has no tooltip of its own: the ⓘ after it has the words about the values, the text survey 2026-11-23)
        for col, (text, tip) in enumerate((("Value", ""),
                                           ("Hz", "Shelf start frequency, or center frequency for half-tilt and ear gain"),
                                           ("Q", "Shelf slope, or ear gain width")), 1):
            h = QLabel(text)
            if tip:
                h.setToolTip(tip)
            theme.mark(h, role="muted")
            if col == 1:  # (the words about the values: behind the ⓘ after Value, the UI audit)
                head = QWidget()
                hh = QHBoxLayout(head)
                hh.setContentsMargins(0, 0, 0, 0)
                hh.setSpacing(4)
                hh.addWidget(h)
                hh.addWidget(InfoMark("Use ↑/↓ or the scroll wheel in the Value and Q fields. Hz and Q apply only when value isn't "
                                      "0.", "the values"))
                hh.addStretch(1)
                g.addWidget(head, 0, col)
            else:
                g.addWidget(h, 0, col)

        def field(path, kind, options=None, width=56):
            f = Field(form, path, kind, options)
            f.committed.connect(changed)
            f.make_auto_clicked.connect(make_auto)
            if kind == "num":
                f.box.setFixedWidth(width)
            else:
                f.box.setFixedWidth(104)
            form.fields[path] = f
            return f
        out.rows = {}
        rows = (("tilt", "Tilt", "dB/oct", None, None), ("bass", "Bass", "dB", "bass_freq", "bass_q"),
                ("halftilt", "Half-tilt", "dB", "halftilt_freq", None), ("ear", "Ear gain", "dB", "ear_freq", "ear_q"),
                ("treble", "Treble", "dB", "treble_freq", "treble_q"), ("air", "Air", "dB", "air_freq", "air_q"))
        for i, (k, name, unit, hz, q) in enumerate(rows, 1):
            amount = "tilt" if k == "tilt" else k + "_gain"
            lab = QLabel(name)
            g.addWidget(lab, i, 0)
            a = field("target_adjust." + amount, "num")
            a.layout().addWidget(_muted_label(unit))
            a.box.setAccessibleName(f"{name} value ({unit})")
            a.minus.setAccessibleName(f"{name} lower")
            a.plus.setAccessibleName(f"{name} higher")
            lab.setToolTip(a.base_tip)
            g.addWidget(a, i, 1)
            deps = []
            if hz:
                f = field("target_adjust." + hz, "num", width=70)
                f.box.setAccessibleName(f"{name} frequency (Hz)")
                g.addWidget(f, i, 2)
                deps.append(f)
            else:
                g.addWidget(_muted_label("full range"), i, 2, 1, 2)
            if q:
                f = field("target_adjust." + q, "choice", _opts(C["target_adjust." + q]))
                f.box.setAccessibleName(f"{name} Q")
                g.addWidget(f, i, 3)
                deps.append(f)
            out.rows[amount] = deps
        g.setColumnStretch(4, 1)
        v.addWidget(grid_w)
        out.reset_btn = QPushButton("Clear adjustments")
        out.reset_btn.clicked.connect(self.clear_adjustments)
        out.save_btn = QPushButton("Save as a target…")
        out.save_btn.setToolTip("Save and select as a new target, resetting adjustments to 0")
        out.save_btn.clicked.connect(self.page.save_adjusted_target)
        help_window.tag(out.save_btn, "#target-save")
        # (their own row: in the last row with Close, the message between them had room for a few letters; the
        # user chose two rows, 2026-12-02)
        b = placed(v, QHBoxLayout())
        b.addWidget(out.reset_btn)
        b.addWidget(out.save_btn)
        b.addStretch(1)
        out.footer = Footer(dlg)
        v.addStretch(1)
        v.addWidget(out.footer)
        return out

    def open_adjust(self):
        """Adjust…: its window, in front (made at the first click, adjust())."""
        dlg = self.adjust_window
        if not dlg.isVisible():
            from ui.window_parts import fit_to_screen
            fit_to_screen(dlg, ADJUST_SIZE, (ADJUST_SIZE[0], None))
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

    def adjusted(self):
        return any(self.page.S["target_adjust"].get(k) for k in ADJUST_GAINS)

    def clear_adjustments(self):
        """Reset adjustments: the target as it is (every adjustment's default); Undo puts them back (in the window's
        own message line: UI-RULES 7)."""
        before = dict(self.page.S["target_adjust"])
        self.page.S["target_adjust"] = dict(self.page.meta["defaults"]["target_adjust"])
        self.page.changed(curves=True)

        def undo():
            self.page.S["target_adjust"] = before
            self.page.changed(curves=True)
        if self.adjust_open():
            self.adjust_footer.say("Target adjustments reset to 0.", undo=undo)
        else:
            self.page.notify("Target adjustments reset to 0.", undo)

    def _adjust_summary_text(self):
        """Under the Target row: what's adjusted (“tilt −1 dB/oct, bass +4 dB”), or nothing."""
        a = self.page.S["target_adjust"]
        n = lambda v: f"{v:+g}".replace("-", "−")
        parts = [f"tilt {n(a['tilt'])} dB/oct"] if a.get("tilt") else []
        parts += [f"{name} {n(a[k + '_gain'])} dB" for k, name in (("bass", "bass"), ("halftilt", "half-tilt"),
                                                                  ("ear", "ear gain"), ("treble", "treble"), ("air", "air"))
                  if a.get(k + "_gain")]
        return ", ".join(parts) if parts else ""

    def _label_checks(self, form=None):
        """A checkbox's words beside it (the form's rows have them as the label: moved into the box)."""
        label_checks(form or self.form)

    # ---------------------------------------------------------------- reading and changing
    def get(self, path):
        return self.eq_settings.get_path(self.page.S, path)

    def is_auto_path(self, path):
        return path in self.auto_paths

    def your_values(self):
        return self.page.S["auto"].setdefault("manual", [])

    def plain_froms(self):
        """The "from" boxes that the automatic settings do not fill, of a range whose "to" they do (Fit range,
        Filters from, Q from): the range has one "default" for its two boxes, so a changed "from" says "custom ↺"
        too, and ↺ gives it its default value (the user, 2026-12-06: "default" stayed after 20 Hz became 60 Hz)."""
        return [a for form in self.forms() for a, b in form.pairs().items()
                if not self.is_auto_path(a) and self.is_auto_path(b)]

    def default_of(self, path):
        return self.eq_settings.get_path(self.eq_settings.DEFAULTS, path)

    def changed_froms(self):
        return [p for p in self.plain_froms() if self.get(p) != self.default_of(p)]

    def changed(self, path, value):
        """A valid value set in a box: into the settings, yours (when the automatic settings fill it), its side
        effects (settings.js onSettingSideEffects), then saved, and the curves or the automatic settings again."""
        S = self.page.S
        if self.get(path) == value:
            return
        self.eq_settings.set_path(S, path, value)
        if self.is_auto_path(path):
            # (a value set back to the one the automatic settings give it is default again, not "custom ↺": the
            # user, 2026-12-06. With no files selected they give none: the setting's own default then)
            auto = ((self.page.auto or {}).get("values") or {}).get(path, self.default_of(path))
            S["auto"]["manual"] = [p for p in self.your_values() if p != path] + ([] if value == auto else [path])
        self.page.changed(curves=any(path.startswith(k) for k in CURVE_KEYS))
        self.refresh()

    def make_auto(self, path):
        S = self.page.S
        S["auto"]["manual"] = [p for p in self.your_values() if p != path] if path else []
        # (a "from" box with its "custom ↺" clicked, or all of them with Revert to defaults: its default value)
        back = [p for p in self.changed_froms() if path in (None, p)]
        for p in back:
            self.eq_settings.set_path(S, p, self.default_of(p))
        self.page.changed(curves=any(p.startswith(k) for p in back for k in CURVE_KEYS))
        self.page.refresh_auto()
        self.refresh()

    def plain_defaults(self):
        """{path: its default} of the row's settings that have no tag (the app does not set them for your files): a
        graphic EQ's bands and sliders, the file types, the sample rate and CPU cores. Your EQ app's own values where
        it gives them (its sliders' range and step, its file type alone: the page's choose_app)."""
        page = self.page
        app = page.eq_app()
        out = {p: self.default_of(p) for p in ("best_fit.bands.freqs", "best_fit.bands.q", "site.sample_rate",
                                               "performance.cores")}
        sliders = page.bands_of(app) if app and app["kind"] == "graphic" else \
            {k: self.default_of("best_fit.bands." + k) for k in ("gain_min", "gain_max", "step")}
        out.update({"best_fit.bands." + k: v for k, v in sliders.items()})
        file = app and (app["file"] or "apo")
        out.update({"export." + k: (k == file) if app else bool(self.default_of("export." + k)) for k, _n in FORMATS})
        return out

    def changed_plain(self):
        """The settings without a tag that are not at their default, of the rows that show now (on Manual, Sample
        rate and CPU cores do not: a value that you cannot see is not counted and not set back)."""
        forms = self.forms()
        return [p for p, v in self.plain_defaults().items() if self.get(p) != v and any(f.applies(p) for f in forms)]

    def revert_all(self):
        """Revert to defaults: every setting of the Settings row back to its default (the user, 2026-12-06: one
        button; "Reset all settings…" went, which also emptied Your EQ app and the target's adjustments). The
        tagged ones as make_auto(None), the others as plain_defaults. Undo in the message line puts all back."""
        import json
        page = self.page
        S = page.S
        before = json.loads(json.dumps(S))
        plain = self.changed_plain()
        for p in plain:
            self.eq_settings.set_path(S, p, self.plain_defaults()[p])
        # (a tagged setting that the automatic settings give no value: its own default. They give none with no
        # files selected, or while they are off; make_auto alone then left the custom value, without its tag)
        given = ((page.auto or {}).get("values") or {}) if S["auto"]["enabled"] else {}
        for p in self.auto_paths:
            if p not in given:
                self.eq_settings.set_path(S, p, self.default_of(p))
        self.make_auto(None)  # (saves, and shows the values)
        if any(p.startswith(k) for p in plain for k in CURVE_KEYS):  # (Sample rate: the curves again)
            page.changed(curves=True)
        page.status("Settings reverted to defaults", undo=lambda: page.put_settings(before))

    def auto_switched(self, on):
        """The automatic settings on or off. No control does this since 1.7.15 (the tick box went: the user,
        2026-12-03), and settings that you load have them on: for the code and the tests."""
        self.page.S["auto"]["enabled"] = bool(on)
        # (the curves and their analysis again: its end of the fit range depends on the automatic settings)
        self.page.changed(curves=True)
        self.refresh()

    # ---------------------------------------------------------------- showing
    def refresh(self):
        S, a = self.page.S, self.page.auto or {}
        # (no control turns the automatic settings off: settings that you load have them on, eq.settings.load. The
        # code and the tests can have them off)
        on = bool(S["auto"]["enabled"])
        mine = [p for p in self.your_values() if self.is_auto_path(p)]
        # (how each default value was set, for the tooltip of its "default". A value with no box has no line)
        why = {n.get("path"): n["text"] for n in (a.get("notes") or [])} if on else {}
        hand = self.method() == "manual"
        # (only the custom values whose boxes show now. One with a box in no form (best_fit.high_shelf) is named
        # too: Revert to defaults resets it)
        forms = self.forms()
        seen = [p for p in mine if any(f.applies(p) for f in forms)
                or not hand and not any(p in f.fields for f in forms)]
        froms = self.changed_froms()
        # (with the automatic settings off there are no tags, and a custom value is one that is not its default)
        off = [] if on else [p for p in self.auto_paths if self.get(p) != self.default_of(p)
                             and any(f.applies(p) for f in forms)]
        self.revert_btn.setEnabled(bool(on and seen or off or self.changed_plain()
                                        or [p for p in froms if any(f.applies(p) for f in forms)]))
        tags = {p: ("yours" if p in mine else "auto") for p in self.auto_paths} if on else {}
        if on:
            tags.update({p: ("yours" if p in froms else "auto") for p in self.plain_froms()})
        for form in self.forms():
            form.refresh(tags, why=why)
        if self._adjust is not None:  # (not made yet: adjust() shows the values as it makes it)
            self._show_adjust_values()
        adj = self.adjusted()
        self.adjust_summary.setText(("Adjusted: " + self._adjust_summary_text()) if adj else "")
        self.adjust_summary.setVisible(adj)
        lay = next((l for l in self.page.meta.get("layouts", []) if l["key"] == S["best_fit"]["layout"]), {})
        # (your own bands: where to enter them, as the Layout row that went was beside them)
        what = "bands, range and step" if lay.get("key") == "bands" else "range and step"
        self.fixed_note.setText(f"{lay.get('name', '')}: Best fit adjusts band gains only. Edit {what} under "
                                "Limits." if lay.get("fixed") else "")
        hz = lambda v: f"{v / 1000:g} kHz" if v >= 1000 else f"{v:g} Hz"
        self.fold.summary.setText(f"Fit range {hz(S['scoring']['band_hz'][0])}–{hz(S['scoring']['band_hz'][1])}")

    def method(self):
        """The method whose settings show: the one chosen on Automatic; on Manual "manual", no method: only
        the settings that an EQ made by hand uses show there (the fit range of its error, Saved files). Best fit's
        rows showed there (the control audit's item E, 2026-11-27): settings of a calculation beside an EQ that
        you edit yourself (the user, 2026-12-02)."""
        return "manual" if getattr(self.page, "way", "auto") == "hand" else self.page.S["mode"]

    def way_changed(self):
        """Automatic or Manual shown: the rows of its method."""
        self.refresh()

    def forms(self):
        """The forms of the settings' boxes made so far: Rig change's (in the Target and Measurement card), and
        the two of Settings (Fit; the sections after it)."""
        return [f for f in (getattr(self, "rig_form", None), getattr(self, "form", None),
                            getattr(self, "adv_form", None)) if f is not None]

    def _show_adjust_values(self):
        """Adjust…'s window (once made) with the values as they are: its boxes, a gain's Hz and Q greyed while it's 0
        (they do nothing then), Clear and Save usable once adjusted."""
        w, S = self._adjust, self.page.S
        w.form.refresh()
        for amount, deps in w.rows.items():
            for f in deps:
                f.box.setEnabled(bool(S["target_adjust"].get(amount)))
        adj = self.adjusted()
        w.reset_btn.setEnabled(adj)  # (always there, so nothing moves; usable once adjusted)
        w.save_btn.setEnabled(adj)
