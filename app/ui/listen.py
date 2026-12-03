"""Listen: hear the EQ through your own IEM or headphone (AutoEQ Local's Listen card and its EQs to compare, natively).

- Play / Stop; the sound (music, pink or white noise, a sweep, a tone, your own file); volume; Same level
- the versions: EQ off, the selected EQ (as edited) and this IEM's EQs to compare; click one or press 1-9; Hide the
  names hides which is which until Show the names; Ears: Same in both ears, or Different in each ear
  (Interchange)
- the ABX test (2026-10-26, ui/abx.py): A and B from the versions and how many trials; each trial X is one of them
  at random, heard with Listen to A, B and X, answered with X is A or X is B; at the end the score and how often
  guessing alone does as well (kept for the session). Same level and both ears the same while it runs, the
  version buttons hidden and keys 1-9 off (either would give X away); Listen's own choices put back after
- the tone's frequency slider (and its range); the sweep's and the tone's frequency shown on the graph
- your EQs to compare (eq.service /api/listen: one list per IEM, kept between sessions, 12 at most): The selected
  EQ, From an EQ file…, Paste filters… (each with Windows 11's add symbol); each renamed in place, on the graph or
  not, ✕ removed
- the device's own EQ (Devices) plays on top of what you hear here: said, with a button to switch it off

The look is Windows 11's (2026-10-23): Windows' symbols beside Play / Stop, Undo, Select a file…, Interchange and the
three that add an EQ to compare (its add symbol, as every other Add has, where they began with a typed "+"); each
version marked on its left in its curve's colour on the graph, and the same colour beside each EQ to compare (the
property listen_mark, matched in ui\\theme_sheet.py's listen part, so light, dark and Windows' accent change them
live); the versions in as many rows as the card needs; your EQs to compare in columns, each ✕ quiet (no fill until
pointed at) and each name box named for a screen reader; the device's own EQ said in Windows 11's warning card
(window_parts.warning_card: its symbol, the words, Disable it at the right), as the banner.

The sound itself is ui/audio.py (sounddevice); nothing plays until Play.
"""
import math
import os

from PySide6.QtCore import QPoint, QRect, QSignalBlocker, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QFileDialog, QGridLayout, QGroupBox,
                               QHBoxLayout, QLabel, QLayout, QLineEdit, QMessageBox, QPushButton, QRadioButton,
                               QSlider, QVBoxLayout, QWidget)

import textfile
from ui import bubble, features, help_window, icons, own_items, placed, tasks, theme, window_parts
from ui.eq_page_parts import count_words, tab_order
from ui.search_combo import SearchCombo

SOUNDS = [("music", "Music (short loop)"), ("pink", "Pink noise"), ("white", "White noise"),
          ("sweep", "Sweep 20 Hz-20 kHz"),
          ("tone", "Tone (select a frequency)"), ("file", "Your audio file…")]
COLOURS = ["c3", "c5", "c4", "c2"]  # (the EQs to compare on the graph, in turn)
ABX_TIP = ("Each trial randomly assigns X to A or B. Listen and pick whether X is A or B. Shows your score and the odds "
           "of guessing that well.")


class _PlayButton(QPushButton):
    """Play / Stop, the card's main action (the accent), with Windows 11's symbol beside its word: ▶ beside Play, ■
    beside Stop, whoever sets the word (the Guide's demo shows Stop on it too). A ▶ or ■ written before the word, as
    the words were before the symbols, is left out: the symbol shows it."""
    SYMBOLS = {"Play": "play", "Stop": "stop"}

    def __init__(self):
        super().__init__()
        self.symbol = None  # (the symbol's name shown, ui\\icons.py's GLYPHS)
        theme.mark(self, primary=True)
        self.setText("Play")
        self.ensurePolished()  # (the stylesheet's type size, for the width below)
        words = max(self.fontMetrics().horizontalAdvance(w) for w in ("Play", "Stop", "In progress…"))
        self.setMinimumWidth(words + 22 + 2 * 11 + 12)  # (the same width whatever it says: the symbol, the padding)

    def setText(self, text):
        word = text.lstrip("▶■ ")
        super().setText(word)
        symbol = self.SYMBOLS.get(word, self.symbol or "play")  # ("In progress…" keeps Play's)
        if symbol != self.symbol:
            self.symbol = symbol
            icons.put(self, symbol)


class _NameBox(QLineEdit):
    """The name box of an EQ to compare. left: each time it loses the keyboard (not to a list or menu that opens
    over it). Qt's own editingFinished comes at a loss of the keyboard only after an edit since it came last, and it
    comes when another program takes the keyboard. Back from that program, Tab or a click with no new letter told
    nothing, and the box kept text that the name did not have (2026-11-22)."""
    left = Signal()

    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        if e.reason() != Qt.PopupFocusReason:
            self.left.emit()


class _Rows(QLayout):
    """Buttons side by side at their own widths, onto a new row when the next one doesn't fit: Listen's versions (up
    to 14, their names as long as you made them; in one row they made the card, and so all of Make an EQ, wider than
    the window)."""

    def __init__(self, parent, gap=6):
        super().__init__(parent)
        self.setContentsMargins(0, 0, 0, 0)
        self._items, self._gap = own_items(self), gap

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, i):
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i):
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return self._place(QRect(0, 0, width, 0), False)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._place(rect, True)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        return size

    def _place(self, rect, move):
        """Each one in its place (move), in rows from the left: the height they take."""
        x, y, row = rect.x(), rect.y(), 0
        for item in self._items:
            if item.isEmpty():  # (one hidden)
                continue
            hint = item.sizeHint()
            if x > rect.x() and x + hint.width() > rect.x() + rect.width():
                x, y, row = rect.x(), y + row + self._gap, 0
            if move:
                item.setGeometry(QRect(QPoint(x, y), hint))
            x += hint.width() + self._gap
            row = max(row, hint.height())
        return y + row - rect.y()


class _Ears(QWidget):
    """Ears: two round buttons, "Same in both ears" (the default, first) and "Different in each ear" (the control
    audit, 2026-11-27, 4-9: a drop-down hid the other of two choices; its A to Z put the default second). changed: a click on one. currentData() is "both" or "split"; set_data() changes it, telling nothing."""
    changed = Signal()

    def __init__(self, on="both"):
        super().__init__()
        self.setAccessibleName("Ears")
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(12)  # (as the row it is in: _Rows' gap)
        self.both = QRadioButton("Same in both ears")
        self.split = QRadioButton("Different in each ear")
        for b in (self.both, self.split):  # (one of the two on: round buttons of one parent are exclusive)
            row.addWidget(b)
            b.toggled.connect(lambda checked: checked and self.changed.emit())
        self.set_data(on)

    def currentData(self):
        return "split" if self.split.isChecked() else "both"

    def set_data(self, key):
        with QSignalBlocker(self.both), QSignalBlocker(self.split):
            (self.split if key == "split" else self.both).setChecked(True)


class Listen(QGroupBox):
    def __init__(self, page):
        super().__init__("Listen")
        self.page = page
        self.engine = None
        self.playing, self.blind_order, self.revealed = False, None, False
        self.file_data, self.file_name = None, ""
        self.pins, self.pins_for = [], None  # this IEM's EQs to compare, and which IEM they're for
        self._rows_of = None  # the list that the rows of the EQs to compare show (render_pins)
        st = page.sw.s.get("listen") or {}
        v = QVBoxLayout(self)
        # (one gray line under the title: the IEM, and with one version only how to get a second, render_versions;
        # the keys 1-9 are in the version buttons' tooltips. The UI audit, 2026-11-08: a second line under the ears'
        # row read as the ABX test's. The text survey, 2026-11-24: "Start with a low volume." is in Help only, at
        # Volume)
        self.note = QLabel()
        self.note.setWordWrap(True)
        theme.mark(self.note, role="muted")
        v.addWidget(self.note)
        # the device's own EQ playing too: said first, as it changes what Play sounds like (Windows 11's warning bar,
        # at the top of what it's about, as Devices' are: UI-RULES 23)
        self.apo_off = QPushButton("Disable it")
        icons.put(self.apo_off, "power")  # (with its symbol, as the warning bars' actions in Devices and the banner)
        self.apo_off.clicked.connect(self.device_eq_off)
        self.apo_box, self.apo_text = window_parts.warning_card("", self.apo_off)
        v.addWidget(self.apo_box)
        row = placed(v, QHBoxLayout())
        self.play_btn = _PlayButton()
        self.play_btn.clicked.connect(self.toggle_play)
        row.addWidget(self.play_btn)
        self.src = SearchCombo()
        for k, name in SOUNDS:
            self.src.addItem(name, k)
        self.src.sort_items()
        self.src.setCurrentIndex(max(0, self.src.findData(st.get("src", "music") if st.get("src") != "file" else "music")))
        self.src.activated.connect(lambda _i: self.source_changed())
        row.addWidget(self.src)
        features.gate(self.src, "sounds")
        row.addWidget(QLabel("Volume"))
        self.vol = QSlider(Qt.Horizontal)
        self.vol.setAccessibleName("Volume")
        self.vol.setRange(-60, 0)
        self.vol.setValue(int(st.get("vol", -24)))
        self.vol.setFixedWidth(150)
        self.vol.valueChanged.connect(self.volume_changed)
        row.addWidget(self.vol)
        self.vol_lab = QLabel()
        row.addWidget(self.vol_lab)
        self.lm = QCheckBox("Same level")
        self.lm.setToolTip("Matches loudness across versions")
        self.lm.setChecked(st.get("lm", True))
        self.lm.toggled.connect(self.same_level_changed)
        for w, key in ((self.src, "#snd-src"), (self.vol, "#snd-vol"), (self.lm, "#snd-lm")):
            help_window.tag(w, key)
        row.addStretch(1)
        # the tone and the file
        self.tone_row = QWidget()
        tr = QHBoxLayout(self.tone_row)
        tr.setContentsMargins(0, 0, 0, 0)
        tr.addWidget(QLabel("Tone"))
        self.tone = QSlider(Qt.Horizontal)
        self.tone.setAccessibleName("Tone frequency")
        self.tone.setRange(0, 10000)
        self.tone.setValue(int(st.get("tone", 0.5) * 10000))
        self.tone.valueChanged.connect(self.tone_changed)
        tr.addWidget(self.tone, 1)
        self.tone_lab = QLabel()
        self.tone_lab.setMinimumWidth(80)
        tr.addWidget(self.tone_lab)
        tr.addWidget(QLabel("from"))
        # (the range as you left it: kept with the slider's place, which is a fraction of it)
        saved = [st.get(k) for k in ("tone_from", "tone_to")]
        saved = [min(max(int(v), 20), 20000) if isinstance(v, (int, float)) and math.isfinite(v) else d
                 for v, d in zip(saved, (20, 20000))]
        self.tone_vals = {"tone.from": saved[0], "tone.to": saved[1]}  # (the values in use: the boxes' last valid)
        self.tone_from = QLineEdit(str(saved[0]))
        self.tone_to = QLineEdit(str(saved[1]))
        # (as the app's other number boxes: red with the reason in its tooltip while it's wrong, and a value past a
        # limit moved to it on leaving, said; the control audit, 2026-11-27, 4-4: "abc" went back and 5 became 20
        # with no word)
        for b, key in ((self.tone_from, "tone.from"), (self.tone_to, "tone.to")):
            b.setFixedWidth(70)
            b.textEdited.connect(lambda _t, b=b, key=key: self.tone_typed(b, key))
            b.editingFinished.connect(lambda b=b, key=key: self.tone_left(b, key))
        tr.addWidget(self.tone_from)
        tr.addWidget(QLabel("to"))
        tr.addWidget(self.tone_to)
        tr.addWidget(QLabel("Hz"))
        for w in (self.tone_from, self.tone_to):
            help_window.tag(w, "#tone-from")
        v.addWidget(self.tone_row)
        self.file_row = QWidget()
        fr = QHBoxLayout(self.file_row)
        fr.setContentsMargins(0, 0, 0, 0)
        pick = QPushButton("Select a file…")
        icons.put(pick, "open")
        pick.clicked.connect(self.select_file)
        fr.addWidget(pick)
        self.file_lab = QLabel("MP3, FLAC, WAV, OGG…")
        theme.mark(self.file_lab, role="muted")
        fr.addWidget(self.file_lab, 1)
        v.addWidget(self.file_row)
        # the versions: right under Play, the most used control after it (keys 1-9); in each ear: Left and Right
        self.ab_box = QWidget()
        self.ab = _Rows(self.ab_box)
        self.version_group = QButtonGroup(self)  # (one of them chosen; the same group however often they're redrawn)
        v.addWidget(self.ab_box)
        self.split_row = QWidget()
        sr = QHBoxLayout(self.split_row)
        sr.setContentsMargins(0, 0, 0, 0)
        sr.addWidget(QLabel("Left"))
        self.left = SearchCombo()
        self.left.activated.connect(lambda _i: self.sides_changed())
        sr.addWidget(self.left, 1)
        sr.addWidget(QLabel("Right"))
        self.right = SearchCombo()
        self.right.activated.connect(lambda _i: self.sides_changed())
        sr.addWidget(self.right, 1)
        swap = QPushButton("Interchange")
        icons.put(swap, "swap")
        swap.clicked.connect(self.interchange_sides)
        sr.addWidget(swap)
        v.addWidget(self.split_row)
        # how they're heard: the same version in each ear or a different one, Hide the names (under the versions they
        # change)
        # (in a row that goes on to a second line when the card is narrow: the round buttons' words are long)
        self.compare_row = QWidget()
        ears = _Rows(self.compare_row, gap=12)
        self.ears = _Ears("split" if st.get("ears") == "split" else "both")
        self.ears.changed.connect(self.ears_changed)
        ears.addWidget(self.ears)
        features.gate(self.ears, "two_ears")
        # (Same level here, with the ears and Hide the names: the 3 settings of how you compare, in one row, which an
        # ABX test disables as one; the Play row stays enabled. The UI audit, 2026-11-08)
        ears.addWidget(self.lm)
        self.blind = QCheckBox("Hide the names")
        self.blind.setToolTip("Shuffles and hides names as A, B, C…")
        self.blind.toggled.connect(self.hide_names_changed)
        ears.addWidget(self.blind)
        features.gate(self.blind, "hide_names")
        self.reveal_btn = QPushButton("Show the names")
        self.reveal_btn.clicked.connect(self.show_names)
        ears.addWidget(self.reveal_btn)
        v.addWidget(self.compare_row)
        # (Ears' round buttons reach its entry through it: a tag of their own named them "Ears" for a screen reader)
        for w, key in ((self.ears, "#snd-ears"), (self.blind, "#snd-blind"), (self.left, "#snd-left"),
                       (self.right, "#snd-right")):
            help_window.tag(w, key)
        self._abx_controls(v)
        # your EQs to compare
        head = QLabel("Your EQs to compare")
        theme.mark(head, role="section")
        v.addWidget(head)
        self.pins_box = QWidget()
        self.pins_lay = QVBoxLayout(self.pins_box)  # (holds their table, drawn again with each change: render_pins)
        self.pins_lay.setContentsMargins(0, 0, 0, 0)
        v.addWidget(self.pins_box)
        help_window.tag(head, "snd_list")
        add = placed(v, QHBoxLayout())
        # (the add symbol, as every other Add; each one's screen-reader name starts with "Add": the symbol is read as
        # nothing)
        # (an EQ's sources in the order of Manually's Start from: UI-RULES 16)
        self.add_btns = {}
        for text, name, fn in (("The selected EQ", "Add the selected EQ", self.add_selected),
                               ("From an EQ file…", "Add from an EQ file…", self.add_file),
                               ("Paste filters…", "Add filters that you paste…", self.add_paste)):
            b = QPushButton(text)
            icons.put(b, "add")
            b.setAccessibleName(name)
            b.clicked.connect(fn)
            add.addWidget(b)
            self.add_btns[text] = b
            if text == "The selected EQ":
                self.add_sel_btn = b
        add.addStretch(1)
        self.active, self.picked = "sel", False
        self.left_key, self.right_key, self.sides_picked = "off", "sel", False
        self.marker_timer = QTimer(self, interval=100, timeout=self.page.draw_marker)
        # (a new name that a mouse press told: on the card when the button is up, _rename)
        self._names_timer = QTimer(self, interval=20, timeout=self._show_new_names)
        self.source_changed(save=False)
        self.volume_changed()
        self.tone_lab.setText(self._tone_text(self.tone_hz()))
        self.refresh()

    # ---------------------------------------------------------------- the ABX test (ui\abx.py)
    def _abx_controls(self, v):
        """The ABX test's row (A, B, how many trials, Start ABX) and its panel while it runs (the trial, Listen to A, B
        and X, X is A, X is B, Stop), then its result."""
        from ui import abx as abx_mod
        self.abx, self.abx_results, self._abx_was = None, [], None
        self._abx_labels, self._abx_heard = {}, {}  # (a test's versions' names and filters as it began)
        self.abx_head = QLabel("ABX test")  # (a section title, as Your EQs to compare: the UI audit, 2026-11-08)
        theme.mark(self.abx_head, role="section")
        v.addWidget(self.abx_head)
        features.gate(self.abx_head, "abx")
        self.abx_row = QWidget()
        ar = QHBoxLayout(self.abx_row)
        ar.setContentsMargins(0, 0, 0, 0)
        ar.addWidget(QLabel("A"))  # (words, no label's colon: UI-RULES 15)
        self.abx_a = SearchCombo()
        self.abx_a.setAccessibleName("ABX test, version A")
        ar.addWidget(self.abx_a, 1)
        ar.addWidget(QLabel("and B"))
        self.abx_b = SearchCombo()
        self.abx_b.setAccessibleName("ABX test, version B")
        ar.addWidget(self.abx_b, 1)
        self.abx_n = SearchCombo()
        for n in abx_mod.TRIALS:
            self.abx_n.addItem(f"{n} trials", n)
        self.abx_n.setCurrentIndex(self.abx_n.findData(16))
        self.abx_n.setAccessibleName("ABX test: number of trials")
        ar.addWidget(self.abx_n)
        self.abx_start = QPushButton("Start ABX")
        icons.put(self.abx_start, "run")
        self.abx_start.setToolTip(ABX_TIP)
        self.abx_start.clicked.connect(self.abx_begin)
        ar.addWidget(self.abx_start)
        # (F1 on its buttons opens ABX test's entry through the row they're in: tagged themselves, a screen reader
        # would name every one of them "ABX test" instead of by its words)
        for w in (self.abx_row, self.abx_a, self.abx_b, self.abx_n):
            help_window.tag(w, "#snd-abx")
        v.addWidget(self.abx_row)
        features.gate(self.abx_row, "abx")
        self.abx_box = QWidget()
        ab = QVBoxLayout(self.abx_box)
        ab.setContentsMargins(0, 0, 0, 0)
        # (during a test: a bold line with the trial, A and B; the Listen to buttons; then "Which version is X?" with
        # X is A, X is B and Stop the test. The instructions are in Start ABX's tooltip and in Help: the UI audit)
        self.abx_text = QLabel()
        self.abx_text.setWordWrap(True)
        theme.mark(self.abx_text, role="section")
        ab.addWidget(self.abx_text)
        row = placed(ab, QHBoxLayout())
        self.abx_group = QButtonGroup(self)
        self.abx_hear = {}
        for which in ("A", "B", "X"):
            b = QPushButton(f"Listen to {which}")
            b.setCheckable(True)
            b.clicked.connect(lambda _=False, w=which: self.abx_listen(w))
            self.abx_group.addButton(b)
            self.abx_hear[which] = b
            row.addWidget(b)
        row.addStretch(1)
        row = placed(ab, QHBoxLayout())
        row.addWidget(QLabel("Which version is X?"))
        self.abx_says = {}
        for which in ("A", "B"):
            b = QPushButton(f"X is {which}")  # (not filled: only the version heard is lit, as Listen's own buttons)
            b.clicked.connect(lambda _=False, w=which: self.abx_answer(w))
            self.abx_says[which] = b
            row.addWidget(b)
        row.addStretch(1)
        stop = QPushButton("Stop the test")  # (no symbol: none of its row's buttons has one, UI-RULES 9)
        stop.clicked.connect(lambda: self.abx_end(finished=False))
        row.addWidget(stop)
        help_window.tag(self.abx_box, "#snd-abx")  # (its buttons: through it, as the row's)
        self.abx_box.hide()
        v.addWidget(self.abx_box)
        self.abx_said = QLabel()
        self.abx_said.setWordWrap(True)
        self.abx_said.hide()
        v.addWidget(self.abx_said)

    def _abx_fill(self):
        """A and B's lists: the versions (EQ off, the selected EQ, your EQs to compare), what was chosen kept."""
        vs = self.versions()
        for box, want in ((self.abx_a, "off"), (self.abx_b, "sel" if any(k == "sel" for k, *_ in vs) else None)):
            now = box.currentData()
            box.blockSignals(True)
            box.clear()
            for k, label, *_ in vs:
                box.addItem(label, k)
            box.sort_items(pinned=sum(k in ("off", "sel") for k, *_ in vs))  # (EQ off, the selected EQ on top: 22)
            pick = now if box.findData(now) >= 0 else want
            if box is self.abx_b and (pick is None or pick == self.abx_a.currentData()):
                pick = next((k for k, *_ in vs if k != self.abx_a.currentData()), pick)
            box.setCurrentIndex(max(0, box.findData(pick)))
            box.blockSignals(False)
        # (on with one version too: pressed, a box says what it needs, as every "do this first" (UI-RULES 25); it was
        # off, its reason only in a tooltip, out of the keyboard's reach)
        self.abx_start.setEnabled(self.abx is None)
        self.abx_start.setToolTip(ABX_TIP)

    def abx_begin(self):
        """An ABX test of A and B: level-matched and both ears the same version while it runs (put back after), the
        version buttons hidden (one lit would give X away), X heard first."""
        from ui import abx as abx_mod
        if len(self.versions()) < 2:
            bubble.tell(None, "ABX testing requires two versions. Calculate an EQ, create a manual EQ, or add an EQ to "
                        "compare.", near=self)
            return
        a, b = self.abx_a.currentData(), self.abx_b.currentData()
        if a is None or b is None or a == b:
            bubble.tell(None, "Select two different versions for A and B", near=self)
            return
        self.abx = abx_mod.Abx(a, b, self.abx_n.currentData())
        vs = self.versions()
        self._abx_labels, self._abx_heard = {k: label for k, label, *_ in vs}, self._abx_filters(vs)
        self._abx_was = {"lm": self.lm.isChecked(), "ears": self.ears.currentData(), "blind": self.blind.isChecked()}
        self._abx_set_options(True, "both", False)
        self.compare_row.setEnabled(False)
        f = self.window().focusWidget()
        if f is not None and self.abx_row.isAncestorOf(f):  # (the test's rows first, with the focus: hidden with it,
            self.abx_box.show()  # Start ABX gave it to the next control in the page's order, 2026-11-13)
            self.abx_hear["A"].setFocus(Qt.OtherFocusReason)
        self.abx_row.hide()
        self.abx_said.hide()
        self.abx_listen("X")

    def abx_listen(self, which):
        if self.abx is None:
            return
        self.choose(self.abx.key(which))
        self.abx_hear[which].setChecked(True)
        self.abx_render()

    def abx_answer(self, says):
        if self.abx is None:
            return
        self.abx.answer(says)
        if self.abx.done:
            self.abx_end(finished=True)
        else:
            self.abx_listen("X")

    def _abx_set_options(self, lm, ears, blind):
        """Same level, the ears and Hide the names as an ABX test needs them, or back as they were: what's heard
        changes, your Listen settings don't (they're the test's for its while, not choices of yours to keep), and
        hidden names that you had keep their letters."""
        for w, set_it in ((self.lm, lambda: self.lm.setChecked(lm)),
                          (self.ears, lambda: self.ears.set_data(ears)),
                          (self.blind, lambda: self.blind.setChecked(blind))):
            with QSignalBlocker(w):
                set_it()
        if self.engine:
            self.engine.set_level_match(lm)
        self._apply_to_engine()

    def _abx_filters(self, vs):
        """What A and B sound like: their filters that are on, in any order."""
        t = self.abx
        return {k: sorted((f.get("type", "PK"), float(f["freq"]), float(f["gain"]), float(f["q"])) for f in fl)
                for k, _label, fl, _c in vs if k in (t.a, t.b)}

    def _abx_stop_reason(self, vs):
        """Why an ABX test can't go on ("" if it can): a version it tests gone, or its filters changed (an edit,
        another result shown): the rest of its trials would be a test of something else."""
        t, now = self.abx, self._abx_filters(vs)
        for k in (t.a, t.b):
            if k not in now:
                return f"{self._abx_labels.get(k, k)} is unavailable"
            if now[k] != self._abx_heard.get(k):
                return f"{self._abx_labels.get(k, k)} filters changed"
        return ""

    def abx_render(self):
        t = self.abx
        if t is None:
            return
        names = {k: label for k, label, *_ in self.versions()}
        self.abx_text.setText(f"Trial {t.trial + 1} of {t.n}: A = {names.get(t.a, t.a)}, B = {names.get(t.b, t.b)}"
                              + ("" if self.playing else " · Click Play to start"))
        self.abx_box.show()
        self.render_versions()

    def abx_end(self, finished, quiet=False, why=""):
        """The test over: its result said (and kept in this session's list) when it was finished or answered at all;
        why: why it stopped by itself (said too). Listen's own choices put back."""
        t, self.abx = self.abx, None
        if t is None:
            return
        # (Start ABX first, with the focus when the test's rows had it: hidden with the focus, Stop the test or the last
        # answer gave it to the next control in the page's order, and the page scrolled to it: 31 and 40 px, 2026-11-13)
        f = self.window().focusWidget()
        self.abx_row.show()
        if f is not None and self.abx_box.isAncestorOf(f):
            self.abx_start.setEnabled(True)  # (as _abx_fill has it with no test)
            self.abx_start.setFocus(Qt.OtherFocusReason)
        self.abx_box.hide()
        self.compare_row.setEnabled(True)
        was, self._abx_was = self._abx_was or {}, None
        self._abx_set_options(was.get("lm", True), was.get("ears") or "both", was.get("blind", False))
        names = {**{k: label for k, label, *_ in self.versions()}, **self._abx_labels}  # (as they were when it began)
        because = f" ({why})" if why else ""
        if not quiet and t.answers:
            self.abx_results = (self.abx_results + [{"what": f"{names.get(t.a, t.a)} vs {names.get(t.b, t.b)}",
                                                     "score": f"{t.correct_count()} of {len(t.answers)}",
                                                     "verdict": t.verdict()}])[-5:]
            now, earlier = self.abx_results[-1], self.abx_results[:-1]
            head = "" if finished else f"Stopped after {len(t.answers)} of {t.n} trials{because}. "
            self.abx_said.setText(head + f"{now['what']}: {now['verdict']}" + (
                "\nPrevious tests: " + " · ".join(f"{r['what']}: {r['score']}" for r in earlier)
                if earlier else ""))
            self.abx_said.show()
        elif not quiet and why:
            self.abx_said.setText(f"ABX test stopped before any trial finished: {why}")
            self.abx_said.show()
        self._abx_fill()
        self.render_versions()

    # ---------------------------------------------------------------- settings kept (the switcher's, app-wide)
    # ---------------------------------------------------------------- Settings › Features: a hidden feature's
    # choice is its default, and yours comes back when the feature shows (ui\features.py's keep)
    def keep_values(self):
        features.keep("listen sound", "sounds", self._take_sound, self._give_sound)
        features.keep("listen ears", "two_ears", self._take_ears, self._give_ears)
        features.keep("listen names", "hide_names", self._take_names, self._give_names)

    def _take_sound(self):
        kind = self.src.currentData()
        if kind == "music":
            return None
        self._give_sound("music")
        return kind if kind != "file" else None  # (your audio file is for this opening of the app: not kept)

    def _give_sound(self, kind):
        if self.src.findData(kind) >= 0:
            self.src.setCurrentIndex(self.src.findData(kind))
            self.source_changed()

    def _take_ears(self):
        if self.ears.currentData() != "split":
            return None
        self._give_ears("both")
        return "split"

    def _give_ears(self, key):
        self.ears.set_data(key)
        self.ears_changed()

    def _take_names(self):
        if not self.blind.isChecked():
            return None
        self.blind.setChecked(False)
        return True

    def _give_names(self, _on):
        if self.ears.currentData() != "split":  # (as the tick box itself: no hidden names with an EQ in each ear)
            self.blind.setChecked(True)

    def _save_listen_settings(self, **kw):
        """Listen's choices into the app's settings, written half a second after the last change (a slider moves
        through many values) and without redrawing the other screens (nothing else shows them)."""
        sw = self.page.sw
        sw.s["listen"] = dict(sw.s.get("listen") or {}, **kw)
        if not hasattr(self, "_save_timer"):
            self._save_timer = QTimer(self, singleShot=True, interval=500, timeout=sw.save)
            QApplication.instance().aboutToQuit.connect(sw.save)
        self._save_timer.start()

    # ---------------------------------------------------------------- the versions
    def versions(self):
        """[(key, label, filters, colour)]: EQ off, the selected EQ, this IEM's EQs to compare. colour: the name of
        its curve's colour on the graph (theme.tokens()): EQ off the measurement's, the selected EQ "with the EQ"'s
        (never the accent: that's Windows' colour, not a curve's), each EQ to compare its own (COLOURS)."""
        out = [("off", "EQ off", [], "meas")]
        run, r = self.page.current()
        if r:
            what = "manual" if run.get("mode") == "manual" else f"#{run.get('n', 1)}"
            out.append(("sel", f"Selected EQ ({what}{', edited' if self.page.edited() else ''})",
                        self.page.enabled_filters(), "with_eq"))
        for i, p in enumerate(self.pins):
            out.append((p["key"], p["name"], [f for f in p["filters"] if f.get("enabled", True) is not False],
                        COLOURS[p.get("color", i) % len(COLOURS)]))
        return out

    def refresh(self, rows=True):
        """After a new result, an edit, or another IEM: the versions and the buttons. rows=False when only a name
        changed (_show_new_names): the rows of the EQs to compare stay, with their new names.
        The rows also stay when they show this list already (a new result, an edit: the list is the same). They
        were made again each time: a calculation that ended while a person typed in a name box recorded the name
        as it was, took a space at its end out of the box, put the recorded name into a box with no text, and left
        Ctrl+Z with no step to undo (2026-11-22)."""
        vs = self.versions()
        keys = [k for k, *_ in vs]
        if self.engine:
            self.engine.set_versions([(k, label, f) for k, label, f, _ in vs])
        has_sel = "sel" in keys
        if self.active not in keys or (not self.picked and has_sel):
            self.active = "sel" if has_sel else "off"
        first_eq = "sel" if has_sel else next((k for k in keys if k != "off"), "off")
        if not self.sides_picked:
            self.left_key, self.right_key = "off", first_eq
        self.left_key = self.left_key if self.left_key in keys else "off"
        self.right_key = self.right_key if self.right_key in keys else first_eq
        if self.blind_order and sorted(self.blind_order) != sorted(keys):
            self.shuffle_blind_order()
        stops = self._abx_stop_reason(vs) if self.abx is not None else ""
        if stops:
            self.abx_end(finished=False, why=stops)
        self._apply_to_engine()
        self.render_versions()
        if rows and not self._rows_show_the_list():
            self.render_pins()
        else:
            self._name_pins()
        self.render_device_eq()
        self._abx_fill()

    def update_sound(self):
        """Only what's heard (a filter dragged on the EQ graph: many changes a second): each version's filters into the
        sound, the buttons left as they are (refresh draws them again)."""
        if self.engine:
            self.engine.set_versions([(k, label, f) for k, label, f, _ in self.versions()])

    def _apply_to_engine(self):
        if self.engine:
            e = self.engine
            e.active, e.ears, e.left, e.right = self.active, self.ears.currentData(), self.left_key, self.right_key

    def choose(self, key):
        if any(k == key for k, *_ in self.versions()):
            self.active, self.picked = key, True
            self._apply_to_engine()
            self.render_versions(chosen=key)

    def choose_number(self, n):
        """Keys 1-9: the nth version as the buttons show them (in a blind test, the nth letter); not during an ABX
        test (its own buttons choose what's heard)."""
        if self.abx is not None:
            return
        order = self._order()
        if 0 <= n < len(order):
            self.choose(order[n][0])

    def _order(self):
        vs = self.versions()
        if self.blind.isChecked() and self.blind_order:
            by = {v[0]: v for v in vs}
            return [by[k] for k in self.blind_order if k in by]
        return vs

    def render_versions(self, chosen=None):
        """The versions' buttons made again. chosen: the version just selected (choose)."""
        # (a version's button with the focus is made again below. Taken out with the focus, it gave the focus to the
        # next control of the page: Ears, where the next Space opened its list, and a second arrow key selected no
        # version, 2026-11-16. The focus goes off the old buttons first, then to the new button of the same version,
        # or of the version just selected: an arrow key selects the next version, and the focus goes with it)
        f = self.window().focusWidget()
        had = f.property("version") if f is not None and self.ab_box.isAncestorOf(f) else None
        if had:
            self.ab_box.setFocus(Qt.OtherFocusReason)
        while self.ab.count():
            w = self.ab.takeAt(0).widget()
            if w:
                if isinstance(w, QPushButton):
                    self.version_group.removeButton(w)
                w.hide()
                w.setParent(None)
                w.deleteLater()
        split = self.ears.currentData() == "split"
        testing = getattr(self, "abx", None) is not None  # (an ABX test: its own buttons; one lit here would give X away)
        self.ab_box.setVisible(not split and not testing)
        self.split_row.setVisible(split and not testing)
        self.blind.setEnabled(not split and not testing)
        self.reveal_btn.setVisible(self.blind.isChecked() and not self.revealed and not split and not testing)
        blind = self.blind.isChecked()
        for i, (key, label, _f, colour) in enumerate(self._order()):
            name = chr(65 + i) + (f" = {label}" if self.revealed else "") if blind else label
            b = QPushButton(f"{i + 1}  {name}")
            b.setCheckable(True)
            b.setChecked(key == self.active)
            if not blind or self.revealed:  # (its curve's colour on its left: theme_sheet.py's listen part)
                theme.mark(b, listen_mark=colour)
            tip = [f"Key {i + 1}"] if i < 9 else []  # (its key: in its tooltip, as the tracer's tools have theirs)
            if self.engine and (not blind or self.revealed):
                s = next((s for s in self.engine.slots if s["key"] == key and not s.get("fading")), None)
                if s:
                    tip.append(f"Level {s['gain_db']:.1f} dB")
            b.setToolTip(" · ".join(tip))
            b.clicked.connect(lambda _=False, k=key: self.choose(k))
            b.setProperty("version", key)
            self.version_group.addButton(b)
            self.ab.addWidget(b)
        # (the new buttons in their place in the Tab sequence, after the sound's rows above them: Qt put them
        # after the card's last button, 2026-11-16)
        tab_order(self.file_row, self.ab_box)
        if had and self.ab_box.isVisibleTo(self.window()):
            new = {b.property("version"): b for b in self.version_group.buttons()}
            b = new.get(chosen or had) or self.version_group.checkedButton()
            if b is not None:
                b.show()  # (now, not after the event loop as Qt does it: a new control gets the focus only when
                b.setFocus(Qt.OtherFocusReason)  # it shows, and until then the focus is on no control)
        self._fill_sides()
        note = f"Listen with {self.page.curves['name']}." if self.page.curves else ""
        if len(self.versions()) < 2:
            note += " To compare versions, calculate an EQ or add EQs to compare."
        self.note.setText(note.strip())
        self.note.setVisible(bool(note))

    def _fill_sides(self):
        for box, key in ((self.left, self.left_key), (self.right, self.right_key)):
            box.blockSignals(True)
            box.clear()
            vs = self.versions()
            for k, label, *_ in vs:
                box.addItem(label, k)
            box.sort_items(pinned=sum(k in ("off", "sel") for k, *_ in vs))  # (EQ off, the selected EQ on top: 22)
            box.setCurrentIndex(max(0, box.findData(key)))
            box.blockSignals(False)

    def ears_changed(self):
        self._save_listen_settings(ears=self.ears.currentData())
        if self.ears.currentData() == "split" and self.blind.isChecked():
            self.blind.setChecked(False)
        self._apply_to_engine()
        self.render_versions()

    def sides_changed(self):
        self.left_key, self.right_key, self.sides_picked = self.left.currentData(), self.right.currentData(), True
        self._apply_to_engine()

    def interchange_sides(self):
        self.left_key, self.right_key, self.sides_picked = self.right_key, self.left_key, True
        self._apply_to_engine()
        self.render_versions()

    def shuffle_blind_order(self):
        import random
        keys = [k for k, *_ in self.versions()]
        random.shuffle(keys)
        self.blind_order, self.revealed = keys, False

    def hide_names_changed(self, on):
        if on:
            self.shuffle_blind_order()
            self.choose(self.blind_order[0])
        else:
            self.blind_order = None
        self.render_versions()

    def show_names(self):
        self.revealed = True
        # (Show the names goes out of view below. With the focus, it gave the focus to the next control of the page:
        # list A of the ABX test, where the next Space opened that list, 2026-11-17. Hide the names gets it: the
        # control at its left in the same row, which brought this button into view and brings it back. UI-RULES 30)
        if self.window().focusWidget() is self.reveal_btn:
            self.blind.setFocus(Qt.OtherFocusReason)
        self.render_versions()

    # ---------------------------------------------------------------- playing
    def ensure_engine(self):
        if self.engine is None:
            from ui import audio
            self.engine = audio.Engine(audio.card_rate())
            self.engine.volume_db = self.vol.value()
            self.engine.level_match = self.lm.isChecked()
            self.refresh()

    def toggle_play(self):
        self.stop() if self.playing else self.play()

    def play(self):
        self.ensure_engine()
        from ui import audio
        kind = self.src.currentData()
        sr = self.engine.sr
        if kind == "file":
            if self.file_data is None:
                self.select_file(play_after=True)
                return
            data = self.file_data
        elif kind == "tone":
            data = None
        else:
            if kind == "music" and not hasattr(self, "_music"):
                self.play_btn.setText("In progress…")
                self.play_btn.repaint()
            cache = {"music": "_music", "pink": "_pink", "white": "_white", "sweep": "_sweep"}[kind]
            if not hasattr(self, cache):
                setattr(self, cache, audio.music_loop(sr) if kind == "music" else audio.sweep(sr) if kind == "sweep"
                        else audio.noise(sr, kind == "pink"))
            data = getattr(self, cache)
        self.engine.set_source(kind, data)
        self.tone_changed()
        try:
            self.engine.start()
        except Exception as e:  # noqa: BLE001 - no sound card, a driver refusing: said
            self.play_btn.setText("Play")
            QMessageBox.warning(self, "Listen", f"Couldn't open playback device: {e}")
            return
        self.playing = True
        self.play_btn.setText("Stop")
        if kind in ("tone", "sweep"):
            self.marker_timer.start()
        self.abx_render()  # (an ABX test's trial: "Click Play to start" goes)

    def stop(self):
        if self.engine:
            self.engine.stop()
        self.playing = False
        self.play_btn.setText("Play")
        self.marker_timer.stop()
        self.page.draw_marker()
        self.abx_render()

    def marker_hz(self):
        """The frequency being played (the tone's, the sweep's), for the graph's marker; None otherwise."""
        if not self.playing or not self.engine:
            return None
        if self.engine.kind == "tone":
            return self.engine.tone_hz
        return self.engine.sweep_hz()

    def source_changed(self, save=True):
        kind = self.src.currentData()
        self.tone_row.setVisible(kind == "tone")
        self.file_row.setVisible(kind == "file")
        if save:
            self._save_listen_settings(src=kind)
        if self.playing:
            self.play()

    def volume_changed(self, *_):
        self.vol_lab.setText(f"{self.vol.value()} dB")
        if self.engine:
            self.engine.volume_db = self.vol.value()
        self._save_listen_settings(vol=self.vol.value())

    def same_level_changed(self, on):
        if self.engine:
            self.engine.set_level_match(on)
        self._save_listen_settings(lm=bool(on))
        self.render_versions()

    def tone_range(self):
        """The tone's From and To as used: the boxes' last valid values, within the sound card's top, To not below
        From."""
        top = min(20000, (self.engine.sr if self.engine else 48000) / 2 - 1)
        lo = min(max(self.tone_vals["tone.from"], 20), top)
        return lo, min(max(self.tone_vals["tone.to"], lo), top)

    def tone_hz(self):
        lo, hi = self.tone_range()
        return lo * (hi / lo) ** (self.tone.value() / 10000)

    def _tone_limits(self):
        """The limits of From and To (eq.settings.UI_LIMITS: 20 to 20,000 Hz, whole numbers), From at most To."""
        from ui.forms import Limits
        return Limits((self.page.meta or {}).get("limits", {}), [("tone.from", "tone.to", False)])

    def _tone_check(self, box, key):
        """The box's value, or None: then the box is red, with the reason as its tooltip (as forms.py's boxes)."""
        text = box.text().strip().replace(",", ".")
        try:
            v = float(text)
        except ValueError:
            v = None
        if v is not None and not math.isfinite(v):  # ("nan" or "inf": Play stopped working for every sound)
            v = None
        bad = ("bad", "Enter a number") if v is None else self._tone_limits().check(key, v, self.tone_vals.get)
        theme.mark(box, bad=bool(bad))
        box.setToolTip(bad[1] if bad else "")
        return None if bad else int(v)

    def tone_typed(self, box, key):
        """A From or To typed: used and kept for the next start when it's valid (the other box checked again: a
        From above To is a problem of both)."""
        other, other_key = (self.tone_to, "tone.to") if key == "tone.from" else (self.tone_from, "tone.from")
        v = self._tone_check(box, key)
        if v is None:
            return
        self.tone_vals[key] = v
        w = self._tone_check(other, other_key)
        if w is not None:
            self.tone_vals[other_key] = w
        self._save_listen_settings(tone_from=self.tone_vals["tone.from"], tone_to=self.tone_vals["tone.to"])
        self.tone_changed()

    def tone_left(self, box, key):
        """Leaving a From or To box: a value past a limit moves to the limit (said, "Adjusted to …"); an emptied box
        shows the value in use."""
        from ui.forms import number_text
        text = box.text().strip().replace(",", ".")
        if text == "":
            box.setText(str(self.tone_vals[key]))
            self._tone_check(box, key)
            return
        try:
            v = float(text)
        except ValueError:
            return
        lim = self._tone_limits()
        problem = lim.check(key, v, self.tone_vals.get) if math.isfinite(v) else None
        if problem and problem[0] == "range":
            c = lim.clamp(key, v)
            if not lim.check(key, c, self.tone_vals.get):
                box.setText(number_text(c))
                self.tone_typed(box, key)
                self.page.status(f"Adjusted to {number_text(c)} (allowed: {lim.text(key)})")

    @staticmethod
    def _tone_text(f):
        return f"{f / 1000:.2f} kHz" if f >= 1000 else f"{round(f)} Hz"

    def tone_changed(self, *_):
        f = self.tone_hz()
        self.tone_lab.setText(self._tone_text(f))
        if self.engine:
            self.engine.tone_hz = f
        self._save_listen_settings(tone=self.tone.value() / 10000)
        self.page.draw_marker()

    def select_file(self, play_after=False):
        """Your own file, read (and converted to the sound card's rate) off the window's thread. (m4a/AAC isn't
        offered: the sound library can't read it.)"""
        f, _ = QFileDialog.getOpenFileName(self, "Your audio file", os.path.expanduser("~"),
                                           "Audio (*.mp3 *.flac *.wav *.ogg *.opus *.aiff *.aif);;All files (*)")
        if not f:
            if play_after or (self.playing and self.file_data is None):  # (nothing to play: not the old sound)
                self.stop()
            return
        self.ensure_engine()
        from ui import audio
        name, sr = os.path.basename(f), self.engine.sr
        self.file_lab.setText(f"{name} (loading…)")
        self._file_seq = seq = getattr(self, "_file_seq", 0) + 1

        def done(data, err):
            if seq != self._file_seq:  # (another file chosen while this one was read: that one, not this)
                return
            if err is not None:
                self.file_lab.setText(f"Couldn't read {name}. Use an MP3, FLAC, WAV, or OGG file.")
                if play_after:
                    self.stop()
                return
            self.file_data, self.file_name = data, name
            self.file_lab.setText(f"{name} ({round(len(data) / sr)} s, loops)")
            self.src.setCurrentIndex(self.src.findData("file"))
            self.source_changed()
            if play_after and not self.playing:
                self.play()
        tasks.background(lambda: audio.read_file(f, sr), done, owner=self)

    # ---------------------------------------------------------------- the device's own EQ (Devices)
    def render_device_eq(self):
        sw = self.page.sw
        key, rec = sw.playing()
        name = sw.profile_name(rec["active"]) if rec else None
        if rec and sw.trial and sw.trial["key"] == key:  # (an EQ tried for a few minutes plays instead of its own)
            name = sw.trial["name"]
        if rec and sw.compare and sw.compare["key"] == key:  # (its EQ off for now, the on/off hotkey: none on top)
            name = None
        on = bool(name) and sw.apo.includes_studio()
        self.apo_box.setVisible(on)
        if on:
            from switcher.core import shown
            self.apo_text.setText(f"{shown(rec)} has “{name}” active, which stacks on playback here. Disable it while "
                                  "comparing.")

    def device_eq_off(self):
        key, rec = self.page.sw.playing()
        if rec:
            self.page.sw.set_active(key, None)
            from switcher.core import shown
            self.page.status(f"Turned off EQ for {shown(rec)}. Re-enable it in Devices or the system tray.", 8000)
        self.render_device_eq()

    # ---------------------------------------------------------------- your EQs to compare (one list per IEM)
    def load_pins(self, device):
        if device == self.pins_for:
            return
        r = self.page.svc.call("/api/listen", {"device": device})
        self.pins = r.get("eqs") or [] if not r.get("error") else []
        self.max_pins = r.get("max", 12)
        self.pins_for = device
        self.refresh()

    def save_pins(self):
        """This IEM's list saved, and the card and the graph drawn with it; refused, the list is read back as it's
        kept (the change undone). Returns whether it was saved."""
        kept = self._store_pins()
        if kept is None:
            return False
        self.pins = kept
        self._names_timer.stop()  # (a new name that waited for the mouse button is on the card with this)
        self.refresh()
        self.page.draw()
        return True

    def _store_pins(self):
        """This IEM's list written to its file: the list as kept, or None when it was refused (said, and read back)."""
        if not self.pins_for:
            return None
        r = self.page.svc.call("/api/listen/save", {"device": self.pins_for, "eqs": self.pins})
        if r.get("error"):
            QMessageBox.warning(self, "EQs to compare", r["error"])
            device, self.pins_for = self.pins_for, None
            self.load_pins(device)
            self.page.draw()
            return None
        return r.get("eqs", self.pins)

    def add(self, name, filters, note="", say=None, near=None, engine=None):
        """An EQ into this IEM's list (the same filters twice: refused). Returns whether it went in. say: where a window
        of its own says it's there already (History's line; the page's by itself: UI-RULES 7). near: the window that
        asked (History), where a refusal's bubble goes (said at this card, it was behind History, 2026-11-10).
        engine: the result's engine; "graphic" is kept with the EQ, so that its row counts "bands" (count_words)."""
        near = near or self
        if not self.pins_for:
            bubble.tell(None, "Select a measurement first. Comparison lists are stored per IEM or headphone.",
                        near=near)
            return False
        filters = [dict(f) for f in filters if f.get("enabled", True) is not False and f.get("freq") and f.get("q")]
        if not filters:
            bubble.tell(None, "This EQ has no filters to compare", near=near)
            return False
        sig = lambda fl: sorted((f.get("type", "PK"), float(f["freq"]), float(f["gain"]), float(f["q"])) for f in fl
                                if f.get("enabled", True) is not False)
        if any(sig(p["filters"]) == sig(filters) for p in self.pins):
            (say or self.page.status)("Already in EQs to compare")
            return False
        most = getattr(self, "max_pins", 12)  # (the limit of the service, load_pins; 12 before a list was loaded)
        if len(self.pins) >= most:
            bubble.tell(None, f"EQs to compare is full (max {most}). Remove one first.", near=near)
            return False
        import uuid
        used = {p.get("color", i) % len(COLOURS) for i, p in enumerate(self.pins)}  # (a colour not in use, as eqlist.js)
        colour = next((i for i in range(len(COLOURS)) if i not in used), len(self.pins))
        self.pins.append({"key": uuid.uuid4().hex[:8], "name": name[:80], "filters": filters, "note": note, "shown": True,
                          "color": colour, **({"engine": "graphic"} if engine == "graphic" else {})})
        if not self.save_pins():
            return False
        if say is None:  # (a window of its own says it in its line: History's; said behind it, it took the Undo there)
            self.page.status(f"Added “{name}” to EQs to compare for {self.pins_for}")
        return True

    def add_selected(self):
        run, r = self.page.current()
        if not r:  # (on all along: what's needed said in a bubble at the button, UI-RULES 25)
            bubble.tell(None, "No EQ to add. Calculate an EQ or create a manual EQ first.", near=self)
            return
        st = self.page.stats()
        from ui.eq_page import MODE_SHORT
        self.add(f"#{run.get('n', 1)}: {MODE_SHORT.get(run['mode'], 'EQ')}, "
                 f"{count_words(st['n'], r.get('engine'))}{' (edited)' if self.page.edited() else ''}",
                 [dict(f) for f in self.page.enabled_filters()],
                 f"error {st['rms']:.2f} dB" if st["rms"] is not None else "", engine=r.get("engine"))

    def add_file(self):
        """From an EQ file…: as Manually's An EQ file (its files, from your Saved EQs folder, read the same way)."""
        import paths
        start = paths.SAVED_EQS if os.path.isdir(paths.SAVED_EQS) else os.path.expanduser("~")
        f, _ = QFileDialog.getOpenFileName(self, "An EQ file", start, "EQ files (*.txt *.peace *.cfg *.csv);;All files (*)")
        if not f:
            return
        try:
            text = textfile.read(f)
        except OSError as e:  # (no rights, an offline OneDrive file, one another program holds)
            QMessageBox.warning(self, "EQs to compare", f"Couldn't read file: {e}")
            return
        self._add_text(text, os.path.splitext(os.path.basename(f))[0], f"from {os.path.basename(f)}",
                       at=self.add_btns.get("From an EQ file…"))

    def add_paste(self):
        from ui.eq_page_parts import PASTE_HINT, paste_dialog
        got = paste_dialog(self, "Paste filters", "e.g., Crinacle's EQ", PASTE_HINT, "Add")
        if got:
            self._add_text(got[1], got[0] or "Pasted EQ", "pasted", at=self.add_btns.get("Paste filters…"))

    def _add_text(self, text, name, note, at=None):
        """An EQ file's or pasted text read as Manually's Start from reads it (eq\\eqtext.py: Equalizer APO's lines, a
        Room EQ Wizard export, a Peace preset, as Equalizer APO plays them); what an EQ here can't have is said. at:
        the button that asked (From an EQ file…, Paste filters…), where a refusal's bubble points."""
        r = self.page.svc.call("/api/filters/read", {"text": text, "settings": self.page.S})
        left = r.get("left_out") or []
        if r.get("error"):
            QMessageBox.warning(self, "EQs to compare", r["error"])
            return
        if not r.get("filters"):  # (a bubble at the button, as its other refusals: UI-RULES 25; the control audit,
            # 2026-11-27, 4-3: it was a box that waited for OK)
            bubble.tell(at, f"Unsupported items: {' · '.join(left)}" if left else "No filters found in this text",
                        near=self)
            return
        added = self.add(name, [dict(f, enabled=f.get("enabled", True) is not False) for f in r["filters"]], note)
        if added and left:  # (refused, there or full: what was left out of an EQ never added isn't said)
            from ui.eq_page_parts import skipped_words
            QMessageBox.information(self, "EQs to compare", skipped_words(name, left))

    def render_pins(self):
        """Your EQs to compare as a table, a row each, in columns: its colour (its curve's on the graph), its name
        (edit it to rename it), its filters and where it's from, Graph, ✕."""
        # (a row's control with the focus is made again below: Graph or ✕ after a key or a click on it, or a name box
        # that is this window's focus control while History's window adds an EQ. Hidden with the focus, it gave the
        # focus to the next control of the page: The selected EQ, where the next Space added an EQ, 2026-11-16. The
        # focus goes off the old rows first, then to the same control of the row now in that place, else of the last
        # row, else to The selected EQ under the empty list: UI-RULES 30. A new name and a new result do not make
        # the rows again: _rename, refresh)
        f = self.window().focusWidget()
        place = f.property("pin_place") if f is not None and self.pins_box.isAncestorOf(f) else None
        # (a name box with the focus: its text, its caret and the other end of its selection, read now, as a box
        # that loses the focus clears its selection. The new box of that row gets them below when it has the same
        # text: it had its caret at the end of the name, and the next letter typed went there, 2026-11-22)
        caret = None
        if place and isinstance(f, QLineEdit):
            at = f.cursorPosition()
            ends = (f.selectionStart(), f.selectionEnd()) if f.hasSelectedText() else (at, at)
            caret = (f.text(), at, ends[1] if at == ends[0] else ends[0])
        if place:
            self.pins_box.setFocus(Qt.OtherFocusReason)
        # (the table before: hidden now, deleted a moment later, as the control that changed the list is in it)
        while self.pins_lay.count():
            w = self.pins_lay.takeAt(0).widget()
            if w:
                w.hide()
                w.deleteLater()
        table = QWidget()
        grid = QGridLayout(table)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setVerticalSpacing(4)
        grid.setColumnStretch(1, 1)
        self.pins_lay.addWidget(table)
        if not self.pins:
            empty = QLabel("No saved EQs yet. Click Keep to compare on a result, or add one below."
                           if self.pins_for else "Select a measurement")
            theme.mark(empty, role="muted")
            grid.addWidget(empty, 0, 0, 1, 5)
        rows = []
        for i, p in enumerate(self.pins):
            sw = QLabel("■")
            theme.mark(sw, listen_mark=COLOURS[p.get("color", i) % len(COLOURS)])  # (theme_sheet.py's listen part)
            grid.addWidget(sw, i, 0)
            name = _NameBox(p["name"])
            name.returnPressed.connect(lambda p=p, name=name: self._rename(p, name, enter=True))
            name.left.connect(lambda p=p, name=name: self._rename(p, name))
            grid.addWidget(name, i, 1)
            note = QLabel(count_words(len(p["filters"]), p.get("engine")) + (f" · {p['note']}" if p.get("note") else ""))
            theme.mark(note, role="muted")
            grid.addWidget(note, i, 2)
            graph = QCheckBox("Graph")
            graph.setChecked(p.get("shown", True))
            graph.toggled.connect(lambda on, p=p: (p.__setitem__("shown", on), self.save_pins()))
            grid.addWidget(graph, i, 3)
            x = QPushButton("✕")
            # (no fill until pointed at, as every ✕; no tooltip: the symbol is the usual one, the text survey,
            # 2026-11-24. A screen reader reads its name, _name_pins)
            theme.mark(x, quiet=True)
            x.clicked.connect(lambda _=False, p=p: self._remove(p))
            grid.addWidget(x, i, 4)
            rows.append({"name": name, "graph": graph, "x": x})
            for kind, w in rows[i].items():
                w.setProperty("pin_place", f"{kind}:{i}")
        self.pin_rows = rows
        self._rows_of = (bool(self.pins_for), list(self.pins))
        self._name_pins()
        # (the new rows in their place in the Tab sequence, after the ABX test above them and before the buttons
        # that add an EQ: Qt put them after those buttons, 2026-11-16)
        tab_order(self.abx_box, table)
        if place:
            kind, _, row = place.partition(":")
            w = rows[min(int(row), len(rows) - 1)][kind] if rows else self.add_sel_btn
            table.show()  # (now, as the version's button above: a new control gets the focus only when it shows;
            w.setFocus(Qt.OtherFocusReason)  # with the focus not yet on the row, the page moved to the list, 7 px)
            if caret and isinstance(w, QLineEdit) and w.text() == caret[0]:
                # (the same text only: the same caret and selection, with Qt's own positions. A different text, as
                # the name is recorded with no space at its two ends, one space for each group of spaces and 80
                # characters at most: the box stays as it is made, the caret at the end of the name and nothing
                # selected. Positions counted again in Python's letters put the caret between the two halves of an
                # emoji, 2 positions for Qt, and the next letter typed took the emoji out of the name, 2026-11-22)
                at, other = caret[1:]
                w.setSelection(other, at - other)

    def _rows_show_the_list(self):
        """Whether the rows are the rows of this list: made for an IEM or for none, as now (the line of an empty
        list tells which), and for these same EQs in this order. The same objects, not only equal ones: the
        controls of each row work on the EQ that the row was made for."""
        made = self._rows_of
        return (made is not None and made[0] == bool(self.pins_for) and len(made[1]) == len(self.pins)
                and all(a is b for a, b in zip(made[1], self.pins)))

    def _name_pins(self):
        """Each row of the list with the name of its EQ as it is now: the name box, and the names of the row's
        controls that a screen reader reads. A name box with the focus keeps its text: the letters typed there."""
        f = self.window().focusWidget()
        for p, row in zip(self.pins, self.pin_rows):
            name = p.get("name") or "this EQ"
            if row["name"] is not f and row["name"].text() != p["name"]:
                row["name"].setText(p["name"])
            row["name"].setAccessibleName(f"Name of {name}")  # (a screen reader read it as nothing)
            row["graph"].setAccessibleName(f"Show {name} on the graph")
            row["x"].setAccessibleName(f"Remove {name} from the EQs to compare")

    def _rename(self, p, box, enter=False):
        """A new name from a name box (enter: the Enter key; else the box lost the keyboard): recorded, and shown on
        the card and the graph.
        A mouse press on another control takes the focus from the name box, and the box tells its new name before
        that control gets the press. The rows and the versions' buttons were made again then: the press and its
        release went to a removed control, and Graph or ✕ of a row did nothing (2026-11-17). So while a mouse button
        is down, the name is only recorded, in the list's own EQs (the rows' controls work on them), and put into
        the lists that open at a press. The card shows it when the button is up (_show_new_names): after the
        control did what the click asked, and no control moved under the pointer before that. The rows are not made
        again then either: a click or a drag in the name box of another row put its caret at the end of the name
        with nothing selected, as the new box of that row had the focus (2026-11-17).
        With no mouse button down (Enter, Tab, another program's window), the card shows the name at once, and the
        rows stay too. They were made again: after Enter the name box was a new control, where Ctrl+Z did not take
        the typed letters out again and a name wider than the box moved under the caret; a space typed before
        going to another program was gone from the box (2026-11-22).
        After Enter, or when the focus went to another control, the box shows the recorded name. It kept text that
        the name did not have: a space at one end, the letters after 80 characters, or no text at all, which is no
        name (2026-11-22). While another program has the keyboard, the box is still the focus control of this
        window and keeps its text: the person may be getting a name there."""
        text = box.text().strip()[:80]
        if text and text != p["name"]:
            p["name"] = text
            kept = self._store_pins()
            if kept is None:
                return
            for mine, theirs in zip(self.pins, kept):
                mine.update(theirs)
            if not self._show_new_names():  # (a mouse button is down: on the card when it is up)
                self.update_sound()
                self._fill_sides()
                self._abx_fill()
                self._names_timer.start()
        if box.text() != p["name"] and (enter or box is not self.window().focusWidget()):
            # (in the place of the full text, as an edit: Ctrl+Z gives the typed text again. setText left no step to
            # undo)
            box.selectAll()
            box.insert(p["name"])

    def _show_new_names(self):
        """A new name that _rename recorded, on the card and the graph: when no mouse button is down and no list or
        menu shows (a list that the press opened stays as it is while it shows). The rows stay: the name box, or the
        control that the click was on, keeps its caret and its selection. Returns whether it showed the name."""
        if QGuiApplication.mouseButtons() != Qt.NoButton or QApplication.activePopupWidget() is not None:
            return False
        self._names_timer.stop()
        self.refresh(rows=False)
        self.page.draw()
        return True

    def _remove(self, p):
        """✕: off the list, with Undo in the window's message line (UI-RULES 20, 24: the row of its own that was here
        moved the card's buttons as it came and went)."""
        self.pins = [x for x in self.pins if x is not p]
        if self.save_pins():
            device = self.pins_for
            self.page.status(f"Removed “{p['name']}” from EQs to compare", undo=lambda: self._put_back(device, p))

    def _put_back(self, device, p):
        """Undo of ✕ (eqlist.js undoRemove): back in the list it came from, also after another IEM was chosen."""
        if device == self.pins_for:
            # (say given: add says only a refusal, so the Undo has one message for both cases, the "Restored" one below)
            if self.add(p["name"], p["filters"], p.get("note", ""), say=self.page.status, engine=p.get("engine")):
                self.page.status(f"Restored “{p['name']}” to EQs to compare for {device}", 6000)
            return
        r = self.page.svc.call("/api/listen", {"device": device})
        eqs = (r.get("eqs") or []) + [p]
        r = self.page.svc.call("/api/listen/save", {"device": device, "eqs": eqs})
        if r.get("error"):
            QMessageBox.warning(self, "EQs to compare", r["error"])
        else:
            self.page.status(f"Restored “{p['name']}” to EQs to compare for {device}", 6000)
