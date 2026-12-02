"""Make an EQ's cards (a part of EqPage, ui/eq_page.py): the page laid out once the EQ part has opened, top to
bottom (the UI audit, 2026-11-08): Target and Measurement in one card (a row each, Find…, Add…, the Target's
Adjust…), the graph (its title, Trace a graph image…, History…, View, Y range, Channels, Hide previews), Make the EQ
(Your EQ app, then the tabs Automatically and Manually: Method and Settings to try, or Start from, with Name and
Filters for Pasted filters; then the rows that open, Settings and More settings (ui/eq_settings.py); then Calculate,
or Start (Import an EQ file… for An EQ file) and, for An empty EQ, Add filter), Your result (its numbers, the
filters, File name, Save filters, Use on device) and Listen (ui/listen.py). This is the file to restyle Make an EQ in.
The look is Windows 11's (the restyle, 2026-10-23): Windows 11's symbols beside the main actions' words
(ui/icons.py), and every card as wide as the window and no wider (a long
title wraps, a long name ends in "…"; Target and Measurement one above the other, so their names fit). Its own
style rules are theme_sheet.py's eq_screen part (the property eqtitle).
EqCards is a plain class (no __init__, no signals); EqPage (ui/eq_page.py) joins it with the other parts. What it
makes is the page's (self.run_btn, self.plot …), and the other parts use it.

The page is made in steps (_build_steps, 2026-10-24: made in one go it froze the window for ~0.45 s), one per turn of
the window's event loop, so the window answers in between (each step a few ms; EqPage runs them): the page's frame
first (its scroll area and column, in the page, hidden), then Target and Measurement, the graph, Make
the EQ, the settings in four parts (ui/eq_settings.py), the result, Listen, the files in their lists, and last the
whole page shown at once ("Opening Make an EQ…" until then: never seen half-made). The rule for every step: each part
goes into its final place in the step that makes it, never in a later one. Qt styles what it made between steps, and
a part moved once styled is styled again, all of it (the settings' folds moved a step later cost 42 ms; the whole page
moved into place at the end, as before, 149 ms).
"""
import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFrame, QGridLayout, QGroupBox, QHBoxLayout,
                               QLabel, QLineEdit, QMenu, QPlainTextEdit, QProgressBar, QPushButton, QScrollArea,
                               QStackedWidget, QVBoxLayout, QWidget)

from ui import features, help_window, icons, placed, theme
from ui.bubble import InfoMark
from ui.eq_page_graph import HoverEnd
from ui.eq_page_parts import (PASTE_HINT, TICKS, CurveNames, Elided, NameCombo, PairTitle, SameWidth, WrapRow,
                              combo_width, hz, label)
from ui.forms import CHOICE_MOST, LONG
from ui.search_combo import SearchCombo


# Number of filters' longest line (eq_page_result.show_result: a count, its error, the pick's words), for its width.
# "bands" (a graphic EQ's result, eq_page_parts.count_words), not "filters": in Segoe UI 9 pt "00 bands" is 47 px
# and "00 filters" 44 px (measured with QFontMetrics, 2026-11-24)
COUNT_LONGEST = "00 bands  ·  00.00 dB  ✓ recommended"
# (px: the height of Manually's Filters box, as the height of the box of Best fit's Start from your filters, the same
# kind of box: forms.Field's "block")
BLOCK_H = 110


class EqCards:
    # ---------------------------------------------------------------- building
    def _build_steps(self):
        """The page, a step at a time (each yield ends one: EqPage runs the next in the next turn of the event loop).
        Each part goes into its final place in the step that makes it (see the module's words); the page is shown in
        the last step (after the last yield), whole."""
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        col = QVBoxLayout(body)
        col.setSpacing(12)
        col.setContentsMargins(14, 14, 14, 14)
        scroll.setWidget(body)
        from ui.window_parts import scroll_bar_in_margin
        scroll_bar_in_margin(scroll, col)  # (the cards' right edge where the other screens' is: the bar in the space)
        self.page_area = scroll  # (the page's own scroll area: what floats over the page goes on its view, eq_page_live)
        scroll.hide()  # ("Opening Make an EQ…" until the page is whole)
        self.layout().addWidget(scroll)  # (in its place first: the cards then go straight into it, never moved)
        yield "the page's frame"
        # (Target and Measurement first, above the graph: the first screen has the lists, and the graph is directly
        # under them as you select; the UI audit, 2026-11-08)
        col.addWidget(self._select_card())
        yield "Target, Measurement"
        col.addWidget(self._graph_card())
        yield "the graph"
        col.addWidget(self._eq_card())
        yield "Make the EQ"
        from ui.eq_settings import EqSettings
        settings = EqSettings(self)
        # (Adjust… onto the Target row; Settings and More settings, rows that open in Make the EQ, in their place,
        # under the way's own steps: in the Tab sequence too)
        yield from settings.build_parts(self.settings_slot, self.way_stack, self.target_row, self.target_under,
                                        self.rig_slot)
        self.settings = settings
        self.measurement_pad.follow(settings.adjust_btn)  # (the two drop-downs end at one x: Adjust… is the Target's)
        col.addWidget(self._result_card())
        # (the settings shown again now the result card is there: its line under File name, "Will save: …",
        # was made after Make the EQ first showed them, and stayed empty until a setting changed, 2026-10-23)
        self.show_settings()
        yield "the result"
        from ui.listen import Listen
        self.listen = Listen(self)
        self.listen.hide()  # (once there are curves)
        col.addWidget(self.listen)
        col.addStretch(1)
        yield "Listen"
        self.show_inputs(self.meta["inputs"])  # (the files in their lists before the page shows: never empty there)
        yield "the files"
        self.loading.hide()
        scroll.show()

    def _graph_card(self):
        card = QFrame()
        theme.mark(card, card=True)
        v = QVBoxLayout(card)
        # (a card frame's padding leaves 4 px for this: its title then starts where the cards' titles below it do;
        # Qt's own 9 px put it 5 px further in, 2026-10-23)
        v.setContentsMargins(4, 4, 4, 4)
        head = placed(v, QHBoxLayout())
        self.graph_title = PairTitle()  # (the target under the measurement on a narrow window: on one line it made
        theme.mark(self.graph_title, eqtitle=True)  # the page wider than the window)
        head.addWidget(self.graph_title, 1)
        self.chip_noeq = label("", "chip", wrap=False)
        head.addWidget(self.chip_noeq, 0, Qt.AlignVCenter)  # (its own height: a value, not a button)
        # (each opens a window: "…", and the tracer's own words, as Find…'s, UI-RULES 11 and 16)
        self.trace_btn = QPushButton("Trace a graph image…")
        icons.put(self.trace_btn, "trace")
        self.trace_btn.clicked.connect(self.open_trace)
        head.addWidget(self.trace_btn)
        features.gate(self.trace_btn, "trace")
        self.hist_btn = QPushButton("History…")
        icons.put(self.hist_btn, "history")
        self.hist_btn.clicked.connect(lambda: self.open_history(False))
        head.addWidget(self.hist_btn)
        features.gate(self.hist_btn, "history")
        opts = placed(v, QHBoxLayout())  # (the graph's views, as AutoEQ Local's: kept between sessions)
        g = self.sw.s.get("graph") or {}
        view_lab, y_lab = label("View", wrap=False), label("Y range", wrap=False)
        opts.addWidget(view_lab)
        self.view_combo = SearchCombo()
        self.view_combo.addItem("Frequency response", "abs")
        self.view_combo.addItem("Difference from target", "rel")
        self.view_combo.sort_items()
        self.view_combo.setCurrentIndex(max(0, self.view_combo.findData(g.get("view", "abs"))))
        self.view_combo.activated.connect(lambda _i: self.set_graph_option(view=self.view_combo.currentData()))
        help_window.tag(self.view_combo, "#opt-view")
        opts.addWidget(self.view_combo)
        opts.addWidget(y_lab)
        self.yrange_combo = SearchCombo()
        for k, name in (("auto", "Automatic"), ("30", "30 dB"), ("40", "40 dB"), ("50", "50 dB"), ("60", "60 dB")):
            self.yrange_combo.addItem(name, k)
        self.yrange_combo.sort_items(pinned=1)  # ("Automatic" on top, the user's ask)
        self.yrange_combo.setCurrentIndex(max(0, self.yrange_combo.findData(g.get("y", "auto"))))
        self.yrange_combo.activated.connect(lambda _i: self.set_graph_option(y=self.yrange_combo.currentData()))
        help_window.tag(self.yrange_combo, "#opt-y")
        opts.addWidget(self.yrange_combo)
        self.channels_chk = QCheckBox("Channels")
        self.channels_chk.setChecked(bool(g.get("channels")))
        self.channels_chk.toggled.connect(lambda on: self.set_graph_option(channels=on))
        help_window.tag(self.channels_chk, "#opt-ch")
        opts.addWidget(self.channels_chk)
        # (which of the files Channels shows: only while Channels is ticked, with more than one file; the user,
        # 2026-12-02. A menu of the files, each with a tick, filled when it opens)
        self.files_btn = QPushButton("Files")
        self.files_menu = QMenu(self.files_btn)
        self.files_menu.aboutToShow.connect(self.fill_files_menu)
        self.files_btn.setMenu(self.files_menu)
        help_window.tag(self.files_btn, "#opt-files")
        self.files_btn.hide()
        opts.addWidget(self.files_btn)
        for w in (view_lab, self.view_combo, y_lab, self.yrange_combo, self.channels_chk, self.files_btn):
            features.gate(w, "graph_views")
        # (a view of the graph, with the others: it popped into the header between Trace and History, moving them)
        self.clear_prev_btn = QPushButton("Hide previews")  # (Find…'s Preview and Hide, and the legend's words)
        icons.put(self.clear_prev_btn, "hide")
        self.clear_prev_btn.clicked.connect(self.clear_previews)
        self.clear_prev_btn.hide()
        opts.addWidget(self.clear_prev_btn)
        opts.addStretch(1)
        self.hover_lab = Elided("")
        theme.mark(self.hover_lab, role="muted")
        opts.addWidget(self.hover_lab)
        # (the curves' names in a line between the views and the graph, not on the curves: the UI audit, 2026-11-08;
        # pyqtgraph's legend still gathers them, hidden)
        self.curve_names = CurveNames()
        self.curve_names.clicked.connect(self.toggle_curve)  # (a click on a name: that curve hidden, or shown)
        help_window.tag(self.curve_names, "#curve-names")
        v.addWidget(self.curve_names)
        self.plot = pg.PlotWidget()
        self.plot.setMinimumHeight(300)
        self.plot.scene().sigMouseMoved.connect(self._hover)
        HoverEnd(self.plot, self.hover_lab)
        self.eqplot = pg.PlotWidget()
        self.eqplot.setFixedHeight(130)
        self.eqplot.setXLink(self.plot)
        for p in (self.plot, self.eqplot):
            p.setLogMode(x=True, y=False)
            p.setMenuEnabled(False)
            p.setMouseEnabled(x=False, y=False)
            p.hideButtons()
            p.getAxis("bottom").setTicks([[(np.log10(t), hz(t).replace(" Hz", "").replace(" kHz", "k")) for t in TICKS]])
            p.setXRange(np.log10(20), np.log10(20000), padding=0)
        self.legend = self.plot.addLegend(offset=(10, 10))
        self.legend.setVisible(False)
        self.plot.getAxis("left").setLabel("dB")
        self.eqplot.getAxis("left").setLabel("EQ dB")
        # (the EQ graph is where the filters are dragged: ui/eq_page_handles.py; a double-click adds one)
        self.eqplot.scene().sigMouseClicked.connect(self.eq_graph_clicked)
        self.eqplot.setAccessibleName("EQ graph")
        # (with no EQ: words in its middle that tell what a double-click there does; the UI audit, 2026-11-08)
        self.eq_empty = QLabel("Double-click here to add a filter and start a manual EQ", self.eqplot)
        self.eq_empty.setAlignment(Qt.AlignCenter)
        self.eq_empty.setWordWrap(True)  # (on a narrow graph: two lines, never cut)
        self.eq_empty.setAttribute(Qt.WA_TransparentForMouseEvents)
        theme.mark(self.eq_empty, role="muted")
        features.gate(self.eq_empty, "manual")
        self.eqplot.installEventFilter(self)  # (the words follow its size: eventFilter, eq_page)
        self.eqplot.setToolTip("Drag handle: frequency & gain · Scroll on handle: Q · Right-click: filter type or "
                               "remove · Double-click graph: add filter")
        help_window.tag(self.eqplot, "#eq-graph")
        # (both graphs' value axes one width: the width of "-188" + 1 px, room for their labels ("-12", "100") in the
        # font pyqtgraph draws them in: left to themselves, each took the width of the first numbers it drew, so a page
        # made ahead, first drawn with its curves, had a narrower one than the EQ graph under it (their edges 4 px
        # apart), and each jumped wider once its curves came, 2026-10-24)
        room = QFontMetrics(QApplication.font()).horizontalAdvance("-188") + 1
        for p in (self.plot, self.eqplot):
            p.getAxis("left").setStyle(autoExpandTextSpace=False, tickTextWidth=room)
        v.addWidget(self.plot)
        v.addWidget(self.eqplot)
        self.graph_note = label("", "muted")
        self.graph_note.hide()  # (shown when it has words: a rig's note, or why there are no curves)
        v.addWidget(self.graph_note)
        self._recolour(draw=False)
        return card

    def notify(self, text, undo=None):
        """What was just done to your files or settings (Use, an average, a move, a preset) in the window's message
        line, with Undo beside it when it can be undone (window_parts.MessageLine: every message in one place; the
        notice card that was here, between the cards, made the page jump as it came and went)."""
        self.status(text, undo=undo)

    def _select_card(self):
        """Target and Measurement, the 2 inputs of the EQ, in one card (the UI audit, 2026-11-08: two cards used
        approximately 90 px more): a row each, their labels in a column at the left, as Make the EQ's. Under a row, its
        information (a note; the Target's adjustments; Other measurements of this model… and History's line)."""
        card = QFrame()
        theme.mark(card, card=True)
        g = QGridLayout(card)
        g.setContentsMargins(4, 4, 4, 4)  # (a card frame's padding and these: a card's inset)
        g.setHorizontalSpacing(12)
        g.setVerticalSpacing(4)
        g.setColumnStretch(1, 1)
        for i, kind in enumerate(("target", "measurement")):
            g.addWidget(label("Target" if kind == "target" else "Measurement", wrap=False), 3 * i, 0)
            g.addWidget(self._file_row(kind), 3 * i, 1)
            under = QWidget()
            u = QVBoxLayout(under)
            u.setContentsMargins(0, 0, 0, 0)
            u.setSpacing(4)
            g.addWidget(under, 3 * i + 1, 1)
            if kind == "target":  # (Rig change, under the Target's rows: its tick box goes into rig_slot, eq_settings;
                # it was Settings › Target, the control audit, 2026-11-27)
                self.rig_label = label("Rig change", wrap=False)
                g.addWidget(self.rig_label, 2, 0)
                self.rig_row = rig = QWidget()
                self.rig_slot = QHBoxLayout(rig)
                self.rig_slot.setContentsMargins(0, 0, 0, 6)
                g.addWidget(rig, 2, 1)
            setattr(self, f"{kind}_under", u)
            if kind == "measurement":  # (its files and rig; no line when empty: the box's placeholder says what to do)
                self.measurement_note = note = label("", "muted")
                note.hide()  # (shown when it has words: eq_page_files.show_inputs)
                u.addWidget(note)
                other = QPushButton("Other measurements of this model…")  # (no tooltip: the text survey)
                other.clicked.connect(self.open_other_measurements)
                u.addWidget(other, 0, Qt.AlignLeft)
                features.gate(other, "other_meas")
                row2 = placed(u, QHBoxLayout())
                self.eqd_before = label("", wrap=False)
                row2.addWidget(self.eqd_before)
                self.eqd_show = QPushButton("Show in History…")  # (it opens History, this IEM's: UI-RULES 11, 16)
                self.eqd_show.clicked.connect(lambda: self.open_history(True))
                row2.addWidget(self.eqd_show)
                row2.addStretch(1)
                self.eqd_before.hide()
                self.eqd_show.hide()
        self.select_box = card
        return card

    def _file_row(self, kind):
        """A row of the Target and Measurement card: the list (a long name ends in "…"), Find… and Add… (the
        Target's Adjust… comes after them: eq_settings). It is target_box or measurement_box."""
        box = QWidget()
        row = QHBoxLayout(box)
        row.setContentsMargins(0, 0, 0, 0)
        combo = NameCombo()
        combo.setMinimumContentsLength(20)
        combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        combo.setAccessibleName("Target" if kind == "target" else "Measurement")
        # (empty, the box says what to do, in gray: the owner, 2026-11-29; the gray line under it went)
        combo.setPlaceholderText("No targets: click Find… or Add…" if kind == "target" else
                                 "No measurements: click Find… or Add…")
        combo.activated.connect(lambda _i, k=kind: self._file_chosen(k))
        help_window.tag(combo, "slot:" + kind)
        row.addWidget(combo, 1)
        find = QPushButton("Find…")
        icons.put(find, "find")
        find.setToolTip("Search local files and online databases")
        find.clicked.connect(lambda _=False, k=kind: self.find(k))
        row.addWidget(find)
        add = QPushButton("Add…")
        icons.put(add, "add")
        add.setToolTip("Add from this PC")
        add.clicked.connect(lambda _=False, k=kind: self.add_files(k))
        row.addWidget(add)
        if kind == "measurement":
            # (room as wide as the Target's Adjust… after Add…, so that the two drop-downs end at one x at every
            # width: the Measurement's went on 105 px further; a code review, 2026-11-10)
            self.measurement_pad = SameWidth()
            row.addWidget(self.measurement_pad)
        setattr(self, f"{kind}_combo", combo)
        setattr(self, f"{kind}_box", box)
        if kind == "target":
            self.target_row = row
        return box

    def _eq_card(self):
        """Make the EQ (the UI audit, 2026-11-08): Your EQ app first, as it is for the 2 ways; then the tabs
        Automatically and Manually (their words lined up with the labels; the card as high with either tab: nothing
        under it moves, but for Manually with Pasted filters, whose Name and Filters boxes are in the card); then only
        that way's steps (Method and Settings to try, or Start from); then the rows that open, Settings and More
        settings (eq_settings: for the 2 ways, above the button that uses them); then the way's main button (Calculate
        with Queue…, or Start with Add filter), so the result card comes directly after it. The gray notes are
        behind an ⓘ after their labels (bubble.InfoMark). Its grids keep one label column (_line_up_ways)."""
        self.eq_box = box = QGroupBox("Make the EQ")
        v = QVBoxLayout(box)
        v.setSpacing(8)

        def grid(parent=None):
            g = QGridLayout(parent) if parent is not None else QGridLayout()
            g.setContentsMargins(0, 0, 0, 0)
            g.setHorizontalSpacing(12)
            g.setVerticalSpacing(8)
            g.setColumnStretch(2, 1)
            self._way_grids.append(g)
            return g

        def name(words, info=None):
            if info is None:
                lab = label(words, wrap=False)
                self._way_labels.append(lab)
                return lab
            w = QWidget()
            h = QHBoxLayout(w)
            h.setContentsMargins(0, 0, 0, 0)
            h.setSpacing(4)
            h.addWidget(label(words, wrap=False))
            h.addWidget(info)
            h.addStretch(1)
            self._way_labels.append(w)
            return w
        self._way_labels, self._way_grids = [], []
        g = placed(v, grid())
        self.app_note = InfoMark("", "Your EQ app", links=self.open_link)
        g.addWidget(name("Your EQ app", self.app_note), 0, 0)
        self.app_combo = SearchCombo()
        # (what to choose, in gray while nothing is: no row of the list, which had it as a choice that did the same as
        # "Not in the list"; the control audit, 2026-11-27, UI-RULES 38. Reset all settings… shows it again)
        self.app_combo.setPlaceholderText("Select your EQ app")
        self.app_combo.addItem("Not in the list, or not sure: no limits, an Equalizer APO file", "other")
        for a in sorted(self.meta.get("eq_apps", []), key=lambda a: a["name"].lower()):
            self.app_combo.addItem(f"{a['name']}  ·  {', '.join(a['platforms'])}", a["key"])
        self.app_combo.setCurrentIndex(-1)
        self.app_combo.sort_items(pinned=1)  # ("Not in the list" on top: it was among the apps)
        self.app_combo.activated.connect(lambda _i: self.choose_app(self.app_combo.currentData()))
        help_window.tag(self.app_combo, "eq_app")
        self.app_combo.setFixedWidth(CHOICE_MOST)  # (one width for the drop-downs: their edges on one line, UI-RULES 26)
        g.addWidget(self.app_combo, 0, 1, 1, 3, Qt.AlignLeft)
        tabs = placed(v, QHBoxLayout())
        tabs.setSpacing(20)
        self.way_btns = {}
        for key, words in (("auto", "Automatically"), ("hand", "Manually")):
            b = QPushButton(words)
            b.setCheckable(True)
            theme.mark(b, nav=True, flush=True)  # (its words start at the labels' left edge: the UI audit)
            b.clicked.connect(lambda _=False, key=key: self.set_way(key))
            help_window.tag(b, "#make-way" if key == "auto" else "#by-hand")  # (F1: the entry named as it reads)
            tabs.addWidget(b)
            features.gate(b, "manual")  # (with Manually hidden there is one way: no tabs)
            self.way_btns[key] = b
        tabs.addStretch(1)
        features.watch(self.features_changed)

        # the way's own steps: a stack, as high as the higher one (the card keeps one height with either tab)
        self.way_stack = QStackedWidget()
        self.auto_w = QWidget()
        g = grid(self.auto_w)
        self.mode_hint = InfoMark("", "Method")
        mode_name = name("Method", self.mode_hint)
        g.addWidget(mode_name, 0, 0)
        self.mode_combo = SearchCombo()
        for k, mode in self.meta["modes"].items():
            self.mode_combo.addItem(mode, k)
        self.mode_combo.sort_items()
        self.mode_combo.activated.connect(lambda _i: self.set_mode(self.mode_combo.currentData()))
        help_window.tag(self.mode_combo, "slot:method")
        self.mode_combo.setFixedWidth(CHOICE_MOST)
        g.addWidget(self.mode_combo, 0, 1, 1, 3, Qt.AlignLeft)
        for w in (mode_name, self.mode_combo):  # (with the Website methods hidden there is one method: no row)
            features.gate(w, "website")
        g.addWidget(name("Settings to try"), 1, 0)
        # what a run tries and how long it takes, in one short line ("36 EQs, 1 to 32 filters · ~20 s");
        # the whole text in its tooltip and in Help (the UI audit, 2026-11-08: 2 lines, 5 numbers, 3 settings)
        self.sa = QWidget()
        sa = QVBoxLayout(self.sa)
        sa.setContentsMargins(0, 0, 0, 0)
        self.estimate = label("", wrap=False)
        theme.mark(self.estimate, role="section")
        sa.addWidget(self.estimate)
        self.sa_what = self.estimate  # (the name tests\eq_screen\test_guide.py reads)
        self.sa.setAccessibleName("Settings to try")
        help_window.tag(self.sa, "sa")
        g.addWidget(self.sa, 1, 1, 1, 3)
        self.way_stack.addWidget(self.auto_w)
        self.hand_w = QWidget()
        g = grid(self.hand_w)
        self.hand_src_note = InfoMark("", "Start from")
        g.addWidget(name("Start from", self.hand_src_note), 0, 0)
        self.hand_source = SearchCombo()
        self.hand_source.setAccessibleName("Start from")
        self.hand_source.setFixedWidth(CHOICE_MOST)  # (as Your EQ app's: UI-RULES 26)
        self.hand_source.currentIndexChanged.connect(lambda _i: self.manual_source_changed())
        self.hand_source.activated.connect(lambda _i: self.source_chosen())
        help_window.tag(self.hand_source, "#by-hand")
        g.addWidget(self.hand_source, 0, 1, 1, 3, Qt.AlignLeft)
        # Pasted filters: the name and the lines in the card (they were in a window of their own, Paste filters, which
        # Listen still has). Shown only on Manually with Pasted filters (show_hand_rows): hidden, a row takes no
        # height, so the card keeps its height on Automatically and with the other items
        name_lab = name("Name")
        g.addWidget(name_lab, 1, 0)
        # (no gray example: a screen reader reads a box's gray text as its description, and the line a screen reader
        # reads is the tooltip, which this box has none of: the owner, 2026-11-24. Empty, the EQ is "Pasted EQ": Help)
        self.hand_paste_name = QLineEdit(self.hand_w)
        self.hand_paste_name.setAccessibleName("Name")
        self.hand_paste_name.setFixedWidth(LONG)
        help_window.tag(self.hand_paste_name, "#hand-paste")
        g.addWidget(self.hand_paste_name, 1, 1, 1, 3, Qt.AlignLeft)
        self.hand_paste_note = InfoMark(PASTE_HINT, "Filters")
        filters_lab = name("Filters", self.hand_paste_note)
        g.addWidget(filters_lab, 2, 0, Qt.AlignTop)
        self.hand_paste = QPlainTextEdit(self.hand_w)
        self.hand_paste.setPlaceholderText("e.g., Filter 1: ON PK Fc 100 Hz Gain 3 dB Q 1")
        self.hand_paste.setAccessibleName("Filters")
        self.hand_paste.setTabChangesFocus(True)  # (Tab goes on to the next control, as in Start from your filters)
        self.hand_paste.setFixedSize(LONG, BLOCK_H)  # (as Best fit's Start from your filters: UI-RULES 26)
        help_window.tag(self.hand_paste, "#hand-paste")
        g.addWidget(self.hand_paste, 2, 1, 1, 3, Qt.AlignLeft)
        self.hand_paste_rows = (name_lab, self.hand_paste_name, filters_lab, self.hand_paste)
        for w in self.hand_paste_rows:
            w.hide()
        g.setRowStretch(3, 1)
        self.way_stack.addWidget(self.hand_w)
        v.addWidget(self.way_stack)

        # Settings and More settings: rows that open, for the 2 ways (eq_settings puts them here in its own steps)
        self.settings_slot = placed(v, QVBoxLayout())
        self.settings_slot.setSpacing(2)

        self.go_stack = QStackedWidget()
        go_auto = QWidget()
        ga = QVBoxLayout(go_auto)
        ga.setContentsMargins(0, 4, 0, 0)
        ga.setSpacing(6)
        run_row = placed(ga, QHBoxLayout())
        run_row.setSpacing(10)
        self.run_btn = QPushButton("Calculate")
        theme.mark(self.run_btn, primary=True)
        icons.put(self.run_btn, "run")
        self.run_btn.setMinimumWidth(120)
        self.run_btn.clicked.connect(lambda: self.run())  # (not self.run: Qt hands it the click's checked=False as retry)
        # (Cancel at the row's end while a run goes on: beside Calculate it pushed Queue… along, and in Calculate's
        # place a double-click on Calculate cancelled the run it started, UI-RULES 13)
        self.cancel_btn = QPushButton("Cancel")
        icons.put(self.cancel_btn, "cancel")
        self.cancel_btn.clicked.connect(lambda: self.svc.call("/api/cancel"))
        self.cancel_btn.hide()
        self.queue_btn = QPushButton("Queue…")
        icons.put(self.queue_btn, "list")  # (every button in the row with its symbol, UI-RULES 9)
        self.queue_btn.setToolTip("Generate EQs for many measurements or targets, one after another")
        self.queue_btn.clicked.connect(self.open_queue)
        help_window.tag(self.queue_btn, "#queue")
        run_row.addWidget(self.run_btn)
        run_row.addWidget(self.queue_btn)
        features.gate(self.queue_btn, "queue")
        run_row.addWidget(self.cancel_btn)
        run_row.addStretch(1)
        ga.addStretch(1)
        self.go_stack.addWidget(go_auto)
        go_hand = QWidget()
        gh = QHBoxLayout(go_hand)
        gh.setContentsMargins(0, 4, 0, 0)
        gh.setSpacing(10)
        self.hand_start = QPushButton("Start")
        theme.mark(self.hand_start, primary=True)  # (Manually's main action, as Calculate is Automatically's)
        icons.put(self.hand_start, "edit")
        self.hand_start.setMinimumWidth(120)
        self.hand_start.clicked.connect(self.start_from_source)
        help_window.tag(self.hand_start, "#hand-start")
        gh.addWidget(self.hand_start, 0, Qt.AlignTop)
        # (An empty EQ: a manual EQ with its first filter from here, without going down to the result card or up to
        # the EQ graph; shown only with An empty EQ: show_hand_rows)
        self.hand_add = QPushButton("Add filter", go_hand)
        icons.put(self.hand_add, "add")
        self.hand_add.clicked.connect(self.add_filter_here)
        help_window.tag(self.hand_add, "#hand-add")
        gh.addWidget(self.hand_add, 0, Qt.AlignTop)
        # (Cancel of a calculation that goes on while Manually shows: begun on Automatically, then a manual EQ begun,
        # as Profiles' Edit in Make an EQ does. At the row's end, as Calculate's own, UI-RULES 13)
        self.hand_cancel = QPushButton("Cancel", go_hand)
        icons.put(self.hand_cancel, "cancel")
        self.hand_cancel.clicked.connect(lambda: self.svc.call("/api/cancel"))
        self.hand_cancel.hide()
        gh.addWidget(self.hand_cancel, 0, Qt.AlignTop)
        gh.addStretch(1)
        self.go_stack.addWidget(go_hand)
        v.addWidget(self.go_stack)
        # (the calculation's progress under either way's buttons: under Calculate alone, it went out of sight when a
        # manual EQ was begun meanwhile, and the calculation looked cancelled: the user, 2026-12-02. Hidden, they
        # take no room)
        self.progress = QProgressBar()  # (Windows 11's thin line: its height is the theme's)
        self.progress.setTextVisible(False)
        self.progress.hide()
        v.addWidget(self.progress)
        self.progress_text = label("", "muted")
        self.progress_text.hide()  # (shown with words only: an empty band under Calculate before any run, say_progress)
        v.addWidget(self.progress_text)
        self.show_settings()
        self.fill_manual_sources()
        self.set_way((self.sw.s.get("make_way") if self.sw is not None else None) or "auto", remember=False)
        self._line_up_ways()
        return box

    def _line_up_ways(self):
        """Your EQ app's grid and each way's (3 grids): one label column, as wide as the widest of their labels (Your
        EQ app, Method, Settings to try, Start from), so that their boxes start at one x."""
        for lab in self._way_labels:
            lab.ensurePolished()  # (in the theme's text size)
        width = max(lab.sizeHint().width() for lab in self._way_labels)
        for g in self._way_grids:
            g.setColumnMinimumWidth(0, width)

    def _result_card(self):
        self.result_box = box = QGroupBox("Your result")
        v = QVBoxLayout(box)
        self.res_title = label("")
        theme.mark(self.res_title, eqname=True)  # (a title in a card: 14 px bold)
        head = placed(v, QHBoxLayout())
        head.addWidget(self.res_title, 1)
        # (a manual EQ's Close, on the card's title line, as a card closed from its top: under the Remove of EQs that
        # you made, at the same edge, the two read as one, UI-RULES 14)
        self.hand_close = QPushButton("Close")
        icons.put(self.hand_close, "close")
        self.hand_close.setToolTip("Return to previous EQ (edits stay in the list)")
        help_window.tag(self.hand_close, "#hand-close")  # (a screen reader's name too: "Close (a manual EQ)")
        self.hand_close.clicked.connect(self.close_manual)
        self.hand_close.hide()
        head.addWidget(self.hand_close, 0, Qt.AlignTop)
        self.res_sub = label("", "muted")
        v.addWidget(self.res_sub)
        # (the error first, as a large number, the error without EQ under it, then the other numbers as tags; no
        # Filters tag: the number of filters is in the line above and in Number of filters. The UI audit, 2026-11-08)
        chips = placed(v, QHBoxLayout())
        chips.setSpacing(8)
        err = QWidget()
        ev = QVBoxLayout(err)
        ev.setContentsMargins(0, 0, 12, 0)
        ev.setSpacing(0)
        big = label("", wrap=False)
        theme.mark(big, errbig=True)
        ev.addWidget(big)
        self.err_noeq = label("", "muted", wrap=False)
        ev.addWidget(self.err_noeq)
        chips.addWidget(err)
        self.chips = {"error": big}
        self.chips.update({k: label("", "chip", wrap=False) for k in ("preamp", "boost", "maxq")})
        for k, c in self.chips.items():
            if k != "error":
                chips.addWidget(c, 0, Qt.AlignVCenter)
            help_window.tag(c, {"error": "res.error", "preamp": "res.preamp", "boost": "res.boost",
                                "maxq": "res.maxq"}[k])  # (F1 on a number: its entry in Help)
        chips.addStretch(1)
        self.pick_lab = label("", "muted")  # (the audible pick: the target reached inaudibly, or as close as it gets)
        self.pick_lab.hide()
        v.addWidget(self.pick_lab)
        self.site_row = QWidget()  # (the website methods: what to type into squiglink's AutoEQ panel)
        sr = QHBoxLayout(self.site_row)
        sr.setContentsMargins(0, 0, 0, 0)
        self.site_text = label("")
        self.site_text.setTextFormat(Qt.RichText)
        sr.addWidget(self.site_text, 1)
        self.site_use = QPushButton("Use these settings")
        self.site_use.setToolTip("Switch to Website AutoEQ (one set)")
        self.site_use.clicked.connect(self.use_these_settings)
        sr.addWidget(self.site_use)
        self.site_row.hide()
        v.addWidget(self.site_row)
        self.runs_row = QWidget()
        rr = QHBoxLayout(self.runs_row)
        rr.setContentsMargins(0, 0, 0, 0)
        self.runs_lab = label("EQs that you made", wrap=False)
        rr.addWidget(self.runs_lab)
        self.runs_combo = NameCombo()  # (as wide as its room, a long run's line ending in "…": it made the page wider)
        self.runs_combo.setMinimumContentsLength(20)
        self.runs_combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.runs_combo.setAccessibleName("EQs that you made")
        self.runs_combo.setToolTip("EQs from this session and History")
        self.runs_combo.activated.connect(lambda _i: self.choose_run(self.runs_combo.currentData()))
        rr.addWidget(self.runs_combo, 1)
        drop = QPushButton("Remove")
        icons.put(drop, "remove")
        drop.setToolTip("Saved EQs stay in History")
        drop.clicked.connect(self.remove_run)
        rr.addWidget(drop)
        self.runs_row.hide()
        v.addWidget(self.runs_row)
        pick = placed(v, QHBoxLayout())
        self.count_lab = label("Number of filters", wrap=False)  # (hidden with its list for an EQ made by hand)
        pick.addWidget(self.count_lab)
        self.count_combo = SearchCombo()
        help_window.tag(self.count_combo, "fcounts")
        self.count_combo.activated.connect(lambda _i: self.show_result(self.count_combo.currentData()))
        # (one width, as wide as its longest line can be: All results… and Compare… directly after it, UI-RULES 33.
        # As wide as the lines of each result, it changed width from one result to the next and moved them; a code
        # review, 2026-11-10)
        self.count_combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.count_combo.setFixedWidth(min(CHOICE_MOST, combo_width(self.count_combo, COUNT_LONGEST)))
        pick.addWidget(self.count_combo)
        self.all_btn = QPushButton("All results…")
        self.all_btn.setToolTip("Compare all results by filter count and max Q")
        self.all_btn.clicked.connect(self.open_all_results)
        pick.addWidget(self.all_btn)
        features.gate(self.all_btn, "all_results")
        self.cmp_btn = QPushButton("Compare…")
        self.cmp_btn.setToolTip("Compare two EQs on one graph")
        self.cmp_btn.clicked.connect(self.open_compare)
        help_window.tag(self.cmp_btn, "#compare-results")
        pick.addWidget(self.cmp_btn)
        features.gate(self.cmp_btn, "compare")
        pick.addStretch(1)
        # (the filters' tools, the card's widest row: on one line from 931 px; in a narrower window the tick box and
        # Calculate from these filters on a second line, the tick box at its left end and the button at the card's right
        # end still; in a plain row they made the page scroll sideways)
        tools = placed(v, WrapRow())
        self.view_btns = {}
        for key, name in (("table", "Table"), ("sliders", "Sliders")):
            b = QPushButton(name)
            b.setCheckable(True)
            theme.mark(b, nav=True, flush=True)  # (its words at the card's left edge, as every tab's: the UI audit)
            b.clicked.connect(lambda _=False, k=key: self.set_view(k))
            tools.addWidget(b)
            features.gate(b, "sliders")  # (with Sliders hidden the table is the one view: no tabs)
            tools.space(8)
            self.view_btns[key] = b
        tools.space(12)
        # (Add filter and Undo all have no tooltip: their names tell what they do; the text survey, 2026-11-24)
        for text, symbol, fn, tip in (("Add filter", "add", self.add_filter, ""),
                                      ("Sort", "sort", self.sort_filters, "Sort filters by frequency"),
                                      ("Undo all", "undo", self.undo_all, "")):
            b = QPushButton(text)
            icons.put(b, symbol)
            if tip:
                b.setToolTip(tip)
            b.clicked.connect(fn)
            tools.addWidget(b)
            if text == "Add filter":
                add_btn = b
            if text == "Undo all":
                self.revert_btn = b
        tools.space(12)
        tools.group()  # (the tick box and the button after it: together on the second line, not the button alone)
        # (the graph floating over the page while it's out of sight: on to start with, kept: eq_page_live)
        self.live_check = QCheckBox("Show the graph while you edit")
        self.live_check.setChecked(self.live_graph_on())
        self.live_check.toggled.connect(self.set_live_graph_on)
        help_window.tag(self.live_check, "#live-graph")  # (its tooltip is the line of its Help entry: no words here)
        tools.addWidget(self.live_check)
        tools.to_the_end()
        self.retry_btn = QPushButton("Calculate from these filters")
        icons.put(self.retry_btn, "refresh")  # (every button in the row with its symbol, UI-RULES 9)
        help_window.tag(self.retry_btn, "f_retry")
        self.retry_btn.setToolTip("Recalculate Best fit starting from these filters")
        retry_menu = QMenu(self.retry_btn)
        retry_menu.addAction("Adjust them", lambda: self.run(retry=self.retry_from_card(False)))
        retry_menu.addAction("Keep them and add filters", lambda: self.run(retry=self.retry_from_card(True)))
        self.retry_btn.setMenu(retry_menu)
        tools.addWidget(self.retry_btn)
        features.gate(self.retry_btn, "retry")
        from ui.filter_editor import FilterEditor
        self.editor = FilterEditor(self.meta.get("limits", {}), lambda t, undo=None: self.status(t, 6000, undo))
        self.editor.empty_focus = add_btn  # (the last filter's ✕ pressed: the focus on Add filter, in sight above it)
        self.editor.changed.connect(self.live_update)
        self.editor.changed.connect(self.place_live_graph)  # (after the page has drawn the change: its curves current)
        self.watch_for_live_graph()
        v.addWidget(self.editor)
        self.EDIT, self.ORIG = [], []
        name_row = placed(v, QHBoxLayout())
        self.name_lab = label("File name", wrap=False)
        name_row.addWidget(self.name_lab)
        self.name_edit = QLineEdit()
        help_window.tag(self.name_edit, "x_name")
        self.name_edit.setPlaceholderText("Auto-generated name")
        self.name_edit.textEdited.connect(lambda _t: self.name_edit.setProperty("auto", False))  # (yours from now)
        name_row.addWidget(self.name_edit, 1)
        # (the card's labelled rows in one column, as a form's: each box started at its own label's end, UI-RULES 26)
        labs = (self.runs_lab, self.count_lab, self.name_lab)
        for lab in labs:
            lab.ensurePolished()  # (the theme's text size: its width in it)
        wide = max(lab.sizeHint().width() for lab in labs)
        for lab in labs:
            lab.setMinimumWidth(wide)
        self.formats_line = label("", "muted")
        v.addWidget(self.formats_line)
        btns = placed(v, QHBoxLayout())
        self.save_btn = save = QPushButton("Save filters")
        theme.mark(save, primary=True)
        icons.put(save, "save")
        save.clicked.connect(self.save_filters)
        self.use_btn = QPushButton("Use on device")
        icons.put(self.use_btn, "devices")  # (the Devices screen's own symbol)
        self.use_menu = QMenu(self.use_btn)
        self.use_menu.aboutToShow.connect(self._fill_use_menu)
        self.use_btn.setMenu(self.use_menu)
        help_window.tag(self.use_btn, "#use-device")  # (F1: its 3 functions; its line is empty: no tooltip)
        self.report_btn = report = QPushButton("Report")
        icons.put(report, "report")  # (every button in the row with its symbol, UI-RULES 9)
        report.setToolTip("Open the graph and filters in your browser")
        report.clicked.connect(lambda: self.report(open_it=True))
        folder = QPushButton("Open the Saved EQs folder")
        icons.put(folder, "folder")  # (Windows' folder symbol, as every button that opens a folder has)
        folder.clicked.connect(lambda: self.svc.call("/api/open", {"what": "output"}))
        keep = QPushButton("Keep to compare")
        icons.put(keep, "pin")
        keep.setToolTip("Add it to EQs to compare (graph and Listen)")
        keep.clicked.connect(lambda: self.listen.add_selected())
        copy = QPushButton("Copy")
        icons.put(copy, "copy")
        copy.setToolTip("Copy as Equalizer APO text (kept in History)")
        copy.clicked.connect(lambda: self.copy_filters(self.enabled_filters(), self.stats()["preamp_raw"]))
        # (two rows by function, the user's answer, 2026-11-08: they were 6 buttons in one row for different jobs. Row
        # 1, under File name: the files (Save filters, the accent; Copy; Open the Saved EQs folder). Row 2: this EQ on a
        # device, in Listen, in a report)
        for b in (save, copy, folder):
            btns.addWidget(b)
        btns.addStretch(1)
        v.addSpacing(6)
        use_row = placed(v, QHBoxLayout())
        for b in (self.use_btn, keep, report):
            use_row.addWidget(b)
        features.gate(keep, "compare")
        features.gate(report, "report")
        use_row.addStretch(1)
        box.hide()
        return box
