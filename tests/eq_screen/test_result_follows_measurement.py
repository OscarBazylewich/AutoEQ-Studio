"""A calculated EQ belongs to the measurement it was made for (the user decided this): with another measurement
selected, the result card and "With the EQ" showed that EQ on the other IEM or headphone."""
import math

from PySide6.QtWidgets import QFileDialog

from helpers import eqpage, qt


def _select(s, name):
    page = s.page
    c = page.measurement_combo
    c.setCurrentIndex(c.findData(name))
    page._file_chosen("measurement")
    s.wait_for(lambda: page.curves and page.curves["name"] == name, 60)
    qt.pump(100)


def _look(page):
    return (page.run_result is not None, page.result_box.isVisible(),
            "with" in [k for k, _n, _p in page._curve_list], [f["gain"] for f in page.EDIT])


def test_the_result_leaves_with_its_measurement_and_comes_back(eq_screen, tmp_path, monkeypatch, check):
    page = eq_screen.page
    first = page.curves["name"]
    other = tmp_path / "Other IEM.txt"
    other.write_text("".join(f"{20 * 1000 ** (i / 199):.2f}\t{60 + 6 * math.sin(i / 20):.2f}\n" for i in range(200)),
                     encoding="utf-8", newline="\n")
    monkeypatch.setattr(QFileDialog, "getOpenFileNames", staticmethod(lambda *a, **k: ([str(other)], "")))
    page.add_files("measurement")
    eq_screen.wait_for(lambda: page.measurement_combo.findData("Other IEM") >= 0, 60)
    _select(eq_screen, first)
    run = eqpage.quick_run(eq_screen)
    qt.pump(100)
    page.EDIT[0]["gain"] = round(page.EDIT[0]["gain"] + 1.5, 1)  # (a change of yours to the result)
    page.editor.rebuild()
    page.live_update()
    qt.pump(100)
    seen = {"made": _look(page), "its device": run.get("device") == first}
    mine = list(seen["made"][3])
    _select(eq_screen, "Other IEM")
    seen["another measurement"] = _look(page)
    said = eq_screen.said[-1] if eq_screen.said else ""
    kept = any(x is run for x in page.session_runs)
    _select(eq_screen, first)
    seen["the first again"] = _look(page)
    back = page.run_result is run and page.edited()
    check("result: with another measurement selected, the calculated EQ is off the card and off the graph (no "
          "“With the EQ”), stays in the session's EQs, and the window's line says so; with its measurement selected "
          "again it is back, with the changed filter",
          seen == {"made": (True, True, True, mine), "its device": True,
                   "another measurement": (False, False, False, []),
                   "the first again": (True, True, True, mine)}
          and kept and back and said.startswith(f"EQ for “{first}” hidden."), (seen, kept, back, said))


def test_an_eq_by_hand_stays_with_another_measurement(eq_screen, check):
    page = eq_screen.page
    first = page.curves["name"]
    page.set_way("hand", remember=False)
    try:
        page.hand_source.setCurrentIndex(0)  # (An empty EQ)
        page.hand_start.click()
        qt.pump(100)
        page.add_filter()
        qt.pump(100)
        before = (page.run_result is not None and page.run_result.get("mode"), page.result_box.isVisible())
        other = next(page.measurement_combo.itemData(i) for i in range(page.measurement_combo.count())
                     if page.measurement_combo.itemData(i) != first)
        _select(eq_screen, other)
        after = (page.run_result is not None and page.run_result.get("mode"), page.result_box.isVisible(),
                 len(page.EDIT))
    finally:
        _select(eq_screen, first)
        page.close_manual()
        page.set_way("auto", remember=False)
    check("result: an EQ by hand stays on the card when another measurement is selected",
          before == ("manual", True) and after == ("manual", True, 1), (before, after))
