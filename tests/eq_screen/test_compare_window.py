"""Which measurement to use? (ui\\compare_window.py): the model's measurements ranked for the target, each with its
score and reasons, and Use putting the top one in use. On a page opened by the eq_screen fixture, offline: what's
on this PC (the studio's samples) and in the app is ranked. The two are one chain: one window, ranked, then
its top Use. Its Windows 11 look: the chart in the graph's own colours, drawn again when
the theme changes; at the window's smallest every part has its room; the accent on its one main action; its warning
symbol read as "Warning"; and on a short screen (a laptop at 150 % or 175 %, stood in) it fits above the taskbar with
Close in sight. Each measurement's and average's box starts its words where a card's do."""
import pytest

from helpers import qt

NOTE = ("None of these was measured on the B&K 5128, the rig your target is made for, so every one will be off above "
        "about 2 kHz. A target made for the 711-type coupler would suit them better.")
# (a 1920 x 1080 laptop's room above the taskbar at 150 % and 175 %, as Qt gives it; and Windows 11's title bar there)
SMALL_SCREENS = ((1280, 672), (1097, 569))
TITLE_BAR = 32


def _read_as(widget):
    """What a screen reader reads for a widget (its accessible name)."""
    from PySide6.QtGui import QAccessible
    iface = QAccessible.queryAccessibleInterface(widget)
    return (iface.text(QAccessible.Name) if iface is not None else "") or ""


def _shown_with(page, monkeypatch, items=2):
    """Which measurement shown with a made-up answer (nothing compared or downloaded): `items` measurements on one rig
    (the B&K 5128), the target's, with a note to heed."""
    import numpy as np
    from ui import compare_window
    monkeypatch.setattr(compare_window.CompareWindow, "search_measurements", lambda self, auto=False: None)
    cw = compare_window.CompareWindow(page)
    f = np.geomspace(20, 20000, 60)
    made = [{"name": f"Model {k + 1}", "hash": f"h{k}", "rig": "5128", "rig_name": "B&K 5128", "sure": True,
             "source": f"Site {k + 1}", "site": f"Site {k + 1}", "n_files": 2, "channels": ["L", "R"], "dev": 0.5,
             "score": 80.0 - 9 * k, "reasons": [("+", "Same rig as your target"), ("−", "Stops at 16 kHz")],
             "vals": (np.sin(np.log(f)) * 3 + 1.5 * k).round(2).tolist(), "body": {"src": "db", "id": f"x{k}"}}
            for k in range(items)]
    cw.data = {"query": "Model", "items": made, "f": f.round(2).tolist(), "target_rig": "5128",
               "target_rig_name": "B&K 5128", "note": NOTE, "errors": [], "links": []}
    cw.render()
    cw.show()
    qt.pump(200)
    return cw


@pytest.fixture(scope="module")
def which(eq_screen):
    """Which measurement to use?, opened and shown, then "gate" searched and
    its answer waited for (up to 240 s, times the time factor). Made here, not in the first
    test, so that each test of the chain passes alone and in any sequence (Use failed when it ran first)."""
    from ui.compare_window import CompareWindow
    cw = CompareWindow(eq_screen.page)
    cw.show()
    cw.q.setText("gate")
    cw.search_measurements()
    compared = eq_screen.wait_for(lambda: cw.data is not None and not cw.busy, 240)
    return {"cw": cw, "compared": compared, "data": cw.data}


@pytest.mark.timeout(900)  # (the fixture waits for its answer: up to 240 s, times the time factor)
def test_ranks_the_measurements(eq_screen, which, check):
    cw, compared = which["cw"], which["compared"]
    items = (which["data"] or {}).get("items") or []
    check("ui: Which measurement to use ranks the model's measurements for the target (each with its score and reasons)",
          compared and items and all("score" in c and c.get("reasons") is not None for c in items)
          and items == sorted(items, key=lambda c: -c["score"]), (compared, cw.status.text()))


def test_says_when_nothing_could_be_loaded(eq_screen, monkeypatch, check):
    # (a fault this caught: when the model's measurements were found but none could
    # be loaded, the window failed with "list index out of range"; and its line said nothing called it was found)
    from eq import compare
    from helpers import qt, studio
    from ui.compare_window import CompareWindow
    # (two measurements of the model found, neither loadable: compare's search and download stood in, as
    # tests\eq\test_compare.py's nothing_loads does)
    found = [{"src": "db", "id": f"x{i}", "name": "Truthear GATe", "source": f"Site {i}", "site": f"Site {i}"}
             for i in range(2)]
    monkeypatch.setattr(compare, "candidates", lambda query, links=None: [dict(c) for c in found])

    def no_internet(c):
        raise OSError("no internet in the tests")
    monkeypatch.setattr(compare, "_fetch", no_internet)
    cw = CompareWindow(eq_screen.page)
    try:
        cw.data = compare.compare(eq_screen.page.S, "Truthear GATe", studio.target_path())
        cw.render()
        note = cw.note.text()
        # (said in the list, where they'd be: UI-RULES 21; it was the line over the chart)
        listed = [w.text() for w in cw.scroll.widget().findChildren(type(cw.status))]
        status = " ".join(t for t in listed if "load measurements" in t or "No downloadable results" in t)
        # (in the fold "Not loaded (n)", one on each line)
        from ui.forms import Fold
        folds = [f for f in cw.scroll.widget().findChildren(Fold) if f.btn.text().startswith("Not loaded")]
        reasons = [f.btn.text() + " " + " ".join(lab.text() for lab in f.body.findChildren(type(cw.status)))
                   for f in folds]
    finally:
        qt.close(cw)
    check("ui: Which measurement says, in its list, none of the model's measurements could be loaded, and why (not "
          "that nothing was found)",
          status == "Couldn't load measurements for “Truthear GATe”. Check “Not loaded” below for details."
          and note.startswith("Couldn't download measurements.") and reasons and "no internet in the tests" in reasons[0],
          (status, note, reasons))


@pytest.mark.timeout(900)  # (as above, when it runs first: the fixture waits for the answer)
def test_use_puts_the_top_one_in_use(eq_screen, which, check):
    from PySide6.QtWidgets import QPushButton
    page, cw = eq_screen.page, which["cw"]
    uses = [b for b in cw.scroll.widget().findChildren(QPushButton) if b.text() == "Use"]
    if uses:
        uses[0].click()
        eq_screen.wait_for(lambda: not cw.isVisible(), 60)
    check("ui: Which measurement's Use puts the top one in use", uses and not cw.isVisible() and page.curves is not None,
          len(uses))


# ---------------------------------------------------------------- the Windows 11 look
def test_chart_in_the_graphs_colours(eq_screen, monkeypatch, check):
    # (it drew the one on top in c1, the accent since stage 1 (Windows' own colour, any colour), and an average in c2,
    # the graph's pink EQ since stage 1, under a legend saying "Blue" and "Green dashes"; a theme change left it as
    # it was)
    from PySide6.QtCore import Qt
    from ui import theme
    qapp = eq_screen.qapp
    cw = _shown_with(eq_screen.page, monkeypatch)

    def seen():
        """The chart's background, its curves' colours (in drawing order: the one on top last) and the dashed ones'."""
        items = cw.chart.listDataItems()
        return (cw.chart.backgroundBrush().color().name(), [i.opts["pen"].color().name() for i in items],
                [i.opts["pen"].color().name() for i in items if i.opts["pen"].style() == Qt.DashLine])
    try:
        cw._avg_hover("5128")  # (the mouse over the average's box: its dashes drawn)
        light, t_light, g_light = seen(), theme.tokens(), theme.graph_colours()
        theme.apply(qapp, dark=True)
        qapp.processEvents()
        dark, t_dark, g_dark = seen(), theme.tokens(), theme.graph_colours()
    finally:
        qt.light(qapp)  # (the light theme back, whatever happened: every later test runs light)
        qapp.processEvents()
        qt.close(cw)

    def right(s, t, g):
        bg, curves, dashed = s
        return (bg == g["bg"].lower() and curves[:-1] and curves[-2] == g["with_eq"].lower()
                and dashed == [t["c4"].lower()] and t["accent"].lower() not in curves)
    check("restyle: Which measurement's chart takes the graph's own colours (blue the one on top, green dashes an "
          "average, never the accent) and is drawn again when the theme changes",
          right(light, t_light, g_light) and right(dark, t_dark, g_dark) and light[0] != dark[0],
          (light, dark, t_light["accent"], t_dark["accent"]))


def test_empty_model_box_has_no_gray_line(eq_screen, monkeypatch, check):
    # (the message line's "Enter a model name, e.g., “HD 600”" removed; the box
    # has the focus)
    from ui.compare_window import CompareWindow
    page = eq_screen.page
    real = page.svc.call

    def call(path, body=None):
        r = real(path, body)
        return dict(r, query="") if path == "/api/compare/query" else r
    monkeypatch.setattr(page.svc, "call", call)
    cw = CompareWindow(page)
    try:
        got = (cw.q.text(), cw.status.text())
    finally:
        qt.close(cw)
    check("which measurement: with an empty Model box the message line has no words", got == ("", ""), got)


def test_one_main_action(eq_screen, monkeypatch, check):
    # (Compare, the first Use and every "Average N and use" had the accent: two to four at once. Windows 11 keeps it
    # for the one main action)
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QPushButton
    from ui import compare_window
    seen, ran = {}, []
    for n in (2, 1):  # (two on the target's rig: an average offered; one: none)
        cw = _shown_with(eq_screen.page, monkeypatch, items=n)
        try:
            seen[n] = [b.text() for b in cw.findChildren(QPushButton) if b.property("primary") in (True, "true")]
            if n == 1:  # (Enter in the model's box compares, the button plain)
                monkeypatch.setattr(compare_window.CompareWindow, "search_measurements", lambda self, auto=False: ran.append(auto))
                cw.q.setFocus()
                QTest.keyClick(cw.q, Qt.Key_Return)
                seen["Compare"] = cw.go.property("primary") in (True, "true")
        finally:
            qt.close(cw)
    check("restyle: Which measurement has the accent on one button only, its main action: the average's when one is "
          "offered, else the first measurement's Use (Compare plain: Enter in the model's box runs it)",
          seen == {2: ["Use the average of 2"], 1: ["Use"], "Compare": False} and ran == [False], (seen, ran))


def test_warning_symbol_named(eq_screen, monkeypatch, check):
    # (a label holding Windows' warning symbol, a character of its icon font: a screen reader read that character,
    # which is nothing)
    from PySide6.QtWidgets import QLabel
    cw = _shown_with(eq_screen.page, monkeypatch)
    try:
        symbols = [w for w in cw.findChildren(QLabel) if w.isVisible() and len(w.text()) == 1
                   and 0xE000 <= ord(w.text()) <= 0xF8FF]  # (the icon font's characters)
        read = [_read_as(w) for w in symbols]
    finally:
        qt.close(cw)
    check("access: Which measurement's warning symbol (beside a note to heed) is read as “Warning” by a screen reader",
          read == ["Warning"], read)


def test_fits_a_small_screen(eq_screen, monkeypatch, check):
    # (at 700 x 660 at its smallest, and opening 860 high, its Close was under the taskbar of a 1920 x 1080 laptop at
    # 150 %, out of reach. The screen is stood in: the room Qt says it has above the taskbar)
    from PySide6.QtCore import QRect
    from PySide6.QtGui import QScreen
    from PySide6.QtWidgets import QPushButton, QWidget
    seen = {}
    for width, height in SMALL_SCREENS + ((1920, 1032),):  # (and a big screen: nothing changes there)
        monkeypatch.setattr(QScreen, "availableGeometry", lambda self, w=width, h=height: QRect(0, 0, w, h))
        cw = _shown_with(eq_screen.page, monkeypatch)  # (with a note to heed and an average: its fullest)
        try:
            opens = (cw.width(), cw.height())
            cw.resize(1, 1)  # (to its smallest)
            qt.pump(300)
            parts = [w for w in cw.findChildren(QWidget) if w.parentWidget() is cw and w.isVisible()]
            over = [(type(a).__name__, type(b).__name__) for i, a in enumerate(parts) for b in parts[i + 1:]
                    if a.geometry().intersects(b.geometry())]
            close = next(b for b in cw.findChildren(QPushButton) if b.text() == "Close")
            card = cw.chart.parentWidget()
            seen[height] = {
                "opens": opens, "smallest": (cw.width(), cw.height()),
                "fits": opens[1] + TITLE_BAR <= height and cw.height() + TITLE_BAR <= height
                and max(opens[0], cw.width()) <= width,
                "Close in sight": close.isVisible() and cw.rect().contains(close.geometry()), "over": over,
                "chart": (cw.chart.height(), cw.chart.minimumHeight(), card.rect().contains(cw.chart.geometry())),
                "list": (cw.scroll.height(), cw.scroll.minimumHeight()),
                "model's box": (cw.q.width(), cw.q.sizeHint().width())}
        finally:
            qt.close(cw)
    small, big = [seen[h] for _w, h in SMALL_SCREENS], seen[1032]
    check("restyle: Which measurement fits a laptop's screen at 150 % and 175 % (its size and its smallest above the "
          "taskbar): the chart and the measurements' list give up height, nothing over another, Close in sight; on a "
          "big screen it opens and shrinks as before",
          all(s["fits"] and s["Close in sight"] and not s["over"] and s["chart"][0] >= s["chart"][1] and s["chart"][2]
              and s["list"][0] >= s["list"][1] for s in small)
          # (690: with the names above the chart, at 660 their second line was cut)
          and big["opens"] == (940, 860) and big["smallest"] == (700, 690) and big["chart"][1:] == (150, True)
          and big["list"][1] == 120 and big["Close in sight"] and not big["over"], seen)
    # (Qt's own smallest
    # size counts each wrapped line of text once, and at it the model's box was a few letters wide beside a long
    # target name. On every screen here: the window's smallest width is 700 px on each)
    check("restyle: Which measurement at its smallest gives every part its room (the chart whole with its scale, the "
          "model's box its own width, nothing over another)",
          all(not s["over"] and s["chart"][0] >= s["chart"][1] and s["chart"][2]
              and s["model's box"][0] >= s["model's box"][1] for s in seen.values()),
          {h: (s["chart"], s["model's box"], s["over"][:3]) for h, s in seen.items()})


def test_boxes_words_start_as_a_cards(eq_screen, monkeypatch, check):
    # (each measurement's and each average's box is a card frame, whose padding leaves 4 px for
    # its layout's own margin; they kept Qt's 9, so their words started 22 px inside, 5 px further in than in Make an
    # EQ's cards)
    from PySide6.QtCore import QPoint
    from PySide6.QtWidgets import QFrame, QGroupBox, QWidget
    page = eq_screen.page
    card = next(b for b in page.findChildren(QGroupBox) if b.isVisible() and b.layout() is not None)

    def inset(box):
        """How far inside the box (from its left and its top) its first words or controls start."""
        kids = [w for w in box.findChildren(QWidget) if w.isVisible() and w.parentWidget() is box]
        at = [w.mapTo(box, QPoint(0, 0)) for w in kids]
        return min(p.x() for p in at), min(p.y() for p in at)
    cw = _shown_with(page, monkeypatch)  # (two on the target's rig: an average's box and two measurements')
    try:
        boxes = {f"{w.objectName()} {n}": inset(w) for n, w in enumerate(
            b for b in cw.scroll.widget().findChildren(QFrame) if b.objectName() in ("whichRow", "whichAverage"))}
        cards = inset(card)[0]
    finally:
        qt.close(cw)
    check("restyle: Which measurement's boxes (each measurement, each average) start their words where a card's do: as "
          "far inside as Make an EQ's cards, at the left and the top",
          len(boxes) == 3 and all(v == (cards, cards) for v in boxes.values()), (cards, boxes))


def test_no_average_of_copies(eq_screen, monkeypatch, check):
    # (once your own files' rigs were known, the sample's measurement found twice on this PC,
    # the same files in two folders, offered "Average the 2 measurements on the B&K 5128" with only "Tick at least 2":
    # the second left out as the same data. Copies of one measurement: nothing to average, so no box)
    from PySide6.QtWidgets import QFrame, QPushButton
    seen = {}
    for name, step in (("copies", 0.0), ("two different ones", 1.5)):
        cw = _shown_with(eq_screen.page, monkeypatch)
        try:
            for k, c in enumerate(cw.data["items"]):  # (the second the first's curve again, or 1.5 dB from it)
                c["vals"] = [v + step * k for v in cw.data["items"][0]["vals"]]
            cw.picked.clear()
            cw.render()
            qt.pump(100)
            seen[name] = {"averages": len([b for b in cw.scroll.widget().findChildren(QFrame)
                                           if b.objectName() == "whichAverage"]),
                          "accent on": [b.text() for b in cw.findChildren(QPushButton)
                                        if b.property("primary") in (True, "true")]}
        finally:
            qt.close(cw)
    check("restyle: Which measurement offers no average of copies of one measurement (the same files found twice on "
          "this PC: nothing to average), the first measurement's Use its main action then; two different ones on the "
          "rig are still offered their average",
          seen == {"copies": {"averages": 0, "accent on": ["Use"]},
                   "two different ones": {"averages": 1, "accent on": ["Use the average of 2"]}}, seen)


def test_texts_of_the_cards_and_the_average(eq_screen, monkeypatch, check):
    # (the score bar has no tooltip ("57 / 100" under it says it), the average's box has
    # its title and no gray line under it, and the notes under its ticks have no end periods, each on a line of its own)
    from PySide6.QtWidgets import QFrame, QLabel, QProgressBar
    cw = _shown_with(eq_screen.page, monkeypatch)
    try:
        bars = [b.toolTip() for b in cw.scroll.widget().findChildren(QProgressBar)]
        box = next(b for b in cw.scroll.widget().findChildren(QFrame) if b.objectName() == "whichAverage")
        words = [lab.text() for lab in box.findChildren(QLabel) if lab.text()]
        cw.data["items"][1]["dev"] = 2.5  # (the second far from the first: not ticked at the start)
        cw.picked.clear()
        cw.render()
        qt.pump(50)
        box = next(b for b in cw.scroll.widget().findChildren(QFrame) if b.objectName() == "whichAverage")
        far = [lab.text() for lab in box.findChildren(QLabel) if lab.text()]
    finally:
        qt.close(cw)
    names = "Measurement names differ: verify they're the same model before averaging"
    check("Which measurement: the score bars have no tooltip; the average's box has the title “Average (2 available on "
          "B&K 5128)” and no gray line; its notes are each on a line of their own",
          bars == ["", ""] and words == ["Average (2 available on B&K 5128)", names]
          and far == ["Average (2 available on B&K 5128)",
                      names + "\nUnchecked by default: Site 2 (>2 dB from others on this rig)"], (bars, words, far))


def _with_other_rig(cw):
    """A third measurement, on another rig (the 711), into the window shown by _shown_with: a dotted line."""
    c = dict(cw.data["items"][-1], name="Model on 711", hash="h711", rig="711", rig_name="711", score=40.0)
    c["vals"] = [v - 2 for v in c["vals"]]
    cw.data["items"].append(c)
    cw.picked.clear()
    cw.render()
    qt.pump(100)


def test_curve_names_only_of_lines_drawn(eq_screen, monkeypatch, check):
    # (the line under the chart always had the four names, also before a search and
    # with only one measurement, after a theme change too; it was given again at each move of the pointer)
    from ui import compare_window, theme
    qapp, seen = eq_screen.qapp, {}
    monkeypatch.setattr(compare_window.CompareWindow, "search_measurements", lambda self, auto=False: None)
    empty = compare_window.CompareWindow(eq_screen.page)
    empty.show()
    try:
        theme.apply(qapp, dark=True)  # (drawn again: still no data)
        qapp.processEvents()
        seen["no search"] = [n for n, _p in empty.names.items]
    finally:
        qt.light(qapp)
        qapp.processEvents()
        qt.close(empty)
    for n in (1, 2, 3):
        cw = _shown_with(eq_screen.page, monkeypatch, items=min(n, 2))
        try:
            if n == 3:
                _with_other_rig(cw)
            seen[n] = [name for name, _p in cw.names.items]
            if n == 3:
                given = []
                real = cw.names.set_items
                cw.names.set_items = lambda items, given=given, real=real: (given.append(1), real(items))
                for i in (1, 2, -1, 0, -1):  # (the pointer from row to row)
                    cw._hover(i)
                seen["given again on 5 moves"] = len(given)
        finally:
            qt.close(cw)
    best, rig, other, avg = ("Best for your target, or the row at the pointer", "The rig of your target", "Other rigs",
                             "An average (the pointer on its box)")
    check("ui: Which measurement's names under the chart are only of the lines that its measurements give (none before "
          "a search; one measurement: only the best; an average's name only when one is offered), given again only "
          "when they change, not at each move of the pointer",
          seen == {"no search": [], 1: [best], 2: [best, rig, avg], 3: [best, rig, other, avg],
                   "given again on 5 moves": 0}, seen)


def test_curve_names_samples_as_their_lines(eq_screen, monkeypatch, check):
    # (the sample of "Other rigs" had alpha 160 and its dotted lines 90, the gray one
    # was wider than its lines: each sample must look as its lines do)
    from PySide6.QtGui import QColor
    cw = _shown_with(eq_screen.page, monkeypatch)
    try:
        _with_other_rig(cw)
        cw._avg_hover("5128")  # (the average's line drawn too)
        look = lambda p: (p.color().name(QColor.HexArgb), round(p.widthF(), 2), int(p.style().value))
        lines = {look(i.opts["pen"]) for i in cw.chart.listDataItems()}
        samples = {name: look(p) for name, p in cw.names.items}
    finally:
        qt.close(cw)
    check("ui: each name's sample under Which measurement's chart has its lines' colour, alpha, width and style",
          len(samples) == 4 and all(s in lines for s in samples.values()), (samples, sorted(lines)))



def test_curve_names_above_the_chart(eq_screen, monkeypatch, check):
    # (the names were under the chart; UI-RULES 32 puts a graph's names next
    # to it, above Make an EQ's graph, as every graph of the app)
    cw = _shown_with(eq_screen.page, monkeypatch)
    try:
        qt.pump(100)
        top = lambda w: w.mapTo(cw, w.rect().topLeft()).y()
        seen = {"names": (top(cw.names), top(cw.names) + cw.names.height()), "chart": top(cw.chart),
                "same card": cw.names.parentWidget() is cw.chart.parentWidget()}
    finally:
        qt.close(cw)
    check("ui: Other measurements of this model has its curve names in a line above the chart, in its card (UI-RULES "
          "32)", seen["same card"] and seen["names"][1] <= seen["chart"], seen)

def test_labels_in_one_column(eq_screen, monkeypatch, check):
    # ("Rig of your target" sat at the window's left edge and its list at the far
    # right, out of line with "Model" beside its box. Now the labels are in one column, each control after its label)
    cw = _shown_with(eq_screen.page, monkeypatch)
    try:
        from PySide6.QtWidgets import QLabel
        label = {w.text(): w for w in cw.findChildren(QLabel) if w.text() in ("Model", "Rig of your target")}
        left = lambda w: w.mapTo(cw, w.rect().topLeft()).x()
        seen = {"labels": {k: left(w) for k, w in label.items()}, "model's box": left(cw.q), "rig's list": left(cw.rig),
                "rig's list beside its label": abs(cw.rig.mapTo(cw, cw.rig.rect().center()).y()
                                                   - label["Rig of your target"].mapTo(
                                                       cw, label["Rig of your target"].rect().center()).y()) <= 2}
    finally:
        qt.close(cw)
    check("ui: Which measurement's labels (Model, Rig of your target) in one column, the model's box and the rig's list "
          "after them, in line, each beside its label",
          len(seen["labels"]) == 2 and len(set(seen["labels"].values())) == 1
          and seen["model's box"] == seen["rig's list"] and seen["rig's list beside its label"], seen)


def _click_link(cw, name):
    """A click on the link of `name` in the links line: the label gives the href of that link."""
    import re
    lk = cw.links_line
    href = re.search(r"<a href='([^']+)'[^>]*>" + re.escape(name) + "</a>", lk.text()).group(1)
    lk.linkActivated.emit(href)


def test_website_link_starts_the_wait(eq_screen, monkeypatch, check):
    # (the picture from a website: a link of an entry that the app cannot download opens it in the
    # browser (recorded, helpers.qt) and waits for a picture of its graph; the picture closes the window and goes to
    # the tracer with the entry. Online stood in for net.offline() only: net.check() stays offline)
    import net
    from PySide6.QtWidgets import QApplication, QLabel
    from eq import databases
    from ui import picture_wait, tasks, trace_window
    from ui.trace_window import sample_image
    page = eq_screen.page
    page.svc.call("/api/db/refresh", {"settings": page.S})  # (offline: the saved lists)
    eq_screen.wait_for(lambda: any(it.get("link") for it in databases.items()), 120)
    entry = next(it for it in databases.items() if it.get("link") and it["name"] == "Truthear Gate")
    loaded = []
    monkeypatch.setattr(trace_window.TraceWindow, "load_image",
                        lambda self, img, name="Traced graph", jpeg=False, entry=None: loaded.append(entry))
    monkeypatch.setattr(picture_wait, "SETTLE_MS", 30)
    monkeypatch.setattr(net, "offline", lambda: False)
    QApplication.clipboard().clear()
    cw = _shown_with(page, monkeypatch)
    try:
        cw.data["links"] = [{"id": entry["id"], "name": entry["name"], "site": entry["site"], "rig": "B&K 5128",
                             "link": entry["link"]}]
        cw.render()
        words = [lab.text() for lab in cw.findChildren(QLabel) if "Truthear Gate" in lab.text()]
        n = len(qt.OPENED_URLS)
        _click_link(cw, entry["name"])
        qt.pump(50)
        wait = page.picture_wait
        started = (qt.OPENED_URLS[n:], wait is not None and wait.isVisible() and wait.parent() is cw)
        img, _s = sample_image()
        QApplication.clipboard().setImage(img)
        qt.wait_for(lambda: loaded, 20)
        closed = (not tasks.alive(wait) or not wait.isVisible(), cw.isVisible())
    finally:
        qt.close(cw)
        if getattr(page, "tracer", None) is not None:
            page.tracer.close()
        QApplication.clipboard().clear()
    check("Which measurement: the links line says that a click opens the website to trace a screenshot",
          words and words[0].startswith("No direct download (click to open and trace a screenshot): "), words)
    check("Which measurement: a link of a website entry starts the wait (the browser, then the wait window on top)",
          started == ([entry["link"]], True), started)
    check("Which measurement: the window closes when the picture comes, and the tracer gets it with the entry",
          closed == (True, False) and loaded and loaded[0]["name"] == "Truthear Gate", (closed, loaded))


def test_website_link_messages_in_the_window_line(eq_screen, monkeypatch, check):
    """The messages of the website flow for a link of Which measurement go into this window's own line (UI-RULES 7):
    offline, and after the time limit of the wait."""
    import net
    from PySide6.QtWidgets import QApplication
    from eq import databases
    from ui import picture_wait, tasks
    page = eq_screen.page
    page.svc.call("/api/db/refresh", {"settings": page.S})  # (offline: the saved lists)
    eq_screen.wait_for(lambda: any(it.get("link") for it in databases.items()), 120)
    entry = next(it for it in databases.items() if it.get("link") and it["name"] == "Truthear Gate")
    QApplication.clipboard().clear()
    cw = _shown_with(page, monkeypatch)
    said = {}
    try:
        cw.data["links"] = [{"id": entry["id"], "name": entry["name"], "site": entry["site"], "rig": "B&K 5128",
                             "link": entry["link"]}]
        cw.render()
        n = len(qt.OPENED_URLS)
        monkeypatch.setattr(net, "offline", lambda: True)
        _click_link(cw, entry["name"])
        qt.pump(50)
        said["offline"] = (cw.footer.line.text.text(), qt.OPENED_URLS[n:], getattr(page, "picture_wait", None))
        monkeypatch.setattr(net, "offline", lambda: False)
        monkeypatch.setattr(picture_wait, "TIMEOUT_MS", 200)
        _click_link(cw, entry["name"])
        qt.pump(50)
        wait = page.picture_wait
        qt.wait_for(lambda: wait is not None and (not tasks.alive(wait) or not wait.isVisible()), 10)
        qt.pump(50)
        said["time limit"] = (cw.footer.line.text.text(), cw.isVisible())
    finally:
        qt.close(cw)
        QApplication.clipboard().clear()
    check("Which measurement: offline, a link of a website entry opens nothing and the window's line says how to go "
          "online", said["offline"] == ("Offline: untick Offline in Settings to open this entry", [], None),
          said["offline"])
    check("Which measurement: after the time limit of the wait, the window's line says so and the window stays",
          said["time limit"] == ("Timed out after 10 minutes without a screenshot. Select the entry again.", True),
          said["time limit"])


def test_website_links_with_the_same_page_open_their_own_entry(eq_screen, monkeypatch, check):
    # (the entries of a database whose link is the page of the database (modernGraphTool, a name with a
    # comma) have the same link, and each link of the links line opened the last of them. Also:
    # a target entry from Which measurement goes to the tracer as a target)
    import net
    from PySide6.QtWidgets import QApplication
    from eq import databases
    page = eq_screen.page
    page.svc.call("/api/db/refresh", {"settings": page.S})  # (offline: the saved lists)
    eq_screen.wait_for(lambda: any(it.get("link") for it in databases.items()), 120)
    target = next(it for it in databases.items() if it.get("link") and it["kind"] == "target")
    meas = next(it for it in databases.items() if it.get("link") and it["name"] == "Truthear Gate")
    monkeypatch.setattr(net, "offline", lambda: False)
    QApplication.clipboard().clear()
    cw = _shown_with(page, monkeypatch)
    seen = {}
    try:
        page_link = meas["site_url"]
        cw.data["links"] = [{"id": it["id"], "name": it["name"], "site": it["site"], "rig": "B&K 5128",
                             "link": page_link} for it in (target, meas)]
        cw.render()
        for it in (target, meas):
            _click_link(cw, it["name"])
            qt.pump(50)
            wait = page.picture_wait
            seen[it["name"]] = (wait.entry.get("id"), wait.entry.get("as")) if wait is not None else None
            wait.reject()
            qt.pump(50)
    finally:
        qt.close(cw)
        QApplication.clipboard().clear()
    check("Which measurement: two links with the same address (the page of the database) each open their own entry, "
          "a target as a target and a measurement as a measurement",
          seen == {target["name"]: (target["id"], "target"), meas["name"]: (meas["id"], "measurement")}, seen)


EDGE = 12  # (how near a pixel is to the line from the letters' colour to the background: an edge)


def _link_pixels(label, colour, near=40, not_edge_of=None):
    """How many pixels of the label are near `colour` (each of red, green and blue within `near`). `not_edge_of`: a
    colour whose letters are on the label: the pixels at the edges of its letters (a mix of it and the background, the
    most frequent colour of the label, within EDGE of their line) are not counted."""
    import collections
    from PySide6.QtGui import QColor
    want, img = QColor(colour), qt.picture(label)
    pixels = [img.pixelColor(x, y).getRgb()[:3] for y in range(img.height()) for x in range(0, img.width(), 2)]
    w = want.getRgb()[:3]
    near_it = [p for p in pixels if max(abs(a - b) for a, b in zip(p, w)) <= near]
    if not_edge_of is None:
        return len(near_it)
    ink, bg = QColor(not_edge_of).getRgb()[:3], collections.Counter(pixels).most_common(1)[0][0]
    span = [b - a for a, b in zip(ink, bg)]
    size = sum(d * d for d in span) or 1

    def edge(p):  # (the nearest point of the line from the letters' colour to the background)
        t = min(1.0, max(0.0, sum((c - a) * d for c, a, d in zip(p, ink, span)) / size))
        return max(abs(c - (a + t * d)) for c, a, d in zip(p, ink, span)) <= EDGE
    return sum(1 for p in near_it if not edge(p))


def test_links_take_the_theme_of_the_moment(eq_screen, monkeypatch, check):
    # (made in light and changed to dark, the links line kept the light theme's dark
    # blue on the dark background. A label's rich text keeps the colour that its links had when it was set)
    import os
    from helpers import session
    from ui import theme
    qapp, seen = eq_screen.qapp, {}
    folder = os.path.join(session.SESSION.root, "pictures")
    os.makedirs(folder, exist_ok=True)
    try:
        for first, then in (("light", "dark"), ("dark", "light")):
            getattr(qt, first)(qapp)
            qapp.processEvents()
            colours = {}
            cw = _shown_with(eq_screen.page, monkeypatch)
            try:
                cw.data["links"] = [{"id": "x1", "name": "Truthear Gate", "site": "Hangout.Audio 5128",
                                     "rig": "B&K 5128", "link": "https://example.invalid/gate"}]
                cw.render()
                qt.pump(100)
                colours[first] = theme.tokens()["accent_text"]
                getattr(qt, then)(qapp)
                qapp.processEvents()
                qt.pump(100)
                colours[then] = theme.tokens()["accent_text"]
                lk = cw.links_line
                cw.scroll.ensureWidgetVisible(lk)
                qt.pump(50)
                qt.picture(lk).save(os.path.join(folder, f"which-links-made-{first}-then-{then}.png"))
                seen[f"made in {first}, then {then}"] = {
                    "pixels in the link colour of " + then: _link_pixels(lk, colours[then]),
                    "pixels in the link colour of " + first: _link_pixels(lk, colours[first],
                                                                          not_edge_of=colours[then])}
            finally:
                qt.close(cw)
    finally:
        qt.light(qapp)  # (the light theme back, whatever happened: every later test runs light)
        qapp.processEvents()
    # (the theme of the moment's colour: the link's whole letters; the other theme's: none, the edges of the letters
    # (where the colour goes over to the background's) not counted. With these words the link is on the
    # second line, and 26 edge pixels of the light link were near the dark link colour: 102 against 26, not 10 times.
    # The dark link colour itself is 37 from that line, so a link in it is still counted)
    ok = all(v[f"pixels in the link colour of {k.split(', then ')[1]}"] >= 20
             and v[f"pixels in the link colour of {k.split(', then ')[1]}"]
             >= 10 * v[f"pixels in the link colour of {k.split()[2].rstrip(',')}"] for k, v in seen.items())
    check("Which measurement: the links of its links line take the link colour of the theme of the moment (made in "
          "light then changed to dark, and the opposite)", len(seen) == 2 and ok, seen)


def test_use_keeps_the_list_where_it_is(eq_screen, monkeypatch, check):
    # (measured with the fault: a measurement's Use or the average's Use, clicked, went off
    # with the focus while its job ran; Qt gave the focus to the next measurement's Use, and the list scrolled to it,
    # 79 to 136 px. Now Close has the focus while the job runs, and a refused job gives it back)
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QPushButton
    from ui import compare_window
    jobs = []
    monkeypatch.setattr(compare_window.tasks, "background", lambda fn, done, *a, **k: jobs.append(done))
    seen = {}
    for which in ("Use", "Use the average"):
        cw = _shown_with(eq_screen.page, monkeypatch, items=6)
        try:
            cw.activateWindow()
            qt.pump(50)
            shown = [b for b in cw.scroll.widget().findChildren(QPushButton) if b.isVisible()]
            b = ([x for x in shown if x.text() == "Use"][3] if which == "Use"
                 else next(x for x in shown if x.text().startswith("Use the average")))
            cw.scroll.ensureWidgetVisible(b, 0, 100)
            qt.pump(50)
            bar = cw.scroll.verticalScrollBar()
            at = bar.value()
            QTest.mouseClick(b, Qt.LeftButton, Qt.NoModifier, QPoint(10, 10))
            qt.pump(50)
            during = (bar.value(), QApplication.focusWidget() is cw.footer.close_btn, b.isEnabled())
            jobs.pop()(None, "refused")  # (a stand-in answer: the job refused)
            qt.pump(50)
            seen[which] = (at, during, (bar.value(), QApplication.focusWidget() is b, b.isEnabled()))
        finally:
            qt.close(cw)
    check("which measurement: Use and the average's Use leave the list where it was while their job runs, the focus "
          "on Close, and give the focus back to the button when the job is refused (the list scrolled to the next "
          "measurement's Use)",
          len(seen) == 2 and all(d == (at, True, False) and a == (at, True, True) for at, d, a in seen.values()), seen)


def test_a_refused_use_leaves_a_focus_that_you_moved(eq_screen, monkeypatch, check):
    # (a refused job gives the focus back to its button only when Close still has it. A focus
    # moved meanwhile, to the Model box, stays there)
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QPushButton
    from ui import compare_window
    jobs = []
    monkeypatch.setattr(compare_window.tasks, "background", lambda fn, done, *a, **k: jobs.append(done))
    seen = {}
    for which in ("Use", "Use the average"):
        cw = _shown_with(eq_screen.page, monkeypatch, items=6)
        try:
            cw.activateWindow()
            qt.pump(50)
            shown = [b for b in cw.scroll.widget().findChildren(QPushButton) if b.isVisible()]
            b = ([x for x in shown if x.text() == "Use"][3] if which == "Use"
                 else next(x for x in shown if x.text().startswith("Use the average")))
            cw.scroll.ensureWidgetVisible(b, 0, 100)
            qt.pump(50)
            QTest.mouseClick(b, Qt.LeftButton, Qt.NoModifier, QPoint(10, 10))
            qt.pump(50)
            on_close = QApplication.focusWidget() is cw.footer.close_btn
            cw.q.setFocus(Qt.TabFocusReason)  # (the focus moved while the job runs)
            qt.pump(50)
            jobs.pop()(None, "refused")  # (a stand-in answer: the job refused)
            qt.pump(50)
            seen[which] = (on_close, QApplication.focusWidget() is cw.q, b.isEnabled())
        finally:
            qt.close(cw)
    check("which measurement: a focus moved to the Model box while the job of Use or of the average's Use runs stays "
          "there when the job is refused (it went back to the button)",
          seen == {"Use": (True, True, True), "Use the average": (True, True, True)}, seen)


def test_each_reason_is_in_sight(eq_screen, monkeypatch, check):
    # (the reasons' grid is put into the row as it is made, ui.placed: filled and not put in, no reason showed)
    from PySide6.QtWidgets import QLabel
    cw = _shown_with(eq_screen.page, monkeypatch)
    try:
        shown = [lab.text() for lab in cw.findChildren(QLabel) if lab.isVisible()]
        seen = {text: shown.count(text) for text in ("Same rig as your target", "Stops at 16 kHz")}
    finally:
        cw.close()
        cw.deleteLater()
    check("ui: Which measurement to use shows each measurement's reasons, a line each",
          seen == {"Same rig as your target": 2, "Stops at 16 kHz": 2}, seen)


def test_the_list_starts_at_the_windows_inset(eq_screen, monkeypatch, check):
    # (its cards' edges in line with the chart's and the folds': the list had Qt's own 9 px around it)
    cw = _shown_with(eq_screen.page, monkeypatch)
    try:
        m = cw.scroll.widget().layout().contentsMargins()
        seen = (m.left(), m.top(), m.right(), m.bottom())
    finally:
        cw.close()
        cw.deleteLater()
    check("ui: Which measurement to use: no margin of its own around the list of measurements", seen == (0, 0, 0, 0), seen)
