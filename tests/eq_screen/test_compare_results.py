"""Compare… on Make an EQ (ui\\compare_results.py): the result shown now and another side by side (the error as the
result card works it out, every number, both filter tables), and Show B putting B on the result card. Moved from
eq_checks.py's compare_results_checks: one page for the file (the eq_screen fixture) with a History EQ on the card, as
the old check had, and a made-up run of this session to compare it with (the result's first 4 filters). Then the
graph's colours (Windows 11's look, 2026-10-23: the graph's own, never the accent), light and dark, the window at
its smallest, and its numbers and filter tables in Windows 11's table look (no grid lines, each heading over its
words at the left, rows told apart by their shade)."""
import pytest

from helpers import eqpage, qt
from ui.compare_results import CompareResults, options


@pytest.fixture(scope="module")
def history_eq(eq_screen):
    """A History EQ of at least 4 filters on the result card (eq_checks.py lines 1528-1532, 1573-1574 and 1583: a
    quick run, saved as "UI check", brought back with History's Show). B is its first 4 filters, so the check needs
    4 or more: the old run's pick happened to have 5 of the 3 and 5 it tried; here Best fit tries 5 filters only, so
    its result has 5."""
    page = eq_screen.page
    page.choose_app("apo")  # (your EQ app as the old checks had chosen it before their run, line 1491)
    eqpage.quick_run(eq_screen, counts=(5,))  # (raises when the run makes no result)
    entry = eqpage.save_result(eq_screen, "UI check")
    eqpage.show_from_history(eq_screen, entry)
    _run, r = page.current()
    if r is None or len(r["filters"]) < 4:
        raise RuntimeError(f"Compare's check needs a result of 4 filters or more on the card: {r and len(r['filters'])}")
    return entry


def test_compare_two_results(eq_screen, history_eq, check):
    page = eq_screen.page
    run, r = page.current()
    first = page.sel
    # (lines 2481-2499: another run of this session to compare with, the result with its first four filters; Compare
    # opened, B chosen, Show B; then that run taken away and the first result shown again)
    extra = dict(run, n=99, pick="cmp-4", best="cmp-4", device=page.curves["name"],
                 results=[dict(r, id="cmp-4", n_filters=4, rms=r["rms"] + 0.3, filters=r["filters"][:4])])
    page.session_runs.append(extra)
    opts = options(page)
    dlg = CompareResults(page)
    if len(opts) > 1:  # (B: the other run's result; the lists are A to Z, so by its name)
        dlg.combos[1].setCurrentIndex(dlg.combos[1].findText(opts[1]["label"]))
    a_rms = dlg.numbers.item(0, 1).text() if dlg.numbers.rowCount() else ""
    card = page.stats()["rms"]
    names = [dlg.numbers.item(i, 0).text() for i in range(dlg.numbers.rowCount())]
    apart = dlg.apart.text()  # (the maximum difference: a line under the values, the UI audit, 2026-11-08)
    rows = (dlg.tables[0].rowCount(), dlg.tables[1].rowCount())
    other = opts[1] if len(opts) > 1 else None
    if other and other["rid"] is not None:
        dlg.show_on_card(1)
    moved = page.sel
    dlg.close()
    page.session_runs.remove(extra)
    page.run_result = run
    page.show_result(first)
    # was eq_checks.py:2500
    check("compare: the result shown now and another side by side (the error as the result card's, every number, "
          "both filter tables); Show B puts it on the result card", len(opts) >= 2 and opts[0]["label"].startswith("Shown: ")
          and a_rms == f"{card:.2f}" and len(names) == 5 and apart.startswith("Max difference in the range (A vs. B): ")
          and rows[0] == len(page.enabled_filters()) and rows[1] == 4
          and (other is None or other["rid"] is None or moved == other["rid"]) and page.cmp_btn.isVisibleTo(page),
          (len(opts), a_rms, card, names, rows, moved))


def test_compare_texts_of_the_text_survey(eq_screen, history_eq, check):
    # (the text survey, area 20, 2026-11-24: the line above A and B and the tooltip of Show A / Show B removed; the
    # two messages of Show A / Show B in the owner's words)
    from PySide6.QtWidgets import QLabel, QPushButton
    page = eq_screen.page
    dlg = CompareResults(page)  # (A: the result shown now)
    try:
        b = dlg.combos[1]  # (B: the History EQ, by its name: the lists are A to Z)
        b.setCurrentIndex(next(i for i in range(b.count()) if b.itemText(i).startswith("History · ")))
        shows = [b for b in dlg.findChildren(QPushButton) if b.text() in ("Show A", "Show B")]
        lines = [lab.text() for lab in dlg.findChildren(QLabel) if lab.wordWrap()]
        said = {}
        before, hist = page.run_result, dlg.chosen()[1].get("entry") or {}
        for i in (0, 1):
            dlg.show_on_card(i)
            said[dlg.chosen()[i]["label"].split(" · ")[0]] = dlg.footer.line.text.text()
        found = {"tooltips": [b.toolTip() for b in shows], "names": sorted(b.text() for b in shows),
                 "lines": lines, "said": said,
                 # (Gemini's finding 14, 2026-11-27: Show B on a History EQ only said "History EQ: open History… and
                 # click Show"; now it shows it, as History's Show)
                 "History EQ on the card": page.run_result is not before
                 and bool(hist) and page.run_result.get("history") == hist.get("base")
                 and [f["freq"] for f in page.enabled_filters()]
                 == [f["freq"] for f in hist.get("filters", []) if f.get("enabled", True) is not False]}
    finally:
        qt.close(dlg)
    check("compare: no line above A and B, Show A and Show B have no tooltip (their words stay their names); Show A "
          "on the shown EQ says “Already on the result card”, Show B on a History EQ puts it on the result card as "
          "History's Show, said in Compare's own line (“From History: …”)",
          found["tooltips"] == ["", ""] and found["names"] == ["Show A", "Show B"] and found["lines"] == []
          and "Already in Your result" in found["said"].values()
          and any(v.startswith("From History: ") for v in found["said"].values())
          and found["History EQ on the card"], found)



def test_compare_curve_names_above_the_graph(eq_screen, history_eq, check):
    # (2026-11-27, faults seen in the pictures: the names were under the graph; UI-RULES 32 puts a graph's names next
    # to it, above Make an EQ's graph, as every graph of the app)
    dlg = CompareResults(eq_screen.page)
    try:
        dlg.show()
        qt.pump(200)
        top = lambda w: w.mapTo(dlg, w.rect().topLeft()).y()
        seen = {"names": (top(dlg.names), top(dlg.names) + dlg.names.height()), "graph": top(dlg.plot),
                "same card": dlg.names.parentWidget() is dlg.plot.parentWidget(), "count": len(dlg.names.items)}
    finally:
        qt.close(dlg)
    check("compare: the curves' names are in a line above the graph, in its card (UI-RULES 32)",
          seen["same card"] and seen["names"][1] <= seen["graph"] and seen["count"] >= 3, seen)

def test_compare_one_filter_says_filter(eq_screen, history_eq, check):
    # (2026-11-10: a result of one filter was "#98 · 1 filters · …" in Compare's lists)
    page = eq_screen.page
    run, r = page.current()
    extra = dict(run, n=98, mode="best_fit", pick="cmp-1", best="cmp-1", device=page.curves["name"],
                 results=[dict(r, id="cmp-1", n_filters=1, rms=r["rms"] + 0.5, filters=r["filters"][:1]),
                          dict(r, id="cmp-2", n_filters=2, rms=r["rms"] + 0.4, filters=r["filters"][:2])])
    page.session_runs.append(extra)
    try:
        labels = [o["label"] for o in options(page) if o["label"].startswith("#98 ")]
    finally:
        page.session_runs.remove(extra)
    check("compare: a result of one filter is “1 filter” in Compare's lists (it said “1 filters”), of two “2 filters”",
          any(x.startswith("#98 · 1 filter · ") for x in labels) and any(x.startswith("#98 · 2 filters · ") for x in labels)
          and not any("1 filters" in x for x in labels), labels)


def test_compare_colours_follow_the_theme(eq_screen, history_eq, check):
    from helpers import palette
    from ui import theme, theme_tokens
    page, qapp = eq_screen.page, eq_screen.qapp
    dlg = CompareResults(page)  # (A: the result shown now, B: the History EQ)
    dlg.show()
    qt.pump(200)

    def drawn():
        """A's and B's pens and the axes' as drawn now, with the graph's colours and the accent."""
        pens = {it.name(): it.opts["pen"].color().name() for it in dlg.plot.listDataItems()}
        col = theme.graph_colours()
        return {"A": (pens.get("A: with the EQ"), col["with_eq"]), "B": (pens.get("B: with the EQ"), col["eq"]),
                "axis": (dlg.plot.getAxis("left").pen().color().name(), col["axis"]),
                "accent": theme.tokens()["accent"]}
    try:
        light = drawn()
        theme.apply(qapp, dark=True)
        qt.pump(200)
        dark = drawn()
    finally:
        qt.light(qapp)  # (the light theme back, whatever happened: every later test runs light)
        qt.pump(100)
        qt.close(dlg)
    told = {mode: palette.check([g["meas"], g["with_eq"], g["c2"]], mode, base["card"], "all")[0]
            for mode, base, g in (("light", theme_tokens.BASE_LIGHT, theme_tokens.GRAPH_LIGHT),
                                  ("dark", theme_tokens.BASE_DARK, theme_tokens.GRAPH_DARK))}
    ok = (all(d[k][0] == d[k][1] for d in (light, dark) for k in ("A", "B", "axis"))
          and all(d["A"][0] != d["accent"] for d in (light, dark)) and light["A"][0] != dark["A"][0])
    check("compare: A in the graph's blue (with the EQ) and B in its pink, never the accent, both told apart from the "
          "orange measurement by colour-blind eyes too (the dataviz checks); the graph's axes as Make an EQ's; redrawn "
          "when the theme changes", ok and all(told.values()), {"light": light, "dark": dark, "told apart": told})


def test_compare_names_whole_at_its_smallest(eq_screen, history_eq, check):
    page = eq_screen.page
    dlg = CompareResults(page)
    dlg.show()
    dlg.resize(dlg.minimumSize())  # (the smallest the window can be made)
    qt.pump(200)
    t = dlg.numbers
    fm = t.fontMetrics()
    names = [t.item(i, 0).text() for i in range(t.rowCount()) if t.item(i, 0)]
    need = max(fm.horizontalAdvance(n) for n in names)
    got = (dlg.width(), t.columnWidth(0), need)
    qt.close(dlg)
    check("compare: at its smallest the numbers' names are whole (“How far apart, at most (scored range)” was cut)",
          names and got[1] >= got[2] + 10, got)


def test_compare_tables_in_windows_11s_table_look(eq_screen, history_eq, check):
    # (2026-10-23, the restyle's checkers: Compare's numbers and both filter tables kept full grid lines and centred
    # headings, while Profiles, Run several and the filter editor have Windows 11's table look)
    page = eq_screen.page
    dlg = CompareResults(page)  # (A: the result shown now, B: the History EQ)
    try:
        dlg.show()
        qt.pump(200)
        found = {name: {"grid lines": t.showGrid(), "rows shaded": t.alternatingRowColors(),
                        "headings over their words": qt.headings_over_words(t, cols)}
                 for name, t, cols in (("numbers", dlg.numbers, (1, 2)), ("A's filters", dlg.tables[0], range(4)),
                                       ("B's filters", dlg.tables[1], range(4)))}
    finally:
        qt.close(dlg)
    over = lambda pairs: all(h is not None and c is not None and abs(h - c) <= 3 for h, c in pairs)
    check("compare: its numbers and both filter tables in Windows 11's table look, as Profiles and Run several: no "
          "grid lines, each heading at the left over its words, rows told apart by their shade",
          all(not f["grid lines"] and f["rows shaded"] and over(f["headings over their words"]) for f in found.values()),
          found)


def test_compare_fits_a_small_screen(eq_screen, history_eq, check, monkeypatch):
    # (2026-10-24, left from the restyle: it opened 820 high, under the taskbar of a 1920 x 1080 laptop at 150 % (672
    # px above it) and 175 %)
    page = eq_screen.page
    seen = qt.on_screens(monkeypatch, lambda: CompareResults(page))
    big = seen[qt.BIG_SCREEN]
    check("compare: opens within a laptop's screen at 150 % and 175 % (above the taskbar, its smallest size too), its "
          "parts not squeezed; on a big screen as before (1000 x 820, at least 760 wide)",
          all(seen[s]["fits"] for s in qt.SMALL_SCREENS) and big["fits"] and big["opens"] == (1000, 820)
          and big["smallest"][0] == 760, seen)


def test_compare_graph_and_tables_whole_at_its_smallest(eq_screen, history_eq, check):
    # (2026-11-10, the code's review: at the window's smallest, 760 x 440, the graph was 480 px high in about 370 px
    # of room, its frequency scale always under the edge; each filter table had its own scroll bar (10 filters in 5
    # rows of room) and "High shelf (off)" read "High shel…". Now the graph is as tall as the room in sight allows,
    # each table as tall as its rows, and the page scrolls as one)
    page = eq_screen.page
    run, r = page.current()
    ten = [{"enabled": k != 3, "type": ("LSQ", "PK", "PK", "HSQ")[k % 4], "freq": 30 * (k + 1) ** 2,
            "gain": 1.5 - k * 0.4, "q": 0.7 + k / 10} for k in range(10)]
    extra = dict(run, n=98, pick="cmp-10", best="cmp-10", device=page.curves["name"],
                 results=[dict(r, id="cmp-10", n_filters=10, rms=r["rms"] + 0.3, filters=ten)])
    page.session_runs.append(extra)
    from PySide6.QtCore import QSize
    from PySide6.QtWidgets import QScrollArea
    seen = {}
    try:
        dlg = CompareResults(page)
        try:
            b = dlg.combos[1]
            b.setCurrentIndex(next(i for i in range(b.count()) if b.itemText(i).startswith("#98 ")))
            dlg.show()
            card, room = dlg.plot.parentWidget(), dlg.findChild(QScrollArea).viewport()
            for size in ("smallest", "usual"):
                dlg.resize(dlg.minimumSize() if size == "smallest" else QSize(1000, 820))
                qt.pump(300)
                tb = dlg.tables[1]
                fm = tb.fontMetrics()
                seen[size] = {
                    "window": (dlg.width(), dlg.height()),
                    "graph's card, room in sight": (card.height(), room.height()),
                    "graph": dlg.plot.height(),
                    "tables' scroll bars": [t.verticalScrollBar().isVisible() for t in dlg.tables],
                    "B's rows in sight": all(tb.visualRect(tb.model().index(i, 0)).bottom() <= tb.viewport().height()
                                             for i in range(tb.rowCount())),
                    "type column, its words": (tb.columnWidth(0), fm.horizontalAdvance("High shelf (off)"))}
        finally:
            qt.close(dlg)
    finally:
        page.session_runs.remove(extra)
    small, usual = seen.get("smallest", {}), seen.get("usual", {})
    check("compare: at its smallest the graph's card (its scale and names too) fits in the room in sight, each filter "
          "table shows all its rows with no scroll bar of its own, and a type's words are whole; at the usual size the "
          "graph is as high as before (480 px)",
          small and small["graph's card, room in sight"][0] <= small["graph's card, room in sight"][1]
          and all(not s["tables' scroll bars"][0] and not s["tables' scroll bars"][1] and s["B's rows in sight"]
                  and s["type column, its words"][0] >= s["type column, its words"][1] for s in (small, usual))
          and usual["graph"] == 480, seen)
