"""Listen: hear the EQ through your own IEM or headphone (AutoEQ Local's Listen card and its EQs to compare, natively).

- Play / Stop; the sound (music, pink or white noise, a sweep, a tone, your own file); volume; Same level
- the versions: EQ off, the selected EQ (as edited) and this IEM's EQs to compare; click one or press 1-9
- Blind test (the user, 2026-12-04; it was the tick box Hide the names, beside an ABX test and Different in each
  ear, which went: the question is which EQ you like, not whether you hear a difference): the versions in a random
  sequence as A, B, C…; "This one sounds best" takes the one that plays and shows the names; Try again hides and
  mixes them again, and a line counts how often you picked each; Stop ends it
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

from PySide6.QtCore import QPoint, QRect, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QFileDialog, QGridLayout, QGroupBox,
                               QHBoxLayout, QLabel, QLayout, QLineEdit, QMessageBox, QPushButton, QSlider,
                               QVBoxLayout, QWidget)

import textfile
from ui import bubble, features, help_window, icons, own_items, placed, tasks, theme, window_parts
from ui.eq_page_parts import count_words, tab_order
from ui.search_combo import SearchCombo

SOUNDS = [("music", "Music (short loop)"), ("pink", "Pink noise"), ("white", "White noise"),
          ("sweep", "Sweep 20 Hz-20 kHz"),
          ("tone", "Tone (select a frequency)"), ("file", "Your audio file…")]
COLOURS = ["c3", "c5", "c4", "c2"]  # (the EQs to compare on the graph, in turn)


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


class Listen(QGroupBox):
    def __init__(self, page):
        super().__init__("Listen")
        self.page = page
        self.engine = None
        self.playing, self.blind_order, self.revealed = False, None, False
        self.blind_picks, self.blind_rounds = {}, 0  # (a blind test: how often each version was the pick)
        self.file_data, self.file_name = None, ""
        self.pins, self.pins_for = [], None  # this IEM's EQs to compare, and which IEM they're for
        self._rows_of = None  # the list that the rows of the EQs to compare show (render_pins)
        st = page.sw.s.get("listen") or {}
        v = QVBoxLayout(self)
        # (one gray line under the title: the IEM, and with one version only how to get a second, render_versions;
        # the keys 1-9 are in the version buttons' tooltips. The text survey, 2026-11-24: "Start with a low volume." is in Help only, at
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
        # the versions: right under Play, the most used control after it (keys 1-9)
        self.ab_box = QWidget()
        self.ab = _Rows(self.ab_box)
        self.version_group = QButtonGroup(self)  # (one of them chosen; the same group however often they're redrawn)
        v.addWidget(self.ab_box)
        # how you compare (under the versions that they change): Same level, and the blind test's buttons, of which
        # only the ones of its state show (in a row that goes on to a second line when the card is narrow)
        self.compare_row = QWidget()
        how = _Rows(self.compare_row, gap=12)
        how.addWidget(self.lm)
        self.blind_btn = QPushButton("Blind test")
        self.blind_btn.setToolTip("Shuffles and hides names as A, B, C…")
        self.blind_btn.clicked.connect(self.blind_begin)
        self.lm.setMinimumHeight(self.blind_btn.sizeHint().height())  # (its tick at the middle of the buttons' height)
        self.best_btn = QPushButton("This one sounds best")
        self.best_btn.clicked.connect(self.blind_pick)
        self.again_btn = QPushButton("Try again")
        self.again_btn.clicked.connect(self.blind_again)
        self.blind_stop = QPushButton("Stop")
        self.blind_stop.setAccessibleName("Stop the blind test")
        self.blind_stop.clicked.connect(self.blind_end)
        # (F1 on its buttons opens Blind test's entry through the part they're in: tagged themselves, a screen reader
        # would name every one of them "Blind test" instead of by its words)
        self.blind_part = QWidget()
        bp = QHBoxLayout(self.blind_part)
        bp.setContentsMargins(0, 0, 0, 0)
        for b in (self.blind_btn, self.best_btn, self.again_btn, self.blind_stop):
            bp.addWidget(b)
        how.addWidget(self.blind_part)
        features.gate(self.blind_part, "hide_names")
        help_window.tag(self.blind_part, "#snd-blind")
        v.addWidget(self.compare_row)
        # (after a pick: which version it was, and how often each was the pick in this test)
        self.blind_said = QLabel()
        self.blind_said.setWordWrap(True)
        self.blind_said.hide()
        v.addWidget(self.blind_said)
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
        # (an EQ's sources in the order of Manual's Start from: UI-RULES 16)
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
        self.marker_timer = QTimer(self, interval=100, timeout=self.page.draw_marker)
        # (a new name that a mouse press told: on the card when the button is up, _rename)
        self._names_timer = QTimer(self, interval=20, timeout=self._show_new_names)
        self.source_changed(save=False)
        self.volume_changed()
        self.tone_lab.setText(self._tone_text(self.tone_hz()))
        self.refresh()

    # ---------------------------------------------------------------- settings kept (the switcher's, app-wide)
    def keep_values(self):
        features.watch(self._features_changed)

    def _features_changed(self):
        """Blind test is hidden (Settings › Features): a test that runs ends, or its buttons were out of reach."""
        if not features.shown("hide_names"):
            self.blind_end()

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
        if self.blind_order and sorted(self.blind_order) != sorted(keys):
            if len(keys) < 2:  # (one version left: nothing to compare)
                self.blind_order, self.revealed = None, False
            else:
                self.shuffle_blind_order()
                self.blind_picks = {k: n for k, n in self.blind_picks.items() if k in keys}
            self.blind_said.hide()  # (its line named the letters of the sequence that went)
        self._apply_to_engine()
        self.render_versions()
        if rows and not self._rows_show_the_list():
            self.render_pins()
        else:
            self._name_pins()
        self.render_device_eq()

    def update_sound(self):
        """Only what's heard (a filter dragged on the EQ graph: many changes a second): each version's filters into the
        sound, the buttons left as they are (refresh draws them again)."""
        if self.engine:
            self.engine.set_versions([(k, label, f) for k, label, f, _ in self.versions()])

    def _apply_to_engine(self):
        if self.engine:
            self.engine.active = self.active

    def choose(self, key):
        if any(k == key for k, *_ in self.versions()):
            self.active, self.picked = key, True
            self._apply_to_engine()
            self.render_versions(chosen=key)

    def choose_number(self, n):
        """Keys 1-9: the nth version as the buttons show them (in a blind test, the nth letter)."""
        order = self._order()
        if 0 <= n < len(order):
            self.choose(order[n][0])

    def _order(self):
        vs = self.versions()
        if self.blind_order:
            by = {v[0]: v for v in vs}
            return [by[k] for k in self.blind_order if k in by]
        return vs

    def render_versions(self, chosen=None):
        """The versions' buttons made again. chosen: the version just selected (choose)."""
        # (a version's button with the focus is made again below. Taken out with the focus, it gave the focus to the
        # next control of the page, and a second arrow key selected no version, 2026-11-16. The focus goes off the old buttons first, then to the new button of the same version,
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
        blind = self.blind_order is not None
        self._blind_buttons()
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
        note = f"Listen with {self.page.curves['name']}." if self.page.curves else ""
        if len(self.versions()) < 2:
            note += " To compare versions, calculate an EQ or add EQs to compare."
        self.note.setText(note.strip())
        self.note.setVisible(bool(note))

    def shuffle_blind_order(self):
        import random
        keys = [k for k, *_ in self.versions()]
        random.shuffle(keys)
        self.blind_order, self.revealed = keys, False

    # ---------------------------------------------------------------- the blind test
    def _blind_buttons(self):
        """The blind test's buttons of its state: Blind test; or, while it runs, This one sounds best (the names
        hidden) or Try again (the names shown), and Stop. One that goes with the focus gives it to the one that
        comes in its place first (UI-RULES 30: hidden with the focus, Qt gave it to the next control of the page)."""
        on = self.blind_order is not None
        want = {self.blind_btn: not on, self.best_btn: on and not self.revealed, self.again_btn: on and self.revealed,
                self.blind_stop: on}
        f = self.window().focusWidget()
        moves = f in want and not want[f]
        for b, show in want.items():
            if show:
                b.setVisible(True)
        if moves:
            next(b for b in (self.best_btn, self.again_btn, self.blind_btn) if want[b]).setFocus(Qt.OtherFocusReason)
        for b, show in want.items():
            if not show:
                b.setVisible(False)

    def blind_begin(self):
        """Blind test: the versions in a random sequence as A, B, C…, the first one playing."""
        if len(self.versions()) < 2:
            bubble.tell(None, "Blind test requires two versions. Calculate an EQ, create a manual EQ, or add an EQ to "
                        "compare.", near=self.blind_btn)
            return
        self.blind_picks, self.blind_rounds = {}, 0
        self.blind_said.hide()
        self.shuffle_blind_order()
        self.choose(self.blind_order[0])
        self.render_versions()

    def blind_pick(self):
        """This one sounds best: the version that plays is the pick of this round; the names show, and the line
        under the buttons says which it was (from the second round, how often it was the pick)."""
        if self.blind_order is None or self.revealed or self.active not in self.blind_order:
            return
        names = {k: label for k, label, *_ in self.versions()}
        key = self.active
        self.blind_rounds += 1
        self.blind_picks[key] = self.blind_picks.get(key, 0) + 1
        self.revealed = True
        text = f"You picked {chr(65 + self.blind_order.index(key))} = {names.get(key, key)}"
        if self.blind_rounds > 1:
            text += " · " + " · ".join(f"{names.get(k, k)}: {n} of {self.blind_rounds} rounds"
                                       for k, n in sorted(self.blind_picks.items(), key=lambda x: -x[1])
                                       if k in names)
        self.blind_said.setText(text)
        self.blind_said.show()
        self.render_versions()

    def blind_again(self):
        """Try again: the names hidden and the versions mixed again; the counts stay."""
        if self.blind_order is None:
            return
        self.shuffle_blind_order()
        self.choose(self.blind_order[0])
        self.render_versions()

    def blind_end(self):
        """Stop: the versions with their names, in their own sequence."""
        if self.blind_order is None:
            return
        self.blind_order, self.revealed = None, False
        self.blind_said.hide()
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

    def stop(self):
        if self.engine:
            self.engine.stop()
        self.playing = False
        self.play_btn.setText("Play")
        self.marker_timer.stop()
        self.page.draw_marker()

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
        if rec and sw.compare and sw.compare["key"] == key:  # (its EQ off for now, the on/off hotkey: none on top)
            name = None
        on = bool(name) and sw.apo.includes_studio()
        self.apo_box.setVisible(on)
        if on:
            from switcher.core import shown
            self.apo_text.setText(f"{shown(rec)} has “{name}” active, which also affects the sound you hear in Listen. "
                                  "Disable it while comparing.")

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
        """From an EQ file…: as Manual's An EQ file (its files, from your Saved EQs folder, read the same way)."""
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
        """An EQ file's or pasted text read as Manual's Start from reads it (eq\\eqtext.py: Equalizer APO's lines, a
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
        # (the new rows in their place in the Tab sequence, after the row of how you compare above them and before
        # the buttons that add an EQ: Qt put them after those buttons, 2026-11-16)
        tab_order(self.compare_row, table)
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

    def remove_named(self, name):
        """The ✕ of an EQ's name above the graph: that EQ off EQs to compare, as its ✕ here (with Undo)."""
        p = next((x for x in self.pins if x["name"] == name), None)
        if p is not None:
            self._remove(p)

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
