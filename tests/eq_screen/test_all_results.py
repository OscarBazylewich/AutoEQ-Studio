"""All results on Make an EQ (ui\\all_results.py): every result of a run listed, the grid's cells by filter count and
max Q (the best per cell), a click shows one (and marks it), the table sorts by value. One page for the file (the
eq_screen fixture) with an EQ on the card (a quick run saved as "UI check" and brought back with History's Show);
the run of 18 results is made up from it.
Then its look (Windows 11's) on a made-up run of four: the shading in the theme's colour for "good",
light and dark (read from what's drawn), the grid's corner and words, and the window at its smallest; Windows 11's
table look for the grid and the table (no grid lines, each heading over its words at the left, the grid's rows
told apart by a line in the theme's colour); the grid's rows saying how many filters the run tried there, different
for every row, a cell with fewer saying its own count; and the table's Rows column for the website's methods only."""
import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor

from helpers import eqpage, qt
from ui.all_results import AllResults


@pytest.fixture(scope="module")
def history_eq(eq_screen):
    """The History EQ on the result card (a quick run, saved as "UI check", brought back with History's Show)."""
    page = eq_screen.page
    page.choose_app("apo")
    eqpage.quick_run(eq_screen)  # (raises when the run makes no result)
    entry = eqpage.save_result(eq_screen, "UI check")
    eqpage.show_from_history(eq_screen, entry)
    return entry


def test_all_results(eq_screen, history_eq, check):
    page = eq_screen.page
    # (lines 1979-1999: a run of 18 results made from the one shown, filter counts 4, 6, 8 by max Q 2, 4, 6, two
    # each; All results opened on it, a grid cell picked, the table sorted; closed and the real run put back)
    real = page.run_result
    page.show_result(real["pick"])
    base = next(r for r in real["results"] if r["id"] == real["pick"])
    rs = [dict(base, id=f"t{n}-{q}" + "b" * k, n_filters=n, rows=n, q_max=q, rms=base["rms"] + 0.01 * (8 - n) + 0.002 * q + k * 0.0001)
          for n in (4, 6, 8) for q in (2, 4, 6) for k in (0, 1)]
    fake = dict(real, mode="best_fit", results=rs, best="t8-2", pick="t8-2")
    page.run_result = fake
    page.show_result("t8-2")
    ar = AllResults(page)
    grid_cells = [ar.grid.item(i, j) for i in range(ar.grid.rowCount()) for j in range(ar.grid.columnCount())]
    ids = [c.data(Qt.UserRole) for c in grid_cells if c is not None and c.data(Qt.UserRole) is not None]
    ar.select_result("t4-6")
    grid_cells = [ar.grid.item(i, j) for i in range(ar.grid.rowCount()) for j in range(ar.grid.columnCount())]
    bold = [c.data(Qt.UserRole) for c in grid_cells if c is not None and c.font().bold()]
    picked = page.sel
    ar.table.sortItems(1, Qt.DescendingOrder)
    counts = [ar.table.item(i, 1).value for i in range(ar.table.rowCount())]
    shape = (ar.grid.rowCount(), ar.grid.columnCount(), ar.table.rowCount(), ar.grid.isHidden())
    ar.close()
    page.run_result = real
    page.show_result(real["pick"])
    check("all results: every result listed, the grid's cells by filter count and max Q (the best per cell), a click "
          "shows one (and marks it), the table sorts by value", shape == (3, 3, 18, False) and len(ids) == 9
          and picked == "t4-6" and bold == ["t4-6"] and counts == sorted(counts, reverse=True) and counts[0] == 8,
          (shape, len(ids), picked, bold, counts[:3]))


def test_all_results_sort_stays_after_a_click(eq_screen, history_eq, check):
    # (each click on a result filled the table again and sorted it by the error, so a sort
    # chosen by a click on a heading was lost at the next click on a row)
    page = eq_screen.page
    real = page.run_result
    page.show_result(real["pick"])
    base = next(r for r in real["results"] if r["id"] == real["pick"])
    rs = [dict(base, id=f"k{n}-{q}", n_filters=n, rows=n, q_max=q, rms=base["rms"] + 0.01 * (8 - n) + 0.002 * q)
          for n in (4, 6, 8) for q in (2, 4)]
    page.run_result = dict(real, mode="best_fit", results=rs, best="k8-2", pick="k8-2")
    page.show_result("k8-2")
    found = {}
    try:
        ar = AllResults(page)
        try:
            h = ar.table.horizontalHeader()
            found["opened"] = (h.sortIndicatorSection(), h.sortIndicatorOrder())
            h.setSortIndicator(1, Qt.DescendingOrder)  # (as a click on the Filters heading, twice)
            row = next(i for i in range(ar.table.rowCount()) if ar.table.item(i, 0).data(Qt.UserRole) == "k4-4")
            ar.table.cellClicked.emit(row, 0)  # (a click on a row: the result shown, the table filled again)
            found["after the click"] = (h.sortIndicatorSection(), h.sortIndicatorOrder())
            found["counts"] = [ar.table.item(i, 1).value for i in range(ar.table.rowCount())]
            found["shown"] = page.sel
        finally:
            qt.close(ar)
        ar = AllResults(page)  # (opened again: the lowest error first)
        try:
            h = ar.table.horizontalHeader()
            found["opened again"] = (h.sortIndicatorSection(), h.sortIndicatorOrder())
            found["errors"] = [ar.table.item(i, 0).value for i in range(ar.table.rowCount())]
        finally:
            qt.close(ar)
    finally:
        page.run_result = real
        page.show_result(real["pick"])
    check("all results: a sort chosen by a click on a heading stays after a click on a row (the table sorted itself "
          "by the error again); a window opened again starts with the lowest error first",
          found["opened"] == (0, Qt.AscendingOrder) and found["after the click"] == (1, Qt.DescendingOrder)
          and found["counts"] == sorted(found["counts"], reverse=True) and found["counts"][0] == 8
          and found["shown"] == "k4-4" and found["opened again"] == (0, Qt.AscendingOrder)
          and found["errors"] == sorted(found["errors"]), found)


# ---------------------------------------------------------------- the look
def _near(a, b, by=8):
    """Two colours the same but for a little rounding (each of red, green and blue within `by`)."""
    a, b = QColor(a), QColor(b)
    return max(abs(a.red() - b.red()), abs(a.green() - b.green()), abs(a.blue() - b.blue())) <= by


@pytest.fixture
def four(eq_screen, history_eq):
    """All results open on a made-up run of four: 1 and 2 filters by max Q 2 and 4, the 2-filter ones sounding the
    same as the target (0.1 dB as the ear hears it), the 1-filter ones not (1 dB); closed after, the real run put
    back."""
    page = eq_screen.page
    real = page.run_result
    page.show_result(real["pick"])
    base = next(r for r in real["results"] if r["id"] == real["pick"])
    rs = [dict(base, id=f"s{n}-{q}", n_filters=n, rows=n, q_max=q, rms=base["rms"] + 0.1 * (3 - n) + 0.01 * q,
               ear=0.1 if n == 2 else 1.0, low_shelf=False, high_shelf=False, yours=0) for n in (1, 2) for q in (2, 4)]
    page.run_result = dict(real, mode="best_fit", results=rs, best="s2-2", pick="s2-2", ear_db=0.25)
    page.show_result("s2-2")
    ar = AllResults(page)
    ar.show()
    qt.pump(200)
    yield ar
    qt.close(ar)
    page.run_result = real
    page.show_result(real["pick"])


def test_all_results_shading_follows_the_theme(four, eq_screen, check):
    from PySide6.QtWidgets import QAbstractButton
    from ui import theme
    ar, qapp = four, eq_screen.qapp

    def drawn():
        """Each cell's colour away from its words, and the grid's corner, as drawn now; the theme's colours."""
        g = ar.grid
        img = qt.picture(g.viewport())
        cells = {}
        for i in range(g.rowCount()):
            for j in range(g.columnCount()):
                r = g.visualItemRect(g.item(i, j))
                cells[g.item(i, j).data(Qt.UserRole)] = img.pixelColor(r.left() + 3, r.center().y()).name()
        corner = g.findChild(QAbstractButton)  # (the corner between the grid's headings)
        t = theme.tokens()
        return {"cells": cells, "corner": qt.picture(g).pixelColor(corner.geometry().center()).name(),
                "pill": t["pill"], "card": t["card"], "sel": t["sel"]}
    try:
        light = drawn()
        theme.apply(qapp, dark=True)
        qt.pump(200)
        dark = drawn()
        theme.apply(qapp, dark=False, contrast=theme.system_tokens())  # (a contrast theme's colours: Windows' own)
        qt.pump(200)
        contrast = drawn()
    finally:
        qt.light(qapp)  # (the light theme back, whatever happened: every later test runs light)
        qt.pump(100)

    def marked(d, key):
        return len(d["cells"]) == 4 and all(_near(c, d[key] if rid.startswith("s2") else d["card"])
                                            for rid, c in d["cells"].items())
    check("all results: a cell that sounds the same as the target is shaded in the theme's colour for “good” (the "
          "others not), light and dark: taken as it's drawn, so it follows the theme",
          marked(light, "pill") and marked(dark, "pill") and light["pill"] != dark["pill"], {"light": light, "dark": dark})
    check("all results: in Windows' contrast themes, which have no colour for “good”, such a cell is marked in "
          "Windows' highlight instead (it vanished)", contrast["pill"] == contrast["card"] != contrast["sel"]
          and marked(contrast, "sel"), contrast)
    check("all results: the grid's corner is drawn as its headings (the card's colour), not a grey block",
          _near(light["corner"], light["card"]) and _near(dark["corner"], dark["card"]),
          (light["corner"], light["card"], dark["corner"], dark["card"]))


def _heading_ink(t):
    """{heading: how wide its words are drawn, in px} for the table's columns in sight, the sorted one aside (its
    arrow is drawn too)."""
    from PySide6.QtCore import QRect
    h = t.horizontalHeader()
    img, out = qt.picture(h), {}
    for c in range(t.columnCount()):
        if t.isColumnHidden(c) or c == h.sortIndicatorSection():
            continue
        rect = QRect(h.sectionViewportPosition(c), 0, h.sectionSize(c), h.height())
        back = img.pixelColor(rect.left() + 1, rect.center().y()).getRgb()[:3]
        cols = [x for x in range(rect.left(), rect.right() + 1)
                if any(max(abs(a - b) for a, b in zip(img.pixelColor(x, y).getRgb()[:3], back)) > 80
                       for y in range(rect.top() + 2, rect.bottom() - 1))]
        out[t.horizontalHeaderItem(c).text()] = (cols[-1] - cols[0] + 1) if cols else 0
    return out


def test_all_results_headings_whole(four, check):
    # (with every column the same width, "Maximum gain" was cut to "Maximum ga" in a window of 780 px
    # and at the window's smallest size. Each heading's words are measured as drawn, and again in a very wide window)
    ar = four
    t = ar.table
    seen = {}
    for name, size in (("at 780 px", (780, 720)), ("at its smallest", None), ("very wide", (2400, 720))):
        ar.resize(*size) if size else ar.resize(ar.minimumSize())
        qt.pump(200)
        seen[name] = _heading_ink(t)
        if name == "at its smallest":
            h = t.horizontalHeader()
            t.sortByColumn(6, Qt.AscendingOrder)  # (sorted by Maximum gain: its arrow beside its words, not over them)
            qt.pump(100)
            sorted_width = (h.sectionSize(6), _heading_ink(t).get("Filters"))
            t.sortByColumn(0, Qt.AscendingOrder)
            qt.pump(100)
    wide = seen["very wide"]
    check("all results: each heading of the table is drawn whole at 780 px and at the window's smallest size (as "
          "wide as in a very wide window)",
          len(wide) == 6 and all(v > 10 for v in wide.values())
          and all(abs(seen[k][n] - wide[n]) <= 1 for k in ("at 780 px", "at its smallest") for n in wide), seen)
    check("all results: the column that the table is sorted by has room for its arrow beside its heading",
          sorted_width[0] >= wide["Maximum gain"] + 16 + 16 and sorted_width[1] == wide["Filters"], (sorted_width, wide))


def test_all_results_words_whole(four, check):
    from PySide6.QtGui import QFont, QFontMetrics
    ar = four
    g = ar.grid
    labels = [g.verticalHeaderItem(i).text() for i in range(g.rowCount())]
    bold = QFont(g.font())
    bold.setBold(True)
    widest = max(QFontMetrics(bold).horizontalAdvance(g.item(i, j).text())
                 for i in range(g.rowCount()) for j in range(g.columnCount()))
    # (no note under the grid: the user decided this)
    check("all results: the grid's rows say “1 filter”, “2 filters”; its columns never narrower than their numbers "
          "(in bold, as the one shown)",
          labels == ["1 filter", "2 filters"] and g.horizontalHeader().minimumSectionSize() >= widest,
          (labels, widest, g.horizontalHeader().minimumSectionSize()))


def test_all_results_texts_of_the_text_survey(four, check):
    # (the line at the top in the user's words, and no note under the grid)
    from PySide6.QtWidgets import QLabel
    ar = four
    muted = [lab.text() for lab in ar.findChildren(QLabel)  # (the footer's message line aside)
             if lab.property("role") == "muted" and not ar.footer.isAncestorOf(lab) and not lab.isHidden()]
    found = {"muted lines": muted, "grid shown": not ar.grid.isHidden(), "note": hasattr(ar, "grid_note")}
    check("all results: the only gray line is “Click a result to show it in Your result”; under the grid there "
          "is no note (it told the lowest error, the highlighted cells and “up to … filters”)",
          found == {"muted lines": ["Click a result to show it in Your result"], "grid shown": True, "note": False},
          found)


def test_all_results_wide_grid_in_a_narrow_window(eq_screen, history_eq, check):
    page = eq_screen.page
    real = page.run_result
    page.show_result(real["pick"])
    base = next(r for r in real["results"] if r["id"] == real["pick"])
    # (a made-up run of 1 and 2 filters by eight max Qs: wider than the window at its smallest)
    rs = [dict(base, id=f"w{n}-{q}", n_filters=n, rows=n, q_max=q, rms=base["rms"] + 0.1 * (3 - n) + 0.01 * q, ear=1.0)
          for n in (1, 2) for q in range(1, 9)]
    page.run_result = dict(real, mode="best_fit", results=rs, best="w2-8", pick="w2-8")
    page.show_result("w2-8")
    ar = AllResults(page)
    try:
        ar.show()
        ar.resize(ar.minimumSize())  # (the smallest the window can be made)
        qt.pump(300)
        g = ar.grid
        last = g.visualItemRect(g.item(g.rowCount() - 1, 0))
        state = {"scrolls sideways": g.horizontalScrollBar().maximum() > 0, "last row ends": last.bottom(),
                 "rows' room": g.viewport().height(), "scrolls down": g.verticalScrollBar().maximum()}
    finally:
        qt.close(ar)
        page.run_result = real
        page.show_result(real["pick"])
    check("all results: in a narrow window a wide grid scrolls sideways, its last row whole above the scroll bar (the "
          "bar covered it)", state["scrolls sideways"] and state["last row ends"] < state["rows' room"]
          and state["scrolls down"] == 0, state)


def test_all_results_in_windows_11s_table_look(four, eq_screen, check):
    # (All results kept full grid lines and centred headings, while Profiles, Run
    # several and the filter editor have Windows 11's table look)
    from ui import theme
    ar, qapp = four, eq_screen.qapp
    g, t = ar.grid, ar.table

    def lines():
        """The colour of the line under the grid's first cell, half-way across, and the theme's colour for lines."""
        r = g.visualItemRect(g.item(0, 0))
        return qt.picture(g.viewport()).pixelColor(r.center().x(), r.bottom()).name(), theme.tokens()["line"]
    shown = [c for c in range(t.columnCount()) if not t.isColumnHidden(c)]  # (Rows: the website's methods only)
    found = {"grid lines": (g.showGrid(), t.showGrid()), "table rows shaded": t.alternatingRowColors(),
             "grid: headings over their words": qt.headings_over_words(g, range(g.columnCount())),
             "table: headings over their words": qt.headings_over_words(t, shown)}
    try:
        found["line under a grid row, light"] = lines()
        theme.apply(qapp, dark=True)
        qt.pump(200)
        found["line under a grid row, dark"] = lines()
    finally:
        qt.light(qapp)  # (the light theme back, whatever happened: every later test runs light)
        qt.pump(100)
    over = lambda pairs: all(h is not None and c is not None and abs(h - c) <= 3 for h, c in pairs)
    check("all results: the grid and the table in Windows 11's table look, as Profiles and Run several: no grid lines, "
          "each heading at the left over its words, the grid's rows told apart by a line under each in the theme's "
          "colour for lines (light and dark), the table's by their shade",
          found["grid lines"] == (False, False) and found["table rows shaded"]
          and over(found["grid: headings over their words"]) and over(found["table: headings over their words"])
          and all(_near(*found[f"line under a grid row, {m}"]) for m in ("light", "dark"))
          and found["line under a grid row, light"][1] != found["line under a grid row, dark"][1], found)


def test_all_results_rows_say_their_results_count(eq_screen, history_eq, check):
    # (Best fit's results are grouped by the filters the run added, shelves and
    # your own aside, and the grid said that number: "9 filters" for results of 10 with their shelf, and a Retry's only
    # row "0 filters" though each of its results had 10, as their result card said)
    page = eq_screen.page
    real = page.run_result
    page.show_result(real["pick"])
    base = dict(next(r for r in real["results"] if r["id"] == real["pick"]), low_shelf=False, high_shelf=False,
                yours=0, keep=True)
    # (as Best fit records them: a low shelf added with each count; a Retry fine-tuning your 10 filters, none added;
    # a run where one result left a filter too small to matter out)
    runs = {"a shelf with each": [dict(base, id=f"h{n}-{q}", rows=n, n_filters=n + 1, q_max=q, low_shelf=True,
                                       rms=base["rms"] + 0.1 * (3 - n) + 0.01 * q) for n in (1, 2) for q in (2, 4)],
            "a Retry": [dict(base, id=f"r{q}", rows=0, n_filters=10, q_max=q, yours=10, keep=False,
                             rms=base["rms"] + 0.01 * q) for q in (2, 4)],
            "a filter left out of one": [dict(base, id=f"m{q}", rows=9, n_filters=10 if q == 2 else 9, q_max=q,
                                              low_shelf=True, rms=base["rms"] + 0.01 * q) for q in (2, 4)]}
    words = {}
    try:
        for name, rs in runs.items():
            page.run_result = dict(real, mode="best_fit", results=rs, best=rs[0]["id"], pick=rs[0]["id"])
            page.show_result(rs[0]["id"])
            ar = AllResults(page)
            try:
                words[name] = [ar.grid.verticalHeaderItem(i).text() for i in range(ar.grid.rowCount())]
            finally:
                qt.close(ar)
    finally:
        page.run_result = real
        page.show_result(real["pick"])
    # (a row where a result kept fewer says what the run tried, “up to 10 filters”, and
    # that cell its own count; test_all_results_rows_told_apart)
    check("all results: the grid's rows say how many filters their results have, as the result card does (grouped "
          "by the filters the run added, shelves and yours aside, they said “9 filters” for results of 10 and a "
          "Retry's row “0 filters”); which results share a row is as before",
          words == {"a shelf with each": ["2 filters", "3 filters"], "a Retry": ["10 filters"],
                    "a filter left out of one": ["up to 10 filters"]}, words)


def test_all_results_rows_told_apart(eq_screen, history_eq, check):
    # (a run's rows all starting at 6, as results kept 6 filters where a seventh and
    # more were too small to matter, read “6–7 filters”, “6–8 filters”, “6–9 filters”, “6–10 filters”: alike)
    page = eq_screen.page
    real = page.run_result
    page.show_result(real["pick"])
    base = dict(next(r for r in real["results"] if r["id"] == real["pick"]), low_shelf=True, high_shelf=False,
                yours=0, keep=True)
    # (5 to 9 peaking filters added, each with a low shelf; at Q 1 the fits from 6 kept only 6 of them)
    rs = [dict(base, id=f"t{n}-{q}", rows=n, n_filters=6 if q == 1 and n >= 6 else n + 1, q_max=q, max_boost=5.0,
               rms=base["rms"] + 0.1 * (10 - n) + 0.01 * q) for n in range(5, 10) for q in (1, 2)]
    page.run_result = dict(real, mode="best_fit", results=rs, best="t9-2", pick="t9-2")
    page.show_result("t9-2")
    ar = AllResults(page)
    try:
        g = ar.grid
        found = {"rows": [g.verticalHeaderItem(i).text() for i in range(g.rowCount())],
                 "cells": [[g.item(i, j).text() for j in range(g.columnCount())] for i in range(g.rowCount())]}
    finally:
        qt.close(ar)
        page.run_result = real
        page.show_result(real["pick"])
    own = [[cell.endswith("· 6f)") for cell in row] for row in found["cells"]]
    check("all results: Best fit's rows say how many filters the run tried, different for every row (“6 filters”, then "
          "“up to 7 filters” … “up to 10 filters” where a result kept fewer; they read “6–7 filters” … “6–10 filters”, "
          "alike), never fewer than a result there has; a cell whose result kept fewer says its own count (“· 6f”), "
          "as the website sweep's cells do",  # (no note under the grid says why)
          found["rows"] == ["6 filters", "up to 7 filters", "up to 8 filters", "up to 9 filters", "up to 10 filters"]
          and len(set(found["rows"])) == len(found["rows"])
          and own == [[False, False]] + [[True, False]] * 4,
          found)


def test_all_results_rows_column_for_the_website_only(eq_screen, history_eq, check):
    # (the table's Rows column showed Best fit's own count of the filters it added,
    # “1” for a result of 2 filters, and nothing for a Retry's; for the website's methods it's the filter rows typed in)
    page = eq_screen.page
    real = page.run_result
    page.show_result(real["pick"])
    base = next(r for r in real["results"] if r["id"] == real["pick"])
    found = {}
    try:
        for mode in ("best_fit", "site_sweep"):
            rs = [dict(base, id=f"c{n}", rows=n, n_filters=n + 1, q_max=2, freq_high=10000,
                       rms=base["rms"] + 0.1 * (3 - n)) for n in (1, 2)]
            page.run_result = dict(real, mode=mode, results=rs, best="c2", pick="c2")
            page.show_result("c2")
            ar = AllResults(page)
            try:
                t = ar.table
                found[mode] = {"Rows shown": not t.isColumnHidden(2),
                               "Rows": sorted(t.item(i, 2).text() for i in range(t.rowCount()))}
            finally:
                qt.close(ar)
    finally:
        page.run_result = real
        page.show_result(real["pick"])
    check("all results: the table's Rows column shows only for the website's methods, its filter rows (for Best fit it "
          "showed the run's own count of the filters it added: “1” for a result of 2 filters, nothing for a Retry)",
          found.get("best_fit", {}).get("Rows shown") is False
          and found.get("site_sweep") == {"Rows shown": True, "Rows": ["1", "2"]}, found)


def test_all_results_opens_wide_enough(eq_screen, history_eq, check, monkeypatch):
    # (with Windows 11's room at the left of the cells and rows named by their results' count, e.g.
    # “6–10 filters”, a run's grid of nine filter counts by six Q limits was wider than the window as it opened)
    from ui import all_results
    page = eq_screen.page
    real = page.run_result
    page.show_result(real["pick"])
    base = next(r for r in real["results"] if r["id"] == real["pick"])
    rs = [dict(base, id=f"g{n}-{q}", rows=n, n_filters=n + 1 if q > 1 or n < 6 else 6, q_max=q, max_boost=10.0,
               low_shelf=True, high_shelf=False, yours=0,  # (a low shelf with each count, as Best fit records it)
               rms=base["rms"] + 0.1 * (10 - n) + 0.01 * q) for n in range(1, 10) for q in (1, 1.5, 2, 3, 4, 5)]
    monkeypatch.setattr(all_results, "screen_room", lambda widget: 1920)  # (a screen with room: the PC's size)
    page.run_result = dict(real, mode="best_fit", results=rs, best="g9-5", pick="g9-5")
    page.show_result("g9-5")
    ar = AllResults(page)
    try:
        ar.show()
        qt.pump(300)
        g = ar.grid
        found = {"window": (ar.width(), ar.height()), "rows": [g.verticalHeaderItem(i).text() for i in (0, 8)],
                 "scrolls sideways": g.horizontalScrollBar().maximum()}
    finally:
        qt.close(ar)
        page.run_result = real
        page.show_result(real["pick"])
    # (the last row's words: what the run tried, “up to 10 filters”; its Q 1 cell says
    # “· 6f”, so the grid is wider)
    check("all results: opened, its whole grid is in sight when the screen has room (nine filter counts by six Q "
          "limits scrolled sideways)",
          found["scrolls sideways"] == 0 and found["rows"] == ["2 filters", "up to 10 filters"], found)


def test_all_results_fits_a_small_screen(eq_screen, history_eq, check, monkeypatch):
    # (it opened 720 high, under the taskbar of a 1920 x 1080 laptop at 150 % (672
    # px above it) and 175 %, as Find… and Sources did before theirs)
    page = eq_screen.page
    page.show_result(page.run_result["pick"])
    seen = qt.on_screens(monkeypatch, lambda: AllResults(page))
    big = seen[qt.BIG_SCREEN]
    check("all results: opens within a laptop's screen at 150 % and 175 % (above the taskbar, its smallest size too), "
          "its parts not squeezed; on a big screen as before (720 high, its smallest 720 x 560)",
          all(seen[s]["fits"] for s in qt.SMALL_SCREENS) and big["fits"] and big["opens"][1] == 720
          and big["opens"][0] >= 940 and big["smallest"] == (720, 560), seen)


def test_a_run_of_more_results_than_the_table_lists(eq_screen, history_eq, check, monkeypatch):
    # (the title said "All N results" over a table cut at 500, with no word of it)
    from ui import all_results
    page = eq_screen.page
    real = page.run_result
    base = next(r for r in real["results"] if r["id"] == real["pick"])
    rs = [dict(base, id=f"c{i}", rms=base["rms"] + 0.001 * i) for i in range(18)]
    page.run_result = dict(real, mode="best_fit", results=rs, best="c0", pick="c0")
    page.show_result("c0")
    try:
        monkeypatch.setattr(all_results, "MAX_ROWS", 10)
        ar = AllResults(page)
        cut = (not ar.cut_note.isHidden(), ar.cut_note.text(), ar.table.rowCount(), ar.windowTitle()[:14])
        ar.close()
        monkeypatch.undo()
        ar = AllResults(page)
        whole = (ar.cut_note.isHidden(), ar.table.rowCount())
        ar.close()
    finally:
        monkeypatch.undo()
        page.run_result = real
        page.show_result(real["pick"])
    check("all results: a run of more results than the table lists says that the lowest errors are listed; a run "
          "that fits says nothing", cut == (True, "The 10 lowest errors are listed", 10, "All 18 results")
          and whole == (True, 18), (cut, whole))


def test_a_row_of_the_website_s_grid_says_its_rows(check):
    # (the website's grid has no Best fit cells to count: its rows are the filter rows typed into the site)
    said = [AllResults._row_words(n, {}, True) for n in (1, 2)]
    check("all results: a row of the website's grid says its number of filter rows", said == ["1 row", "2 rows"], said)


def test_all_results_columns_fit_after_the_rows_are_made(four, check):
    # (the columns are measured after the rows are in the table and sorted: measured before, they kept the widths
    # of the rows before)
    ar = four
    t = ar.table
    shown = [c for c in range(t.columnCount()) if not t.isColumnHidden(c)]
    for c in shown:
        t.setColumnWidth(c, 30)
    ar.render()
    after = [t.columnWidth(c) for c in shown]
    ar._fit_columns()
    again = [t.columnWidth(c) for c in shown]
    check("all results: its columns are as wide as the new rows need when the table is made again",
          after == again and min(after) > 30, (after, again))


def test_how_many_filters_a_result_tried_from_the_window(four, check):
    # (tried() needs no window: the class asks it for each row, and a caller with the window asks it the same)
    ar = four
    r = {"rows": 4, "low_shelf": True, "high_shelf": False, "yours": 1}
    said = (ar.tried(r), AllResults.tried(r))
    check("all results: how many filters a result tried, asked of the window or of the class: its rows, shelves and "
          "your filters", said == (6, 6), said)
