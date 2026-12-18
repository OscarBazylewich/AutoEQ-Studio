"""The automatic tracer's rules for what is a part of the curve's band (ui\\trace_auto.py: band()'s gray rule, its pale
pieces, its steep near pieces and the piece past the widest piece's end; lost_channel's line that was no channel;
faded_ends with the band's bottom edge; comes_in; steep_exit's peak or dip at the edge; measurement_colour's pale
stages; find_target's tint for a line alone and its pale line; weak_ticks), on drawn pictures and on look-alikes
(helpers.website_graph; no picture of a real website is kept here). The true words of each look-alike stand in for
Windows' text reader.

What is held: each look-alike here was refused, or passed with a wrong curve, before its rule; it is now read within
0.5 dB of the truth (the nearest of the true curve within one pixel to the left and right of each point)."""
import random

import numpy as np

from helpers import website_graph as wg
from helpers.website_graph import STEEP_END, as_rgb, target_graph, truth_reader, website_graph
from ui import trace_auto, trace_core

COVERS = ("ui.trace_auto", "ui.trace_core")
NO_WORDS = lambda rgb: []  # noqa: E731  (an ocr_words that reads nothing: the stand-in gives the words)
CREAM = (255, 247, 234)
BLUE = (26, 72, 160)
GREEN = (46, 139, 87)
# (GREEN's darkness with 0.36 of its hue, and with none: the gray target line next to a green curve in a JPEG)
PALE_GREEN = (98, 122, 97)
GRAY = (112, 104, 91)


def _band_of(*pieces, colour=BLUE):
    """band() of a drawn picture: cream, a line of `colour` in rows 100 to 102 from column 10 to 789, and more
    [(rows, columns)] or [(rows, columns, color)] (slices). Returns band's result."""
    rgb = np.full((300, 800, 3), CREAM, np.uint8)
    rgb[100:103, 10:790] = colour
    for rs, cs, *own in pieces:
        rgb[rs, cs] = own[0] if own else colour
    return trace_auto.band(rgb, {"x0": 10.0, "x1": 789.0, "y0": 10, "y1": 290}, CREAM, colour)


def _bottom(b, x):
    return float(b["bot"][x - b["x0"]])


def _read(monkeypatch, w, jpeg, look=None, **kw):
    """(the largest error in dB or None, AutoRead) of a look-alike: website_graph(plot_w=w, **kw), or with look
    target_graph(plot_w=w, target=look). The error of a point: the nearest of the true curve within one pixel."""
    img, truth = target_graph(plot_w=w, target=look, **kw) if look else website_graph(plot_w=w, **kw)
    monkeypatch.setattr(trace_auto, "read_strip", truth_reader(truth))
    r = trace_core.auto_read(as_rgb(img, jpeg), NO_WORDS, bool(jpeg), "Sample IEM")
    fn, px = truth["tgt" if look else "avg"], 10 ** (3 / w)
    e = [min(abs(v - fn(f * px ** (k / 4))) for k in range(-4, 5)) for f, v in r.points or [] if 20.5 <= f <= 19500]
    return (max(e) if e else None), r


def test_pieces_that_are_no_part_of_the_curve(monkeypatch, check):
    """band(): a near piece with little of the curve's hue, or gray, is not the curve; a steep near piece is, with a
    second run of rows in a third of its columns."""
    near = (slice(120, 123), slice(300, 361))
    b = _band_of(near, colour=GREEN)
    check("a near line of 61 pixels in the curve's green: a part of the band", abs(_bottom(b, 330) - 122.5) < 0.6,
          _bottom(b, 330))
    b = _band_of((*near, PALE_GREEN), colour=GREEN)
    check(f"the same line with 0.36 of the curve's hue (under {trace_auto.PALE_PIECE:g}: a piece of the gray target "
          f"line that a JPEG gave a little green): not a part of the band", abs(_bottom(b, 330) - 102.5) < 0.6,
          _bottom(b, 330))
    monkeypatch.setattr(trace_auto, "PALE_PIECE", 0.0)
    monkeypatch.setattr(trace_auto, "PALE_LINE", 0.0)  # (pale_lines would take it out of the band's columns too)
    b = _band_of((*near, PALE_GREEN), colour=GREEN)
    check("the same line without the rules for pale pieces and lines is a part of the band (they leave it out)",
          abs(_bottom(b, 330) - 122.5) < 0.6, _bottom(b, 330))
    b = _band_of((*near, GRAY), colour=GREEN)
    check("the same line in a gray as dark as the green (the target line, a grid line): not a part of the band",
          abs(_bottom(b, 330) - 102.5) < 0.6, _bottom(b, 330))
    # (a line that falls 1 row for each column, 4 rows high; with a second run of 2 rows in each third column)
    steep = [(slice(110 + k, 114 + k), slice(300 + k, 301 + k)) for k in range(30)]
    breaks = [(slice(115 + k, 117 + k), slice(300 + k, 301 + k)) for k in range(0, 30, 3)]
    b = _band_of(*steep, *breaks)
    check(f"a near piece of 30 pixels as high as it is wide, one run in 67 % of its columns (a steep line that a JPEG "
          f"broke: {trace_auto.NEAR_ONE_RUN[1]:g} or more): a part of the band", abs(_bottom(b, 315) - 128.5) < 0.6,
          _bottom(b, 315))


def test_pale_line_joined_to_the_curve(check):
    """pale_lines: a line of the band with little of the other line's hue (the target line where the curve crosses
    it) is named for its columns; a lighter channel and a part of 2 columns are not."""
    def lines(second_hue, a=300, e=340, second_rows=slice(120, 123)):
        c, hue = np.zeros((200, 400)), np.zeros((200, 400))
        c[100:103], hue[100:103] = 1.0, 100.0
        c[second_rows, a:e], hue[second_rows, a:e] = 1.0, second_hue
        nruns = (np.diff((c > 0.5).astype(int), axis=0) == 1).sum(0) + (c[0] > 0.5)
        return trace_auto.pale_lines(c, hue, nruns)
    got = lines(25.0)
    check(f"a second line under the curve for 40 columns with a quarter of its hue (under {trace_auto.PALE_LINE:g}): "
          f"the last line of those columns", got == dict.fromkeys(range(300, 340), 1), sorted(got.items())[:3])
    got = lines(25.0, second_rows=slice(80, 83))
    check("the same line over the curve: the first line of those columns", got == dict.fromkeys(range(300, 340), 0),
          sorted(got.items())[:3])
    check("a second line with 0.4 of the curve's hue (a lighter channel): no column", lines(40.0) == {}, lines(40.0))
    check(f"a line of 2 columns with a quarter of the hue (under {trace_auto.PALE_LINE_COLS} columns): no column",
          lines(25.0, 300, 302) == {}, lines(25.0, 300, 302))


def test_piece_that_goes_on_from_a_kept_piece(check):
    """band(): a short piece that starts where a kept piece ends, in its rows, is the same line after a JPEG break."""
    near = (slice(120, 123), slice(300, 361))  # (a kept near piece: the other channel)
    # (13 columns from the column after `near`, a row lower: the two touch at a corner only, two pieces)
    short = lambda rows, a=361: (rows, slice(a, a + 13))  # noqa: E731
    # (the band's bottom edge before its cuts: lost_channel leaves out the columns after a second line's end)
    full = lambda b, x: float(b["full_bot"][x - b["x0"]])  # noqa: E731
    b = _band_of(near, short(slice(123, 126)))
    check(f"a piece of 13 pixels (under {trace_auto.NEAR_PIECE_PX}) from the column after a kept piece, next to its "
          f"rows: a part of the band", abs(full(b, 367) - 125.5) < 0.6, full(b, 367))
    b = _band_of(short(slice(123, 126)))
    check("the same piece with no kept piece before it: not a part of the band", abs(full(b, 367) - 102.5) < 0.6,
          full(b, 367))
    b = _band_of(near, short(slice(126, 129)))
    check("the same piece from 4 rows under the kept piece's last row (2 at most): not a part of the band",
          abs(full(b, 367) - 102.5) < 0.6, full(b, 367))
    b = _band_of(near, short(slice(123, 126), 364))
    check("the same piece 4 columns after the kept piece's end (2 at most): not a part of the band",
          abs(full(b, 370) - 102.5) < 0.6, full(b, 370))


def test_flat_edge_that_is_no_text(check):
    """flat_beside_steep: an edge that is flat for 3 columns beside a steep edge is text only where the band has 3
    lines or more, or where it is flat for 5 columns (a JPEG makes a steep line's edge flat for 3 columns)."""
    n = 60
    x = np.arange(n, dtype=float)
    top = 50 + 6.0 * x  # (falls 6 rows for each column: 3 line widths)

    def cut(flat, runs):
        bot = top + 8
        a = 30 - flat // 2
        bot[a:a + flat] = bot[a]  # (the bottom edge level for `flat` columns)
        nruns = np.full(n, runs)
        line = (nruns, top + 2, top + 1, bot - 1)
        return int(trace_auto.flat_beside_steep(top, bot, 2.0, line).sum())
    check("a bottom edge level for 3 columns beside a top edge 3 line widths steep, two lines: no text",
          cut(3, 2) == 0, cut(3, 2))
    check("the same where the band has 3 lines: text, its columns and 3 on each side are left out",
          cut(3, 3) == 7, cut(3, 3))
    check("level for 5 columns, two lines: text", cut(5, 2) == 7, cut(5, 2))
    check("one line, level for 3 columns: no text", cut(3, 1) == 0, cut(3, 1))


def test_small_rise_of_the_band_s_height(check):
    """height_steps: a short rise of the band's height is a step (text) from STEP_TEXT line widths and from
    STEP_TEXT_PX pixels (a letter is higher than that; a steep pair of thin lines rises by less)."""
    def steps(rise, lw):
        n = 400
        top, bot = np.full(n, 100.0), np.full(n, 100.0 + lw)
        bot[200:203] += rise
        b = {"top": top, "bot": bot, "runs": np.ones(n, int), "c1": top + lw / 2, "c2": top + lw / 2, "lw": lw,
             "x0": 0}
        return [k for _x, k in trace_auto.height_steps(b)]
    px = trace_auto.STEP_TEXT_PX
    check(f"a rise of 6 pixels for 3 columns, a line of 1.2 pixels (5 line widths, under {px} pixels): no step",
          steps(6.0, 1.2) == [], steps(6.0, 1.2))
    check(f"a rise of 9 pixels there ({px} or more): a step", "text" in steps(9.0, 1.2), steps(9.0, 1.2))
    check(f"a rise of 9 pixels, a line of 3 pixels (under {trace_auto.STEP_TEXT:g} line widths): no step",
          steps(9.0, 3.0) == [], steps(9.0, 3.0))
    check("a rise of 13 pixels there: a step", "text" in steps(13.0, 3.0), steps(13.0, 3.0))


def test_line_that_was_no_channel(check):
    """lost_channel(): a second line that is lost for longer than it was there, level beside a curve that moves, or
    there for a fifth of that or less, was no channel: its columns go to `level`, and no column is left out."""
    def band(n, slope, second, second_slope=0.0):
        """A line 3 rows high that falls `slope` rows for each column; in the columns `second` also a line 20 rows
        under it at the first of them, that moves second_slope rows for each column."""
        x = np.arange(n, dtype=float)
        top = 100 + slope * x
        c1, bot, c2, runs = top + 1.5, top + 3, top + 1.5, np.full(n, 1)
        k = np.arange(second.start, second.stop)
        c2[k] = c1[second.start] + 20 + second_slope * (k - second.start)
        bot[k], runs[k] = c2[k] + 1.5, 2
        return top, bot, runs, c1, c2
    arrays = band(500, 0.8, slice(200, 214))
    level = {}
    got = trace_auto.lost_channel(*arrays, 3.0, None, level)
    check("a level line for 14 columns beside a curve that moves 0.8 rows for each column: no column left out, and "
          "its 14 columns are the second line's", not got.any() and level == dict.fromkeys(range(200, 214), 1),
          (np.flatnonzero(got), level))
    got = trace_auto.lost_channel(*arrays, 3.0)
    check("the same without `level` (the text rule's look): the columns after it are left out", got[214:].all(),
          np.flatnonzero(got))
    top, bot, runs, c1, c2 = band(500, 0.8, slice(0, 200), 0.8)
    k = np.arange(240, 500)
    c2[k], bot[k], runs[k] = c1[k] + 20, c1[k] + 21.5, 2
    level = {}
    got = trace_auto.lost_channel(top, bot, runs, c1, c2, 3.0, None, level)
    check("two lines that move together, the second lost for 40 columns after 200 with it: a channel, those 40 "
          "columns are left out", list(np.flatnonzero(got)) == list(range(200, 240)) and not level,
          (np.flatnonzero(got), level))
    level = {}
    got = trace_auto.lost_channel(*band(500, 0.8, slice(200, 205), 0.8), 3.0, None, level)
    check(f"a second line that moves with the curve for 5 columns and is lost for 295 ({trace_auto.LONG_LOST:g} "
          f"times as long or more): no channel", not got.any() and sorted(level) == list(range(200, 205)),
          (np.flatnonzero(got), level))
    level = {}
    got = trace_auto.lost_channel(*band(500, 0.8, slice(0, 40), 0.8), 3.0, None, level)
    check(f"the same for 40 columns ({trace_auto.NEAR_PIECE_PX} or more: a channel's piece can be that wide), lost "
          f"for 460: a channel, the 460 columns are left out",
          list(np.flatnonzero(got)) == list(range(40, 500)) and not level, (np.flatnonzero(got), level))
    # (a column with no curve next to the last one with two lines: one column only to fit a slope to)
    n = 200
    top, c1, c2, runs, bot = np.full(n, 99.0), np.full(n, 100.0), np.full(n, 110.0), np.full(n, 2), np.full(n, 111.0)
    for a_ in (top, c1, c2, bot):
        a_[49] = np.nan
    runs[49] = 0
    c2[51:], bot[51:], runs[51:] = 100.0, 101.0, 1
    level = {}
    got = trace_auto.lost_channel(top, bot, runs, c1, c2, 2.0, None, level)
    check("a line lost one column after a column with no curve: the columns are left out (no error)",
          got[51:].all() and not level, (np.flatnonzero(got), level))


def test_two_lines_that_meet_at_a_steep_part(monkeypatch, check):
    """lost_channel_run's LOST_CLOSING: a level line and a steep one that close by 6 rows for each column and cross
    (the band of a 600 px PNG look-alike, 20 columns: runs, top, bottom, the two lines' middles)."""
    rows = [(2, 150.4, 182.5, 155.0, 179.3), (2, 141.2, 180.2, 148.4, 175.2), (2, 132.1, 175.7, 140.4, 169.1),
            (2, 123.2, 169.6, 131.9, 161.8), (3, 115.2, 163.2, 123.4, 162.2), (2, 108.6, 152.7, 115.6, 143.8),
            (2, 104.5, 142.9, 109.6, 134.9), (2, 103.4, 134.6, 106.1, 126.8), (2, 103.1, 119.5, 104.4, 116.6),
            (2, 103.7, 118.7, 105.3, 114.6), (1, 104.6, 113.4, 109.0, 109.0), (1, 106.8, 112.7, 109.8, 109.8),
            (1, 109.2, 116.4, 112.8, 112.8), (1, 111.7, 120.8, 116.2, 116.2), (1, 114.3, 125.6, 119.9, 119.9),
            (2, 116.4, 129.7, 118.2, 125.6), (2, 117.4, 134.3, 118.6, 130.1), (2, 115.8, 138.8, 117.6, 134.5),
            (2, 112.7, 143.9, 115.4, 139.1), (2, 109.5, 149.5, 112.6, 144.5)]
    nruns, top, bot, c1, c2 = (np.array(v, float) for v in zip(*rows))
    lost = lambda: trace_auto.lost_channel_run(top, bot, nruns.astype(int), c1, c2, 1.82, 5.89, 602)  # noqa: E731
    check("two lines that close by 6 rows for each column and cross: no channel lost", not lost().any(),
          np.flatnonzero(lost()))
    monkeypatch.setattr(trace_auto, "LOST_CLOSING", 99.0)
    check("the same without the rule: the columns of the crossing are left out (the look-alike failed)",
          lost().sum() >= 5, np.flatnonzero(lost()))
    monkeypatch.undo()
    # (a channel lost where the lines close slowly: 14, 12, 10 rows apart, then one line in the first one's place)
    n = 12
    c1 = np.full(n, 100.0)
    c2 = np.array([114.0, 114.0, 114.0, 114.0, 114.0, 114.0, 112.0, 110.0, 100.0, 100.0, 100.0, 100.0])
    nruns = np.where(c2 > c1, 2, 1)
    got = trace_auto.lost_channel_run(c1 - 1.2, c2 + 1.2, nruns, c1, c2, 1.63, 3.0, 500)
    check("two lines that close by 1.2 line widths for each column, then one line: the channel is lost there",
          got[8:].all(), np.flatnonzero(got))
    # (the rate is for each column: 0.8 rows for each column over 7 columns with no curve is no steep closing)
    n = 800
    c1 = np.full(n, 100.0)
    c2 = np.where(np.arange(n) < 17, 120.0 - 0.8 * np.arange(n), 100.0)
    top, bot = c1 - 1.2, c2 + 1.2
    for v in (top, bot, c1, c2):
        v[8:15] = np.nan
    nruns = np.where(c2 > c1, 2, 1)
    got = trace_auto.lost_channel(top, bot, nruns, c1, c2, 1.63, 3.0)
    check("two lines that close by 0.8 rows for each column, 7 columns with no curve between them, then one line: "
          "the channel is lost", got[17:].all(), np.flatnonzero(got))


def test_second_measurement_in_the_background_s_hue(check):
    """measurement_colour's pale stages leave the background's hue out for the measurement, not for the second one:
    two pale lines, red and blue, on white were one measurement."""
    rgb = np.full((100, 200, 3), 255, np.uint8)
    rgb[30:33], rgb[60:63] = (150, 105, 105), (105, 105, 150)
    d = np.sqrt(((rgb.astype(float) - 255) ** 2).sum(2))
    mc = trace_auto.measurement_colour(rgb, {"x0": 0, "x1": 199, "y0": 0, "y1": 99, "bg": (255, 255, 255), "d": d})
    check("a pale red and a pale blue line on white: the second one is on half of the columns or more (trace_single "
          "fails)", mc is None or mc["second"] >= 0.5, mc)


def test_ends_that_come_together(check):
    """faded_ends() with the band's bottom edge: two lines that come together in the end zone lose no line."""
    n, lw = 1000, 3.0
    x = np.arange(n, dtype=float)
    apart = np.minimum(10.0, x / 3)  # (10 rows apart from column 30, together at column 0)
    c1 = np.full(n, 100.0)
    c2 = c1 + apart
    runs = np.where(apart >= 4.5, 2, 1)
    top, bot = c1 - 1.5, c2 + 1.5
    old = trace_auto.faded_ends(top, runs, c1, c2, lw)
    got = trace_auto.faded_ends(top, runs, c1, c2, lw, None, bot)
    check("two lines that come together at the left end: no column with the bottom edge (without it: the columns "
          "where they are one line)", old[:10].all() and not got.any(), (np.flatnonzero(old), np.flatnonzero(got)))
    c2b, runs_b = c1 + 10.0, np.full(n, 2)
    c2b[:15], runs_b[:15] = c1[:15], 1
    bot_b = c2b + 1.5
    got = trace_auto.faded_ends(top, runs_b, c1, c2b, lw, None, bot_b)
    check("two lines 10 rows apart, the second lost in the first 15 columns: those 15 columns",
          list(np.flatnonzero(got)) == list(range(15)), np.flatnonzero(got))


def test_tip_one_column_before_the_edge(check):
    track = [(0, 540, 566), (1, 500, 569), (2, 470, 569), (3, 440, 569)]
    check("comes_in: the tip of a steep line 3 rows from the bottom edge in its first column, at the edge in the next "
          "3: it comes in", trace_auto.comes_in(track, (18.0, 569.0)))
    check("comes_in: a level run 3 rows from the edge: not", not trace_auto.comes_in(
        [(0, 563, 566), (1, 563, 566), (2, 563, 566), (3, 563, 566)], (18.0, 569.0)))


def test_exit_beside_the_line_s_own_tip(check):
    """steep_exit: the tip of a line that went out is at the edge on both sides of the column that touches it, but
    the line does not go on there: an exit. A steep dip that comes back goes on at both sides: no exit."""
    solid = np.zeros((100, 40), bool)
    for x in range(10, 20):  # (a line that falls 10 rows for each column from row 4 and leaves in column 19)
        solid[4 + (x - 10) * 10:min(100, 16 + (x - 10) * 10), x] = True
    solid[92:97, 20] = True  # (its tip in the next column, 3 rows from the edge)
    edge = lambda s: (np.where(s.any(0), s.argmax(0), np.nan),  # noqa: E731
                      np.where(s.any(0), s.shape[0] - s[::-1].argmax(0) - 0.5, np.nan))
    got = np.flatnonzero(trace_auto.steep_exit(solid, *edge(solid), (-0.5, 99.5), 0, 2.0))
    check("a steep line that leaves at the bottom with its tip in the next column: its columns are an exit",
          len(got) >= 3 and got.max() <= 19 and got.min() >= 10, got)
    dip = np.zeros((100, 40), bool)
    for x in range(10, 31):  # (8 rows for each column down to the edge at column 20 and up again, 14 rows high)
        low = 99 - 8 * abs(x - 20)
        dip[max(0, low - 13):low + 1, x] = True
    got = np.flatnonzero(trace_auto.steep_exit(dip, *edge(dip), (-0.5, 99.5), 0, 3.0))
    check("a steep dip that touches the bottom edge and comes back: no exit", not len(got), got)


LOOK_ALIKES = (
    ("a steep pair of channels near the grid's end (before: passed 2.3 dB off)", 1800, 70,
     dict(colours=("#6fb3e0", "#4f97c8"), legend_xy=(200, 280), offset_db=4.0, target="solid", chan_fns=STEEP_END,
          clip_db=True, db_range=(40, 80))),
    ("an olive curve with a gray target line (the gray rule)", 500, 85,
     dict(colours=("#8a8a2a", "#6e6e1f"), legend_xy=(300, 200), one_curve=True, offset_db=4.0, target="solid",
          db_range=(40, 80))),
    ("a light blue curve in a small JPEG (the pale stages of the measurement's color)", 500, 85,
     dict(colours=("#6fb3e0", "#4f97c8"), legend_xy=(200, 280), one_curve=True, offset_db=1.0, db_range=(40, 80))),
    ("the widest piece ends before the grid's end, and the piece past it has both channels", 500, 70,
     dict(colours=("#2e8b57", "#1f6b41"), legend_xy=(200, 280), db_range=(40, 80))),
    ("a level line beside a single curve for a few columns (no channel)", 500, 70,
     dict(colours=("#1a48a0", "#0d357d"), legend_xy=(600, 120), one_curve=True, offset_db=2.0, target="dashed",
          db_range=(40, 80))),
    ("a second line for a few columns, lost for much longer (no channel)", 1200, 30,
     dict(colours=("#c0392b", "#962d22"), legend_xy=(120, 60), one_curve=True, target="solid", chan_fns=STEEP_END,
          clip_db=True, db_range=(40, 80))),
    ("pieces of the gray target line with a little of the green curve's hue", 1000, 50,
     dict(colours=("#2e8b57", "#1f6b41"), page=True, legend_xy=(300, 200), one_curve=True, offset_db=4.0,
          target="solid", chan_fns=STEEP_END, clip_db=True, db_range=(40, 80))),
    ("the grid's light lines in a small JPEG (weak_ticks)", 500, 30,
     dict(colours=("#c0392b", "#962d22"), legend_xy=(500, 285), db_range=(40, 80))),
    ("the same with a dashed target line", 600, 30,
     dict(colours=("#1a48a0", "#0d357d"), legend_xy=(500, 285), target="dashed", db_range=(40, 80))),
    ("the gray target line under a narrow peak of a green curve (pale_lines; before: passed 1.3 dB off)", 600, 50,
     dict(colours=("#2e8b57", "#1f6b41"), legend_xy=(600, 120), one_curve=True, offset_db=4.0, target="solid",
          chan_fns=STEEP_END, clip_db=True, db_range=(40, 80))),
    ("one channel at its dip where the other is steep (no text: the edge is level for 3 columns)", 700, None,
     dict(colours=("#c0392b", "#962d22"), legend_xy=(120, 60), target="solid", chan_fns=STEEP_END, clip_db=True,
          db_range=(40, 80))),
    ("a JPEG's level steps on a steep part of two near channels (no text)", 600, 85,
     dict(colours=("#6fb3e0", "#4f97c8"), legend_xy=(300, 200), offset_db=1.0, db_range=(40, 80))),
    ("a steep pair of thin lines whose band rises by under 8 pixels (no text step)", 500, None,
     dict(colours=("#2e8b57", "#1f6b41"), page=True, legend_xy=(200, 280), offset_db=4.0, target="solid",
          chan_fns=STEEP_END, clip_db=True, db_range=(40, 80))),
    ("13 or 14 of the grid's lines as strong peaks, in a page (find_plot's fit with the weak peaks)", 500, 30,
     dict(colours=("#1a48a0", "#0d357d"), page=True, legend_xy=(500, 285), db_range=(40, 80))),
    ("a steep pair whose tip is 2.05 rows from the bottom dB grid line's fitted row (comes_in; before, with the dB "
     "grid lines' peaks joined: passed 6.3 dB off)", 2400, 70,
     dict(colours=("#6fb3e0", "#4f97c8"), legend_xy=(600, 120), offset_db=2.0, target="dashed", chan_fns=STEEP_END,
          clip_db=True, db_range=(40, 80))),
    ("a green pair 4 dB apart in a JPEG: the parts of a track kept in their order from left to right (pale_lines; "
     "out of order: refused for gaps)", 700, 50,
     dict(colours=("#2e8b57", "#1f6b41"), legend_xy=(500, 285), offset_db=4.0, db_range=(40, 80))),
    ("a green pair 1 dB apart in a small JPEG: a short piece near the band waits for no other piece (band's near "
     "pieces; before: refused for gaps)", 500, 70,
     dict(colours=("#2e8b57", "#1f6b41"), legend_xy=(300, 200), offset_db=1.0, db_range=(40, 80))),
)
# (read by auto_read's second read only: with the limit of the first read the curve's checks fail)
SECOND_READ = (
    ("a light blue pair in a small JPEG", 500, 85,
     dict(colours=("#6fb3e0", "#4f97c8"), legend_xy=(500, 285), db_range=(40, 80))),
    ("a red pair 4 dB apart with a gray target line", 700, 50,
     dict(colours=("#c0392b", "#962d22"), legend_xy=(300, 200), offset_db=4.0, target="solid", db_range=(40, 80))),
    ("an orange pair 4 dB apart (the second of the wide limits)", 1200, 30,
     dict(colours=("#e67e22", "#c96a15"), legend_xy=(500, 285), offset_db=4.0, target="dashed", db_range=(40, 80))),
)


def test_look_alikes_that_the_rules_read(qapp, monkeypatch, check):
    for name, w, jpeg, kw in LOOK_ALIKES:
        e, r = _read(monkeypatch, w, jpeg, **kw)
        check(f"{name}: read within 0.5 dB ({w} px, JPEG {jpeg})", r.ok and e is not None and e <= 0.5,
              (r.ok, [c.name for c in r.checks if not c.ok], e))


def test_second_read_with_the_wide_limit(qapp, monkeypatch, check):
    for name, w, jpeg, kw in SECOND_READ:
        e, r = _read(monkeypatch, w, jpeg, **kw)
        check(f"{name}: read within 0.5 dB ({w} px, JPEG {jpeg})", r.ok and e is not None and e <= 0.5,
              (r.ok, [c.name for c in r.checks if not c.ok], e))
        monkeypatch.setattr(trace_auto, "COVER_OFF_WIDE", ())
        monkeypatch.setattr(trace_auto, "LOOSE_READS", ())
        e, r = _read(monkeypatch, w, jpeg, **kw)
        failed = {c.name for c in r.checks if not c.ok}
        check(f"{name}: with no second read, only the curve's checks fail",
              failed and failed <= {"trace_curve", "trace_gaps", "trace_steps"}, failed)
        monkeypatch.undo()


# (read by one of auto_read's reads with a looser limit only: the limit, then as LOOK_ALIKES)
LOOSE_READ = (
    ("STEP_LINE", "one green curve with a gray target line", 800, 50,
     dict(colours=("#2e8b57", "#1f6b41"), legend_xy=(200, 280), one_curve=True, target="solid", db_range=(40, 80))),
    ("ENDS_ZONE", "an olive steep pair 4 dB apart", 500, 50,
     dict(colours=("#8a8a2a", "#6e6e1f"), legend_xy=(200, 280), offset_db=4.0, chan_fns=STEEP_END, clip_db=True,
          db_range=(40, 80))),
    ("TEXT_RUNS", "a red steep pair with a gray target line", 600, 30,
     dict(colours=("#c0392b", "#962d22"), legend_xy=(600, 120), target="solid", chan_fns=STEEP_END, clip_db=True,
          db_range=(40, 80))),
)


def test_reads_with_a_looser_limit(qapp, monkeypatch, check):
    for limit, name, w, jpeg, kw in LOOSE_READ:
        e, r = _read(monkeypatch, w, jpeg, **kw)
        check(f"{name}: read within 0.5 dB ({w} px, JPEG {jpeg})", r.ok and e is not None and e <= 0.5,
              (r.ok, [c.name for c in r.checks if not c.ok], e))
        monkeypatch.setattr(trace_auto, "LOOSE_READS", tuple(v for v in trace_auto.LOOSE_READS if v[0] != limit))
        e, r = _read(monkeypatch, w, jpeg, **kw)
        failed = {c.name for c in r.checks if not c.ok}
        check(f"{name}: with no read with a looser {limit}, only the curve's checks fail",
              failed and failed <= {"trace_curve", "trace_gaps", "trace_steps"}, failed)
        monkeypatch.undo()


def test_narrow_peak_and_words_on_a_channel(qapp, monkeypatch, check):
    """height_steps: the rise of the band's height at a channel's narrow peak is no text (STEP_HUMP); the legend's
    words on a channel are (LINE_JUMP: the line's middle jumps and is level), also after the columns of a crossing
    that lost_channel left out (the olive JPEG)."""
    steep = dict(chan_fns=STEEP_END, clip_db=True, db_range=(40, 80))
    kw = dict(colours=("#c0392b", "#962d22"), legend_xy=(120, 60), **steep)
    e, r = _read(monkeypatch, 500, 85, **kw)
    check("a red steep pair, the legend away from the curve: read within 0.5 dB (500 px, JPEG 85)",
          r.ok and e is not None and e <= 0.5, (r.ok, [c.name for c in r.checks if not c.ok], e))
    monkeypatch.setattr(trace_auto, "STEP_HUMP", 99.0)
    e, r = _read(monkeypatch, 500, 85, **kw)
    check("the same with no rule for a narrow peak: the rise at 16 kHz is a jump",
          {c.name for c in r.checks if not c.ok} == {"trace_steps"}, [c.name for c in r.checks if not c.ok])
    monkeypatch.undo()
    for name, jpeg, colours in (("an orange steep pair", None, ("#e67e22", "#c96a15")),
                                ("an olive steep pair", 85, ("#8a8a2a", "#6e6e1f"))):
        kw = dict(colours=colours, legend_xy=(600, 120), **steep)
        e, r = _read(monkeypatch, 500, jpeg, **kw)
        check(f"{name}, the legend's words on a channel at 5 kHz: refused for a jump (500 px, JPEG {jpeg})",
              {c.name for c in r.checks if not c.ok} == {"trace_steps"}, [c.name for c in r.checks if not c.ok])
        monkeypatch.setattr(trace_auto, "LINE_JUMP", 99.0)
        e, r = _read(monkeypatch, 500, jpeg, **kw)
        check(f"{name}: with no rule for a line that jumps, passed and more than 1 dB off",
              r.ok and e is not None and e > 1.0, (r.ok, [c.name for c in r.checks if not c.ok], e))
        monkeypatch.undo()


def test_part_with_no_curve_where_the_curve_goes_on_evenly(qapp, monkeypatch, check):
    """straight_gap, and trace_gaps with it: a part with no curve of 1 to 2 % of the width is no gap when one parabola
    fits both of its sides and the straight line across it."""
    x = np.arange(60, dtype=float)
    ys = 100 + 0.5 * x + 0.004 * (x - 30) ** 2
    ys[26:34] = np.nan
    check("a gently bent curve with 8 columns left out: the curve goes on evenly",
          trace_auto.straight_gap(ys, 25, 34, 1.5, 5.0))
    peak = ys + np.where(x > 33, 12.0, 0.0)
    check("the same with the right side 12 rows lower (a step in the part): not even",
          not trace_auto.straight_gap(peak, 25, 34, 1.5, 5.0))
    bend = 100 + np.abs(x - 30) * 2.0
    bend[26:34] = np.nan
    check("two straight sides that meet at a tip in the part (the straight line across is 8 rows from it): not even",
          not trace_auto.straight_gap(bend, 25, 34, 1.5, 5.0))
    check("under GAP_SIDE columns on a side, or a column with no curve there: not even",
          not trace_auto.straight_gap(ys, 2, 34, 1.5, 5.0) and not trace_auto.straight_gap(ys, 27, 34, 1.5, 5.0))
    for name, w, jpeg, kw in (
            ("an olive pair with a gray target line, 7 columns of a lost channel left out", 500, 50,
             dict(colours=("#8a8a2a", "#6e6e1f"), legend_xy=(300, 200), target="solid", db_range=(40, 80))),
            ("a green pair 2 dB apart, 13 columns of a lost channel left out", 700, 30,
             dict(colours=("#2e8b57", "#1f6b41"), legend_xy=(120, 60), offset_db=2.0, db_range=(40, 80)))):
        e, r = _read(monkeypatch, w, jpeg, **kw)
        check(f"{name}: read within 0.5 dB ({w} px, JPEG {jpeg})", r.ok and e is not None and e <= 0.5,
              (r.ok, [c.name for c in r.checks if not c.ok], e))
        monkeypatch.setattr(trace_auto, "GAP_STRAIGHT", trace_auto.MAX_GAP)
        e, r = _read(monkeypatch, w, jpeg, **kw)
        check(f"{name}: with no such test, a gap", {c.name for c in r.checks if not c.ok} == {"trace_gaps"},
              [c.name for c in r.checks if not c.ok])
        monkeypatch.undo()


def test_which_read_is_the_result(monkeypatch, check):
    """auto_read's choice between the first read and its other reads (read_once replaced)."""
    Check = trace_auto.Check
    def result(*failed, target_only=False):
        return trace_auto.AutoRead(not failed, None, [Check(n, False, "") for n in failed] or [Check("axes_plot", True, "")],
                                   None, None, None, None, None, 0.0, "", target_only)
    def run(first, later, lost=0):
        """auto_read with read_once giving `first`, then `later` for each other read (its band's cut "lost": lost).
        Returns (the result, the limits of the reads after the first: a wide or a paler limit, or (looser limit,
        wide limit or None))."""
        asked = []
        def read_once(rgb, ocr_words=None, jpeg=False, name="", want=None, wide=None):
            if wide is None:
                return first
            asked.append(wide.get("pale") or (tuple(wide["loose"].items()) + (wide.get("beside"),)
                                              if "loose" in wide else wide["beside"]))
            wide["band"] = {"cut": {"lost": lost}}
            return later
        monkeypatch.setattr(trace_auto, "read_once", read_once)
        return trace_auto.auto_read(np.zeros((50, 50, 3), np.uint8), None), asked
    good, wide = result(), tuple(trace_auto.COVER_OFF_WIDE)
    every = list(wide) + [(v, b) for b in (None, wide[0]) for v in trace_auto.LOOSE_READS]
    r, asked = run(good, good)
    check("the first read passes: no second read", r is good and not asked, asked)
    first = result("axes_db_labels", "trace_curve")
    r, asked = run(first, good)
    check("a check of the axes fails too: no second read", r is first and not asked, asked)
    first = result("trace_curve", "trace_gaps")
    r, asked = run(first, good)
    check("only the curve's checks fail, and the read with the first wide limit passes: that read",
          r is good and asked == list(wide[:1]), asked)
    r, asked = run(first, good, lost=3)
    check("the other reads pass with a channel lost in 3 columns: the first read, after the wide limits, the looser "
          "limits, and the looser limits with the first wide one", r is first and asked == every, asked)
    r, asked = run(first, result(target_only=True))
    check("the wide reads see a target line alone: the first read", r is first, asked)
    alone = result("trace_curve", target_only=True)
    r, asked = run(alone, good)
    check("the first read is a target line alone that fails: no second read", r is alone and not asked, asked)
    alone = result("trace_single", target_only=True)
    r, asked = run(alone, good)
    check("the first read is a target line alone with a second line: the read with the paler limit",
          r is good and asked == list(trace_auto.PALE_AGAIN[:1]), asked)
    r, asked = run(alone, result(target_only=True))
    check("the paler reads see a target line alone too: the first read", r is alone, asked)
    r, asked = run(first, result("trace_steps"))
    check("the other reads fail: the first read", r is first and asked == every, asked)


def test_dB_grid_line_with_two_peaks(check):
    """uniform_rows(): a dB grid line of 3 rows gave 2 or 3 row peaks of nearly one height in a JPEG."""
    rows = [65, 143, 222, 300, 379, 457, 535, 614, 692, 771, 849, 928, 1006]
    py = [(r + d, 100.0 + d) for r in rows for d in ((0, 1) if r % 2 else (-1, 0, 1))]
    got = [q[0] for q in trace_auto.uniform_rows(py)]
    check("13 dB grid lines, each with peaks in 2 or 3 rows next to each other: 13 rows, each within 1 row",
          len(got) == 13 and max(abs(g - r) for g, r in zip(got, rows)) <= 1.0, got)
    got = [q[0] for q in trace_auto.uniform_rows([(float(r), 100.0) for r in range(10, 60, 5) for r in (r, r + 2)])]
    check("lines 5 rows apart, each with a second peak 2 rows after it: 10 rows (no two lines joined)", len(got) == 10,
          got)
    got = [q[0] for q in trace_auto.uniform_rows([(float(r), 100.0) for r in rows])]
    check("one peak for each line: the same 13 rows", len(got) == 13 and max(abs(g - r) for g, r in zip(got, rows)) <= 1.0,
          got)


def test_tip_near_the_fitted_edge_row(check):
    track = [(0, 900, 975), (1, 860, 975), (2, 820, 975), (3, 780, 975)]
    check("comes_in: a steep line's last row 2.05 rows before the bottom edge's fitted row: it comes in",
          trace_auto.comes_in(track, (34.8, 976.05)))
    check("comes_in: the same line 3 rows before it: not", not trace_auto.comes_in(track, (34.8, 977.0)))


def test_target_alone_in_a_jpeg(qapp, monkeypatch, check):
    """find_target's tint (ALONE_TINT): a JPEG gives the gray line of a target graph a tint, and the line was not
    found in a picture with no measurement."""
    for w, jpeg in ((1200, 50), (800, 70)):
        e, r = _read(monkeypatch, w, jpeg, look="dashed", page=False)
        check(f"a dashed target line alone, {w} px, JPEG {jpeg}: read within 0.5 dB",
              r.ok and e is not None and e <= 0.5, (r.ok, [c.name for c in r.checks if not c.ok], e))


def test_light_grid_lines(check):
    """weak_ticks(): the grid's light lines, under a quarter of its heavy ones, are ticks where the fit of the strong
    lines says a tick is."""
    def profile(light, stray=None):
        """25 ticks from column 20, 200 columns for each decade: 10 heavy (100 high), 9 of 30, 6 of `light`."""
        p = np.zeros(660)
        at = np.round(20 + 200 * trace_auto.LOGT).astype(int)
        for k, x in enumerate(at):
            p[x] = 100.0 if k % 8 in (0, 3, 6) or k == 24 else 30.0 if k % 2 else light
        if stray:
            p[stray] = 20.0
        return p
    def fits(p):
        px, noise = trace_auto.strong_peaks(p, 1.0)
        fit = trace_auto.tick_fit([q[0] for q in px], 200)
        return fit, trace_auto.weak_ticks(p, px, noise, fit, 200)
    fit, more = fits(profile(20.0))
    check("6 light lines a fifth as high as the heavy ones: not strong peaks, and ticks of the second fit",
          fit["hits"] == 19 and more["hits"] == 25 and more["err"] <= 1.0, (fit["hits"], more["hits"], more["err"]))
    fit, more = fits(profile(5.0))
    check(f"light lines a twentieth as high (under {trace_auto.WEAK_TICK:g}): no ticks", more["hits"] == 19,
          more["hits"])
    fit, more = fits(profile(5.0, stray=330))
    check("a weak peak 5 columns or more from each tick: no tick", more["hits"] == 19, more["hits"])


def _random_curves(seed, lo, hi):
    """(left, right): smooth made-up channels within the dB axis lo to hi, 0.5 dB apart with small differences."""
    rnd = random.Random(seed)
    mid, span = (lo + hi) / 2, (hi - lo) * 0.28
    v, base = 0.0, []
    for f in (20, 35, 60, 100, 170, 300, 500, 800, 1300, 2000, 3000, 4500, 6000, 8000, 10000, 12500, 15000, 17500,
              20000):
        v = max(-1.0, min(1.0, v + rnd.gauss(0, 0.25 if f < 5000 else 0.45)))
        base.append((f, mid + span * v))
    left = wg._smooth([(f, d + 0.25 + rnd.gauss(0, 0.2)) for f, d in base])
    right = wg._smooth([(f, d - 0.25 + rnd.gauss(0, 0.2)) for f, d in base])
    return left, right


def test_pale_curve_beside_a_target_line(qapp, monkeypatch, check):
    """A green curve that a small JPEG made too pale for measurement_colour, with a dashed target line: not read as
    a target line alone (the curve is a second line of the picture), and read with auto_read's paler limit."""
    kw = dict(colours=("#2e8b57", "#1f6b41"), legend_xy=(600, 120), one_curve=True, offset_db=4.0, target="dashed",
              db_range=(30, 90), chan_fns=_random_curves(624472, 30, 90))
    e, r = _read(monkeypatch, 600, 30, **kw)
    failed = [c.name for c in r.checks if not c.ok]
    check("a pale green curve with a dashed target line, 600 px, JPEG 30: the measurement within 0.5 dB (not a "
          "target line alone)", r.ok and r.target_only is not True and e is not None and e <= 0.5,
          (r.ok, failed, r.target_only, e))
    monkeypatch.setattr(trace_auto, "PALE_AGAIN", ())
    e, r = _read(monkeypatch, 600, 30, **kw)
    check("the same with no second read: the read fails (a target line and a second line)",
          not r.ok and [c.name for c in r.checks if not c.ok] == ["trace_single"],
          (r.ok, [c.name for c in r.checks if not c.ok], e))


def test_a_line_of_fewer_than_three_points_stays_as_it_is(check):
    # (_smooth_parts cuts a line where two points next to each other are far apart: with no point, one or two there
    # is nothing to cut, and it raised an error or lost a point)
    got = [trace_auto._smooth_parts(xs, ys, 2.0, 500) for xs, ys in (
        ([], []), ([5.0], [10.0]), (np.array([5.0, 6.0]), np.array([10.0, 40.0])))]
    check("a line of 0, 1 or 2 points comes back as it is",
          [(list(map(float, a)), list(map(float, b))) for a, b in got]
          == [([], []), ([5.0], [10.0]), ([5.0, 6.0], [10.0, 40.0])], got)
