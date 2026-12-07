"""Make an EQ's graph (ui\\eq_page.py): curves shown from Find… taken off it with Hide previews; the views (Relative to
target, the Y range) and the values under the pointer, kept in the settings. Moved from eq_checks.py's review_checks,
review_low_checks and rest_checks: one page for the file (the eq_screen fixture), each check on its own (any curves
do: no run needed)."""
import numpy as np
from PySide6.QtCore import QPoint, QPointF


def test_hide_shown_curves(eq_screen, check):
    page = eq_screen.page
    # (lines 1698-1701: the measurement shown as a curve from Find… would be, then Hide previews)
    page.add_preview("check", "Check", list(page.curves["meas"]),
                     {"src": "app", "kind": "target", "names": [page.S["files"]["active_target"]]})
    shown = page.clear_prev_btn.isVisibleTo(page)
    page.clear_previews()
    # was eq_checks.py:1702
    check("review: a curve shown from Find… can be hidden from the graph (Hide previews)",
          shown and not page.previews and not page.clear_prev_btn.isVisibleTo(page))


def test_graph_views_and_the_values_under_the_pointer(eq_screen, check):
    page = eq_screen.page
    # (lines 2005-2017: the views chosen, the plot resized and the pointer at its centre, the views put back and the
    # timer that would save them stopped)
    keep = dict(page.sw.s.get("graph") or {})
    page.set_graph_option(view="rel")
    tgt = dict(page._drawn["series"])["Target"]
    rel_ok = page._drawn["rel"] and float(np.max(np.abs(tgt))) < 1e-9 and page.plot.getAxis("left").labelText == "Δ dB"
    page.set_graph_option(y="30")
    lo, hi = page.plot.viewRange()[1]
    page.set_graph_option(view="abs", y="auto")
    page.plot.resize(800, 300)
    pl = page.plot
    page._hover(pl.mapToScene(QPoint(int(pl.width() * 0.5), int(pl.height() * 0.5))))
    read = page.hover_lab.text()
    from PySide6.QtCore import QEvent
    from PySide6.QtWidgets import QApplication
    QApplication.sendEvent(pl.viewport(), QEvent(QEvent.Leave))
    left = page.hover_lab.text()
    curves = len(page._drawn["series"])
    page.set_graph_option(**keep)
    page._graph_timer.stop()
    # was eq_checks.py:2018
    check("graph views: Relative to target (the target at 0 dB, the axis Δ dB), a 30 dB Y range, the values under "
          "the pointer (Hz and each curve's dB, each value with its unit); kept in the settings",
          rel_ok and abs((hi - lo) - 30) < 0.01
          and "Hz" in read and "Measurement" in read and curves > 1 and read.count(" dB") == curves
          and all(part.endswith(" dB") for part in read.split("  ·  ")[1:]) and (page.sw.s.get("graph") or {}).get("view") == keep.get("view", "abs"),
          (rel_ok, lo, hi, read))
    # (the user, 2026-12-02: the last values stayed in the line)
    check("graph: the pointer out of the graph, the line of its values is empty", left == "", left)


def test_long_auto_message_keeps_the_page_width(eq_screen, monkeypatch, check):
    # (2026-11-10, a code review: a message from /api/auto went whole into the Search line, a label that does not
    # wrap, so a long one made the page wider)
    from PySide6.QtGui import QFontMetrics
    from helpers import qt
    page = eq_screen.page
    page.refresh_auto()
    qt.pump(100)
    before = (page.minimumSizeHint().width(), page.estimate.text(), page.estimate.toolTip())
    long = "The app cannot calculate the automatic settings: " + "the curves are not correct, " * 12 + "end."
    real_call = page.svc.call

    def call(path, body=None):
        return {"error": long} if path == "/api/auto" else real_call(path, body)
    with monkeypatch.context() as m:
        m.setattr(page.svc, "call", call)
        page.refresh_auto()
        qt.pump(100)
        fm = QFontMetrics(page.estimate.font())
        found = {"text": page.estimate.text(), "tooltip": page.estimate.toolTip(),
                 "label width": page.estimate.sizeHint().width(), "room": fm.averageCharWidth() * 61,
                 "page width": page.minimumSizeHint().width(), "page width before": before[0]}
    page.refresh_auto()  # (the real line back)
    qt.pump(100)
    found["back"] = (page.estimate.text(), page.estimate.toolTip()) == before[1:]
    check("make an EQ: a long message from the automatic settings ends in “…” on the Search line, its whole text in "
          "the tooltip, and the page does not get wider (the line does not wrap)",
          found["text"].endswith("…") and len(found["text"]) < len(long) and found["tooltip"] == long
          and found["label width"] <= found["room"] and found["page width"] <= found["page width before"]
          and found["back"], found)


def test_settings_to_try_tooltip_keeps_the_name_of_an_app(eq_screen, monkeypatch, check):
    # (the text survey, 2026-11-23: the text of a graphic EQ starts with the name of its layout. The tooltip made
    # the first letter a capital, so "foobar2000" showed as "Foobar2000" and "eqMac" as "EqMac")
    import copy
    from eq import autoset, settings
    from helpers import qt
    page = eq_screen.page
    page.refresh_auto()
    qt.pump(100)
    before = (page.estimate.text(), page.estimate.toolTip())
    cfg = settings.with_auto({"mode": "best_fit"})
    cfg["best_fit"]["layout"] = "app:foobar2000"
    text = autoset.describe(cfg)
    real_call = page.svc.call

    def call(path, body=None):
        out = real_call(path, body)
        return dict(copy.deepcopy(out), search=text, time="~1 s") if path == "/api/auto" else out
    with monkeypatch.context() as m:
        m.setattr(page.svc, "call", call)
        page.refresh_auto()
        qt.pump(100)
        tip = page.estimate.toolTip()
    page.refresh_auto()  # (the real line back)
    qt.pump(100)
    back = (page.estimate.text(), page.estimate.toolTip()) == before
    check("make an EQ: the tooltip of Settings to try shows the text of a run as it is: for foobar2000 it starts "
          "with “foobar2000 (its equalizer): 18 band gains”, with no capital letter put in",
          text.startswith("foobar2000 (its equalizer): 18 band gains")
          and tip == f"{text} · Est. time: ~1 s" and back, (text, tip, back))


def test_empty_eq_graph_words_clear_of_the_0_db_line(eq_screen, check):
    # (a code review, 2026-11-10: the words of the empty EQ graph were drawn on its 0 dB line, so the line went
    # through them; now they are only as wide as they are, on the graph's colour, and the line stops at their edges)
    from helpers import qt
    from ui import theme
    page = eq_screen.page
    run, sel = page.run_result, page.sel
    found = {}
    try:
        page.run_result, page.sel = None, None  # (no EQ: the words show)
        page.draw()
        for dark in (False, True):
            theme.apply(qt.app(), dark=dark)
            qt.pump(150)
            lab, plot = page.eq_empty, page.eqplot
            vb = plot.getPlotItem().vb
            zero = plot.mapFromScene(vb.mapViewToScene(QPointF(2.0, 0.0))).y()  # (the 0 dB line's row)
            img = qt.picture(plot)
            g = lab.geometry()
            bg = theme.graph_colours()["bg"].lower()
            inside = img.pixelColor(g.left() + 3, zero).name()  # (the words' own padding, on the 0 dB line's row)
            outside = img.pixelColor(max(45, g.left() - 30), zero).name()  # (the line itself, left of the words)
            found["dark" if dark else "light"] = {"shown": lab.isVisible(), "words": (g.left(), g.right(), g.top(),
                                                  g.bottom()), "zero": zero, "plot width": plot.width(),
                                                  "inside": inside, "outside": outside, "bg": bg}
    finally:
        theme.apply(qt.app(), dark=False)
        page.run_result, page.sel = run, sel
        page.draw()
        qt.pump(100)
    check("EQ graph: with no EQ, its words are on the graph's colour and the 0 dB line stops at their edges (it "
          "went through them), light and dark",
          all(f["shown"] and f["words"][2] < f["zero"] < f["words"][3] and f["words"][1] - f["words"][0] < f["plot width"] - 100
              and f["inside"] == f["bg"] and f["outside"] != f["bg"] for f in found.values()), found)


def test_curve_name_line_as_wide_as_its_curve(eq_screen, check):
    # (2026-11-10: the short line before a curve's name was at least 2 px wide, so a 1.2 px curve's looked thicker)
    import pyqtgraph as pg
    from PySide6.QtGui import QImage, QPainter
    from ui.eq_page_parts import CurveNames
    widths = {w: CurveNames.sample_pen(pg.mkPen("#c04000", width=w)).widthF() for w in (0.5, 1.2, 2.0, 2.5, 4.0)}
    colour = CurveNames.sample_pen(pg.mkPen("#c04000", width=1.2)).color().name()
    # (drawn: the line of a 1.2 px curve and of a 3 px one, the rows of pixels it covers counted)
    rows = {}
    for w in (1.2, 3.0):
        img = QImage(40, 20, QImage.Format_ARGB32)
        img.fill(0)
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(CurveNames.sample_pen(pg.mkPen("#c04000", width=w)))
        p.drawLine(5, 10, 35, 10)
        p.end()
        rows[w] = sum(1 for y in range(20) if (img.pixel(20, y) >> 24) & 0xFF > 40)
    check("graph names: the short line before a curve's name is as wide as the curve (a 1.2 px curve's was 2 px), at "
          "least 1 px, in the curve's colour",
          widths == {0.5: 1.0, 1.2: 1.2, 2.0: 2.0, 2.5: 2.5, 4.0: 4.0} and colour == "#c04000" and rows[1.2] < rows[3.0],
          (widths, colour, rows))


def test_long_curve_name_ends_in_dots(eq_screen, check):
    # (a code review, 2026-11-10: a name longer than the line of names went past the graph's edge and was cut off;
    # now it ends in "…", its whole name in its tooltip; set_items is as before for its callers)
    import pyqtgraph as pg
    from PySide6.QtWidgets import QWidget
    from helpers import qt
    from ui.eq_page_parts import CurveNames
    holder = QWidget(eq_screen.page)
    names = CurveNames()
    names.setParent(holder)
    long = "A measurement with a very long name, longer than the whole line of names is wide on a narrow window " * 2
    names.set_items([(long, pg.mkPen("#c04000")), ("Target", pg.mkPen("#808080"))])
    names.resize(400, names.heightForWidth(400))
    holder.show()
    qt.pump(50)
    places, height = names._places(names.width())
    shown = names.shown_names()
    first = places[0]
    tip = names.full_name_at(QPoint(first[0] + 40, first[1] + 4))
    tip_short = names.full_name_at(QPoint(places[1][0] + 30, places[1][1] + 4))
    found = {"shown": shown, "right edges": [x + w for x, _y, w, *_r in places], "width": names.width(),
             "tooltip whole": tip == long, "short name's tooltip": tip_short, "items": [n for n, _p in names.items]}
    qt.close(holder)
    check("graph names: a name longer than the line ends in “…” within the line (it went past the graph's edge), its "
          "whole name in its tooltip; a short name whole, without one; the names kept as given",
          shown[0].endswith("…") and long.startswith(shown[0][:-1].rstrip()) and shown[1] == "Target"
          and all(r <= found["width"] for r in found["right edges"]) and found["tooltip whole"] and tip_short == ""
          and found["items"] == [long, "Target"], found)


def test_a_previews_x_removes_only_that_preview(eq_screen, check):
    # (the user, 2026-12-06: one preview off the graph from its name; Hide previews takes them all)
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    from helpers import qt
    page = eq_screen.page
    names = page.curve_names
    kept = (list(page.previews), dict(page.preview_bodies), dict(page.sw.s.get("graph") or {}))
    seen = {}
    try:
        n = len(page._drawn["f"])
        page.add_preview("k1", "First", [60.0] * n)
        page.add_preview("k2", "Second", [62.0] * n)
        qt.pump(60)
        seen["with a ✕"] = sorted(names.removable)
        seen["tooltip"] = names.removable["preview:First"]
        places = names._places(names.width())[0]
        at = {names.keys[i]: (x, y, w) for i, (x, y, w, *_r) in enumerate(places)}
        x, y, w = at["preview:First"]
        cross, name = QPoint(x + w - 3, y + 6), QPoint(x + 30, y + 6)
        tx, ty, tw_ = at["target"]
        seen["where"] = (names.remove_at(cross), names.remove_at(name), names.remove_at(QPoint(tx + tw_ - 3, ty + 6)))
        QTest.mouseClick(names, Qt.LeftButton, Qt.NoModifier, name)  # (the name: hidden, not removed)
        qt.pump(60)
        seen["a click on the name"] = ([p[1] for p in page.previews], "preview:First" in names.off)
        QTest.mouseClick(names, Qt.LeftButton, Qt.NoModifier, cross)
        qt.pump(60)
        seen["a click on the ✕"] = ([p[1] for p in page.previews], sorted(names.removable),
                                    "preview:First" in ((page.sw.s.get("graph") or {}).get("hidden") or []),
                                    page.clear_prev_btn.isVisible())
    finally:
        page.previews, page.preview_bodies = kept[0], kept[1]
        page.sw.s["graph"] = kept[2]
        page.draw()
        qt.pump(60)
    check("graph: each preview's name has a ✕ (no other name has one); a click on a preview's name hides its curve, "
          "a click on its ✕ removes that preview only, hidden no more, and Hide previews stays for the other",
          seen == {"with a ✕": ["preview:First", "preview:Second"], "tooltip": "Remove preview",
                   "where": ("preview:First", None, None),
                   "a click on the name": (["First", "Second"], True),
                   "a click on the ✕": (["Second"], ["preview:Second"], False, True)}, seen)
