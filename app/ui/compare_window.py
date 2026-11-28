"""Other measurements of this model ("Which measurement" in the code; AutoEQ Local's compare.js, natively): every
measurement of a model from the online databases, this PC and the app, ranked for the current target by
eq\\compare.py (the rig's match first, then how they agree, the seal, averaging and the data), with the reasons for
each.

- the chart: every candidate levelled together; the best one for your target (or the one under the mouse) in blue; grey ones
  are on your target's rig, dotted ones on others; while the mouse is over an average's box, that average (green)
- Use: the measurement into the app and in use (downloaded first when it's online)
- Use the average of n: measurements on one rig averaged into one (unit and fit differences even out); ticked by
  default, except one far from the others (a fit problem?) and the same data published twice; not offered when
  they're all copies of one measurement
Offline (net.py): what's on this PC and in the app is compared; online measurements downloaded before too; the others
are listed in the fold "Not loaded (n)" under the measurements.

The look (Windows 11's; theme_sheet's find_windows part matches the names given here): the chart on a card in the
graph's own colours (blue the best one for your target, green the average: never the accent, which is Windows' and may be any
colour), drawn again when the theme changes (the links line's links too, in the theme's link colour); a note to heed
as a warning box (its symbol read as "Warning"); each measurement and each average a card (its words starting where
every card's do), filled while the mouse is over it; the accent on one button only, the main action: the first
average's when one is offered, else the first measurement's Use (Search is plain: Enter in the model's box runs it);
an average's button under its ticks, after what it depends on. Its title is its button's words (Measurement's "Other
measurements of this model…"); nothing found is said in the list; its footer is every window's (window_parts.Footer:
Close).
Its size kept within the screen's free room (window_parts.fit_to_screen): on a short screen (a laptop at 150 %) the
chart and the measurements' list give up height, so Close stays in sight.
"""
import re
import weakref

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QCheckBox, QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
                               QProgressBar, QPushButton, QScrollArea, QVBoxLayout, QWidget)

import net
from ui import help_window, icons, placed, tasks, theme
from ui.eq_page_parts import CurveNames
from ui.forms import Fold
from ui.search_combo import SearchCombo
from ui.theme_sheet import CARD
from ui.window_parts import Footer, fit_to_screen, warning_card

TICKS = [20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000]
# (a measurement's or an average's box is a card frame, whose padding leaves 4 px for its layout's own margin: with Qt's
# 9 its words started 5 px further in than a card's, 16 px inside its border as Make an EQ's cards. The recheck,
# 2026-10-23)
CARD_MARGINS = (4, 4, 4, 4)
ENTRY_HREF = "entry:"  # (a link of the links line: the id of its entry after it, _open_site)


class _Row(QFrame):
    """A box that tells the window when the mouse is over it (the chart then puts its curve on top)."""

    def __init__(self, on_enter, on_leave):
        super().__init__()
        self.on_enter, self.on_leave = on_enter, on_leave

    def enterEvent(self, e):
        self.on_enter()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self.on_leave()
        super().leaveEvent(e)


def _not_loaded(errors):
    """The measurements that did not load, in a fold "Not loaded (n)", one on each line; when the text after
    "name (source): " is the same for all of them (a network error, for example), that cause is said once, at the end.
    A cause that names its measurement or website (the offline one: "No local copy of … from …, and you're offline.
    Switch to Online (top right) to download it.") differs from line to line, so each line keeps its own."""
    fold = Fold(f"Not loaded ({len(errors)})")
    names, causes = [], []
    for e in errors:
        name, _sep, cause = e.partition("): ")
        names.append(name + (")" if _sep else ""))
        causes.append(cause)
    one = len(set(causes)) == 1 and causes[0]
    text = "<br>".join(_esc(n) if one else _esc(e) for n, e in zip(names, errors)) + \
        (f"<br><br>{_esc(causes[0])}" if one else "")
    lab = QLabel(text)
    lab.setTextFormat(Qt.RichText)
    lab.setWordWrap(True)
    theme.mark(lab, role="muted")
    fold.add(lab)
    return fold


class CompareWindow(QDialog):
    def __init__(self, page):
        super().__init__(page)
        self.page, self.svc = page, page.svc
        self.data, self.hot, self.avg_hot, self.picked, self.busy, self.again = None, -1, None, {}, False, None
        self.has_average = False  # (an average's box offered: its line's name above the chart)
        self.setWindowTitle("Other measurements of this model")  # (its button's words, UI-RULES 17)
        # (Qt's own minimum counts each wrapped line of text once, and then squeezed the chart's card, cutting off its
        # scale: room here for the note and the legend on two lines each (690: at 660 the legend's second line was
        # cut, and with the legend above the chart, its scale, 2026-11-27). Both kept within the screen's free room: on
        # a short screen the chart and the measurements' list give up what its smallest size is lower, each keeping
        # some, so Close stays in the window)
        short = fit_to_screen(self, (940, 860), (700, 690))
        both = 150 + 120 - short  # (their usual smallest heights: 150 and 120)
        chart_min = max(40, both * 150 // 270)  # (40: 60 until the names went above it; at 175 % the chart kept 60
        # and went past its card's foot, its scale cut)
        list_min = max(40, both - chart_min)
        v = QVBoxLayout(self)
        v.setContentsMargins(CARD, CARD, CARD, CARD)  # (Windows 11's roomier edges, as every window's)
        # (the labels in one column, each beside its control, as a form's label column (UI-RULES 26): the rig's list
        # was at the window's far right, its label far at the left, out of line with the model's box. The code's
        # review, 2026-11-10)
        top = placed(v, QGridLayout())
        top.addWidget(QLabel("Model"), 0, 0)
        self.q = QLineEdit()
        self.q.setPlaceholderText("e.g., Truthear Gate")
        self.q.setClearButtonEnabled(True)
        self.q.returnPressed.connect(lambda: self.search_measurements())
        top.addWidget(self.q, 0, 1)
        # (plain: the accent is the main action's, a measurement's or an average's. "Search", what it does: it was
        # "Compare", the result card's word for two EQs side by side)
        self.go = QPushButton("Search")
        icons.put(self.go, "find")
        self.go.clicked.connect(lambda: self.search_measurements())
        top.addWidget(self.go, 0, 2)
        # (the target's rig on a line of its own: beside the model, a long target name left the model's box a few
        # letters wide at 10.5 pt. Its label in the usual colour, the target's name in gray under it, as a row of
        # Windows 11's Settings: the UI audit, 2026-11-08; its label was gray words, "Target … is made for")
        top.addWidget(QLabel("Rig of your target"), 1, 0)
        self.rig = SearchCombo()
        self.rig.setAccessibleName("Rig of your target")
        help_window.tag(self.q, "#cmp-q")
        help_window.tag(self.rig, "#cmp-rig")
        self.rig.activated.connect(lambda _i: (self.data or self.busy) and self.search_measurements())
        # (its own width, under the model's box; in the Search column too, so the window is not wider for it)
        top.addWidget(self.rig, 1, 1, 1, 2, Qt.AlignLeft)
        self.target_lab = QLabel()
        self.target_lab.setWordWrap(True)
        theme.mark(self.target_lab, role="muted")
        top.addWidget(self.target_lab, 2, 0, 1, 3)
        top.setColumnStretch(1, 1)
        self.status = QLabel()
        self.status.setWordWrap(True)
        theme.mark(self.status, role="muted")
        v.addWidget(self.status)
        self.note_box, self.note = warning_card("")  # (a note to heed: every window's warning bar, Windows 11's)
        self.note_box.hide()
        v.addWidget(self.note_box)
        self.chart = pg.PlotWidget()
        self.chart.setMinimumHeight(chart_min)  # (230 high, less in a small window: the measurements stay in sight)
        self.chart.setMaximumHeight(230)
        self.chart.setLogMode(x=True, y=False)
        self.chart.setMenuEnabled(False)
        self.chart.setMouseEnabled(x=False, y=False)
        self.chart.hideButtons()
        self.chart.getAxis("bottom").setTicks([[(np.log10(t), f"{t / 1000:g}k" if t >= 1000 else str(t)) for t in TICKS]])
        chart_card = QFrame()  # (on a card, as Make an EQ's graph; its room inside from the layout, not the sheet)
        chart_card.setObjectName("whichChart")
        theme.mark(chart_card, card=True)
        cc = QVBoxLayout(chart_card)
        cc.setContentsMargins(6, 6, 6, 4)
        # (the lines' names in a line above the chart, each after a short line in its colour and style, as the other
        # graphs of the app (UI-RULES 32; under it until 2026-11-27): the UI audit, 2026-11-08; 2 lines of words told
        # them)
        self.names = CurveNames()
        cc.addWidget(self.names)
        cc.addWidget(self.chart)
        v.addWidget(chart_card, 1)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setMinimumHeight(list_min)  # (a measurement's card in sight however small the window)
        v.addWidget(self.scroll, 4)
        how = Fold("How the app sorts them")
        text = QLabel("<b>Rig (max 40):</b> Matches your target's rig, or how accurately it can be compensated.<br>"
                      "<b>Consensus (max 25):</b> How closely it matches other measurements on the same rig.<br>"
                      "<b>Bass (max 15):</b> Lower bass than others may indicate a seal leak.<br>"
                      "<b>Averaging (max 10):</b> Multiple seatings and both channels.<br>"
                      "<b>Data (max 10):</b> Frequency range, point density, and stereo (L/R) channels.<br>"
                      "Unit variation, fit, and ear tips also affect results.")
        text.setWordWrap(True)
        how.add(text)
        v.addWidget(how)
        self.footer = Footer(self)
        v.addWidget(self.footer)
        _redraw_on_theme(self)
        self.load_query()

    # ---------------------------------------------------------------- asking compare.py
    def load_query(self):
        db = self.svc.call("/api/db")
        if not db.get("count") and not db.get("loading"):  # (the online lists, from this PC's copy: once)
            self.svc.call("/api/db/refresh", {"settings": self.page.S})
        r = self.svc.call("/api/compare/query", {"settings": self.page.S})
        if r.get("error"):
            self.status.setText(r["error"])
            return
        rigs = r.get("rigs") or {}
        auto = f"{rigs.get(r['target_rig'], r['target_rig'])} ({r.get('how')})" if r.get("target_rig") else "not known"
        self.rig.clear()
        self.rig.addItem(f"Automatic: {auto}", "")
        self.rig.addItem("Not known / ignore the rig", "none")
        for k, name in rigs.items():
            self.rig.addItem(name, k)
        # ("Automatic" and "Not known / ignore the rig" on top, the rigs A to Z under them: UI-RULES 22)
        self.rig.sort_items(pinned=2)
        self.target_lab.setText((r.get("target") or "No target selected").rsplit(".", 1)[0])
        self.q.setText(r.get("query") or "")
        if self.q.text().strip():
            self.search_measurements(auto=True)
        else:
            self.status.setText("Enter a model name, e.g., “HD 600”")
            self.q.setFocus()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Return, Qt.Key_Enter):  # (the search box runs it; never a Use button made the default)
            from ui.window_parts import focused_button
            pressed = focused_button(self)
            if pressed is not None:  # (a focused button takes Enter, as in Windows: it did nothing)
                pressed.click()
            return
        super().keyPressEvent(e)

    def done(self, r):
        if hasattr(self, "_retry"):  # (the window closing stops a wait for the lists)
            self._retry.stop()
        super().done(r)

    def search_measurements(self, auto=False):
        if self.busy:
            self.again = auto
            return
        query = self.q.text().strip()
        if not query:
            self.q.setFocus()
            return
        self.busy = True
        self.go.setEnabled(False)
        self.status.setText(f"Searching for “{query}”" + (" locally (offline)" if net.offline() else
                                                          " and downloading measurements") + "…")
        body = {"query": query, "rig": self.rig.currentData() or "", "auto": auto is True, "settings": self.page.S}

        def done(res, err):
            self.busy = False
            self.go.setEnabled(True)
            if (res or {}).get("error") == self.svc.LISTS_NOT_READY:
                if not self.isVisible():  # (closed meanwhile: nothing more is compared or downloaded)
                    return
                self.status.setText("Loading online database index…")
                a = auto if self.again is None else self.again
                self.again = None
                if not hasattr(self, "_retry"):
                    self._retry = QTimer(self, singleShot=True, interval=800)
                    self._retry.timeout.connect(lambda: self.search_measurements(self._retry_auto))
                self._retry_auto = a
                self._retry.start()
                return
            if err or (res or {}).get("error"):
                self.status.setText(str(err or res["error"]))
            else:
                self.data, self.hot, self.avg_hot = res, -1, None
                self.picked.clear()
                self.q.setText(res.get("query") or query)
                self.render()
            if self.again is not None and self.isVisible():  # (not once closed: nothing more downloaded)
                a, self.again = self.again, None
                self.search_measurements(a)
            self.again = None
        tasks.background(lambda: self.svc.call("/api/compare", body), done, owner=self)

    def _open_site(self, url):
        # ("entry:<id>": an entry of the links line. Its link is not its key: the entries of a database whose link is
        # the page of the database all have the same link, and each one opened the last of them, 2026-11-13)
        entry_id = url[len(ENTRY_HREF):] if url.startswith(ENTRY_HREF) else None
        if entry_id:  # (an entry that the app cannot download: the browser, then a wait for a picture of its graph)
            self.page.trace_from_website(entry_id, over=self, say=self.footer.say)
            return
        if net.offline():
            self.footer.say("Offline: switch to Online to open websites")
            return
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        QDesktopServices.openUrl(QUrl(url))

    # ---------------------------------------------------------------- showing
    def render(self):
        d = self.data
        n = len(d["items"])
        st = f"{n} measurement{'s' if n != 1 else ''} for “{d['query']}”. " if n else ""
        st += (f"Target rig: {d['target_rig_name']}." if d.get("target_rig") else
               "Target rig unknown; select it above to compare rigs.")
        self.status.setText(st)
        self.note.setText(d.get("note") or "")
        self.note_box.setVisible(bool(d.get("note")))
        body = QWidget()
        lay = QVBoxLayout(body)
        lay.setContentsMargins(0, 0, 0, 0)  # (its cards' edges lined up with the chart's and the folds': Qt's 9 px)
        lay.setSpacing(8)
        averages = self._averages()  # (the first's button the main action, the accent: as Windows 11, only one)
        self.has_average = bool(averages)
        for w in averages:
            lay.addWidget(w)
        for i, c in enumerate(d["items"]):
            lay.addWidget(self._row(i, c, main_action=i == 0 and not averages))
        if not n:  # (said in the list, where they'd be: UI-RULES 21)
            none = QLabel(f"Couldn't load measurements for “{d['query']}”. Check “Not loaded” below for details."
                          if d.get("errors") else
                          f"No downloadable results for “{d['query']}”. Try a shorter name (e.g., just the model).")
            none.setWordWrap(True)
            theme.mark(none, role="muted")
            lay.addWidget(none)
        if d.get("errors"):  # (a fold, as How the app sorts them: the UI audit, 2026-11-08)
            lay.addWidget(_not_loaded(d["errors"]))
        self.links_line = None
        if d.get("links"):
            lk = self.links_line = QLabel(self._links_text())
            lk.setWordWrap(True)
            lk.setTextFormat(Qt.RichText)
            lk.linkActivated.connect(self._open_site)  # (offline: said in the window's line, UI-RULES 25)
            lay.addWidget(lk)
        lay.addStretch(1)
        self.scroll.setWidget(body)
        self.draw()

    def _links_text(self):
        """The links line's words, its links in the theme's link colour of this moment. A label's rich text keeps the
        colour that its links had when it was set: made in light and then changed to dark, they were dark blue on the
        dark background (the review, 2026-11-11). Thus each theme change sets the words again (recolour)."""
        colour = theme.tokens()["accent_text"]
        links = " · ".join(f"<a href='{_esc(ENTRY_HREF + l['id'] if l.get('id') else l['link'])}' "
                           f"style='color: {colour}'>{_esc(l['name'])}</a> ({_esc(l['site'])}"
                           f"{', ' + _esc(l['rig']) if l.get('rig') else ''})" for l in self.data["links"])
        # (its website: the entry itself, or only the page of its database, eq.databases.entry_link)
        return "No direct download (click to open and trace a screenshot): " + links

    def recolour(self):
        """What a theme change draws again: the chart, and the links line in the new theme's link colour."""
        self.draw()
        lk = getattr(self, "links_line", None)
        if lk is not None and tasks.alive(lk):
            lk.setText(self._links_text())

    def _row(self, i, c, main_action=False):
        """A measurement's card: its rank, name, where it's from, its reasons, its score and Use (main_action: the
        window's one main action, in the accent)."""
        row = _Row(lambda: self._hover(i), lambda: self._hover(-1))
        row.setObjectName("whichRow")  # (filled while the mouse is over it: theme_sheet's find_windows)
        theme.mark(row, card=True)
        h = QHBoxLayout(row)
        h.setContentsMargins(*CARD_MARGINS)
        rank = QLabel(str(i + 1))
        rank.setObjectName("whichRank")
        rank.setFixedWidth(30)
        h.addWidget(rank, 0, Qt.AlignTop)
        main = placed(h, QVBoxLayout(), 1)
        # (the name, and for the first "· best for your target" in the good colour after it)
        head = placed(main, QHBoxLayout())
        name = QLabel(c["name"])
        name.setObjectName("whichName")  # (semibold)
        name.setTextFormat(Qt.PlainText)
        head.addWidget(name)
        if i == 0:
            best = QLabel("· best for your target")
            theme.mark(best, role="good")
            head.addWidget(best)
        head.addStretch(1)
        bits = [c["source"], (c["rig_name"] + ("" if c.get("sure") else " (typical)")) if c.get("rig")
                else "unknown rig", f"{c['n_files']} file{'s' if c['n_files'] > 1 else ''}"
                + (f" ({'+'.join(c['channels'])})" if c.get("channels") else "")]
        if c.get("variant"):
            bits.append(f"“{c['variant']}”")
        if c.get("also"):
            bits.append("also " + ", ".join(c["also"]))
        src = QLabel(" · ".join(bits))
        src.setWordWrap(True)
        theme.mark(src, role="good" if self.data.get("target_rig") and c.get("rig") == self.data["target_rig"] else "muted")
        main.addWidget(src)
        if c.get("reasons"):  # (each a line with its bullet, + good and − not in their colours: find_windows)
            reasons = placed(main, QGridLayout())
            reasons.setContentsMargins(4, 4, 0, 0)
            reasons.setHorizontalSpacing(8)
            reasons.setVerticalSpacing(2)
            reasons.setColumnStretch(1, 1)
            for k, (s, x) in enumerate(c["reasons"]):
                kind = {"+": "plus", "−": "minus"}.get(s, "")
                for col, text in ((0, "•"), (1, x)):
                    lab = QLabel(text)
                    lab.setTextFormat(Qt.PlainText)
                    lab.setWordWrap(col == 1)
                    if kind:
                        lab.setProperty("reason", kind)
                    reasons.addWidget(lab, k, col, Qt.AlignTop)
        side = placed(h, QVBoxLayout())
        bar = QProgressBar()
        bar.setRange(0, 100)
        bar.setValue(max(3, int(round(c["score"]))))
        bar.setTextVisible(False)
        bar.setFixedWidth(110)
        # (no tooltip: the line under the bar gives the value and the maximum, "57 / 100". The text survey, 2026-11-24)
        side.addWidget(bar)
        score = QLabel(f"<b>{round(c['score'])}</b> / 100")
        score.setTextFormat(Qt.RichText)
        side.addWidget(score, 0, Qt.AlignHCenter)
        use = QPushButton("Use")
        if main_action:
            theme.mark(use, primary=True)
        use.clicked.connect(lambda _=False, c=c, b=use: self.use(c, b))
        side.addWidget(use)
        side.addStretch(1)
        return row

    def _averages(self):
        """Measurements on one known rig, to average into one (the target's rig first): a box each, the first's
        button the window's main action (the accent)."""
        d, out = self.data, []
        groups = {}
        for c in d["items"]:
            if c.get("rig"):
                groups.setdefault(c["rig"], []).append(c)
        order = sorted(groups.items(), key=lambda kv: (kv[0] != d.get("target_rig"), -len(kv[1])))
        for rig, lst in order:
            if len(lst) < 2:
                continue
            copy_of = {}  # (the same data published twice counts once: within 0.25 dB RMS of a higher-ranked one)
            for i, c in enumerate(lst):
                for p in lst[:i]:
                    if p["hash"] not in copy_of and np.sqrt(np.mean((np.asarray(c["vals"]) - np.asarray(p["vals"])) ** 2)) < 0.25:
                        copy_of[c["hash"]] = p
                        break
            # (copies of one measurement only, e.g. the same files in two folders of this PC: nothing to average. Their
            # box offered only "Tick at least 2", the copy left out, once your own files' rigs were known: the recheck,
            # 2026-10-23)
            if len(lst) - len(copy_of) < 2:
                continue
            if rig not in self.picked:
                self.picked[rig] = {c["hash"] for c in lst if (c.get("dev") is None or c["dev"] < 2) and c["hash"] not in copy_of}
            sel = self.picked[rig]
            box = _Row(lambda r=rig: self._avg_hover(r), lambda: self._avg_hover(None))
            box.setObjectName("whichAverage")  # (filled while the mouse is over it: theme_sheet's find_windows)
            theme.mark(box, card=True)
            bv = QVBoxLayout(box)
            bv.setContentsMargins(*CARD_MARGINS)
            head = placed(bv, QHBoxLayout())
            title = QLabel(f"Average ({len(lst)} available on {lst[0]['rig_name']})")
            title.setObjectName("whichName")  # (semibold)
            title.setTextFormat(Qt.PlainText)
            title.setWordWrap(True)
            # (no gray line under the title any more, why an average of one rig is better: the text survey, 2026-11-24)
            words = placed(head, QVBoxLayout(), 1)
            words.addWidget(title)
            btn = QPushButton()  # (under the ticks it depends on, at the right as a measurement's Use: added below)
            if not out:
                theme.mark(btn, primary=True)
            note = QLabel()
            note.setTextFormat(Qt.PlainText)  # (its "\n" a line break, and a "<" in a source's name shown as it is)
            note.setWordWrap(True)
            names = {" ".join(re.sub(r"[^a-z0-9]+", " ", c["name"].lower()).split()) for c in lst}

            def update(lst=lst, sel=sel, btn=btn, note=note, names=names, copy_of=copy_of, rig=rig):
                n = sum(1 for c in lst if c["hash"] in sel)
                btn.setEnabled(n >= 2)
                btn.setText(f"Use the average of {n}" if n >= 2 else "Select 2 or more")
                far = [c["source"] for c in lst if c.get("dev") is not None and c["dev"] >= 2]
                via = lambda c: c["source"] + (" through AutoEq" if str(c.get("site", "")).startswith("AutoEq") else "")
                dup = [f"{via(c)} (same as {via(copy_of[c['hash']])})" for c in lst if c["hash"] in copy_of]
                # (each note on a line of its own: the texts of the survey (2026-11-24) end with no period, so a
                # space between them would run them into one sentence)
                note.setText("\n".join(
                    ["Measurement names differ: verify they're the same model before averaging"] * (len(names) > 1)
                    + [f"Unchecked by default (duplicate data): {', '.join(dup)}"] * bool(dup)
                    + [f"Unchecked by default: {', '.join(far)} (>2 dB from others on this rig)"] * bool(far)))
                if self.avg_hot == rig:
                    self.draw()
            for c in lst:
                cb = QCheckBox(f"{c['name']} · {c['source']}" + (f" · {c['n_files']} files" if c["n_files"] > 1 else ""))
                cb.setChecked(c["hash"] in sel)
                cb.toggled.connect(lambda on, h=c["hash"], sel=sel, update=update: (sel.add(h) if on else sel.discard(h), update()))
                bv.addWidget(cb)
            bv.addWidget(note)
            go = placed(bv, QHBoxLayout())
            go.addStretch(1)
            go.addWidget(btn)
            btn.clicked.connect(lambda _=False, lst=lst, sel=sel, btn=btn: self.use_average(lst, sel, btn))
            update()
            out.append(box)
        return out

    def _hover(self, i):
        self.hot = i
        self.draw()

    def _avg_hover(self, rig):
        self.avg_hot = rig
        self.draw()

    def draw(self):
        """The chart in the graph's own colours (theme.graph_colours(): never the accent, Windows' own colour): the
        best one for your target, or the one under the mouse, blue on top; the others grey (your target's rig) or dotted (other
        rigs); an average's box under the mouse: that average in green dashes. Drawn again when the theme changes."""
        ch = self.chart
        ch.clear()
        col, t = theme.graph_colours(), theme.tokens()
        ch.setBackground(col["bg"])
        for ax in ("left", "bottom"):
            ch.getAxis(ax).setPen(pg.mkPen(col["axis"]))
            ch.getAxis(ax).setTextPen(pg.mkPen(col["axis"]))
        ch.showGrid(x=True, y=True, alpha=0.2)
        pens = _pens(col, t)  # (the lines and their samples in the names' line: one pen each, so they look the same)
        self._set_names(pens)
        d = self.data
        if not d or not d["items"]:
            return
        f = np.asarray(d["f"])
        top = self.hot if self.hot >= 0 else 0
        order = [i for i in range(len(d["items"])) if i != top] + [top]
        for i in order:
            c = d["items"][i]
            ch.plot(f, np.asarray(c["vals"], dtype=float),
                    pen=pens["top" if i == top else "same" if self._same_rig(c) else "other"])
        if self.avg_hot:
            lst = [c for c in d["items"] if c.get("rig") == self.avg_hot and c["hash"] in self.picked.get(self.avg_hot, set())]
            if len(lst) >= 2:
                avg = np.mean([np.asarray(c["vals"], dtype=float) for c in lst], axis=0)
                ch.plot(f, avg, pen=pens["average"])  # (the graph's green)
        inside = (f >= 30) & (f <= 12000)
        vals = np.sort(np.concatenate([np.asarray(c["vals"], dtype=float)[inside] for c in d["items"]]))
        lo = np.floor((vals[int(len(vals) * 0.01)] - 3) / 5) * 5
        hi = np.ceil((vals[int(len(vals) * 0.99)] + 3) / 5) * 5
        ch.setYRange(lo, hi, padding=0)
        ch.setXRange(np.log10(20), np.log10(20000), padding=0)

    def _same_rig(self, c):
        """Drawn as on your target's rig: on it, or every one when the target's rig is not known (not compared)."""
        return not self.data.get("target_rig") or c.get("rig") == self.data["target_rig"]

    def _set_names(self, pens):
        """The names above the chart: only of the lines that these measurements give (a line that the pointer shows,
        on a row or an average's box, included), nothing before a search. Given again only when they change: the
        chart is drawn again at each move of the pointer from row to row."""
        d, items = self.data, []
        rows = (d or {}).get("items") or []
        if rows:
            items.append(("Best for your target, or the row at the pointer", "top"))
            # (with 2 or more, each one can be a line under the one on top: the pointer on another's row)
            if len(rows) > 1 and any(self._same_rig(c) for c in rows):
                items.append(("The rig of your target" if d.get("target_rig") else "The other measurements", "same"))
            if len(rows) > 1 and not all(self._same_rig(c) for c in rows):
                items.append(("Other rigs", "other"))
            if self.has_average:
                items.append(("An average (the pointer on its box)", "average"))
        key = [(name, pens[k].color().name(QColor.HexArgb), pens[k].widthF(), int(pens[k].style().value))
               for name, k in items]
        if key != getattr(self, "_names_key", None):
            self._names_key = key
            self.names.set_items([(name, pens[k]) for name, k in items])

    # ---------------------------------------------------------------- using
    def _off_for_job(self, btn):
        """btn off while its job runs. With the focus, it gives the focus to Close first (in sight, under the list): Qt
        gave it to the next control in the window's order, the next measurement's Use, and the list scrolled to it (79
        to 136 px, 2026-11-13). Returns what turns btn on again, with the focus back when it had it (a refusal)."""
        had = self.footer.close_btn is not None and self.focusWidget() is btn
        if had:
            self.footer.close_btn.setFocus(Qt.OtherFocusReason)
        btn.setEnabled(False)

        def back():
            btn.setEnabled(True)
            if had and self.focusWidget() is self.footer.close_btn:
                btn.setFocus(Qt.OtherFocusReason)
        return back

    def use(self, c, btn):
        back = self._off_for_job(btn)
        body = dict(c["body"], kind="measurement", settings=self.page.S)

        page = self.page

        def done(res, err):
            here = tasks.alive(self)  # (closed meanwhile: what was downloaded is still used)
            if err or (res or {}).get("error"):
                if here:
                    back()
                    QMessageBox.warning(self, "Use", str(err or res["error"]))
                return
            page.file_used(res)
            if here:
                self.accept()
        tasks.background(lambda: self.svc.call("/api/use", body), done)

    def use_average(self, lst, sel, btn):
        keys = [c["hash"] for c in lst if c["hash"] in sel]
        back = self._off_for_job(btn)
        btn.setText("In progress…")  # (a second click would save the average twice)
        body = {"keys": keys, "name": self.data["query"], "settings": self.page.S}

        page = self.page

        def done(res, err):
            here = tasks.alive(self)
            if err or (res or {}).get("error"):
                if here:
                    QMessageBox.warning(self, "Use the average", str(err or res["error"]))
                    back()
                    btn.setText(f"Use the average of {len(keys)}")
                return
            page.file_used(dict(res, kind="measurement", names=[]))
            if here:
                self.accept()
        tasks.background(lambda: self.svc.call("/api/compare/average", body), done)


def _redraw_on_theme(window):
    """The window's chart and links drawn again when Windows' theme or accent changes (their colours are not styled),
    for as long as the window is there: held weakly, so a window closed and deleted never stays for it (theme.apply
    lets go of a listener that raises RuntimeError)."""
    ref = weakref.ref(window)

    def again():
        w = ref()
        if w is None or not tasks.alive(w):
            raise RuntimeError("Which measurement is closed")
        w.recolour()
    theme.on_change(again)


def _pens(col, t):
    """The chart's pens (col: theme.graph_colours(), t: theme.tokens()): the one on top in blue, the others gray (your
    target's rig) or dotted (other rigs), an average in green dashes."""
    return {"top": pg.mkPen(col["with_eq"], width=2.5),
            "same": pg.mkPen(_colour(col["target"], 130), width=1.2),
            "other": pg.mkPen(_colour(col["axis"], 90), width=1.2, style=Qt.DotLine),
            "average": pg.mkPen(t["c4"], width=3, style=Qt.DashLine)}


def _colour(hex_, alpha):
    c = QColor(hex_)
    c.setAlpha(alpha)
    return c


def _esc(s):
    return str(s or "").replace("&", "&amp;").replace("<", "&lt;")
