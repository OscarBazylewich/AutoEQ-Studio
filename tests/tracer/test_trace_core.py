"""The tracer's workings (ui\\trace_core.py) on the app's sample graph, drawn here with Windows' fonts
(ui\\trace_window.sample_image: an IEM's left and right channel and a dashed grey target): the gridlines and their
frequencies found, Auto trace's three curves against the curves the picture was drawn from (and the target in a JPEG
of it), Erase, Undo, Smooth and Redo, a value you set kept by the automatic settings, one file per curve; and two
faults that need no picture of the sample: an axis with ten gridlines before its first decade line, and
Hz far from two blue lines close together.

From the third test on, the tests are a chain on one picture in the tracer of this file's Make an EQ: what they
share is kept in the module's `sample` fixture, and they run
in the order written. The label reading between the first two is checked in test_ocr.py; saving without a dB value
and Add as measurement in test_trace_window.py."""
import types

import numpy as np
import pytest

from ui import ocr, trace_core
from ui.trace_core import Tracer
from ui.trace_window import rgb_of, sample_image

COVERS = ("ui.eq_page",)  # (the tracer's window opened from Make an EQ: page.open_trace)


def test_ten_gridlines_before_first_decade(check):
    try:
        vals = trace_core.freq_values([0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 110, 400, 410, 420])
        crash = ""
    except Exception as e:  # noqa: BLE001 - (the crash it had, said)
        vals, crash = None, repr(e)
    check("review: the tracer reads an axis with ten gridlines before its first decade line (it crashed)",
          not crash and vals is not None, crash)


def test_hz_far_from_two_close_blue_lines(check):
    # (a plain white 400 x 300 picture, as pasted on Make an EQ, which the tracer opens as "Traced graph". It goes
    # straight into a tracer here, and it must be there: with no picture there would be nothing to check)
    t = Tracer()
    t.load(np.full((300, 400, 3), 255, np.uint8), "Traced graph")
    assert t.has_image, "the white picture didn't load"
    t.v.update(f1="1000", f2="1001", d1="90", d2="40")
    t.cal.update(x1=200.0, x2=203.0)
    k = t.calib()
    try:
        far = k.hz_at(0) if k else None
        ok = True
    except OverflowError:
        ok = False
    check("review: the tracer's Hz far from two close blue lines is huge, not an error", ok, far)


@pytest.fixture(scope="module")
def sample(eq_screen):
    """This file's Make an EQ, and what the chain below has done with the sample graph in its tracer so far."""
    return types.SimpleNamespace(page=eq_screen.page, wait_for=eq_screen.wait_for, tw=None, t=None, img=None,
                                 truth=None, errs=None, n=None)


def test_gridlines_found(sample, check):
    img, truth = sample_image()
    sample.page.open_trace()
    tw = sample.page.tracer
    t = tw.t
    sample.tw, sample.t, sample.img, sample.truth = tw, t, img, truth
    tw.load_image(img, "Sample IEM")
    check("trace: the gridlines and their frequencies found (20 Hz to 20 kHz, 28 lines), the frame, the clean colours",
          [g["v"] for g in t.grid_x][:3] == [20, 30, 40] and len(t.grid_x) == 28 and t.v["f2"] == "20000"
          and t.bg == (255, 255, 255) and t.v["tol"] == 45, (t.v, t.box))


def test_auto_trace_finds_three_curves(sample, check):
    tw, t, s = sample.tw, sample.t, sample.truth
    # (the axis labels' reading waited for, and the dB values typed when Windows has no text reader; the reading is
    # checked in test_ocr.py)
    sample.wait_for(lambda: not tw.reading, 60)
    try:
        ocr._get_engine()
    except ocr.Unavailable:
        t.v.update(d1="90", d2="40")
    msgs = [t.auto_trace() for _ in range(3)]
    errs = []
    for c, truth in zip(t.curves, (s["chans"][0], s["chans"][1], s["tgt"])):
        pts, _gaps = t.points(c["ys"])
        errs.append(round(max(abs(v - truth(f)) for f, v in pts), 2))
    sample.errs = errs
    check("trace: Auto trace finds the left and right channels and then the dashed target, each within 0.7 dB",
          [c["label"] for c in t.curves] == ["L", "R", "L2"] and max(errs) < 0.7 and "dashed" in msgs[0], (errs, msgs))


def test_blended_pixel_not_taken_for_target(sample, check):
    errs = sample.errs
    check("trace: a pixel where two other lines blend into the target's grey isn't taken for it (within 0.2 dB)",
          errs[2] < 0.2, errs)


def test_grey_target_in_a_jpeg(sample, check):
    from PySide6.QtCore import QBuffer, QIODevice
    from PySide6.QtGui import QImage
    t, s, img = sample.t, sample.truth, sample.img
    # (the sample as a JPEG of quality 50, in memory; its scales set as read on the clean picture: the same columns
    # and rows)
    buf = QBuffer()
    buf.open(QIODevice.WriteOnly)
    img.save(buf, "JPG", 50)
    jp = QImage()
    jp.loadFromData(bytes(buf.data()), "JPG")
    tj = Tracer()
    tj.load(rgb_of(jp), "Sample IEM (JPEG)", True)
    tj.cal, tj.v["d1"], tj.v["d2"], tj.v["f1"], tj.v["f2"] = dict(t.cal), t.v["d1"], t.v["d2"], t.v["f1"], t.v["f2"]
    for _ in range(3):
        tj.auto_trace()
    grey = [c for c in tj.curves if c["colour"] and max(c["colour"]) - min(c["colour"]) < 45]
    jerr = round(max(abs(v - s["tgt"](f)) for f, v in tj.points(grey[0]["ys"])[0]), 2) if grey else None
    check("trace: the dashed grey target in a JPEG found by Auto trace and traced within 0.3 dB (it went along the "
          "coloured curves where they neared it)", jerr is not None and jerr < 0.3, (jerr, [c["colour"] for c in tj.curves]))


def test_erase_beside_the_picture(sample, check):
    tw, t = sample.tw, sample.t
    tw.changed()
    n = sample.n = int(np.isfinite(t.ys).sum())
    beside = t.erase(-50, 0, -10, t.H)  # (a fault: a box left of the picture erased nearly the whole curve)
    check("trace: Erase with a box beside the picture erases nothing", beside == 0
          and int(np.isfinite(t.ys).sum()) == n, (beside, n))


def test_erase_undo_smooth_redo(sample, check):
    t, n = sample.t, sample.n
    t.erase(0, 0, t.W, t.H)
    erased = int(np.isfinite(t.ys).sum())
    t.undo()
    t.smooth()
    t.undo()
    t.redo()
    check("trace: Erase, Undo, Smooth and Redo", erased == 0 and int(np.isfinite(t.ys).sum()) == n and t.undo_stack,
          (n, erased))


def test_value_you_set_is_yours(sample, check):
    tw, t = sample.tw, sample.t
    # (first saving without a dB value, checked in test_trace_window.py: an Undo, the first curve chosen, its dB
    # value cleared)
    t.undo()
    t.cur = 0
    t.v["d1"] = ""
    tw.update_ui()
    t.v["d1"] = "90"
    t.v["tol"] = 70
    t.mark_your_value("tol")
    t.load(t.px, "Again")  # (another picture: its own automatic values again)
    tw.fit_and_show()
    t.v["tol"] = 70
    t.mark_your_value("tol")
    t.fit_settings()
    kept_tol = t.v["tol"]
    t.make_auto("tol")
    check("trace: a value you set is yours (kept by the automatic settings) until handed back",
          kept_tol == 70 and t.v["tol"] == 45 and not t.is_your_value("tol"), (kept_tol, t.v["tol"]))


def test_each_curve_its_own_file(sample, check):
    tw, t, img = sample.tw, sample.t, sample.img
    tw.load_image(img, "Sample IEM")
    sample.wait_for(lambda: not tw.reading, 60)
    t.v.update(d1="90", d2="40")
    t.auto_trace()
    t.auto_trace()
    t.curves[0]["label"] = "R"
    try:
        t.outputs()
        same = ""
    except ValueError as e:
        same = str(e)
    t.curves[0]["label"] = "L"
    outs = t.outputs()
    check("trace: each curve its own file (“Sample IEM L.txt”, “… R.txt”, 48 points per octave); two named alike refused",
          [o["file"] for o in outs] == ["Sample IEM L.txt", "Sample IEM R.txt"] and "Duplicate curve name “R”" in same
          and outs[0]["text"].startswith("* Traced from Sample IEM") and 470 < len(outs[0]["text"].splitlines()) < 480,
          ([o["file"] for o in outs], same, len(outs[0]["text"].splitlines())))


def _white(width=400):
    t = Tracer()
    t.load(np.full((300, width, 3), 255, np.uint8), "Traced graph")
    assert t.has_image, "the white picture didn't load"
    return t


def test_default_values_are_of_the_picture_taken(check):
    # (a value set back to its default is default again, 2026-12-06: the defaults are the picture's, so they go with
    # a picture that the tracer takes; the tracer kept the ones of the picture before)
    t = _white()
    t.v.update(f1="20", f2="20000", d1="90", d2="40")
    t.cal.update(x1=10.0, x2=390.0, y1=10.0, y2=290.0)
    t.fit_settings()
    before = dict(t.ta["auto"])
    other = _white()  # (no axis values: no default for the points per octave or the range to save)
    t.take(other)
    after = dict(t.ta["auto"])
    t.v["fmax"] = before.get("fmax")
    t.mark_your_value("fmax")
    check("trace: a picture taken from another tracer brings its own default values: the range to save of the "
          "picture before is no default of a picture with no axis values",
          {"ppo", "fmin", "fmax"} <= set(before) and set(after) == {"tol"} and t.is_your_value("fmax"),
          (before, after, t.ta["manual"]))


def test_raised_color_tolerance_is_the_default(check, monkeypatch):
    # (a trace that stops early is tried again with more colour tolerance: that value is then the default one, so
    # the box set to another value and back says default again, 2026-12-06)
    t = _white()
    t.add_curve()
    t.fit_settings()
    first = t.v["tol"]
    box = t.box
    mid = ((box["x0"] + box["x1"]) // 2, (box["y0"] + box["y1"]) // 2)
    width = box["x1"] - box["x0"]
    t.v["dashed"] = True  # (so the only second try is the one with more colour tolerance)
    t.ta["manual"].add("dashed")
    monkeypatch.setattr(t, "pick_colour", lambda x, y, hue=None: (200, 0, 0))
    monkeypatch.setattr(t, "squared_colour_distance", lambda y, x, c: 0)
    asked = []

    def follow(x, y, c, dashed=None, tol=None):
        asked.append(tol)
        n = width - 4 if tol else width // 4
        return {box["x0"] + 2 + i: float(mid[1]) for i in range(n)}
    monkeypatch.setattr(t, "follow", follow)
    said = t.trace_at(*mid)
    raised = t.v["tol"]
    t.v["tol"] = raised + 5
    t.mark_your_value("tol")
    changed = t.is_your_value("tol")
    t.v["tol"] = raised
    t.mark_your_value("tol")
    check("trace: the colour tolerance that a second try raised is the default value: changed, it is yours; set "
          "back to the raised value, it is default again",
          "(higher color tolerance)" in said and asked == [None, raised] and raised > first and changed
          and not t.is_your_value("tol") and t.ta["auto"]["tol"] == raised,
          (said, asked, first, raised, changed, t.ta["manual"], t.ta["auto"]))
