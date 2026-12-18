"""Sources (AutoEQ Local's Settings › Sources, natively): where Find… looks.
- This PC: the folders searched for curve files, a list with "Add a folder…" (Windows' folder dialog) and a ✕ on each
  row (Undo in the window's line); empty, it says that Downloads, Documents, Desktop and Music are searched; and
  "Search again" (the same folders searched again for new files)
- Online databases: every database by kind of rig, each on or off (a group at once too), how many curves each list
  has, a search and All / On / Off; ones you added switched off as the others (kept in the list), and taken off
  only with their row's ✕ (Undo in the window's line)
- Add a database: from squig.link's list (searched; one clicked fills the address box, double-clicked is added), or
  any squig.link-style page by its address; one Add, beside the box (Enter there too)
Changes are saved at once and the lists load again a moment later (offline: the saved ones). The footer is every
window's (window_parts.Footer): Update the lists (online only) and Open the downloads folder at the left, its own
message line, Close; a list with nothing to show says so.
The look: Windows 11's; the folders' and the databases' lists are styled as the lists by theme_sheet's find_windows
(sourcesTree). Its size kept within the screen's free
room (window_parts.fit_to_screen). A tab for each part (This PC, Online databases, Add a database),
so each list has the full height of the window; its footer stays in sight.
"""
import os

from PySide6.QtCore import QEvent, Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QDialog, QFileDialog, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QPushButton, QStackedWidget, QTreeWidget, QTreeWidgetItem,
                               QVBoxLayout, QWidget)

import net
from ui import bubble, help_window, icons, placed, tasks, theme
from ui.search_combo import SearchCombo
from ui.theme_sheet import CARD
from ui.window_parts import EmptyText, Footer, enter_presses, fit_to_screen, muted as _muted

url_key = lambda u: u.strip().rstrip("/").lower()


class Sources(QDialog):
    def __init__(self, page):
        super().__init__(page)
        self.page, self.svc = page, page.svc
        self.setWindowTitle("Sources: where Find… looks")
        # (Qt's own minimum counts each wrapped line of text once, and then pushed the databases' tree over the
        # heading under it: room here for the notes on two lines. Both within the screen's free room: on a smaller
        # screen its lists are shorter, each on its own tab)
        fit_to_screen(self, (760, 820), (560, 700))
        S = page.S
        S["databases"].setdefault("enabled", [])
        S["databases"].setdefault("extra", [])
        S["databases"].setdefault("disabled", [])
        S["databases"].setdefault("extra_off", [])
        self.st, self.dir = {"sites": []}, None
        outer = QVBoxLayout(self)
        outer.setContentsMargins(CARD, CARD, CARD, CARD)  # (Windows 11's roomier edges, as every window's)
        # (a tab for each part, as Find…'s sources: each list gets the full height of the window;
        # in one page the online databases showed approximately 5 rows)
        tabs = placed(outer, QHBoxLayout())
        tabs.setSpacing(20)
        self.pages = QStackedWidget()
        self.tab_btns = []
        for i, name in enumerate(("This PC", "Online databases", "Add a database")):
            b = QPushButton(name)
            b.setCheckable(True)
            b.setChecked(i == 1)
            theme.mark(b, nav=True, flush=True)
            b.clicked.connect(lambda _=False, i=i: self.show_tab(i))
            tabs.addWidget(b)
            self.tab_btns.append(b)
        tabs.addStretch(1)
        outer.addWidget(self.pages, 1)

        def page_of():
            w = QWidget()
            lay = QVBoxLayout(w)
            lay.setContentsMargins(0, 8, 0, 0)
            self.pages.addWidget(w)
            return lay
        v = page_of()
        v.addWidget(QLabel("Folders to search (including subfolders)"))
        # (a list with Windows' folder dialog, a ✕ on each row; a box of typed
        # paths, one on each line, took a wrong path with no word)
        self.folders = QTreeWidget()
        self.folders.setObjectName("sourcesTree")  # (as the databases' list: theme_sheet's find_windows)
        self.folders.setHeaderHidden(True)
        self.folders.setRootIsDecorated(False)
        self.folders.setColumnCount(2)
        self.folders.setAccessibleName("Folders to search")
        fh = self.folders.header()
        fh.setStretchLastSection(False)
        fh.setSectionResizeMode(0, QHeaderView.Stretch)
        fh.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        help_window.tag(self.folders, "library.folders")
        # (an empty list says what is searched then, in its middle: UI-RULES 21)
        usual = [f.replace("\\", "/").rstrip("/").split("/")[-1] for f in page.meta.get("library_defaults") or []]
        usual = usual or ["Downloads", "Documents", "Desktop", "Music"]
        names = ", ".join(usual[:-1]) + " and " + usual[-1] if len(usual) > 1 else usual[0]
        self.folders_empty = EmptyText(self.folders, f"No folders added, so {names} are searched")
        v.addWidget(self.folders, 1)
        row = placed(v, QHBoxLayout())
        self.add_folder_btn = QPushButton("Add a folder…")
        icons.put(self.add_folder_btn, "add")
        self.add_folder_btn.clicked.connect(self.add_folder)
        help_window.tag(self.add_folder_btn, "library.folders")
        row.addWidget(self.add_folder_btn)
        rescan = QPushButton("Search again")
        icons.put(rescan, "find")
        rescan.clicked.connect(self.rescan)
        row.addWidget(rescan)
        self.lib_status = _muted()
        row.addWidget(self.lib_status, 1)
        self.render_folders()
        v = page_of()
        # ("3 days": databases.MAX_AGE, the age at which a saved list is downloaded again)
        v.addWidget(_muted("Lists update every 3 days. Curves download when you click Use or Preview."))
        bar = placed(v, QHBoxLayout())
        self.filter = QLineEdit()
        self.filter.setPlaceholderText("Search databases…")
        self.filter.setClearButtonEnabled(True)
        self.filter.textChanged.connect(self.render)
        bar.addWidget(self.filter, 1)
        self.show_box = SearchCombo()
        self.show_box.setAccessibleName("Show the databases")
        for k, name in (("all", "All"), ("on", "On"), ("off", "Off")):
            self.show_box.addItem(name, k)
        self.show_box.sort_items(pinned=1)  # (All on top, the others A to Z: UI-RULES 22)
        self.show_box.activated.connect(lambda _i: self.render())
        bar.addWidget(self.show_box)
        self.db_status = _muted()
        self.db_status.setWordWrap(False)  # (one line beside the box: wrapped, "curves" went to a line of its own)
        bar.addWidget(self.db_status)
        self.tree = QTreeWidget()
        self.tree.setObjectName("sourcesTree")  # (as the lists: theme_sheet's find_windows)
        self.tree.setMinimumHeight(110)  # (the window's main list: a few rows, however small the window)
        self.tree.setHeaderLabels(["Database", "Curves", "", ""])  # (its website, then the ✕ of one you added)
        self.tree.setAccessibleName("Online databases")
        hd = self.tree.header()
        hd.setStretchLastSection(False)
        hd.setSectionResizeMode(0, QHeaderView.Stretch)
        hd.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        hd.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        hd.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.tree.itemChanged.connect(self.item_changed)
        self.tree.installEventFilter(self)  # (Enter on a database's row opens its website: eventFilter)
        help_window.tag(self.tree, "databases")
        v.addWidget(self.tree, 1)
        v = page_of()
        # (the gray line above the list: only offline, when squig.link's list did not load, and with its count; while
        # the list loads it is hidden, as the list's own line tells it)
        self.dir_note = _muted()
        v.addWidget(self.dir_note)
        self.dir_q = QLineEdit()
        self.dir_q.setPlaceholderText("Search by name or type (IEMs, 5128, headphones)…")
        self.dir_q.setClearButtonEnabled(True)
        self.dir_q.textChanged.connect(self.render_squiglink_list)
        v.addWidget(self.dir_q)
        self.dir_list = QListWidget()
        self.dir_list.setAccessibleName("squig.link's databases")
        self.dir_list.itemDoubleClicked.connect(self._add_listed)
        # (an empty list says why, in its middle: offline, or its list loading; UI-RULES 21)
        self.dir_empty = EmptyText(self.dir_list, "")
        # (one clicked: its address in the box, for the one Add under the list, UI-RULES 19; "+ Add" in its words
        # looked like a button, and a click on it did nothing)
        self.dir_list.itemClicked.connect(lambda it: it.data(Qt.UserRole) and self.url.setText(it.data(Qt.UserRole)))
        v.addWidget(self.dir_list, 1)
        row = placed(v, QHBoxLayout())
        self.url = QLineEdit()
        self.url.setPlaceholderText("https://example.squig.link/")
        self.url.setClearButtonEnabled(True)
        self.url.returnPressed.connect(lambda: self._add_typed())
        row.addWidget(self.url, 1)
        add = QPushButton("Add")
        icons.put(add, "add")
        add.clicked.connect(self._add_typed)
        row.addWidget(add)
        self.pages.setCurrentIndex(1)
        refresh = QPushButton("Update the lists")
        icons.put(refresh, "refresh")
        refresh.setToolTip("Refresh database lists (not while offline)")
        refresh.clicked.connect(lambda: self.refresh(force=True))
        folder = QPushButton("Open the downloads folder")
        icons.put(folder, "folder")
        folder.clicked.connect(lambda: self.svc.call("/api/open", {"what": "downloads"}))
        for b in (refresh, folder):
            b.setAutoDefault(False)
        self.footer = Footer(self, [refresh, folder])  # (under the page: always in sight, as every window's)
        outer.addWidget(self.footer)
        enter_presses(self)  # (Enter in the address box adds it; anywhere else it presses nothing)
        self._refresh_soon = QTimer(self, singleShot=True, interval=500, timeout=self.refresh)
        self._poll = QTimer(self, interval=700, timeout=self.poll)
        self._lib_poll = QTimer(self, interval=600, timeout=self.poll_lib)
        self.poll()
        self.poll_lib()
        self.load_squiglink_list()

    def show_tab(self, i):
        self.pages.setCurrentIndex(i)
        for k, b in enumerate(self.tab_btns):
            b.setChecked(k == i)

    # ---------------------------------------------------------------- this PC
    def folder_list(self):
        return self.page.S["library"].setdefault("folders", [])

    def render_folders(self):
        """A row for each folder to search, as saved (a path with %VAR% or ~ too), with its ✕ (UI-RULES 18)."""
        self.folders.clear()
        for path in self.folder_list():
            it = QTreeWidgetItem([path, ""])
            it.setToolTip(0, path)
            self.folders.addTopLevelItem(it)
            x = QPushButton("✕")
            theme.mark(x, quiet=True)
            x.setToolTip("Remove folder")
            x.setAccessibleName(f"Remove {path} from the list")
            x.setAutoDefault(False)
            x.clicked.connect(lambda _=False, p=path: self.remove_folder(p))
            self.folders.setItemWidget(it, 1, x)
        self.folders_empty.refresh()

    def folders_changed(self):
        self.page.save_settings_soon()
        # (not inside a row's own button's click: drawing the list again deletes the button)
        QTimer.singleShot(0, self, self.render_folders)

    def add_folder(self):
        """Windows' folder dialog; the folder chosen goes at the end of the list (one already there is said)."""
        have = self.folder_list()
        start = os.path.expandvars(os.path.expanduser(have[-1])) if have else os.path.expanduser("~")
        got = QFileDialog.getExistingDirectory(self, "Add a folder", start)
        if not got:
            return
        got = os.path.normpath(got)
        same = lambda p: os.path.normcase(os.path.normpath(os.path.expandvars(os.path.expanduser(p))))
        if any(same(p) == same(got) for p in have):
            bubble.tell(self.add_folder_btn, "Folder already added")
            return
        have.append(got)
        self.folders_changed()

    def remove_folder(self, path):
        """A folder off the list (its ✕), with Undo in the window's line, which puts it back in its place (UI-RULES
        20). With no folder left, the usual folders are searched: the empty list says so."""
        have = self.folder_list()
        if path not in have:
            return
        at = have.index(path)
        copies = have.count(path)  # (old settings can list a folder twice: ✕ takes one)
        have.remove(path)
        self.folders_changed()

        def undo():
            now = self.folder_list()
            if now.count(path) < copies:  # (not added again meanwhile)
                now.insert(min(at, len(now)), path)
                self.folders_changed()
        name = path.replace("\\", "/").rstrip("/").split("/")[-1] or path
        self.footer.say(f"Removed “{name}”", undo=undo)

    def rescan(self):
        self.svc.call("/api/settings", {"settings": self.page.S})
        self.svc.call("/api/library/scan", {"settings": self.page.S, "force": True})
        self._lib_poll.start()
        self.poll_lib()

    def poll_lib(self):
        st = self.svc.call("/api/library")
        if st.get("error") and not st.get("folders"):
            self.lib_status.setText(f"Search failed: {st['error']}")
            return
        files = lambda n, what: f"{n} {what} file{'' if n == 1 else 's'}"
        if st.get("scanning"):
            self.lib_status.setText(f"Searching… {files(st.get('found', 0), 'curve')}")
            self._lib_poll.start()
            return
        self._lib_poll.stop()
        where = ", ".join(f.replace("\\", "/").rstrip("/").split("/")[-1] for f in st.get("folders") or [])
        self.lib_status.setText(f"Search interrupted: {st['error']}" if st.get("error") else
                                f"{files(st.get('found', 0), 'curve')} in {where}"
                                + (f" ({files(st['cloud'], 'cloud-only OneDrive')} skipped; download to include)"
                                   if st.get("cloud") else ""))

    # ---------------------------------------------------------------- the online databases
    def rows(self):
        S, meta = self.page.S, self.page.meta
        by_url = {s.get("url"): s for s in self.st.get("sites") or []}
        rows = [dict(d, on=(d["name"] not in S["databases"]["disabled"]) if d.get("on", True)
                     else d["name"] in S["databases"]["enabled"], builtin=d.get("on", True), extra=False)
                for d in meta.get("database_sites") or []]
        # (only ones still yours: one just removed came straight back from the last status. One switched off stays a
        # row with no list loaded: named and grouped as the EQ part names them, from squig.link's saved list, or by
        # its address without "https://" in "Added by you")
        mine = {url_key(u) for u in S["databases"]["extra"]}
        off = {url_key(u) for u in S["databases"]["extra_off"]}
        rows += [{"name": s["name"], "url": s["url"], "group": s.get("group") or "added",
                  "on": url_key(s["url"]) not in off, "extra": True, "builtin": False}
                 for s in self.st.get("sites") or [] if s.get("extra") and url_key(s["url"]) in mine]
        have = {url_key(r["url"]) for r in rows}
        # (web addresses only: an address of a file from a restored backup's settings opened as a program at its ↗)
        rest = [u for u in S["databases"]["extra"] if url_key(u) not in have
                and str(u).lower().startswith(("http://", "https://"))]
        named = self.svc.call("/api/db/added", {"urls": rest}).get("sites") or {} if rest else {}
        for u in rest:
            if url_key(u) in have:  # (the same address twice in the settings: one row)
                continue
            have.add(url_key(u))
            n = named.get(u) or {}
            rows.append({"name": n.get("name") or u.split("://")[-1].rstrip("/"), "url": u,
                         "group": n.get("group") or "added", "on": url_key(u) not in off, "extra": True,
                         "builtin": False})
        return rows, by_url

    def set_on(self, d, on):
        db = self.page.S["databases"]
        if d["extra"]:  # (a page you added stays in the list, switched off: only its ✕ removes it)
            kept = [u for u in db["extra_off"] if url_key(u) != url_key(d["url"])]
            db["extra_off"] = kept if on else kept + [d["url"]]
            return
        key = "disabled" if d["builtin"] else "enabled"
        names = set(db[key])
        names.discard(d["name"]) if on == d["builtin"] else names.add(d["name"])
        db[key] = sorted(names)

    def changed(self):
        self.page.save_settings_soon()
        self._refresh_soon.start()

    def render(self):
        rows, by_url = self.rows()
        groups = self.page.meta.get("database_groups") or []
        keys = {g for g, _t in groups}
        f = self.filter.text().strip().lower()
        show = self.show_box.currentData()
        # (the focus and the selected row kept: a ✕ clicked or Space on a row draws the list again, and the focus went
        # out of the window with the deleted button, the row back to none: UI-RULES 30)
        focus_in = self.tree.isAncestorOf(self.focusWidget()) if self.focusWidget() is not None else False
        now = self.tree.currentItem()
        now = self._row_key(now) if now is not None else None
        self.tree.blockSignals(True)
        self.tree.clear()
        total_on, shown = 0, 0
        after = self.tree  # (the rows' buttons right after the list in the Tab sequence, not after Close)
        for g, title in groups:
            members = [r for r in rows if (r["group"] if r["group"] in keys else "added") == g]
            if not members:
                continue
            on = [r for r in members if r["on"]]
            total_on += len(on)
            n = sum((by_url.get(r["url"]) or {}).get("count", 0) for r in on)
            vis = [r for r in members if (not f or f in r["name"].lower()) and (show == "all" or (show == "on") == r["on"])]
            if not vis:
                continue
            top = QTreeWidgetItem([title, f"{len(on)} of {len(members)} on" + (f" · {n:,}" if n else ""), "", ""])
            # (its tick set here, not by Qt's auto-tristate: that switched every database off one by one before the
            # group's own change could ask about the ones you added)
            top.setFlags(top.flags() | Qt.ItemIsUserCheckable)
            top.setData(0, Qt.UserRole, ("group", g))
            self.tree.addTopLevelItem(top)
            shown += 1
            for d in vis:
                s = by_url.get(d["url"])
                count = ("off" if not d["on"] else "" if not s else "failed to load" if s.get("error")
                         # (list only: marked by the app, or it refused a download, as its lists say)
                         else f"{s.get('count', 0):,}" + (" · from image" if d.get("browse") or s.get("list_only")
                                                          else ""))
                if d["on"] and not s and self.st.get("loading"):
                    count = "loading…"
                # (one you added has its website too, its ✕ after it)
                it = QTreeWidgetItem([d["name"], count, "", ""])
                it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
                it.setCheckState(0, Qt.Checked if d["on"] else Qt.Unchecked)
                it.setData(0, Qt.UserRole, ("site", d))
                if s and s.get("error"):
                    from ui.picture_wait import plain_tip  # (a server's own words can be in the error)
                    it.setToolTip(1, plain_tip(s["error"]))
                top.addChild(it)
                # (the row's website as a quiet button, as every row's command: it was plain text that a click in its
                # column opened. Not in the Tab sequence: about 150 of them came after
                # the list. Enter on the row opens it from the keyboard; its name for a screen reader names the row)
                site = QPushButton("↗ website")
                theme.mark(site, quiet=True)
                site.setAutoDefault(False)
                site.setFocusPolicy(Qt.NoFocus)
                site.setProperty("a11y_skip", True)  # (reached by Enter on its row: the accessibility checks know)
                site.setAccessibleName(f"Open the website of {d['name']}")
                site.clicked.connect(lambda _=False, d=d: self.open_site(d))
                self.tree.setItemWidget(it, 2, site)
                if d["extra"]:  # (one you added: its row's ✕, as every list's, UI-RULES 18; it was the word Remove)
                    x = QPushButton("✕")
                    theme.mark(x, quiet=True)
                    x.setToolTip("Remove database")
                    x.setAccessibleName(f"Remove {d['name']} from the list")
                    x.setAutoDefault(False)
                    x.clicked.connect(lambda _=False, d=d: self.remove_added(d))
                    self.tree.setItemWidget(it, 3, x)
                    QWidget.setTabOrder(after, x)
                    after = x
            n_on = sum(d["on"] for d in vis)
            top.setCheckState(0, Qt.Checked if n_on == len(vis) else Qt.Unchecked if not n_on else Qt.PartiallyChecked)
            top.setExpanded(True)
        if not shown:  # (a list with nothing to show says so, UI-RULES 21)
            none = QTreeWidgetItem(["No matches. Try a different search or select All." if f or show != "all" else
                                    "No databases yet. Click Add a database.", "", "", ""])
            none.setFlags(Qt.NoItemFlags)
            none.setData(0, Qt.UserRole, ("none", None))
            self.tree.addTopLevelItem(none)
        if now is not None:
            again = next((x for x in self._all_rows() if self._row_key(x) == now), None)
            if again is not None:
                self.tree.setCurrentItem(again)
        self.tree.blockSignals(False)
        if focus_in and self.isVisible():
            self.tree.setFocus(Qt.OtherFocusReason)
        self.db_status.setText("In progress…" if self.st.get("loading") else
                               f"{total_on} on · {self.st.get('count', 0):,} curves")

    def _all_rows(self):
        for i in range(self.tree.topLevelItemCount()):
            top = self.tree.topLevelItem(i)
            yield top
            for j in range(top.childCount()):
                yield top.child(j)

    @staticmethod
    def _row_key(it):
        kind, d = it.data(0, Qt.UserRole) or (None, None)
        return (kind, url_key(d["url"]) if kind == "site" else d)

    def eventFilter(self, obj, ev):
        if obj is self.tree and ev.type() == QEvent.KeyPress and ev.key() in (Qt.Key_Return, Qt.Key_Enter) \
                and not ev.modifiers() & ~Qt.KeypadModifier:
            it = self.tree.currentItem()
            kind, d = (it.data(0, Qt.UserRole) or (None, None)) if it is not None else (None, None)
            if kind == "site":
                self.open_site(d)
            return True  # (Enter on the list presses no button: UI-RULES 4)
        return super().eventFilter(obj, ev)

    def item_changed(self, it, col):
        kind, d = it.data(0, Qt.UserRole)
        if col != 0:
            return
        if kind == "group":  # (every database of the group on or off)
            state = it.checkState(0)
            if state == Qt.PartiallyChecked:
                return
            on = state == Qt.Checked
            for r in [it.child(i).data(0, Qt.UserRole)[1] for i in range(it.childCount())]:
                self.set_on(r, on)
        else:
            self.set_on(d, it.checkState(0) == Qt.Checked)
        self.changed()
        # (not inside the item's own signal: render deletes it; the window its owner, so a window closed and deleted
        # meanwhile drops it instead of reaching for its deleted tree)
        QTimer.singleShot(0, self, self.render)

    def open_site(self, d):
        """A database's ↗ website: its page in the browser (offline: said, nothing opens)."""
        if net.offline():  # (said in this window's line, as every "Offline: …", UI-RULES 7)
            self.footer.say(net.OFFLINE_WEBSITES)
        elif str(d.get("url", "")).lower().startswith(("http://", "https://")):  # (never a file: it would run)
            QDesktopServices.openUrl(QUrl(d["url"]))

    def remove_added(self, d):
        """A database you added, off the list (its ✕), with Undo in the window's line, which puts it back in its place,
        on or off as it was (UI-RULES 20)."""
        db = self.page.S["databases"]
        key = url_key(d["url"])
        at = next((i for i, u in enumerate(db["extra"]) if url_key(u) == key), len(db["extra"]))
        was_off = any(url_key(u) == key for u in db["extra_off"])
        db["extra"] = [u for u in db["extra"] if url_key(u) != key]
        db["extra_off"] = [u for u in db["extra_off"] if url_key(u) != key]
        self.changed()
        QTimer.singleShot(0, self, self.render)  # (not inside its own button's click: render deletes the button)

        def undo():
            if any(url_key(u) == key for u in db["extra"]):  # (added again meanwhile)
                return
            db["extra"].insert(min(at, len(db["extra"])), d["url"])
            if was_off:
                db["extra_off"].append(d["url"])
            self.changed()
            self.render()
            self.render_squiglink_list()
        self.footer.say(f"Removed “{d['name']}”", undo=undo)

    def refresh(self, force=False):
        self.svc.call("/api/db/refresh", {"settings": self.page.S, "force": force})
        self._poll.start()
        self.poll()

    def poll(self):
        self.st = self.svc.call("/api/db")
        if not self.st.get("loading"):
            self._poll.stop()
        else:
            self._poll.start()
        self.render()

    # ---------------------------------------------------------------- adding one
    def say_dir_note(self, text):
        """The gray line above squig.link's list: hidden with no text (an empty line kept its room)."""
        self.dir_note.setText(text)
        self.dir_note.setVisible(bool(text))

    def load_squiglink_list(self):
        if net.offline():
            self.say_dir_note("Offline: you can still add a database by URL")
            self.dir_empty.set_text("Offline: untick Offline in Settings to browse squig.link's list")
            return
        self.say_dir_note("")
        self.dir_empty.set_text("Loading squig.link's list…")

        def done(res, err):
            items = (res or {}).get("items") or []
            if err or not items:
                self.say_dir_note("You can still add a database by URL below")
                # ("10 minutes": databases.RETRY_AFTER, the time before a failed try asks squig.link again)
                self.dir_empty.set_text("Couldn't load squig.link's list. Check your connection and reopen Sources in "
                                        "10 minutes.")
                return
            self.dir = items
            self.say_dir_note(f"{len(items)} squig.link databases")
            self.render_squiglink_list()
        tasks.background(lambda: self.svc.call("/api/db/directory"), done, owner=self)

    def listed(self):
        rows, _ = self.rows()
        return {url_key(r["url"]) for r in rows}

    def render_squiglink_list(self):
        self.dir_list.clear()
        if not self.dir:
            return
        have = self.listed()
        ws = self.dir_q.text().lower().split()
        hits = [d for d in self.dir if all(w in (d["name"] + " " + d.get("type", "")).lower() for w in ws)]
        for d in hits[:60]:
            added = url_key(d["url"]) in have
            it = QListWidgetItem(f"{d['name']}  ·  {d.get('type', '')}" + ("   ✓ Added" if added else ""))
            if not added:
                it.setData(Qt.UserRole, d["url"])
            self.dir_list.addItem(it)
        if not hits:  # (a list with nothing to show says so, UI-RULES 21)
            self.dir_list.addItem("No matches. Try a different search.")
        if len(hits) > 60:
            self.dir_list.addItem(f"{len(hits) - 60} more: keep typing to filter")

    def _add_typed(self):
        if self.add_database(self.url.text()):  # (refused: kept in the box to correct)
            self.url.clear()

    def _add_listed(self, it):
        """A database double-clicked in the list: added as if typed (its first click put its address in the box, which
        stayed there after: Add then said it was in the list already)."""
        if it.data(Qt.UserRole):
            self.url.setText(it.data(Qt.UserRole))
            self._add_typed()

    def add_database(self, u):
        u = (u or "").strip()
        if not u.startswith(("http://", "https://")):
            bubble.tell(None, "Enter a database URL starting with https:// or http://", near=self)
            return False
        if url_key(u) in self.listed():
            bubble.tell(None, "Database already added", near=self)
            return False
        self.page.S["databases"]["extra"].append(u)
        self.changed()
        # (offline, the app loads no list: only "Database added")
        self.footer.say("Database added" if net.offline() else "Database added. Loading list…")
        self.render()
        self.render_squiglink_list()
        return True

    def done(self, r):
        self.svc.call("/api/settings", {"settings": self.page.S})  # (kept now, not in a moment)
        if self._refresh_soon.isActive():  # (a change still to load: the lists load now, in the background)
            self.svc.call("/api/db/refresh", {"settings": self.page.S})
        for t in (self._refresh_soon, self._poll, self._lib_poll):
            t.stop()
        super().done(r)
