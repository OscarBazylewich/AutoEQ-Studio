"""History: your past EQs, kept between sessions (eq.service /api/history, eq/history.py; AutoEQ Local's history.js,
natively). An EQ goes in when it's saved or copied, or after every run if History keeps says so.

The window lists them by day, newest first (a search over IEM, target and method; "This IEM only"), under History
keeps (which EQs it keeps: the setting itself, in a form's cell). Each row, its
buttons as every list's (.claude\\notes\\UI-RULES.md 18): Show (the EQ back on the graph and in the result card, with
its files and curve settings when they're still in the app), then ⋯ (quiet, a menu: Copy, its filters as Equalizer
APO text; Keep to compare, into Listen's EQs to compare; Remove from the history, with Undo in the window's line; the
UI audit, 2026-11-08). Clear the history… removes them all, asked first (saved files stay). The footer is every
window's (window_parts.Footer): Clear the history at the left, the window's own message line, Close.
Show and ⋯ show Windows 11's symbols; only the first row's Show (the newest of those listed) is in the accent, as
Windows 11 keeps the accent for one main action (every row's was: a column of them), and Enter presses it.
A row's target is in the theme's quieter colour, redone when Windows switches light/dark (follow_theme, which
Compare's graph uses too).
Each row is a card, its words starting where a card's do; in a narrow window (History at its smallest, or in the
Guide's frame) its buttons go on a line under its words, so the words keep room to be read (_fit_row).
"""
import datetime

from PySide6.QtCore import QEvent, Qt, QTimer
from PySide6.QtWidgets import (QMenu, QBoxLayout, QCheckBox, QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
                               QPushButton, QScrollArea, QVBoxLayout, QWidget)

from ui import bubble, help_window, icons, placed, theme
from ui.eq_page_parts import count_words
from ui.theme_sheet import CARD
from ui.window_parts import EmptyText, Footer, enter_presses, fit_to_screen

FIRST_ROWS, ROWS_AT_ONCE = 40, 15  # (rows made at once, then a batch at a time: as Find…)
WORDS_ROOM = 240  # (the least a row's words get beside its buttons: with less, the buttons go on a line under them)
MODE_SHORT = {"site_single": "Website AutoEQ", "site_sweep": "Website best settings", "best_fit": "Best fit",
              "autoeq": "AutoEq", "manual": "Manually"}
NBSP, NBH = chr(0xA0), chr(0x2011)  # (a space and a hyphen that never end a line: the words they join stay together)


def follow_theme(window, redraw):
    """redraw(window) each time the theme changes (Windows switched light/dark or its accent colour) while the window
    is shown: for what a window draws in the theme's colours by itself (a graph, a colour in a row's words). The
    window is held weakly, never kept by this; once it's gone the theme forgets this (theme.apply drops a listener
    that raises RuntimeError)."""
    import weakref

    import shiboken6
    ref = weakref.ref(window)

    def again():
        w = ref()
        if w is None or not shiboken6.isValid(w):
            raise RuntimeError("its window is gone")
        if w.isVisible():
            redraw(w)
    theme.on_change(again)


def day_of(t):
    d = datetime.datetime.fromtimestamp(t).date()
    today = datetime.date.today()
    days = (today - d).days
    if days < 7:
        return d.strftime("%A")
    return f"{d.day} {d.strftime('%B')}" + ("" if d.year == today.year else f" {d.year}")


def time_of(t):
    return datetime.datetime.fromtimestamp(t).strftime("%H:%M")


class HistoryWindow(QDialog):
    def __init__(self, page, this_iem=False):
        super().__init__(page)
        self.page = page
        self.setWindowTitle("History")
        # (smaller, no row was readable; this still fits the Guide's frame, which shows it beside its card. Within the
        # screen's room, as every window: at 175 % its Clear and Close were under the taskbar)
        fit_to_screen(self, (760, 640), (520, 380))
        v = QVBoxLayout(self)
        v.setContentsMargins(CARD, CARD, CARD, CARD)  # (Windows 11's roomier edges, as a card's)
        top = placed(v, QHBoxLayout())
        self.q = QLineEdit()
        self.q.setPlaceholderText("Search IEMs, targets and methods…")
        self.q.setClearButtonEnabled(True)
        # (each key waits a moment: a full History, 1,000 entries, took 2 s a key drawn at once)
        self._later = QTimer(self, singleShot=True, interval=80, timeout=self.render)
        self._more = QTimer(self, singleShot=True, interval=0, timeout=self._make_more)
        self._todo, self._lay = [], None
        self._heads = []  # ((label, entry)): the rows' first lines, coloured again when the theme changes
        self.q.textChanged.connect(lambda: self._later.start())
        self.only = QCheckBox("This IEM only", self)  # (its parent at once: setVisible below, on a box with no
        # parent, showed it as a window of its own)
        help_window.tag(self.only, "#hist-this")
        self.only.setChecked(this_iem and bool(page.curves))
        self.only.toggled.connect(lambda: self.render())
        # (the search box goes into the window after the tick box, as before 2026-11-15: the window's first focus
        # and Tab's order stay as they were)
        top.addWidget(self.q, 1)
        top.addWidget(self.only)
        self.only.setVisible(bool(page.curves))
        # (History keeps here, where its effect shows: it was in More settings › History, and a gray line here sent
        # you there; the control audit, 2026-11-27. A form's cell, as in Settings: its label above it, its Help. The
        # tick box beside it, in the next cell: More settings had a tab for it alone, Gemini's finding 7)
        from ui.eq_settings import HISTORY_KEEPS, label_checks
        from ui.forms import Form
        st = page.settings

        def changed(path, value):
            st.changed(path, value)
            if path == "history.eqd_before":  # (the line under Measurement shows or hides at once)
                page.history_note()
        self.keep_form = Form([("", [("History keeps", [("history.keep", "choice", HISTORY_KEEPS)]),
                                     ("", [("history.eqd_before", "check")])])], st.limits,
                              st.get, changed, lambda _p: None, lambda t: self.footer.say(t))
        label_checks(self.keep_form)
        self.keep_form.refresh()
        self.keep_box = self.keep_form.fields["history.keep"].box
        self.eqd_box = self.keep_form.fields["history.eqd_before"].box
        v.addWidget(self.keep_form)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)  # (rows wrap their words instead)
        v.addWidget(self.scroll, 1)
        self.clear_btn = clear = QPushButton("Clear the history…")  # ("…": it asks first, UI-RULES 11)
        icons.put(clear, "delete")
        clear.setAutoDefault(False)
        clear.clicked.connect(self.clear_all)
        clear.setEnabled(bool(self.page.history))  # (off with nothing to clear: _show_entries)
        self.footer = Footer(self, [clear])
        v.addWidget(self.footer)
        self._enter = enter_presses(self)  # (the first row's Show, set as the rows are made)
        self.render()
        follow_theme(self, lambda w: w._recolour())

    def render(self, keep=False):
        """The entries, newest first: the first ones at once, the rest a batch at a time. keep: the place in the list
        stays (after Remove from the history, or its Undo)."""
        page = self.page
        bar = self.scroll.verticalScrollBar()
        pos = bar.value() if keep else 0
        words = [w for w in self.q.text().lower().split() if w]
        only = self.only.isChecked() and page.curves
        name = page.curves["name"] if page.curves else None
        entries = [e for e in reversed(page.history)
                   if (not only or e.get("device") == name)
                   and all(w in f"{e.get('device')} {e.get('target')} {MODE_SHORT.get(e.get('mode'), '')} {e.get('label')}".lower()
                           for w in words)]
        body = QWidget()
        lay = QVBoxLayout(body)
        lay.setSpacing(6)
        if not entries:  # (the gray line in the list's middle, as every empty list's: UI-RULES 21)
            self.empty = EmptyText(body, "No matching EQs. Try a different search or clear filters." if page.history
                                   else "No EQs yet. Saved or copied EQs appear here.")
        else:
            self.empty = None
        todo, day = [], ""
        for e in entries:
            d = day_of(e["when"])
            if d != day:
                day = d
                todo.append(lambda d=d: self._heading(d))
            todo.append(lambda e=e: self._row(e))
        lay.addStretch(1)
        self._more.stop()
        self._lay, self._todo, self._heads, self._first_show = lay, todo, [], None
        self._enter.button = None
        self._make_more(len(todo) if keep else FIRST_ROWS)
        self.scroll.setWidget(body)
        if keep:  # (once laid out; the scroll bar its owner, so a window deleted meanwhile drops it, as Find…'s)
            QTimer.singleShot(0, bar, lambda: bar.setValue(pos))

    @staticmethod
    def _heading(d):
        h = QLabel(d)
        theme.mark(h, role="section")
        return h

    def _make_more(self, n=None):
        todo, self._todo = self._todo[:n or ROWS_AT_ONCE], self._todo[n or ROWS_AT_ONCE:]
        for make in todo:
            self._lay.insertWidget(self._lay.count() - 1, make())  # (before the stretch)
        if self._todo:
            self._more.start()

    def _row(self, e):
        row = QFrame()
        theme.mark(row, card=True)
        # (its words, then its buttons beside them, or under them in a narrow window: _fit_row. The card's padding
        # leaves 4 px for this layout's margin, so its words start where a card's do: Qt's own 9 px put them 5 px
        # further in, 2026-10-23)
        h = QBoxLayout(QBoxLayout.LeftToRight, row)
        h.setContentsMargins(4, 4, 4, 4)
        text = placed(h, QVBoxLayout(), 1)
        head = QLabel(self._head_text(e))
        head.setTextFormat(Qt.RichText)
        head.setWordWrap(True)
        self._heads.append((head, e))
        text.addWidget(head)
        rms = e.get("rms")
        # (each part kept on one line, the line wrapping only between them: a narrower row, with Show's symbol, left
        # "dB" alone on a line, or broke "pre-amp" at its hyphen)
        parts = (time_of(e["when"]), str(MODE_SHORT.get(e.get("mode"), e.get("mode"))),
                 count_words(e.get("n_filters"), (e.get("result") or {}).get("engine")),
                 f"error {'–' if rms is None else f'{rms:.2f} dB'}",
                 f"pre{NBH}amp {self.page.preamp_text(e.get('preamp') or 0)} dB")
        sub = QLabel((NBSP + "· ").join(p.replace(" ", NBSP) for p in parts))
        theme.mark(sub, role="muted")
        sub.setWordWrap(True)
        text.addWidget(sub)
        show = QPushButton("Show")
        if self._first_show is None:
            self._first_show = show
            theme.mark(show, primary=True)
            self._enter.button = show
        icons.put(show, "view")  # (after the accent: its symbol is drawn in the accent's text colour then)
        show.setToolTip("Load this EQ on the graph and result card, with its files if available")
        show.clicked.connect(lambda: (self.page.show_history_entry(e), self.accept()))
        # (Show, then ⋯ with the other commands: Copy, Keep to compare, Remove from the history; the UI audit,
        # 2026-11-08: the 3 buttons with words took half of the row, and an EQ used 5 lines)
        more = QPushButton()
        icons.put(more, "more")
        theme.mark(more, quiet=True, nochevron=True)  # (no chevron: its symbol says it is a menu)
        more.setToolTip("More actions")
        more.setAccessibleName(f"More actions for {e.get('device')} → {e.get('target')}, "  # (each row's own name: a
                               f"{day_of(e['when'])} {time_of(e['when'])}")  # screen reader read one name on all)
        menu = QMenu(more)
        menu.addAction("Copy", lambda: self.page.copy_filters(e["filters"], e.get("preamp") or 0, record=False,
                                                              say=self.footer.say))
        menu.addAction("Keep to compare", lambda: self.keep_to_compare(e))  # (the result card's words, UI-RULES 16)
        menu.addSeparator()
        menu.addAction("Remove from the history", lambda: self.remove([e["key"]]))
        more.setMenu(menu)
        row.btns = btns = placed(h, QHBoxLayout())  # (kept: _fit_row measures it)
        btns.addWidget(show)
        btns.addWidget(more)
        h.setAlignment(btns, Qt.AlignLeft)  # (under the words: at their left, as wide as the buttons)
        row.installEventFilter(self)  # (its width: _fit_row)
        return row

    def eventFilter(self, obj, e):
        if e.type() == QEvent.Resize and obj.property("card") == "true":  # (a row: only rows are watched)
            self._fit_row(obj, e.size().width())
        return super().eventFilter(obj, e)

    @staticmethod
    def _fit_row(row, width):
        """A row's buttons beside its words, or on a line under them when the words would get less than WORDS_ROOM
        beside them (History at its smallest, 520 px, and in the Guide's frame squeezed the words into a column about
        100 px wide, up to 9 lines tall, 2026-10-23). Back beside them only with 16 px to spare: a scroll bar coming or
        going (rows with their buttons under the words can be shorter) never flips them to and fro."""
        h, btns = row.layout(), row.btns
        under = h.direction() == QBoxLayout.TopToBottom
        m, lm = row.contentsMargins(), h.contentsMargins()  # (the card's border and padding; this layout's margin)
        room = (width - m.left() - m.right() - lm.left() - lm.right() - btns.sizeHint().width()
                - max(0, h.spacing()))
        go_under = room < WORDS_ROOM + (16 if under else 0)
        if go_under != under:
            h.setDirection(QBoxLayout.TopToBottom if go_under else QBoxLayout.LeftToRight)

    @staticmethod
    def _head_text(e):
        """A row's first line: the IEM in bold, then the target in the theme's quieter colour (as it is now)."""
        return (f"<b>{_esc(e.get('device'))}</b> <span style='color:{theme.tokens()['muted']}'>→ {_esc(e.get('target'))}"
                "</span>" + ("  · saved/copied" if e.get("saved") else "")
                + ("  · edited" if str(e.get("label", "")).endswith("(edited)") else ""))

    def _recolour(self):
        """The rows' first lines in the theme's colours again (Windows switched light/dark)."""
        for head, e in self._heads:
            head.setText(self._head_text(e))

    def keep_to_compare(self, e):
        """Keep to compare: into Listen's EQs to compare of the IEM on the graph (an EQ made for another one goes in
        with a note saying so). Said in this window's line."""
        page = self.page
        if not page.curves:
            bubble.tell(None, "Select a measurement first. Comparison lists are stored per IEM or headphone.",
                        near=self)
            return
        other = e.get("device") != page.curves["name"]
        ok = page.listen.add(f"{MODE_SHORT.get(e.get('mode'), 'EQ')}, "
                             f"{count_words(e.get('n_filters'), (e.get('result') or {}).get('engine'))} "
                             f"({day_of(e['when'])} {time_of(e['when'])})", [dict(f) for f in e["filters"]],
                             f"made for {e.get('device')}" if other else
                             "from History" + (f" · error {e['rms']:.2f} dB" if e.get("rms") is not None else ""),
                             say=self.footer.say, near=self, engine=(e.get("result") or {}).get("engine"))
        if ok:
            self.footer.say(f"Added to EQs to compare. Built for {e.get('device')}, so it won't sound accurate on "
                            f"{page.curves['name']}." if other else "Added to EQs to compare", 10000 if other else None)

    def remove(self, keys):
        """Remove from the history (a row's ⋯ menu): out of the history, with Undo in this window's line
        (UI-RULES 20)."""
        gone = [e for e in self.page.history if e.get("key") in set(keys)]
        r = self.page.svc.call("/api/history/remove", {"names": keys})
        if r.get("error"):
            QMessageBox.warning(self, "Remove from the history", r["error"])
            return
        mores = self._mores()  # (the row's ⋯ with the focus goes with its row: then no control had it, 2026-11-13)
        at = next((i for i, b in enumerate(mores) if b is self.focusWidget()), None)
        self._show_entries(r.get("entries", []), keep=True)
        if at is not None:
            mores = self._mores()
            (mores[min(at, len(mores) - 1)] if mores else self.q).setFocus(Qt.OtherFocusReason)
        if gone:
            self.footer.say(f"Removed “{gone[0].get('device')} → {gone[0].get('target')}” from History",
                            undo=lambda: self._put_back(gone))

    def _mores(self):
        """The rows' ⋯ buttons, in the rows' order."""
        body = self.scroll.widget()
        return [b for b in body.findChildren(QPushButton) if b.accessibleName().startswith("More actions for ")
                and b.isVisibleTo(body)] if body is not None else []

    def _put_back(self, gone):
        r = self.page.svc.call("/api/history/restore", {"entries": gone})
        if r.get("error"):
            QMessageBox.warning(self, "Undo", r["error"])
            return
        self._show_entries(r.get("entries", []), keep=True)

    def _show_entries(self, entries, keep=False):
        self.page.history = entries
        self.page.history_note()
        self.render(keep=keep)
        # (off with nothing to clear, as Windows' commands with nothing to act on: UI-RULES 25; pressed, "already
        # empty" took the place of the Undo of the last ✕)
        self.clear_btn.setEnabled(bool(entries))

    def clear_all(self):
        n = len(self.page.history)
        if not n:  # (nothing said: the button is off then, and the empty list says "No EQs yet"; the text survey,
            return  # 2026-11-24, took out "The history is empty.")
        if QMessageBox.question(self, "Clear the history",  # (its words the button's: clear, delete, never "remove")
                                f"Delete {'the EQ' if n == 1 else f'all {n} EQs'} from History? Saved files remain in your "
                                "Saved EQs folder.", QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return  # (No the default: it can't be undone, UI-RULES 17)
        r = self.page.svc.call("/api/history/remove", {"all": True})
        if r.get("error"):  # (history.json couldn't be written: nothing is said cleared)
            QMessageBox.warning(self, "Clear the history", r["error"])
            return
        self._show_entries(r.get("entries", []))  # (no message after it: the emptied list shows the result; the text
        # survey, 2026-11-24, took out "You cleared the history.")


def _esc(s):
    return str(s or "").replace("&", "&amp;").replace("<", "&lt;")
