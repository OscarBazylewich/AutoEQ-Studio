"""Editing filters: a table or sliders over the same list (AutoEQ Local's result card, natively).

Table: per filter on/off, type (Peak, Low shelf, High shelf), frequency, gain and Q (checked as typed against the EQ
part's limits for edits: edit.freq, edit.gain, edit.q; red and not used when wrong, moved to the limit on leaving),
and ✕ to delete it; Tab goes through each row's controls, then to the control after the table. Sliders: one per
filter: its gain by dragging, arrow keys or the wheel (0.1 dB steps), double-click for 0 dB; under it a knob for its
frequency and one for its Q (the user, 2026-12-02: after three ways drawn), each with its box for an exact value; the
pre-amp in its own column (set for you).
changed is emitted after every edit (the caller works out the error, pre-amp and graph again); the caller calls
rebuild() after it changes the list itself (adds or sorts filters; delete() rebuilds by itself, and says it with Undo
through say(text, undo=…));
show_values() puts the values back in the boxes and sliders without making anything again or saying it changed (a
filter dragged on the EQ graph, ui/eq_page_handles.py). The editor is as tall as the view shown (a short table leaves
no empty band under it).
Its look is the theme's (ui\\theme_sheet.py's eq_windows, by the object names eqw…): the table's boxes a little apart
without grid lines, Type's heading at the left over its drop-downs' words (the numbers' headings centred over them),
✕ as Windows 11's subtle buttons. The Sliders view is a graphic EQ's (2026-10-27): its sliders (_Slider), knobs
(_Knob), the pre-amp's bar (_Meter), the dB scale (_Scale) and the lines across them (_SliderGrid) draw themselves in
the theme's colours, as the app's own sliders look; each filter's number as its handle on the EQ graph has it.
"""
import math

from PySide6.QtCore import QEvent, QPointF, QRectF, QSignalBlocker, QSize, QTimer, Qt, Signal
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import (QAbstractItemView, QAbstractSlider, QCheckBox, QGridLayout, QHBoxLayout, QHeaderView,
                               QLabel, QLineEdit, QScrollArea, QSlider, QStackedWidget, QStyle, QStyleOptionButton,
                               QTableWidget, QToolButton, QVBoxLayout, QWidget)

from ui import theme
from ui.eq_page_parts import tab_order
from ui.forms import Limits, number_text
from ui.search_combo import SearchCombo

TYPES = [("PK", "Peak"), ("LSQ", "Low shelf"), ("HSQ", "High shelf")]
SLIDERS_HEIGHT = 500  # (the Sliders view at most, with its sideways scroll bar: never one up and down)
TYPE_W, NUMBER_W = 130, 100  # (px: the table's Type column and each number column)
TABLE_MOST = 560  # (px: the table at most; more rows scroll in it)
EMPTY = "No filters. Click Add filter."  # (the gray line of both views with no filters, UI-RULES 21)


def _hz(v):
    return f"{v / 1000:g}k" if v >= 1000 else f"{v:g}"


class FilterEditor(QWidget):
    changed = Signal()

    def __init__(self, limits_map, say=lambda t, undo=None: None):
        super().__init__()
        self.limits = Limits(limits_map, [])
        self.say = say
        self.filters = []          # [{"enabled", "type", "freq", "gain", "q"}] (edited in place)
        self.preamp_text = "0.0"
        self.empty_focus = None    # (what gets the focus when the last filter goes with it: the page's Add filter)
        self._removals = 0         # (forget_removed counts up: an Undo made before it does nothing)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.stack = QStackedWidget()
        self.table = QTableWidget(0, 7)
        self.table.setObjectName("eqwFilters")  # (its look: ui\theme_sheet.py's eq_windows)
        self.table.setShowGrid(False)  # (each row's boxes stand a little apart instead, as Windows 11's rows)
        self.table.setAccessibleName("Filters")
        self.table.setHorizontalHeaderLabels(["On", "#", "Type", "Frequency (Hz)", "Gain (dB)", "Q", ""])
        # (Type's heading at the left, over its drop-downs' words, as Windows 11's tables have them: centred, it sat in
        # the middle of its column, 2026-10-23; the number columns' headings stay centred, as their values are)
        self.table.horizontalHeaderItem(2).setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.table.verticalHeader().hide()
        self.table.setSelectionMode(QAbstractItemView.NoSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        # (Tab goes through the rows' controls in the window's own sequence, where _build_table puts them, and then to
        # the control after the table. With Qt's own Tab in a table, the focus went from cell to cell, and from the
        # last cell to the first again: Tab never left the table, the focus was on no control in each row's first 2
        # cells, and no On box got it, 2026-11-16)
        self.table.setTabKeyNavigation(False)
        # (each column only as wide as necessary, the table at the left: on a wide window a number box was 250 px wide
        # and ✕ far from its row's values; the UI audit, 2026-11-08)
        h = self.table.horizontalHeader()
        h.setSectionResizeMode(QHeaderView.Fixed)
        for c in (0, 1, 6):
            h.setSectionResizeMode(c, QHeaderView.ResizeToContents)
        self.table.ensurePolished()
        fm = QFontMetrics(h.font())  # (a column never narrower than its title: "Frequency (Hz)" was cut)
        for c, w in ((2, TYPE_W), (3, NUMBER_W), (4, NUMBER_W), (5, NUMBER_W)):
            h.resizeSection(c, max(w, fm.horizontalAdvance(self.table.horizontalHeaderItem(c).text()) + 32))
        # (the table as wide as its columns, without a scroll bar across: the width was read before Qt had sized the
        # columns to their boxes, 10 px too narrow, so a bar across showed, took the rows' room and the ✕ was cut;
        # a code review, 2026-11-10. Now kept to the columns each time one changes size, the bar up and down's room
        # in it when the rows need one)
        self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        h.sectionResized.connect(lambda *_a: self._fit_width())
        self.table.setCornerWidget(QWidget())  # (the corner between two scroll bars: Qt's own was white in light)
        self.table_box = QWidget()
        tb = QHBoxLayout(self.table_box)
        tb.setContentsMargins(0, 0, 0, 0)
        tb.addWidget(self.table)
        tb.addStretch(1)
        self.stack.addWidget(self.table_box)
        from ui.window_parts import EmptyText
        self.empty = EmptyText(self.table, EMPTY)
        self.sliders_scroll = QScrollArea()
        self.sliders_scroll.setWidgetResizable(True)
        self.sliders_scroll.setFixedHeight(SLIDERS_HEIGHT)
        self.stack.addWidget(self.sliders_scroll)
        lay.addWidget(self.stack, 0, Qt.AlignTop)  # (in a taller window, Your filters: at the top)

    # ---------------------------------------------------------------- the list
    def set_filters(self, filters, preamp_text="0.0"):
        self.filters = filters
        self.preamp_text = preamp_text
        self.rebuild()

    def set_view(self, view):
        self.stack.setCurrentIndex(1 if view == "sliders" else 0)
        self.rebuild()

    def view(self):
        return "sliders" if self.stack.currentIndex() == 1 else "table"

    def rebuild(self):
        had = self._focus_name()
        if self.view() == "sliders":
            self._build_sliders()
        else:
            self._build_table()
        self._focus_again(had)

    def _focus_name(self):
        """The name of the row's or column's control that has the focus ("Remove filter 2", "Filter 2 on"), or None.
        A rebuild deletes it, and the focus went to no control (a keyboard user's place lost, 2026-11-13)."""
        w = self.window().focusWidget()
        if w is None or w is self.table or not self.isAncestorOf(w):
            return None
        return w.accessibleName() or None

    def _focus_again(self, name):
        """The focus on the new control of that name, else on the one of the filter before it (the last filter's ✕),
        else on empty_focus (no filters left)."""
        if not name:
            return
        names = [name]
        num = next((p for p in name.split() if p.isdigit()), None)
        if num is not None and int(num) > 1:
            names.append(name.replace(num, str(int(num) - 1), 1))
        for n in names:
            w = next((c for c in self.findChildren(QWidget) if c.accessibleName() == n and c.isVisibleTo(self)), None)
            if w is not None:
                w.setFocus(Qt.OtherFocusReason)
                return
        if self.empty_focus is not None and self.empty_focus.isVisible():
            self.empty_focus.setFocus(Qt.OtherFocusReason)

    def _edited(self):
        self.changed.emit()

    def delete(self, i, x=True):
        """✕ (and the EQ graph's handle menu, Remove: x False): filter i off the list, said with Undo, which puts that
        filter back in its place (UI-RULES 20: it came back only with Undo all, which also lost every other edit)."""
        if x:  # (the focus on the ✕ clicked, which a click doesn't give a tool button: after the rebuild it is on the
            # next filter's ✕ (rebuild), so the message shows at the filters, not at a control far from them)
            w = next((c for c in self.findChildren(QToolButton) if c.accessibleName() == f"Remove filter {i + 1}"
                      and c.isVisibleTo(self)), None)
            if w is not None:
                w.setFocus(Qt.MouseFocusReason)
        filters = self.filters
        f = filters.pop(i)
        before = filters[i - 1] if i > 0 else None
        removals = self._removals
        self.rebuild()
        self._edited()

        def put_back():
            # (another EQ shown since, or the list refilled in place by Undo all: this filter isn't one of its own)
            if self.filters is not filters or self._removals != removals:
                return
            # (after the filter that was before it, found as that very filter: Sort may have moved both since)
            if before is None:
                at = 0
            else:
                at = next((n + 1 for n, g in enumerate(filters) if g is before), len(filters))
            filters.insert(at, f)
            self.rebuild()
            self._edited()
        self.say(f"Removed filter {i + 1}", undo=put_back)

    def forget_removed(self):
        """The Undo of each filter removed so far does nothing: the caller refilled the list in place (Undo all), so
        putting a removed filter back would show it twice."""
        self._removals += 1

    # ---------------------------------------------------------------- the table
    def _build_table(self):
        t = self.table
        t.setRowCount(0)
        for i, f in enumerate(self.filters):
            t.insertRow(i)
            on = QCheckBox()
            on.setAccessibleName(f"Filter {i + 1} on")
            on.setChecked(f.get("enabled", True) is not False)
            on.toggled.connect(lambda v, f=f, i=i: (f.__setitem__("enabled", v), self._dim(i), self._edited()))
            on.installEventFilter(self)  # (its row into the table's sight when Tab gives it the focus: eventFilter)
            cell = QWidget()
            cl = QHBoxLayout(cell)
            cl.setContentsMargins(11, 0, 0, 0)  # (under its heading, “On”: the headings' room at the sides, 11 px)
            cl.addWidget(on)
            t.setCellWidget(i, 0, cell)
            num = QLabel(str(i + 1))
            num.setAlignment(Qt.AlignCenter)
            t.setCellWidget(i, 1, num)
            typ = SearchCombo()
            for k, name in TYPES:
                typ.addItem(name, k)
            typ.sort_items(pinned=1)  # ("Peak" on top, the user's ask: TYPES starts with it)
            typ.setCurrentIndex(max(0, typ.findData(f.get("type", "PK"))))
            typ.setAccessibleName(f"Filter {i + 1} type")
            typ.activated.connect(lambda _x, f=f, typ=typ: (f.__setitem__("type", typ.currentData()), self._edited()))
            t.setCellWidget(i, 2, typ)
            for c, key in ((3, "freq"), (4, "gain"), (5, "q")):
                box = QLineEdit(number_text(f[key]))
                box.setAccessibleName(f"Filter {i + 1} " + {"freq": "frequency (Hz)", "gain": "gain (dB)", "q": "Q"}[key])
                box.setAlignment(Qt.AlignCenter)
                lim = self.limits.text("edit." + key)
                box.setToolTip(f"Allowed: {lim}" if lim else "")
                box.textEdited.connect(lambda text, f=f, key=key, box=box: self._typed(f, key, box))
                box.editingFinished.connect(lambda f=f, key=key, box=box: self._edit_finished(f, key, box))
                t.setCellWidget(i, c, box)
            x = QToolButton()
            theme.mark(x, quiet=True)  # (a row's ✕: every list's one look, UI-RULES 18)
            x.setText("✕")
            # (no tooltip: the text survey, 2026-11-24. In every list ✕ removes the item. The name is for a screen
            # reader, and the editor finds the control by it after a rebuild)
            x.setAccessibleName(f"Remove filter {i + 1}")
            x.clicked.connect(lambda _=False, i=i: self.delete(i))
            t.setCellWidget(i, 6, x)
            self._dim(i)
        for i in range(t.rowCount()):  # (in the theme's sizes before the columns are sized to them)
            for c in (0, 6):
                t.cellWidget(i, c).ensurePolished()
        for c in (0, 1, 6):
            t.resizeColumnToContents(c)
        t.resizeRowsToContents()
        rows = sum(t.rowHeight(i) for i in range(t.rowCount())) or 44  # (no filters: room for the line that says so)
        need = t.horizontalHeader().height() + rows + 2 * t.frameWidth() + 2
        height = min(TABLE_MOST, need)
        self._rows_scroll = need > height  # (more rows than its height: the bar up and down needs its room)
        t.setFixedHeight(height)
        self._fit_width()
        self.stack.setFixedHeight(height)  # (as tall as the table: the Sliders view's height left no empty band)
        self.empty.refresh()
        # (the new rows' controls directly after the table in the Tab sequence, row by row: Qt puts new controls at
        # the end of the window's sequence, after the controls under the table)
        tab_order(t)

    def eventFilter(self, obj, ev):
        """Tab gave the focus to a row's On box: the table shows that row (with more rows than its height, the box
        was out of its sight). Qt does this for a control that is a cell's own widget, as the row's other controls
        are; the On box is in a holder, for its place under its heading. Not for a click: the row would move under
        the pointer."""
        if ev.type() == QEvent.FocusIn and ev.reason() in (Qt.TabFocusReason, Qt.BacktabFocusReason):
            self.table.setCurrentIndex(self.table.indexAt(obj.parentWidget().geometry().center()))
        return False

    def _fit_width(self):
        """The table as wide as its columns, and the bar up and down when its rows need one (_build_table)."""
        t = self.table
        bar = t.style().pixelMetric(QStyle.PM_ScrollBarExtent, None, t) if getattr(self, "_rows_scroll", False) else 0
        t.setFixedWidth(t.horizontalHeader().length() + 2 * t.frameWidth() + 2 + bar)

    def _dim(self, i):
        off = self.filters[i].get("enabled", True) is False
        for c in range(1, 6):
            w = self.table.cellWidget(i, c)
            if w:
                w.setEnabled(not off)

    @staticmethod
    def _read(box):
        try:
            return float(box.text().replace(",", "."))
        except ValueError:
            return None

    def _mark(self, box, msg):
        """A box red with the problem as its tooltip (msg), or as usual again (None). The usual tooltip (the limits;
        in the Sliders view the filter too) is kept on the box while the problem shows, and put back with the next
        correct value: before 2026-11-24 the problem stayed as the tooltip of a correct value."""
        box.setProperty("bad", True if msg else None)
        box.style().unpolish(box)
        box.style().polish(box)
        usual = box.property("usual_tip")
        if msg:
            if usual is None:  # (not a second problem in a row: then the tooltip is the first problem's message)
                box.setProperty("usual_tip", box.toolTip())
            box.setToolTip(msg)
        elif usual is not None:
            box.setToolTip(usual)
            box.setProperty("usual_tip", None)

    def _typed(self, f, key, box):
        v = self._read(box)
        problem = ("range", "Enter a number") if v is None else self.limits.check("edit." + key, v, lambda p: None)
        if problem:
            self._mark(box, problem[1])
            return
        self._mark(box, None)
        f[key] = int(v) if key == "freq" and v == int(v) else v
        self._edited()

    def _edit_finished(self, f, key, box):
        v = self._read(box)
        if v is not None and self.limits.check("edit." + key, v, lambda p: None):
            c = self.limits.clamp("edit." + key, v)
            f[key] = c
            self.say(f"Adjusted to {number_text(c)} (allowed: {self.limits.text('edit.' + key)})")
            self._edited()
        box.setText(number_text(f[key]))
        self._mark(box, None)

    def knobs(self):
        """The Sliders view's knobs, filter after filter: its frequency's, then its Q's."""
        return [k for pair in getattr(self, "_knobs", []) for k in pair.values()]

    def _turned(self, f, key, box, knob):
        """A knob of the Sliders view turned: its filter's value, shown in its box."""
        v = knob.number()
        f[key] = int(v) if key == "freq" and v == int(v) else v
        box.setText(number_text(f[key]))
        self._mark(box, None)
        self._edited()

    # ---------------------------------------------------------------- the sliders
    def _build_sliders(self):
        """The Sliders view, as a graphic EQ (the user's ask, 2026-10-27: more polished): the dB at the left and a line
        across at each, every filter a column (its number as on the EQ graph, its gain, its slider filled from 0 dB,
        a knob and a box for its frequency and for its Q, its type, on and ✕), the pre-amp's column first (set for
        you)."""
        holder = _SliderGrid()
        g = QGridLayout(holder)
        g.setContentsMargins(4, 6, 12, 6)
        g.setHorizontalSpacing(8)
        g.setVerticalSpacing(6)
        lim = self.limits.of("edit.gain") or {"min": -36, "max": 35}
        top = max(12.0, *(abs(f["gain"]) * 1.2 for f in self.filters)) if self.filters else 12.0
        top = float(min(top, max(abs(lim["min"]), lim["max"])))
        top = max(6.0, (int(top + 5.999) // 6) * 6)  # (a whole number of the scale's steps: its lines at the ends)
        # rows: 0 the numbers, 1 the gain, 2 the sliders (the scale at their left), 3 the knobs of frequency and Q
        # (each names itself: "Hz", "Q") with their boxes, 4 type, 5 on and ✕
        for row, name in ((1, "Gain (dB)"), (4, "Type"), (5, "On")):
            lab = QLabel(name)
            theme.mark(lab, role="muted")
            g.addWidget(lab, row, 0, Qt.AlignRight | Qt.AlignVCenter)
        holder.scale = _Scale(top)
        g.addWidget(holder.scale, 2, 0, Qt.AlignRight)
        # the pre-amp's own column ("set for you": it follows the filters)
        cap = QLabel("Pre-amp<br>automatic")  # ("automatic" under its name: its column's title, not a row's value)
        cap.setTextFormat(Qt.RichText)
        cap.setAlignment(Qt.AlignCenter)
        theme.mark(cap, role="muted")
        g.addWidget(cap, 0, 1, Qt.AlignHCenter)
        self.pre_label = pre = QLabel(self.preamp_text)
        pre.setAlignment(Qt.AlignCenter)
        theme.mark(pre, role="muted")
        g.addWidget(pre, 1, 1)
        self.pre_meter = _Meter(top)
        self.pre_meter.set_value(self._read_db(self.preamp_text))
        g.addWidget(self.pre_meter, 2, 1, Qt.AlignHCenter)
        # (set apart from the filters by a line and room on its sides, so its bar reads as a meter: Gemini's finding 19)
        g.setColumnMinimumWidth(1, max(cap.sizeHint().width(), COLUMN_W) + 2 * PRE_ROOM)
        holder.apart = 1
        self.slider_vals = []
        self._slider_rows = []  # (per filter: its gain's words, its slider, its frequency and Q boxes: show_values)
        self._knobs = []        # (per filter: {"freq": its knob, "q": its knob})
        eq = theme.graph_colours()["eq"]
        for i, f in enumerate(self.filters):
            col = i + 2
            on = f.get("enabled", True) is not False
            # (its number as the EQ graph's handle has it: the EQ's dot, hollow when switched off, and the number)
            num = QLabel(f"<span style='color:{eq if on else theme.tokens()['muted']}'>{'●' if on else '○'}</span>"
                         f"&nbsp;{i + 1}")
            num.setTextFormat(Qt.RichText)
            theme.mark(num, role="muted")
            num.setAccessibleName(f"Filter {i + 1}")
            g.addWidget(num, 0, col, Qt.AlignHCenter)
            val = QLabel(f"{f['gain']:+.1f}")
            val.setObjectName("eqwGainValue")  # (semibold: theme_sheet's eq_windows)
            val.setAlignment(Qt.AlignCenter)
            if not on:
                theme.mark(val, role="muted")
            g.addWidget(val, 1, col)
            s = _Slider()
            s.setObjectName("eqwGain")
            s.setAccessibleName(f"Filter {i + 1} gain (dB)")
            s.setRange(int(round(-top * 10)), int(round(top * 10)))
            s.setValue(int(round(f["gain"] * 10)))
            s.setSingleStep(1)
            s.setPageStep(10)
            s.setEnabled(on)
            s.setToolTip(f"Filter {i + 1} gain · double-click: 0 dB · arrow keys: ±0.1 dB")
            s.valueChanged.connect(lambda v, f=f, val=val: (f.__setitem__("gain", round(v / 10, 1)),
                                                             val.setText(f"{v / 10:+.1f}"), self._edited()))
            g.addWidget(s, 2, col, Qt.AlignHCenter)
            holder.last = s
            # (frequency and Q: a knob each, side by side, and under it its box, typed in as in the table, with the
            # same limits. The two knobs are made first: Tab goes through them, then through the boxes)
            part = QWidget()
            kg = QGridLayout(part)
            kg.setContentsMargins(0, 0, 0, 0)
            kg.setHorizontalSpacing(6)
            kg.setVerticalSpacing(2)
            knobs, boxes = {}, {}
            for c, (key, unit, what) in enumerate((("freq", "Hz", "frequency"), ("q", "Q", "Q"))):
                lab = QLabel(unit)
                theme.mark(lab, role="muted")
                kg.addWidget(lab, 0, c, Qt.AlignHCenter)
                span = self.limits.of("edit." + key) or KNOB_SPAN[key]
                knob = _Knob(span["min"], span["max"])
                knob.set_number(f[key])
                knob.setAccessibleName(f"Filter {i + 1} {what} knob")
                knob.setToolTip(f"Filter {i + 1} {what} · drag up or down · arrow keys: 1 step")
                knob.setEnabled(on)
                kg.addWidget(knob, 1, c, Qt.AlignHCenter)
                knobs[key] = knob
            for c, key in enumerate(("freq", "q")):
                box = QLineEdit(number_text(f[key]))
                box.setAccessibleName(f"Filter {i + 1} " + ("frequency (Hz)" if key == "freq" else "Q"))
                box.setAlignment(Qt.AlignCenter)
                box.setFixedWidth(KNOB_BOX_W)
                lim_text = self.limits.text("edit." + key)
                # (the unit is in the limits: "Filter 2 frequency (20 to 20000 Hz)")
                box.setToolTip(f"Filter {i + 1} {'frequency' if key == 'freq' else 'Q'}"
                               + (f" ({lim_text})" if lim_text else ""))
                box.textEdited.connect(lambda text, f=f, key=key, box=box: self._typed(f, key, box))
                box.editingFinished.connect(lambda f=f, key=key, box=box: self._edit_finished(f, key, box))
                box.setEnabled(on)
                kg.addWidget(box, 2, c, Qt.AlignHCenter)
                boxes[key] = box
                knob = knobs[key]
                knob.valueChanged.connect(lambda _v, f=f, key=key, box=box, knob=knob: self._turned(f, key, box, knob))
                # (after the two above: the knob follows a value typed)
                box.textEdited.connect(lambda _t, f=f, key=key, knob=knob: knob.set_number(f[key]))
                box.editingFinished.connect(lambda f=f, key=key, knob=knob: knob.set_number(f[key]))
            g.addWidget(part, 3, col, Qt.AlignHCenter)
            self._slider_rows.append((val, s, boxes["freq"], boxes["q"]))
            self._knobs.append(knobs)
            typ = _TypeBox()
            for k, name in TYPES:
                typ.addItem(name, k)
            typ.sort_items(pinned=1)
            typ.setCurrentIndex(max(0, typ.findData(f.get("type", "PK"))))
            # (the type, the tick box and the ✕ of a column have no tooltip: the text survey, 2026-11-24. The labels
            # at the left end of the rows name them. Their accessible names stay)
            typ.setAccessibleName(f"Filter {i + 1} type")
            typ.activated.connect(lambda _x, f=f, typ=typ: (f.__setitem__("type", typ.currentData()), self._edited()))
            typ.setEnabled(on)
            g.addWidget(typ, 4, col, Qt.AlignHCenter)
            foot = QWidget()
            fl = QHBoxLayout(foot)
            fl.setContentsMargins(0, 0, 0, 0)
            fl.setSpacing(2)
            tick = QCheckBox()
            tick.setChecked(on)
            tick.setAccessibleName(f"Filter {i + 1} on")
            # (as wide as its square: a tick box keeps room for words at its right also when it has none, and the
            # tick and the ✕ were 9 px left of the slider's line; the user, 2026-12-02)
            tick.ensurePolished()
            opt = QStyleOptionButton()
            opt.initFrom(tick)
            tick.setFixedWidth(tick.style().subElementRect(QStyle.SE_CheckBoxIndicator, opt, tick).width())
            tick.toggled.connect(lambda v, f=f: (f.__setitem__("enabled", v), self._edited(),
                                                 QTimer.singleShot(0, self.rebuild)))  # (not inside its own signal)
            fl.addWidget(tick)
            x = QToolButton()
            theme.mark(x, quiet=True)
            x.setText("✕")
            x.setAccessibleName(f"Remove filter {i + 1}")
            x.clicked.connect(lambda _=False, i=i: self.delete(i))
            fl.addWidget(x)
            # (the ✕ is in the middle of a button wider than the tick box: room at the left, half as wide as the
            # difference, so the square and the ✕ are as far from the slider's line each)
            x.ensurePolished()
            fl.insertSpacing(0, max(0, x.sizeHint().width() - tick.width()) // 2)
            g.addWidget(foot, 5, col, Qt.AlignHCenter)
        # (the columns start at the left, each as wide as its parts, and the room left over is after the last: the
        # user, 2026-12-02. They shared the card's width before: one filter was in the middle, far from its dB scale)
        g.setColumnStretch(len(self.filters) + 2, 1)
        self.sliders_empty = None
        if not self.filters:  # (the table's gray line, in the room right of the pre-amp: the view was blank there)
            from ui.window_parts import EmptyText
            room = QWidget()
            g.addWidget(room, 0, 2, 6, 1)
            g.setColumnStretch(2, 1)
            self.sliders_empty = EmptyText(room, EMPTY, count=lambda: len(self.filters))
        self.sliders_scroll.setWidget(holder)
        tab_order(self.sliders_scroll)  # (the new columns' controls directly after the view, as _build_table's rows)
        self._fit_sliders()

    def _fit_sliders(self):
        """The Sliders view as high as its rows, and its sideways scroll bar when it shows (the UI audit, 2026-11-08:
        an empty band was under them)."""
        holder = self.sliders_scroll.widget()
        if holder is None or self.view() != "sliders":
            return
        need = holder.sizeHint().height() + 2 * self.sliders_scroll.frameWidth()
        if holder.sizeHint().width() > self.sliders_scroll.viewport().width() > 0:
            need += self.sliders_scroll.horizontalScrollBar().sizeHint().height()
        need = min(need, SLIDERS_HEIGHT)
        self.sliders_scroll.setFixedHeight(need)
        self.stack.setFixedHeight(need)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._fit_sliders()

    @staticmethod
    def _read_db(text):
        """A pre-amp's words ("-6.6") as dB; 0 when they aren't a number."""
        try:
            return float(str(text).replace("−", "-").replace(",", "."))
        except ValueError:
            return 0.0

    def show_values(self):
        """Every filter's values shown again where they are (a filter dragged on the EQ graph): nothing made again and
        no edit said (a box being typed in is left as it is)."""
        if self.view() == "sliders":
            for f, knobs in zip(self.filters, getattr(self, "_knobs", [])):
                for key, knob in knobs.items():
                    knob.set_number(f[key])
            for f, (val, s, fbox, qbox) in zip(self.filters, getattr(self, "_slider_rows", [])):
                with QSignalBlocker(s):
                    if s.minimum() <= round(f["gain"] * 10) <= s.maximum():
                        s.setValue(int(round(f["gain"] * 10)))
                val.setText(f"{f['gain']:+.1f}")
                for box, key in ((fbox, "freq"), (qbox, "q")):
                    if box is not None and not box.hasFocus():
                        box.setText(number_text(f[key]))
            return
        t = self.table
        for i, f in enumerate(self.filters[:t.rowCount()]):
            for c, key in ((3, "freq"), (4, "gain"), (5, "q")):
                box = t.cellWidget(i, c)
                if box is not None and not box.hasFocus():
                    box.setText(number_text(f[key]))

    def set_preamp_text(self, text):
        self.preamp_text = text
        if getattr(self, "pre_label", None) is not None and self.view() == "sliders":
            self.pre_label.setText(text)
            self.pre_meter.set_value(self._read_db(text))


# ---------------------------------------------------------------- the sliders' own parts, drawn in the theme's colours
THUMB_R = 9              # (the thumb's radius: 18 px across, as every slider's in the app, theme_sheet's sliders)
TRACK_PAD = THUMB_R + 3  # (room at the track's ends for the thumb)
SLIDER_H = 210           # (a gain slider's height, its scale's and the pre-amp's alike: their dB at one height)
COLUMN_W = 2 * THUMB_R + 14
PRE_ROOM = 8             # (px more at each side of the pre-amp's column, before the line that sets it apart)


def _track(h):
    """(top, bottom): where a slider's track runs in a part h px tall."""
    return TRACK_PAD, max(TRACK_PAD + 1, h - TRACK_PAD)


def _y_of(v, lo, hi, h):
    """Where a value v (lo to hi) is on a track h px tall: hi at the top."""
    top, bot = _track(h)
    return top + (hi - min(hi, max(lo, v))) / ((hi - lo) or 1) * (bot - top)


def ticks(top):
    """The dB marked on the scale and across the sliders (±top): every 6 dB (every 12 past ±24), 0 among them."""
    step = 6 if top <= 24 else 12
    n = int(top // step)
    return [k * step for k in range(-n, n + 1)]


def _draw_bar(p, cx, y0, y1, colour):
    """A track's or a fill's 4 px bar from y0 to y1 (rounded ends)."""
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(colour))
    p.drawRoundedRect(QRectF(cx - 2, min(y0, y1), 4, max(abs(y1 - y0), 0.01)), 2, 2)


class _Slider(QSlider):
    """A filter's gain slider, as Windows 11's (the app's sliders: a 4 px track, a round thumb with the accent inside,
    bigger while pointed at), filled from 0 dB to its value, so a boost and a cut read at a glance; switched off, grey.
    A click on its track moves the thumb there (on the thumb, it keeps its place under the pointer); double-click puts
    it at 0 dB; the arrow keys and the wheel as any slider's (0.1 dB a step). Its keyboard focus: a ring round the
    thumb."""

    def __init__(self):
        super().__init__(Qt.Vertical)
        self.setAttribute(Qt.WA_Hover)
        self.setFixedSize(COLUMN_W, SLIDER_H)
        self.setProperty("ownFocus", True)  # (the ring round its thumb: no focus frame round it, ui\focus_frame.py)
        self._grab = None
        self._keys = False

    def _y(self, v):
        return _y_of(v, self.minimum(), self.maximum(), self.height())

    def _value_at(self, y):
        top, bot = _track(self.height())
        frac = min(1.0, max(0.0, (y - top) / ((bot - top) or 1)))
        return int(round(self.maximum() - frac * (self.maximum() - self.minimum())))

    def paintEvent(self, _e):
        t = theme.tokens()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        cx = self.width() / 2
        top, bot = _track(self.height())
        on = self.isEnabled()
        _draw_bar(p, cx, top, bot, t["strong"] if on else t["track"])
        y0, yv = self._y(0), self._y(self.value())
        if on and abs(yv - y0) >= 1:
            _draw_bar(p, cx, y0, yv, t["accent"])
        p.setPen(QPen(QColor(t["stroke"]), 1))
        p.setBrush(QColor(t["thumb"]))
        p.drawEllipse(QPointF(cx, yv), THUMB_R, THUMB_R)
        inner = 4 if self.isSliderDown() else 6 if on and self.underMouse() else 5  # (Windows 11's: as pointed, pressed)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(t["accent"] if on else t["disabled"]))
        p.drawEllipse(QPointF(cx, yv), inner, inner)
        if self.hasFocus() and self._keys:
            p.setPen(QPen(QColor(t["ink"]), 1.5))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(QPointF(cx, yv), THUMB_R + 3, THUMB_R + 3)
        p.end()

    def focusInEvent(self, e):
        self._keys = e.reason() in (Qt.TabFocusReason, Qt.BacktabFocusReason)
        super().focusInEvent(e)

    def keyPressEvent(self, e):
        self._keys = True  # (the arrow keys: its focus shown from now on)
        super().keyPressEvent(e)

    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton or not self.isEnabled():
            super().mousePressEvent(e)
            return
        y, yv = e.position().y(), self._y(self.value())
        self._grab = y - yv if abs(y - yv) <= THUMB_R + 2 else 0.0
        self._keys = False
        self.setFocus(Qt.MouseFocusReason)
        self.setSliderDown(True)
        self.setValue(self._value_at(y - self._grab))
        self.update()
        e.accept()

    def mouseMoveEvent(self, e):
        if self._grab is None:
            super().mouseMoveEvent(e)
            return
        self.setValue(self._value_at(e.position().y() - self._grab))
        e.accept()

    def mouseReleaseEvent(self, e):
        if self._grab is None:
            super().mouseReleaseEvent(e)
            return
        self._grab = None
        self.setSliderDown(False)
        self.update()
        e.accept()

    def mouseDoubleClickEvent(self, e):
        self.setValue(0)


KNOB_D = 52        # (px: a knob's part, with room round its arc for the thumb and the ring of its keyboard focus)
KNOB_PAD = 9
KNOB_THUMB = 6     # (the thumb's radius: smaller than a slider's, on an arc 34 px across)
KNOB_STEPS = 600   # (a knob's whole turn; an arrow key goes one: 1.2 % of a frequency)
KNOB_DRAG = 2      # (steps for each px dragged up or down: the whole turn in 300 px)
KNOB_BOX_W = 62    # (px: the box under a knob; "20000" shows whole)
KNOB_SPAN = {"freq": {"min": 20, "max": 20000}, "q": {"min": 0.03, "max": 27}}  # (with no limits given: the app's)


class _Knob(QAbstractSlider):
    """A filter's frequency or Q as a knob, in the look of the gain's slider: an arc of three quarters of a circle,
    filled from its lowest value to the thumb. Its values are spaced evenly in ratio (each step the same per cent, as
    a frequency axis), with 3 significant digits. Drag it up or down (not round: a short arc is hard to follow with
    the mouse); the wheel and the arrow keys as any slider's. Its keyboard focus: a ring round the thumb."""

    def __init__(self, lo, hi):
        super().__init__()
        self.lo, self.hi = float(lo), float(hi)
        self.setRange(0, KNOB_STEPS)
        self.setSingleStep(1)
        self.setPageStep(20)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAttribute(Qt.WA_Hover)
        self.setFixedSize(KNOB_D, KNOB_D)
        self.setProperty("ownFocus", True)  # (the ring round its thumb, as _Slider's)
        self._from = None
        self._keys = False

    def number(self):
        """The value it shows."""
        v = float(f"{self.lo * (self.hi / self.lo) ** (self.value() / KNOB_STEPS):.3g}")
        return min(self.hi, max(self.lo, v))

    def set_number(self, v):
        """Shows v (a value typed, or dragged on the EQ graph): the nearest step, with nothing said. A value that its
        step shows already leaves it there: a step back and forth through 3 digits could land beside it."""
        if v != self.number():
            frac = math.log(min(self.hi, max(self.lo, float(v))) / self.lo) / math.log(self.hi / self.lo)
            with QSignalBlocker(self):
                self.setValue(int(round(frac * KNOB_STEPS)))
        self.update()

    def paintEvent(self, _e):
        t = theme.tokens()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        on = self.isEnabled()
        cx, cy, r = self.width() / 2, self.height() / 2, self.width() / 2 - KNOB_PAD
        arc = QRectF(cx - r, cy - r, 2 * r, 2 * r)
        frac = self.value() / KNOB_STEPS
        pen = QPen(QColor(t["strong"] if on else t["track"]), 4)
        pen.setCapStyle(Qt.RoundCap)
        p.setBrush(Qt.NoBrush)
        p.setPen(pen)
        p.drawArc(arc, 225 * 16, -270 * 16)  # (from the lower left, over the top, to the lower right)
        if on and frac > 0:
            pen.setColor(QColor(t["accent"]))
            p.setPen(pen)
            p.drawArc(arc, 225 * 16, int(round(-270 * 16 * frac)))
        a = math.radians(225 - 270 * frac)
        at = QPointF(cx + r * math.cos(a), cy - r * math.sin(a))
        p.setPen(QPen(QColor(t["stroke"]), 1))
        p.setBrush(QColor(t["thumb"]))
        p.drawEllipse(at, KNOB_THUMB, KNOB_THUMB)
        inner = 2.5 if self.isSliderDown() else 4 if on and self.underMouse() else 3.2
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(t["accent"] if on else t["disabled"]))
        p.drawEllipse(at, inner, inner)
        if self.hasFocus() and self._keys:
            p.setPen(QPen(QColor(t["ink"]), 1.5))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(at, KNOB_THUMB + 3, KNOB_THUMB + 3)
        p.end()

    def focusInEvent(self, e):
        self._keys = e.reason() in (Qt.TabFocusReason, Qt.BacktabFocusReason)
        super().focusInEvent(e)

    def keyPressEvent(self, e):
        self._keys = True
        super().keyPressEvent(e)

    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton:
            super().mousePressEvent(e)
            return
        self._from = (e.position().y(), self.value())
        self._keys = False
        self.setFocus(Qt.MouseFocusReason)
        self.setSliderDown(True)
        self.update()
        e.accept()

    def mouseMoveEvent(self, e):
        if self._from is None:
            super().mouseMoveEvent(e)
            return
        y0, v0 = self._from
        self.setValue(int(round(v0 + (y0 - e.position().y()) * KNOB_DRAG)))
        e.accept()

    def mouseReleaseEvent(self, e):
        if self._from is None:
            super().mouseReleaseEvent(e)
            return
        self._from = None
        self.setSliderDown(False)
        self.update()
        e.accept()


class _TypeBox(SearchCombo):
    """A slider column's type: as wide as the type it shows, not the longest one ("High shelf"). With "Low shelf" and
    "High shelf" in full, six columns as wide as the longest were wider than the card: a sideways scroll bar."""

    def __init__(self):
        super().__init__()
        self.currentIndexChanged.connect(lambda _i: self.updateGeometry())

    def sizeHint(self):
        s, fm = super().sizeHint(), self.fontMetrics()
        widest = max((fm.horizontalAdvance(self.itemText(i)) for i in range(self.count())), default=0)
        return QSize(s.width() - widest + fm.horizontalAdvance(self.currentText()), s.height())

    def minimumSizeHint(self):
        return self.sizeHint()


class _Meter(QWidget):
    """The pre-amp's column: a slider's empty track, filled from 0 dB down to the pre-amp (set for you: no thumb)."""

    def __init__(self, top):
        super().__init__()
        self.top, self.value = top, 0.0
        self.setFixedSize(COLUMN_W, SLIDER_H)
        self.setAccessibleName("Pre-amp")

    def set_value(self, db):
        self.value = db
        self.update()

    def paintEvent(self, _e):
        t = theme.tokens()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        cx = self.width() / 2
        top, bot = _track(self.height())
        _draw_bar(p, cx, top, bot, t["track"])
        y0, yv = (_y_of(v, -self.top, self.top, self.height()) for v in (0, self.value))
        if abs(yv - y0) >= 1:
            _draw_bar(p, cx, y0, yv, t["muted"])
        p.end()


class _Scale(QWidget):
    """The sliders' dB at their left: every mark the lines across them have (ticks), 0 among them."""

    def __init__(self, top):
        super().__init__()
        self.top = top
        self.setFixedHeight(SLIDER_H)

    def sizeHint(self):
        # (measured when it's laid out, in the font it's drawn in: measured as it was made, "+12" was cut at its left)
        return QSize(QFontMetrics(self.font()).horizontalAdvance("−24") + 8, SLIDER_H)

    def minimumSizeHint(self):
        return self.sizeHint()

    def y_of(self, db):
        return _y_of(db, -self.top, self.top, self.height())

    def paintEvent(self, _e):
        t = theme.tokens()
        p = QPainter(self)
        p.setPen(QColor(t["muted"]))
        fm = p.fontMetrics()
        for db in ticks(self.top):
            words = f"{db:+d}" if db else "0"
            y = self.y_of(db)
            p.drawText(QRectF(0, y - fm.height() / 2, self.width() - 4, fm.height()), Qt.AlignRight | Qt.AlignVCenter,
                       words.replace("-", "−"))
        p.end()


class _SliderGrid(QWidget):
    """The Sliders view's page: under its parts, a line across at each dB the scale marks (0 dB a little stronger),
    from the scale to the last slider, so the gains can be read and compared as on a graphic EQ."""

    def __init__(self):
        super().__init__()
        self.scale = self.last = self.apart = None

    def divider_x(self):
        """Where the line down after the pre-amp's column is (apart: that column), or None."""
        g = self.layout()
        if self.apart is None or g is None:
            return None
        return g.cellRect(0, self.apart).right() + g.horizontalSpacing() / 2 + 0.5

    def paintEvent(self, _e):
        if self.scale is None:
            return
        t = theme.tokens()
        p = QPainter(self)
        sc = self.scale.geometry()
        x0 = sc.right() + 6
        x1 = self.width() - self.layout().contentsMargins().right() if self.layout() is not None else self.width()
        for db in ticks(self.scale.top):
            y = round(sc.top() + self.scale.y_of(db)) + 0.5
            p.setPen(QPen(QColor(t["stroke"] if db == 0 else t["line"]), 1))
            p.drawLine(QPointF(x0, y), QPointF(x1, y))
        x = self.divider_x()
        if x is not None:
            m = self.layout().contentsMargins()
            p.setPen(QPen(QColor(t["stroke"]), 1))
            p.drawLine(QPointF(x, m.top()), QPointF(x, self.height() - m.bottom()))
        p.end()
