"""Help (ui\\help_window.py, ui\\help_texts.py): its words told in AutoEQ Studio's own controls, every "See also" and
F1 key found, the search, and F1 on a control; its look in Windows 11's, light
and dark, in a Python of its own: applying the theme restyles the whole application, as test_theme.py
says; its page from the top for a search and named for a screen reader, and Rig tags' words as Find… shows the tags."""
import json
import os
import re

from helpers import paths, session, subproc

COVERS_FILES = ("app/ui/*.py",)  # (st-083 reads every ui file's help_window.tag(...) calls)


def test_words_name_the_apps_controls(check):
    from ui.help_texts import WIKI
    words = json.dumps(WIKI, ensure_ascii=False)
    # ("Match loudness" only as the names of Settings' two tick boxes: AutoEQ
    # Local's Listen called its Same level so)
    gone = [w for w in ("(top bar)", "AutoEQ Local", "Settings › Sources", "Settings › App",
                        "Adjust next to", '"id": "presets"') if w in words]
    if words.count("Match loudness") != (words.count("Match loudness when EQ is off")
                                         + words.count("Match loudness of a device's profiles")):
        gone.append("Match loudness")
    # (an ⓘ is AutoEQ Studio's own control, bubble.InfoMark after a label (UI-RULES 127); Help names
    # it only so, never as the ⓘ of AutoEQ Local's page)
    if words.count("ⓘ") != len(re.findall(r"[Tt]he ⓘ after the label ", words)):
        gone.append("ⓘ")
    check("help: its words name AutoEQ Studio's controls (an ⓘ only as the ⓘ after a label; no top bar, presets or "
          "browser of AutoEQ Local's page)", not gone, gone)


def test_links_and_f1_keys(check):
    from ui import help_window as hw
    by = hw._by_id()
    missing = [(e["id"], s) for e in by.values() for s in e.get("see") or [] if s not in by]
    keys = set()
    ui = os.path.join(paths.PROJECT_APP, "ui")  # (the project's own sources)
    for name in os.listdir(ui):
        if name.endswith(".py"):
            with open(os.path.join(ui, name), encoding="utf-8") as fh:
                keys |= set(re.findall(r'help_window\.tag\([^,]+, "([^"]+)"\)', fh.read()))
    unknown = sorted(k for k in keys if not hw.help_key(k))
    check("help: every “See also” opens an entry, and every control tagged for F1 has a help text",
          not missing and not unknown and len(keys) >= 10, (missing, unknown, len(keys)))


def test_search_and_going_to_an_entry(qapp, check):
    from ui import help_window as hw
    w = hw.open_at()
    try:
        w.q.setText("rig change database")  # ("rig change" alone is in 16 entries)
        found = w.found
        w.q.setText("zzzz qqqq")
        none = "No results matching all words. Try fewer words." in w.view.toPlainText()
        w.q.setText("rig")
        w.show_entry("set-best-fit-filter-counts")
        cur = _current(w)
        check("help: the search keeps the entries with every word; going to an entry clears a search that hid it and "
              "lights it", 0 < found < 15 and none and w.q.text() == "" and w.page_now == "set-best-fit-filter-counts"
              and cur == "set-best-fit-filter-counts", (found, none, w.page_now, cur))
    finally:
        w.close()


def _current(w):
    from PySide6.QtCore import Qt
    it = w.toc.currentItem()
    return it.data(0, Qt.UserRole) if it is not None else None


def test_a_search_with_results_after_one_without(qapp, check):
    # (after a search without results, a search with results left "No results" on the page)
    from ui import help_window as hw
    w = hw.open_at()
    try:
        w.q.setText("")
        w.show_entry("rig-tags")
        w.q.setText("zzzz qqqq")
        none = "No results" in w.view.toPlainText()
        w.q.setText("rig change database")
        by = hw._by_id()
        page, cur = w.view.toPlainText(), _current(w)
        shown = cur in by and not w.items[cur].isHidden() and page.startswith(by[cur]["title"])
        check("help: a search with results after one without shows a result on the page (not “No results”), chosen "
              "in the contents", none and "No results" not in page and shown and w.page_now == cur,
              (none, page[:60], cur, w.page_now))
        w.q.setText("")
        w.show_entry("unit-conversion")
        w.q.setText("rig change")
        check("help: a search keeps the entry that was open on the page when it is one of the results",
              w.page_now == "unit-conversion" and _current(w) == "unit-conversion", (w.page_now, _current(w)))
    finally:
        w.q.setText("")
        w.close()


def test_keys_in_the_contents_open_entries(qapp, check):
    # (only a click opened an entry; the page shows one entry at a time, so the arrow keys
    # and Enter must open them too)
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from helpers import qt
    from ui import help_window as hw
    w = hw.open_at()
    try:
        w.q.setText("")
        w.show_entry("start")
        for i in range(w.toc.topLevelItemCount()):
            w.toc.topLevelItem(i).setExpanded(False)
        qt.pump(50)
        QTest.keyClick(w.toc, Qt.Key_Down)
        down = w.page_now
        QTest.keyClick(w.toc, Qt.Key_Right)  # (a group row: the Right key opens it, as before)
        opened = w.items["questions"].isExpanded()
        QTest.keyClick(w.toc, Qt.Key_Down)
        first_q = w.items["questions"].child(0).data(0, Qt.UserRole)
        entry = w.page_now
        QTest.keyClick(w.toc, Qt.Key_Up)
        QTest.keyClick(w.toc, Qt.Key_Left)  # (and the Left key closes it)
        closed = not w.items["questions"].isExpanded()
        check("help: the arrow keys in the contents open the entry (or group) they go to; Left and Right close and "
              "open a group", down == "questions" and opened and entry == first_q and closed,
              (down, opened, entry, first_q, closed))
        w.toc.blockSignals(True)  # (a row made current without opening it: then Enter opens it)
        w.toc.setCurrentItem(w.items["questions"])
        w.toc.blockSignals(False)
        w.show_page("start")
        QTest.keyClick(w.toc, Qt.Key_Return)
        check("help: Enter in the contents opens the chosen entry", w.page_now == _current(w) != "start",
              (w.page_now, _current(w)))
    finally:
        w.close()


def test_clearing_the_search_keeps_the_entry_s_group_open(qapp, check):
    # (clearing the search closed every group, the one with the entry shown too)
    from ui import help_window as hw
    w = hw.open_at()
    try:
        w.q.setText("")
        w.q.setText("filter")
        now = w.page_now
        w.q.setText("")
        opened, ups = [], []
        p = w.items[now].parent()
        while p is not None:
            opened.append(p.isExpanded())
            ups.append(p.data(0, 0x0100))  # (Qt.UserRole: the row's anchor)
            p = p.parent()
        others = [sid for _t, sid, _e in w.sections if w.items[sid].isExpanded() and sid not in ups]
        check("help: clearing the search closes the groups, but not the group of the entry on the page",
              now in hw._by_id() and opened and all(opened) and not others and w.page_now == now,
              (now, opened, others))
    finally:
        w.close()


def test_help_has_a_smallest_size(qapp, check):
    # (it could be made 392 x 153, its page 40 px wide)
    from helpers import qt
    from ui import help_window as hw
    w = hw.open_at()
    try:
        w.resize(100, 100)
        qt.pump(100)
        size, page = w.size().toTuple(), w.view.width()
        check("help: its window has a smallest size, the page beside the contents still wide enough to read",
              size[0] >= 680 and size[1] >= 400 and page >= 300, (size, page))
    finally:
        w.resize(1000, 760)
        w.close()


def test_names_agree_with_their_controls(check):
    # (one name for one item: Help called the rig list “Target is made for”. The graph
    # handle's tooltip and menu: tests/eq_screen/test_help_tags.py, as that part loads the EQ part. The control's name
    # is read from the source, not from a CompareWindow, which needs the EQ part too. Only the words in quotes, not
    # the code around them: a QLabel(...) of a name kept in a variable is the
    # same control)
    from ui import help_window as hw
    with open(os.path.join(paths.PROJECT_APP, "ui", "compare_window.py"), encoding="utf-8") as fh:
        control = '"Rig of your target"' in fh.read()
    title = hw._by_id()["set-cmp-rig"]["title"]
    check("help: the entry of Other measurements' rig list has the name of the control (“Rig of your target”)",
          control and title == "Rig of your target", (control, title))


def test_f1_on_a_control(qapp, check):
    from PySide6.QtWidgets import QCheckBox
    from ui import help_window as hw
    box = QCheckBox("x")
    hw.tag(box, "scoring.band_hz.1")
    # (the tooltip is the setting's line only, without "F1 opens Help." at its end)
    check("help: F1 on a control opens its setting's entry (a “to” box: its “from” box's); its tooltip is the line of "
          "the setting, with no “F1 opens Help.”",
          hw.entry_of_widget(box) == "set-scoring-band-hz" and box.toolTip()
          and "F1 opens Help." not in box.toolTip() and "\n" not in box.toolTip(), box.toolTip())
    bare = QCheckBox("x")
    hw.tag(bare, "best_fit.filter_counts.1")
    check("help: F1 on a control whose line is removed still opens its setting's entry; the control has no tooltip",
          hw.entry_of_widget(bare) == "set-best-fit-filter-counts" and bare.toolTip() == "", bare.toolTip())


def test_no_text_names_the_f1_key(qapp, check):
    # (the user decided: the F1 key stays, no text names it. Help's All settings, README.md and README.txt once
    # did)
    from ui import help_window as hw
    w = hw.open_at()
    found = []
    try:
        for anchor in ["start", "settings"] + [sid for _t, sid, _e in w.sections] + list(hw._by_id()):
            w.show_page(anchor)
            if re.search(r"\bF1\b", w.view.toPlainText()):
                found.append(anchor)
    finally:
        w.close()
    for name in ("README.md", "README.txt"):
        with open(os.path.join(paths.PROJECT, name), encoding="utf-8") as fh:
            found += [f"{name}:{i}" for i, line in enumerate(fh, 1) if re.search(r"\bF1\b", line)]
    check("help: no text names the F1 key (every page of Help's window, README.md, README.txt)", not found, found)


LOOK = r'''
import json, re, sys, time
sys.path.insert(0, sys.argv[1])
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import QApplication, QStyle, QTreeWidgetItemIterator
qapp = QApplication([])
from ui import theme, help_window as hw
out = {}
def settle():
    for _ in range(20):
        qapp.processEvents()
        time.sleep(0.01)
def shown_items(toc):
    out, it = [], QTreeWidgetItemIterator(toc)
    while it.value():
        item = it.value()
        p, seen = item.parent(), not item.isHidden()
        while seen and p is not None:
            seen = not p.isHidden() and p.isExpanded()
            p = p.parent()
        if seen:
            out.append(item)
        it += 1
    return out
for dark in (False, True):
    theme.apply(qapp, dark=dark, contrast=False)
    w = hw.open_at()
    w.resize(1000, 760)
    w.q.setText("")
    for i in range(w.toc.topLevelItemCount()):
        w.toc.topLevelItem(i).setExpanded(False)
    w.show_page("start")
    settle()
    toc, vw = w.toc, w.toc.viewport().width()
    top = [toc.topLevelItem(i) for i in range(toc.topLevelItemCount())]
    start = [len(shown_items(toc)), any(it.isExpanded() for it in top)]
    img = w.view.grab().toImage()  # (the page's top: the room above its first words)
    k = img.devicePixelRatio()
    w.show_entry("rig-tags")
    settle()
    t = theme.tokens()
    page = w.view.document().toHtml()
    links = {c for s in re.findall(r'<a href="#[^"]*"><span style="([^"]*)"', page) for c in re.findall(r"color:(#\w{6})", s)}
    cur = toc.currentItem()
    # (rows cut with "…": the room for a row's words is its rect less the sheet's padding, 5 px 4 px, and Qt's own
    # margin; the words wrapped in it need more height than the row has. Frequent problems open: the long questions)
    w.items["questions"].setExpanded(True)
    settle()
    margin = 8 + 2 * (toc.style().pixelMetric(QStyle.PM_FocusFrameHMargin, None, toc) + 1)
    wide = []
    for it in shown_items(toc):
        r = toc.visualItemRect(it)
        need = QFontMetrics(it.font(0)).boundingRect(QRect(0, 0, max(r.width() - margin, 1), 100000),
                                                     Qt.TextWordWrap, it.text(0)).height()
        if r.right() >= vw or need > r.height() - 10:
            wide.append((it.text(0)[:40], r.width(), r.height(), need))
    w.items["questions"].setExpanded(False)
    v = out["dark" if dark else "light"] = {
        "start": start, "links": sorted(links), "accent_text": t["accent_text"],
        "chosen": cur is not None and cur.data(0, Qt.UserRole) == "rig-tags" and cur.parent().isExpanded(),
        "one entry": page.count("<h3") == 1, "page": img.pixelColor(int(w.view.width() * k / 2), int(5 * k)).name(),
        "card": t["card"], "wide": wide, "name": w.view.accessibleName()}
    w.q.setText("filter")
    settle()
    groups = [it for it in shown_items(toc) if it.childCount()]
    found = [it for it in shown_items(toc) if not it.childCount()]
    v["search"] = [bool(found), all(g.isExpanded() for g in groups),
                   all(w._matches(hw._by_id()[it.data(0, Qt.UserRole)], ["filter"]) for it in found
                       if it.data(0, Qt.UserRole) in hw._by_id())]
    w.q.setText("")
    w.show_entry("set-best-fit-filter-counts")
    settle()
    cur = toc.currentItem()
    v["setting"] = [cur.data(0, Qt.UserRole), cur.parent().isExpanded(), w.view.document().toHtml().count("<h3")]
print(json.dumps(out))
'''


def test_the_look_follows_the_theme(check):
    # (the Windows 11 look: the page was the colour of a text box and its links the accent's fill colour;
    # long questions in the contents came out wider than the list. The contents are groups
    # that open and close, and the page shows one entry at a time)
    out = subproc.run_python(LOOK, session.SESSION.app)
    d = out.data or {}
    check("help: its page and contents are cards as the rest of the app, its links in the accent's text colour, the "
          "entry asked for alone on the page and chosen in the contents (its group open), light and dark",
          len(d) == 2 and all(v["links"] == [v["accent_text"]] and v["chosen"] and v["one entry"] and v["page"] == v["card"]
                              for v in d.values()), d or out.stderr[-300:])
    check("help: the contents start with their groups closed (a few rows), and no entry is wider than the list",
          len(d) == 2 and all(v["start"][0] <= 12 and not v["start"][1] and not v["wide"] for v in d.values()),
          {m: (v["start"], v["wide"][:3]) for m, v in d.items()} if d else out.stderr[-300:])
    check("help: a search keeps the entries with its words, each group with one open; F1's entry (a setting) opens "
          "its group and is alone on the page; the page is named for a screen reader (“Help page”)",
          len(d) == 2 and all(v["search"] == [True, True, True] and v["setting"] == ["set-best-fit-filter-counts", True, 1]
                              and v["name"] == "Help page" for v in d.values()),
          {m: (v["search"], v["setting"], v["name"]) for m, v in d.items()} if d else out.stderr[-300:])


def test_rig_tags_say_what_find_shows(check):
    # (Help said a guessed tag (“711?”) had a dashed outline and that ⇄ was blue when its conversion is for
    # your target's rig; Find… draws every tag as the same plain chip, the “?” and “ ⇄” in its words)
    from ui import help_window as hw
    e = hw._by_id()["rig-tags"]
    words = " ".join(x for b in e["body"] for x in (b if isinstance(b, list) else [b]))
    check("help: Rig tags says what Find… shows: every tag the same plain chip, its words saying how sure (“5128”, "
          "“711?”, “rig ?”, “mixed”, “5128 ⇄”), no dashed outline or blue",
          not any(w in words.lower() for w in ("dashed", "outline", "blue"))
          and all(f"“{tag}”" in words for tag in ("5128", "711?", "rig ?", "mixed", "5128 ⇄")), words)


def test_help_fits_a_small_screen(qapp, monkeypatch, check):
    # (it opened 760 high, under the taskbar of a 1920 x 1080 laptop at 150 % (672
    # px above it) and 175 %)
    from helpers import qt
    from ui.help_window import HelpWindow
    seen = qt.on_screens(monkeypatch, HelpWindow)
    big = seen[qt.BIG_SCREEN]
    check("help: its window opens within a laptop's screen at 150 % and 175 % (above the taskbar, its smallest size "
          "too), its parts not squeezed; on a big screen as before (1000 x 760)",
          all(seen[s]["fits"] for s in qt.SMALL_SCREENS) and big["fits"] and big["opens"] == (1000, 760), seen)


def test_help_starts_a_cards_room_from_its_edges(qapp, check):
    # (Help kept Qt's own 11 px, every other window CARD, UI-RULES 5)
    from ui import help_window as hw
    from ui.theme_sheet import CARD
    w = hw.open_at()
    try:
        m = w.layout().contentsMargins()
        edges = (m.left(), m.top(), m.right(), m.bottom())
    finally:
        w.close()
    check("help: its words and lists start CARD (16 px) from the window's edges, as every window's", edges == (CARD,) * 4,
          edges)


def test_going_to_an_entry_opens_its_page_once(qapp, monkeypatch, check):
    # (the entry's row made the current one opened its page too: the page was made two times for one F1)
    from ui import help_window as hw
    w = hw.open_at()
    opened = []
    real = type(w).show_page
    monkeypatch.setattr(type(w), "show_page", lambda self, *a, **k: opened.append(a[0]) or real(self, *a, **k))
    try:
        w.show_entry("set-best-fit-filter-counts")
        cur = _current(w)
    finally:
        w.close()
    check("help: going to an entry opens its page once, and its row is the current one",
          opened == ["set-best-fit-filter-counts"] and cur == "set-best-fit-filter-counts", (opened, cur))


def test_two_entries_say_what_the_app_does(check):
    # (Help said that an EQ changes the measurement, and that Known rig hides only the guessed rigs: an EQ changes
    # the sound, and the tick box in Find… hides the unknown, the guessed and the mixed ones)
    from ui import help_window as hw
    words = {i: " ".join(x for b in hw._by_id()[i]["body"] for x in (b if isinstance(b, list) else [b]))
             for i in ("frequency-response", "set-pk-f-sure")}
    check("help: Frequency response says that the EQ changes the sound, not the measurement; Known rig names the "
          "three kinds of item that it hides",
          "changes the sound of your IEM or headphone" in words["frequency-response"]
          and "changes the measurement" not in words["frequency-response"]
          and all(w in words["set-pk-f-sure"] for w in ("unknown rig", "guessed rig", "mixed rigs")), words)


def test_sentences_that_a_correction_wrote_stay_whole(check):
    # (each was corrected once: a wrong time for Undo, a setting that the app no longer has, half a sentence lost.
    # A sentence is one piece of text in Help: a part missing from it is missing here)
    from ui.help_texts import WIKI
    texts = []

    def walk(v):
        if isinstance(v, str):
            texts.append(v)
        for x in (v.values() if isinstance(v, dict) else v if isinstance(v, list) else ()):
            walk(x)
    walk(WIKI)
    wanted = (
        "When you click the row, the app updates the profile immediately. The message has Undo for 20 seconds "
        "(Ctrl+Z does the same). After Undo, the profile has its previous EQ again. Undo is not possible after you "
        "delete the profile, or after its file changes again.",
        "A calculation in progress continues when you start a manual EQ: its progress and Cancel stay in the card. "
        "When it ends, the manual EQ stays in Your result. The calculated EQ is in “EQs that you made”.",
        "If the app cannot trace the image automatically, the tracer opens on the tab where your input is necessary.",
        "Add a database: one from the list of squig.link, or a page of the same type. A database that you added "
        "stays in the list when disabled",
        "The app downloads an online curve when you use it or show a preview of it. Some databases do not let the "
        "app download their files.",
        "It sorts them for your target and gives the causes (rig, consensus, bass, averaging, data). It can also "
        "calculate the average of more than one measurement from one rig.",
        "Select it as Your EQ app. Save filters writes its file to your Saved EQs folder",
        "Add as measurement saves the curve and does not change it.",
        "Add as target saves the selected curve as a target and does not change it.",
        # (the tracer keeps its result while no curve from the picture is added, the target line too: "the curve")
        "You can paste the same image again before you add a curve from it. Then the tracer keeps the result and "
        "your changes.")
    gone = [w for w in wanted if not any(w in t for t in texts)]
    check("help: the sentences that a correction wrote are whole", not gone, gone)


def test_all_settings_a_theme_change_and_help_over_the_next_window(qapp, monkeypatch, check):
    # (All settings' first lines whole, with its list; a change of the theme draws the page that shows again, not
    # only the contents; and Help that comes back over the next window is in front and takes input)
    from PySide6.QtCore import Qt
    from ui import help_window as hw
    w = hw.open_at()
    seen = {}
    try:
        w.show_page("settings")
        text = w.view.toPlainText()
        seen["All settings"] = ("change the value by one step." in " ".join(text.split()), "<ul" in w.view.toHtml())
        w.show_entry("set-best-fit-filter-counts")
        before = w.view.toPlainText()
        opened = []
        real = type(w).show_page
        monkeypatch.setattr(type(w), "show_page", lambda self, *a, **k: opened.append(a[0]) or real(self, *a, **k))
        w._retheme()
        seen["theme"] = (opened, w.view.toPlainText() == before)
        monkeypatch.undo()
        front = []
        monkeypatch.setattr(type(w), "raise_", lambda self: front.append("raised"))
        monkeypatch.setattr(type(w), "activateWindow", lambda self: front.append("active"))
        w.setWindowModality(Qt.ApplicationModal)
        hw._under_gone(w)
        seen["in front"] = front
    finally:
        monkeypatch.undo()
        w.setWindowModality(Qt.NonModal)
        w.close()
    check("help: All settings has its first lines and its list; a theme change draws the page that shows again; Help "
          "shown again after the window under it closed is in front and active",
          seen == {"All settings": (True, True), "theme": (["set-best-fit-filter-counts"], True),
                   "in front": ["raised", "active"]}, seen)
