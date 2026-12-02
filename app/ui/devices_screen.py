"""The Devices screen of AutoEQ Studio's window (ui\\window.py): your playback devices (connected ones first, then A to
Z by the name shown; the one playing has the green dot), and
for the one chosen: its profiles, the one on (or Off), adding and taking off profiles, whether Equalizer APO is
installed on it, your name for it (Rename…), Remove (a device that is not connected off the lists, with Undo),
and a line saying whether its EQ really plays (Equalizer APO asked by itself, switcher\\check.py; again when
something changes; check_line() gives that line its words).
DevicesScreen is one part of the window's class (Window, in ui\\window.py, is made of it, ProfilesScreen and
SettingsScreen): a plain class whose methods work on the window, so they use the window's own things (sw, app,
status(), the answers kept in _checks) and the Profiles part's import_files."""
import os
import re
import subprocess

from PySide6.QtCore import QRect, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QFontMetrics, QIcon, QPainter
from PySide6.QtWidgets import (QApplication, QButtonGroup, QFrame, QGroupBox, QHBoxLayout, QLabel,
                               QListWidget, QListWidgetItem, QMenu, QPushButton, QRadioButton,
                               QSizePolicy, QSplitter, QStyle, QStyledItemDelegate, QStyleOptionButton,
                               QStyleOptionViewItem, QStylePainter, QToolButton, QVBoxLayout, QWidget)

from switcher.core import shown
from ui import bubble, icons, placed, theme, theme_tokens
from ui.search_combo import natural_key
from ui.window_parts import EmptyText, ScreenArea, muted, profile_line, warning_card


DOT = Qt.UserRole + 1  # (a device row's dot: "playing", "connected" or "away", ui\\icons.py's DOTS)


class DeviceRows(QStyledItemDelegate):
    """The device list's rows as Windows 11 lists devices: the device's name, and under it where it is and its EQ, a
    little smaller in the secondary colour (each line cut with "…" when the list is narrow; the row's tooltip has both
    whole). The row's own background (pointed at, chosen, the accent's bar beside it) is the list's, as the theme draws
    any list; the colours, the dot's too (green playing, the accent connected, grey not), are the theme's when the row
    is drawn, so they follow light and dark, Windows' accent and its contrast themes. On the chosen row a dot keeps
    3:1 on the row's fill, as on the list: one that wouldn't (a contrast theme's) is in the chosen row's text colour."""

    def paint(self, painter, option, index):
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        widget = opt.widget
        style = widget.style() if widget is not None else QApplication.style()
        margin = style.pixelMetric(QStyle.PM_FocusFrameHMargin, None, widget) + 1  # (as Qt's own rows have it)
        text_rect = style.subElementRect(QStyle.SE_ItemViewItemText, opt, widget).adjusted(margin, 0, -margin, 0)
        icon_rect = style.subElementRect(QStyle.SE_ItemViewItemDecoration, opt, widget)
        name, _, rest = opt.text.replace("\u2028", "\n").partition("\n")  # (Qt hands the line break as U+2028)
        icon = QIcon(opt.icon)  # (a copy: the option's own is emptied next)
        opt.text, opt.icon = "", QIcon()
        style.drawControl(QStyle.CE_ItemViewItem, opt, painter, widget)  # (the background only)
        t = theme.tokens()
        first = t["sel_ink"] if opt.state & QStyle.State_Selected else t["ink"]
        second = t["ink2"] if t["ink2"] != t["ink"] else first  # (a contrast theme: one colour for text)
        big = QFont(opt.font)
        small = QFont(opt.font)
        if big.pointSizeF() > 0:  # (Fluent's caption under its body text: 12 px under 14)
            small.setPointSizeF(big.pointSizeF() * 12 / 14)
        else:
            small.setPixelSize(max(1, round(big.pixelSize() * 12 / 14)))
        m1, m2 = QFontMetrics(big), QFontMetrics(small)
        gap = 2 if rest else 0
        height = m1.height() + (gap + m2.height() if rest else 0)
        top = text_rect.top() + (text_rect.height() - height) // 2
        painter.save()
        kind = index.data(DOT)
        if kind in icons.DOTS:  # (an 8 px dot in the middle of the icon's place, in the theme's colour for it)
            colour = icons.dot_colour(kind, t)
            if opt.state & QStyle.State_Selected and theme_tokens.contrast(colour, t["sel"]) < 3:
                # (on the chosen row, a dot that would melt into its fill is in the row's text colour: in a contrast
                # theme the playing dot is Windows' highlight colour, the chosen row's fill too, and the device
                # playing is the one chosen when Devices opens, so its dot went; its words still say it)
                colour = t["sel_ink"]
            painter.setRenderHint(QPainter.Antialiasing)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(colour))
            c = QRectF(icon_rect).center()
            painter.drawEllipse(QRectF(c.x() - 4, c.y() - 4, 8, 8))
        elif not icon.isNull():
            icon.paint(painter, icon_rect, Qt.AlignCenter)
        painter.setFont(big)
        painter.setPen(QColor(first))
        painter.drawText(QRect(text_rect.left(), top, text_rect.width(), m1.height()), Qt.AlignLeft | Qt.AlignVCenter,
                         m1.elidedText(name, Qt.ElideRight, text_rect.width()))
        if rest:
            painter.setFont(small)
            painter.setPen(QColor(second))
            painter.drawText(QRect(text_rect.left(), top + m1.height() + gap, text_rect.width(), m2.height()),
                             Qt.AlignLeft | Qt.AlignVCenter, m2.elidedText(rest, Qt.ElideRight, text_rect.width()))
        painter.restore()


class ElidedRadio(QRadioButton):
    """A round button whose words end in "…" when its row is too narrow for them (a long profile name), so the row's ✕
    and the card's Rename… stay whole and in view (a name of 60 letters made the panel wider than the window at its
    smallest width, and cut them). text() and the name a screen reader reads stay whole; the tooltip has the whole
    name while it is cut."""

    def __init__(self, text):
        super().__init__(text)
        policy = self.sizePolicy()
        policy.setHorizontalPolicy(QSizePolicy.Preferred)  # (Qt's round button never becomes narrower than its words)
        self.setSizePolicy(policy)

    def minimumSizeHint(self):
        hint = super().sizeHint()
        fm = self.fontMetrics()
        cut = max(0, fm.horizontalAdvance(self.text()) - fm.horizontalAdvance(self.text()[:3] + "…"))
        return QSize(hint.width() - cut, hint.height())

    def _room(self, opt):
        return self.style().subElementRect(QStyle.SE_RadioButtonContents, opt, self).width()

    def is_cut(self):
        opt = QStyleOptionButton()
        self.initStyleOption(opt)
        return self.fontMetrics().horizontalAdvance(self.text()) > self._room(opt)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.setToolTip(self.text() if self.is_cut() else "")

    def paintEvent(self, _e):
        p = QStylePainter(self)
        opt = QStyleOptionButton()
        self.initStyleOption(opt)
        opt.text = self.fontMetrics().elidedText(self.text(), Qt.ElideRight, self._room(opt))
        p.drawControl(QStyle.CE_RadioButton, opt)


def check_line(ok, text):
    """The device's one-line answer from Equalizer APO's check (switcher\\check.explain's words; all of it in the
    tooltip): the first sentence up to its ": " and without a closing "(…)" remark. A profile's name in “ ” is kept
    whole, brackets and all ("Truthear GATe (Diffuse field)" was cut to “Truthear GATe, 2026-10-21). The line is one
    sentence or fragment, so it has no end period (the text survey, 2026-11-24: style.md's rule 4, as the owner typed
    these texts), also when the cut text had a second sentence after it."""
    if ok is None:  # (couldn't ask: "Couldn't ask Equalizer APO: why")
        return text.split(": ")[0]
    names = re.findall(r"“[^”]*”", text)
    masked = re.sub(r"“[^”]*”", "\x00", text)
    first = masked.split(". ")[0].split(": ")[0]
    first = re.sub(r"\s*\([^()]*\)\.?$", "", first).rstrip(".")
    for n in names:
        first = first.replace("\x00", n, 1)
    return first


def device_line(ok, text, line=None):
    """The device's line for an answer of Equalizer APO's check (ok, text): (its words, its tooltip, its look: "good",
    "warn" or "muted"; "warn" shows it as the warning bar). line: the answer without the sentence that the card's own
    warning bar says (a device without APO: switcher\\check.explain's said_on_card): with its configuration right,
    it is a note in gray with no ✓, as the bar above says that EQ won't apply; else the warning bar, with the
    configuration's problem only."""
    if line is not None:
        fine, words = line
        return check_line(fine, words), words, "muted" if fine else "warn"
    return ("✓ " if ok else "") + check_line(ok, text), text, "good" if ok else "warn" if ok is False else "muted"


class DevicesScreen:
    """The Devices screen's part of the window: the list of devices, the chosen one's panel, Rename…, Remove, and the
    line saying whether its EQ plays. A plain class (no __init__, no signals): what it keeps (_checks, _checking,
    _check_after, check_label) is made in Window.__init__."""

    # ---------------------------------------------------------------- Devices
    def _devices_tab(self):
        split = QSplitter()
        self.dev_list = QListWidget()
        self.dev_list.setAccessibleName("Devices")
        self.dev_list.setMinimumWidth(260)
        self.dev_list.setTextElideMode(Qt.ElideRight)  # (a long name ends in "…": its tooltip has it whole)
        self.dev_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.dev_list.setItemDelegate(DeviceRows(self.dev_list))
        self.dev_list.currentItemChanged.connect(self._pick_device)
        # (no devices: one gray line in the list that tells the next step, as every empty list: UI-RULES 21)
        self.dev_empty = EmptyText(self.dev_list, "No playback devices found. Connect one.")
        split.addWidget(self.dev_list)
        self.dev_panel = QWidget()
        self.dev_lay = QVBoxLayout(self.dev_panel)
        # (its title level with the list's top, as every screen's content: Qt's 9 px put it lower, .claude/notes/
        # UI-RULES.md 5; a gap kept from the list beside it)
        self.dev_lay.setContentsMargins(16, 0, 0, 0)
        scroll = ScreenArea()  # (many profiles on a device, or a small window: the panel scrolls, never squeezed)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidget(self.dev_panel)
        split.addWidget(scroll)
        split.setStretchFactor(1, 1)
        split.setSizes([316, 540])
        return split

    def _device_state(self, key):
        d, rec = self.sw.device(key), self.sw.record(key)
        where = "Active" if key == self.sw.playing_key else "Connected" if d and d.connected else "Not connected"
        if self.sw.compare and self.sw.compare["key"] == key:
            return where, "Compare: EQ off"
        if self.sw.trial and self.sw.trial["key"] == key:
            return where, f"5-min preview: {self.sw.trial['name']}"
        name = self.sw.profile_name(rec["active"]) if rec else None
        return where, f"EQ: {name}" if name else "EQ off"

    def render_devices(self):
        self.dev_list.blockSignals(True)
        self.dev_list.clear()
        # (Windows' devices and the ones gone but with profiles: connected ones first, then A to Z by the name shown)
        for key in self.sw.listed():
            rec, d = self.sw.record(key), self.sw.device(key)
            where, eq = self._device_state(key)
            item = QListWidgetItem(f"{shown(rec)}\n{where} · {eq}")
            kind = "playing" if key == self.sw.playing_key else "connected" if d and d.connected else "away"
            item.setIcon(icons.dot(kind))  # (its place in the row; DeviceRows draws it in the colours of the moment)
            item.setData(DOT, kind)
            item.setData(Qt.UserRole, key)
            item.setToolTip(f"{shown(rec)}\n{where} · {eq}" + (f"\nWindows name: {rec['label']}"
                                                                     if rec.get("nickname") else ""))
            self.dev_list.addItem(item)
            if key == self.selected:
                self.dev_list.setCurrentItem(item)
        if self.dev_list.currentItem() is None and self.dev_list.count():
            self.dev_list.setCurrentRow(0)
            self.selected = self.dev_list.currentItem().data(Qt.UserRole)
        self.dev_list.blockSignals(False)
        self.render_device_panel()

    def _pick_device(self, item, _old=None):
        if item:
            self.selected = item.data(Qt.UserRole)
            self.render_device_panel()

    def render_device_panel(self):
        # (the card's control with the focus is made again below: hidden with the old card, it gave the focus to the
        # window's Make an EQ button, where Space opened Make an EQ, 2026-11-13. The new card gives it to the same
        # place: each control that can have the focus has a card_place)
        f = self.focusWidget()
        place = f.property("card_place") if f is not None and self.dev_panel.isAncestorOf(f) else None
        chosen = getattr(self, "_card_chosen", None)
        if chosen and place and (place in ("off", "trial") or place.startswith("profile:")):
            place = chosen  # (an arrow key selects the next round button, and the focus goes with it)
        old_rows = getattr(self, "_card_rows", [])
        if place:  # (the focus off the old parts before they hide: hidden with the focus, each part gave it to the
            self.dev_panel.setFocus(Qt.OtherFocusReason)  # next control, and the card scrolled to it, to its end)
        while self.dev_lay.count():  # (the old panel's parts go at once: deleteLater alone waits for the event loop)
            w = self.dev_lay.takeAt(0).widget()
            if w:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        key, lay = self.selected, self.dev_lay
        rec = self.sw.record(key) if key else None
        if not rec:  # (no devices: the list says so, in its middle)
            lay.addStretch(1)
            return
        d = self.sw.device(key)
        head = QFrame()
        theme.mark(head, card=True)
        hl = QHBoxLayout(head)
        hl.setContentsMargins(4, 0, 4, 0)  # (a card frame's padding and these: its words start at a card's inset)
        words = placed(hl, QVBoxLayout(), 1)
        words.setSpacing(2)
        title = QLabel(shown(rec))
        theme.mark(title, role="heading")  # (a card's title: 16 px bold)
        title.setWordWrap(True)
        words.addWidget(title)
        where, _ = self._device_state(key)
        words.addWidget(muted(where + ("" if d else " (not in Windows device list)")
                              + (f" · Windows name: {rec['label']}" if rec.get("nickname") else "")))
        ren = QPushButton("Rename…")
        icons.put(ren, "rename")
        ren.clicked.connect(lambda: self.rename_device(key))
        ren.setProperty("card_place", "rename")
        from ui import help_window
        help_window.tag(ren, "#dev-rename")
        hl.addWidget(ren, 0, Qt.AlignVCenter)
        # (Remove last in its group, 12 px apart with the row's own spacing: UI-RULES 14; ✕ = Remove, UI-RULES 10)
        hl.addSpacing(max(0, 12 - hl.spacing()))
        rem = QPushButton("Remove")
        icons.put(rem, "remove")
        rem.setObjectName("devRemove")  # (the bubble of a refused removal points at it, after the redraw)
        rem.setAccessibleName(f"Remove {shown(rec)} from Devices")
        # (on for a connected device too: a click tells why in a bubble, UI-RULES 25)
        rem.setToolTip("Its profiles stay in Profiles")
        rem.clicked.connect(lambda: self.remove_device(key))
        rem.setProperty("card_place", "remove device")
        help_window.tag(rem, "#dev-remove")
        hl.addWidget(rem, 0, Qt.AlignVCenter)
        lay.addWidget(head)

        if d and not d.apo:
            b = None
            if self.sw.apo.configurator:
                b = QPushButton("Open APO's Configurator")
                icons.put(b, "open_new")
                b.clicked.connect(self.open_configurator)
                b.setProperty("card_place", "configurator")
            warn, _ = warning_card("Equalizer APO isn't installed on this device, so EQ won't apply. Enable it in APO "
                                   "Configurator, then restart Windows.", b)
            lay.addWidget(warn)

        box = QGroupBox("EQ for this device")
        bl = QVBoxLayout(box)
        # (its EQ off for now, to compare: a bar at the window's top, as a trial's, says so and brings it back,
        # UI-RULES 23; a yellow card here pushed the choices down)
        c = self.sw.compare if self.sw.compare and self.sw.compare["key"] == key else None
        trying = self.sw.trial if self.sw.trial and self.sw.trial["key"] == key else None
        group = QButtonGroup(box)
        off = QRadioButton("Off")
        off.setChecked(rec["active"] is None and not trying)
        off.toggled.connect(lambda on: on and self._card_choose("off", key, None))
        off.setProperty("card_place", "off")
        group.addButton(off)
        bl.addWidget(off)

        def two_lines(row, rb, data):
            col = placed(row, QVBoxLayout(), 1)
            col.setSpacing(0)
            col.addWidget(rb)
            note = muted(data)
            theme.mark(note, small=True)
            note.setContentsMargins(26, 0, 0, 2)  # (under the name, not under the round button)
            col.addWidget(note)
        if trying:  # (selecting a profile ends the 5 minutes, as in the tray menu: switcher's set_active)
            rb = ElidedRadio(f"5-min preview: {trying['name']}")
            rb.setChecked(True)
            rb.setProperty("card_place", "trial")
            group.addButton(rb)
            # (no gray note under it: the bar at the window's top shows the time, Keep it and Don't keep it, and
            # the message after the start tells where they are; the note went with the text survey, 2026-11-24)
            bl.addWidget(rb)
        for pid in rec["profiles"]:
            p = self.sw.profiles().get(pid)
            row = QHBoxLayout()
            rb = ElidedRadio(p["name"])
            rb.setChecked(rec["active"] == pid and not trying)
            rb.toggled.connect(lambda on, pid=pid: on and self._card_choose(f"profile:{pid}", key, pid))
            rb.setProperty("card_place", f"profile:{pid}")
            group.addButton(rb)
            two_lines(row, rb, profile_line(p) + ("  (missing from APO folder)" if
                                                  self.sw.profile_missing(pid) else ""))
            # (Rename… of Profiles, here too: the user, 2026-12-01. Its symbol alone, as the row's ✕ is: a row of
            # each profile with words on its buttons made the card as wide as its longest name and two buttons)
            r = QToolButton()
            theme.mark(r, quiet=True)
            icons.put(r, "rename")
            r.setToolTip("Rename…")
            r.setAccessibleName(f"Rename {p['name']}")
            r.clicked.connect(lambda _=False, pid=pid: self.rename_profile_here(pid))
            r.setProperty("card_place", f"rename:{pid}")
            help_window.tag(r, "#dev-eq-rename")
            row.addWidget(r, 0, Qt.AlignVCenter)
            x = QToolButton()
            theme.mark(x, quiet=True)  # (a row's ✕: every list's one look, UI-RULES 18)
            x.setText("✕")
            x.setToolTip("Remove from this device. It stays in Profiles.")  # (✕ = Remove: UI-RULES 10, 16)
            x.setAccessibleName(f"Remove {p['name']} from this device")
            x.clicked.connect(lambda _=False, pid=pid: self.remove_profile_from_device(key, pid))
            x.setProperty("card_place", f"remove:{pid}")
            row.addWidget(x, 0, Qt.AlignVCenter)
            holder = QWidget()
            holder.setLayout(row)
            row.setContentsMargins(0, 0, 0, 0)
            bl.addWidget(holder)
        add = QPushButton("Add a profile")  # (its menu's chevron: every menu button's, the theme's buttons part)
        icons.put(add, "add")
        menu = QMenu(add)
        others = [(pid, p) for pid, p in self.sw.profiles().items() if pid not in rec["profiles"]]
        for pid, p in sorted(others, key=lambda x: natural_key(x[1]["name"])):  # (UI-RULES 22)
            menu.addAction(p["name"], lambda pid=pid: self.sw.add_to_device(key, pid))
        if others:
            menu.addSeparator()
        menu.addAction("Import EQ files…", lambda: self.import_files(for_device=key))  # (Profiles' words: one act)
        # (there, Use on device adds it to a device. The row has no tooltip: it went with the text survey,
        # 2026-11-24; Help's entry "Use on device (Make an EQ)" tells the steps)
        menu.addAction("Make an EQ", lambda: self.show_page("eq"))
        add.setMenu(menu)
        add.setProperty("card_place", "add")
        bl.addWidget(add, 0, Qt.AlignLeft)
        lay.addWidget(box)
        self.check_label = self.check_row = self.check_warn = None
        if self.sw.apo.found and d and not c:  # (off for now, APO plays the flat file: asked again once it's back)
            row = QHBoxLayout()
            self.check_label = QLabel()
            self.check_label.setWordWrap(True)
            help_window.tag(self.check_label, "#dev-check")
            row.addWidget(self.check_label, 1)
            chk = QPushButton("Check again")
            icons.put(chk, "refresh")
            chk.setToolTip("Run Equalizer APO's read-only Benchmark again and show full results")
            chk.clicked.connect(lambda: self.check_device(key))
            chk.setProperty("card_place", "check")
            help_window.tag(chk, "#dev-check")
            row.addWidget(chk, 0, Qt.AlignTop)
            holder = QWidget()
            holder.setLayout(row)
            row.setContentsMargins(0, 0, 0, 0)
            lay.addWidget(holder)
            self.check_row = holder
            # (a bad answer: Windows 11's warning bar in the line's place, with its symbol, and Check again in it;
            # the ✕ before it was the symbol of Remove, UI-RULES 10)
            again = QPushButton("Check again")
            icons.put(again, "refresh")
            again.setToolTip(chk.toolTip())
            again.clicked.connect(lambda: self.check_device(key))
            # (one place for the two Check again buttons: only one shows. A card made again while the bar's button
            # had the focus shows the line, with the wait for Equalizer APO, and gave the focus to Add a profile)
            again.setProperty("card_place", "check")
            help_window.tag(again, "#dev-check")
            self.check_warn, self.check_warn_text = warning_card("", again)
            help_window.tag(self.check_warn_text, "#dev-check")
            self.check_warn.hide()
            lay.addWidget(self.check_warn)
            self._auto_check(key)
        hk, onoff = self.sw.s.get("hotkey"), self.sw.s.get("onoff_hotkey")
        lay.addWidget(muted("Switch profiles in the tray menu" + (f" or with {hk} while active." if hk else ".")
                            + (f" {onoff}: EQ off/on." if onoff else "")))
        lay.addStretch(1)
        self._card_rows = [str(pid) for pid in rec["profiles"]]
        self._card_focus_again(place, old_rows)

    def _card_choose(self, place, key, pid):
        """A round button of the card selected (a click, Space or an arrow key): the device's EQ set. The new card
        gives the focus to that button when a round button of the card had it."""
        self._card_chosen = place
        try:
            self.sw.set_active(key, pid)
        finally:
            self._card_chosen = None

    def _card_focus_again(self, place, old_rows):
        """The focus on the new card's control at place (render_device_panel): the same control, else the row now in
        the place of the removed row (old_rows: the rows' profiles before), else the last row, else Add a profile."""
        if not place:
            return
        # (the card's parts shown now, as Qt shows them after the event loop: a hidden control gets no focus. Not the
        # parts hidden on purpose. The panel's own children, not the layout's itemAt: a Python call of itemAt makes a
        # Python object for a layout item, which can cause an access violation, ui/__init__.py)
        for part in self.dev_panel.findChildren(QWidget, options=Qt.FindDirectChildrenOnly):
            if not part.testAttribute(Qt.WA_WState_ExplicitShowHide):
                part.show()
        by_place = {w.property("card_place"): w for w in self.dev_panel.findChildren(QWidget)
                    if w.property("card_place") and w.isVisibleTo(self.dev_panel)}
        w = by_place.get(place)
        kind, _, pid = place.partition(":")
        if w is None and pid in old_rows and self._card_rows:
            w = by_place.get(f"{kind}:{self._card_rows[min(old_rows.index(pid), len(self._card_rows) - 1)]}")
        w = w or by_place.get("add")
        if w is not None:
            w.setFocus(Qt.OtherFocusReason)

    def remove_profile_from_device(self, key, pid):
        """A profile's ✕: off this device (it stays in Profiles), with Undo in the window's line (UI-RULES 20): back in
        its place in the device's list (the hotkey's order), on only if it was."""
        rec = self.sw.record(key)
        if not rec or pid not in rec["profiles"]:  # (taken off already: a second click before the panel was redrawn)
            return
        was_on, at, was_last = rec["active"] == pid, rec["profiles"].index(pid), rec.get("last") == pid
        name = self.sw.profile_name(pid)
        self.sw.remove_from_device(key, pid)

        def undo():
            if pid not in self.sw.profiles():  # (deleted in Profiles meanwhile)
                self.status(f"Can't undo: “{name}” was deleted from Profiles")
                return
            self.sw.add_to_device(key, pid, switch_on=was_on, at=at, last=was_last)
        self.status(f"Removed “{name}” from this device", undo=undo)

    def remove_device(self, key):
        """Remove in the device's card: a device that is not connected off the lists (switcher's remove_device: its
        profiles stay), with Undo in the message (UI-RULES 20). The list then selects the row at the same place (or the
        last row); Undo puts the device back and selects it again. A connected device stays: a bubble at Remove tells
        why (UI-RULES 25: the button stays on)."""
        rec = self.sw.record(key)
        keys = self.sw.listed()
        if not rec or key not in keys:
            return
        name, at, was = shown(rec), keys.index(key), self.selected
        rest = [k for k in keys if k != key]
        self.selected = rest[min(at, len(rest) - 1)] if rest else None  # (before the redraw that the removal starts)
        before = self.sw.remove_device(key)  # (it reads Windows' list again first: a device connected since the poll)
        if before is None:  # (connected, or read-only settings: nothing changed)
            self.selected = was
            self.render_devices()
            d = self.sw.device(key)
            if d and d.connected:  # (after the redraw's new Remove shows: a bubble at a hidden button closes)
                QTimer.singleShot(0, self.dev_list, lambda: bubble.tell(
                    self.dev_panel.findChild(QPushButton, "devRemove"),
                    "Disconnect this device before removing it", near=self.dev_list))
            return

        def undo():
            self.selected = key
            if self.sw.restore_device(before) == "back":
                self.status(f"Can't undo: “{name}” was reconnected")
            self.render_devices()
        self.render_devices()
        self.dev_list.setFocus()  # (the button went with the old panel: the keyboard and the message stay at the list)
        self.status(f"Removed “{name}” from Devices." + (" It will reappear when reconnected." if before["hidden"]
                                                          else ""), undo=undo)

    def rename_profile_here(self, pid):
        """Rename… of a profile's row on the device's card: Profiles' Rename… (the same question, the same act: the
        profile has the new name on every device, and its files too)."""
        from ui.window_parts import ask_text  # (looked up here: the tests answer it)
        name, ok = ask_text(self, "Rename the profile", "Its name", self.sw.profile_name(pid), "Rename")
        if ok:
            self.sw.rename_profile(pid, name)

    def rename_device(self, key):
        from ui.window_parts import ask_text  # (looked up here: the tests answer it)
        rec = self.sw.record(key)
        name, ok = ask_text(self, "Rename the device", "Your name for this device", rec.get("nickname", ""), "Rename",
                            placeholder=rec["label"], note="Leave blank to use the Windows name")
        if ok:
            self.sw.set_nickname(key, name)
            self.render_all()

    def _check_job(self, key):
        """What asking APO about a device needs: (the work, a function giving (ok, text, line) from its answer), or
        None when Windows doesn't list the device now. ok and text: all of the answer (Check again's bubble);
        line: what the device's line shows when it differs from (ok, text), see device_line."""
        from switcher import check
        from switcher import devices as D
        d, rec = self.sw.device(key), self.sw.record(key)
        if not d or not d.guids:
            return None
        main = [e for e in d.endpoints if not e.conn.endswith(D.HANDS_FREE)] or d.endpoints
        guid = next((e.guid for e in main if e.state == D.ACTIVE), main[0].guid)
        t = self.sw.trial if self.sw.trial and self.sw.trial["key"] == key else None
        p = self.sw.profiles().get(rec["active"]) if rec["active"] else None
        name = t["name"] if t else p and p["name"]
        pfile = self.sw.trial_path() if t else os.path.join(self.sw.apo.profiles, p["file"]) if p else None
        apo, on_device = self.sw.apo, d.apo

        def work():  # (an answer APO's tool couldn't give is said, not logged as a crash)
            try:
                return check.run(apo, guid)
            except (OSError, subprocess.SubprocessError) as e:
                return {"error": str(e) or type(e).__name__}

        def explain(found):
            if found.get("error"):
                return None, f"Couldn't read Equalizer APO status: {found['error']}", None
            ok, text = check.explain(apo, found, name, pfile, on_device)
            if on_device:
                return ok, text, None
            # (the card's warning bar above says that APO isn't installed on this device: the line shows the other
            # findings without that sentence, the owner 2026-11-25; it repeated it as a second warning bar)
            return ok, text, check.explain(apo, found, name, pfile, on_device, said_on_card=True)
        return work, explain

    def _check_sig(self, key):
        """What the answer depends on: when any of it changes, APO is asked again."""
        rec, d = self.sw.record(key), self.sw.device(key)
        files = (self.sw.apo.config_txt, os.path.join(self.sw.apo.own, "switcher.txt"))
        return (rec["active"], bool(self.sw.trial and self.sw.trial["key"] == key), d and d.apo,
                d and d.connected, tuple(os.path.getmtime(f) if os.path.exists(f) else 0 for f in files))

    def _show_check(self, key):
        lab, got = self.check_label, self._checks.get(key)
        if lab is None or key != self.selected:
            return
        try:
            look = None
            if key in self._checking and not got:
                lab.setText("Checking Equalizer APO…")
                lab.setToolTip("")
                # (a usual wait, in a note's gray: it kept the colour of the answer before, a warning's after a bad
                # one, while Check again asked)
                theme.mark(lab, role="muted")
            elif got:  # (_auto_check's (sig, ok, text), with the line's own answer (or None) as a 4th item when APO answered)
                words, tip, look = device_line(got[1], got[2], got[3] if len(got) > 3 else None)
                lab.setText(words)
                lab.setToolTip(tip)
                theme.mark(lab, role=look)
            bad = look == "warn"
            if self.check_warn is not None:
                self.check_warn_text.setText(lab.text())
                self.check_warn_text.setToolTip(lab.toolTip())
                # (the line and the warning bar take each other's place, each with its own Check again. The part
                # that comes shows first, and its button takes the focus of the button that goes: hidden with the
                # focus, Check again gave it to the window's Make an EQ button, where Space opened Make an EQ,
                # 2026-11-16)
                came, gone = (self.check_warn, self.check_row) if bad else (self.check_row, self.check_warn)
                came.setVisible(True)
                had = self.focusWidget()
                if had is not None and gone.isAncestorOf(had):
                    came.findChild(QPushButton).setFocus(Qt.OtherFocusReason)
                gone.setVisible(False)
        except RuntimeError:  # (the panel was drawn again meanwhile)
            pass

    def _auto_check(self, key, force=False, then=None):
        """The line saying whether the device's EQ plays: Equalizer APO asked in the background when something it
        depends on changed (the EQ, a trial, config.txt or switcher.txt written, plugged in), else the last answer."""
        from ui import tasks
        sig = self._check_sig(key)
        got = self._checks.get(key)
        if got and got[0] == sig and not force:
            self._show_check(key)
            if then:
                then(got)
            return
        job = self._check_job(key)
        if job is None:
            self._checks[key] = (sig, None, "Not connected: connect this device to check its EQ")
            self._show_check(key)
            return
        if key in self._checking:  # (asked already: a forced ask goes again after it, with its answer said)
            if force or then:
                self._check_after[key] = then
            return
        self._checking.add(key)
        self._checks.pop(key, None)
        self._show_check(key)
        work, explain = job

        def done(found, err):
            self._checking.discard(key)
            if err is not None:
                self._checks[key] = (sig, None, f"Couldn't read Equalizer APO status: {err}")
            else:
                ok, text, line = explain(found)
                self._checks[key] = (sig, ok, text, line)
            # (the EQ changed while APO was asked: that answer is about the one before, so it's asked again and the
            # old answer never shown; a change during an ask was dropped and the line named the previous EQ)
            if key not in self._check_after and self.sw.record(key) and self._check_sig(key) != sig:
                self._checks.pop(key, None)
                self._auto_check(key, then=then)
                return
            self._show_check(key)
            if then:
                then(self._checks[key])
            if key in self._check_after:
                self._auto_check(key, force=True, then=self._check_after.pop(key))
        tasks.background(work, done)

    def check_device(self, key):
        """Check again: APO asked now, and all it found said (switcher\\check.py)."""
        rec = self.sw.record(key)
        if self._check_job(key) is None:
            bubble.tell(None, "Device not found in Windows. Connect it first.", near=self)
            return
        # (no message while it waits: the line beside Check again says "Checking Equalizer APO…", and a bubble then
        # shows all the results; the message went with the text survey, 2026-11-24)

        def said(got):
            """All of the answer, in a bubble at the Check again in sight (the line and the warning bar swap, each
            with its own), which stays until a click elsewhere, ✕ or Esc. It was a message box that waited for OK
            (the control audit, 2026-11-27, 1-3). The answer can come up to 60 s later (Benchmark): with this
            device's card no longer in sight, the window's message says it, with the device's name (UI-RULES 24)."""
            btn = self.examine_button(key)
            if btn is not None:
                bubble.tell(btn, got[2])
            else:
                self.status(f"{shown(rec)}: {got[2]}")
        self._auto_check(key, force=True, then=said)

    def examine_button(self, key):
        """The Check again of this device's card that is in sight, or None (another device, another screen)."""
        try:
            if key != self.selected:
                return None
            for part in (self.check_warn, self.check_row):
                btn = part.findChild(QPushButton) if part is not None else None
                if btn is not None and btn.isVisibleTo(btn.window()) and bubble.in_view(btn, btn.window()):
                    return btn
        except RuntimeError:  # (the card was drawn again meanwhile)
            pass
        return None
