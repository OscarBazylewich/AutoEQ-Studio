"""The tracer's automatic read of a picture of a graph from a CrinGraph website (graph.hangout.audio and the like),
with no help from the user: no Qt here (NumPy and SciPy), so it runs in any thread. trace_core.auto_read() imports
this module the first time it is used (the app's start and the tray stay light).

auto_read(rgb, ocr_words=None, jpeg=False, name="Traced graph", want=None) does it all:
1. find_plot: the grid of the graph in the picture (the whole page or the graph only). The website's 25 frequency
   grid lines (2, 3, 4, 5, 6, 8, 10, 15 in each decade, and 20 kHz) are found by their pattern, also when the grid
   has none at 20 Hz and 20 kHz or only FEW_TICKS or more of them (few_lines); the dB grid lines by their constant
   distance. The background is the color inside the grid (plot_with, other_backgrounds).
2. The labels are read with Windows' text reader (ocr_words: ui.ocr.words), each part enlarged a few ways. The labels
   vote: they give the values (the power of ten of the frequency axis, the dB of each grid line), the grid gives the
   positions.
3. A new Tracer on the part of the picture with the graph (a crop), with the grid and the axis values put in.
4. The measurement: the strong color with the most pixels. Its left and right channels make a band; the curve is the
   middle of the band at each column (one line: the line itself; two lines and one of them steep: the middle of the
   two lines, average_rows). A channel that goes out of the grid at its top or bottom (the website does not draw it
   past the dB axis) is traced to that point (steep_exit, out_parts): the columns after it have no value, and the
   checks count them as out of the grid, not as not traced. The curve must have values on MIN_IN_GRID of the grid's
   width (90 %: a curve to 7.6 kHz only is not a measurement for an EQ; a part out of the grid in the middle counts
   too, and there trace_gaps fails); the words of the ends out of the grid go to 3 Save's note too
   (AutoRead.out_words). Where the website cuts the curves at the top or bottom dB grid line, one channel that goes
   out in the middle leaves the other channel alone in the band: those columns are a part out of the grid too (when
   they are 0.6 % of the width or more).
5. A line in another color (the target line, gray, solid or dashed): a second curve "Target", marked "target": True;
   none when the curve has values on less than MIN_TRACED of the grid's width, except when the curve passes
   trace_curve and is out of the grid only at its ends (a bass roll-off under the grid).
6. Checks: each one passes or fails, with a reason the user reads. The names start with "axes_" or "trace_"
   (the window opens the tab where the user can correct it).
7. A picture with only a target line (a website's graph of a target: a dB axis also around 0 dB, DB_TARGET_LOWEST;
   no strong color on half of the grid's columns or more, so a blue logo is not a measurement): find_target with
   alone=True (a gray line only, ALONE_GREY; its width from line_width; a seed in the color of the dB grid lines is
   not used, one in the color of the frequency grid lines is; the faded ends keep their points, and the parts on a
   dB grid row too, except when the dB grid lines are gray, rows_are_grey; no points on a label; the line with the
   most points, not a gray watermark) is the curve of the result, "Target", marked "target" (AutoRead.target_only). Its
   checks: trace_kind, trace_single (a second gray line apart from it: second_line, SECOND_SHARE), then line_alone's
   trace_curve and trace_gaps (ALONE_GAP; a line out of the grid at an end as a measurement's, with no points in the
   EXIT_CUT before the edge). out_words then gives the first and the last traced frequency. want="target" (an entry
   of a target): the dB axis of a target, and the target line alone is the result also next to a measurement when
   its own checks pass, else trace_kind fails (KIND_NOT_TARGET; with no line and no measurement, trace_curve fails:
   NO_TARGET_LINE). want="measurement" (an entry of a measurement): a gray line alone is never the result;
   trace_curve fails (NO_STRONG_CURVE, and ONLY_GREY_LINE when the app found a gray line; the first failed check
   gets ONLY_GREY_LINE too, as the status line shows only that one).

Every limit here was measured on five real pictures (the fourth: a screen copy of a grid of
1396 px, a channel out of the grid at 18.7 kHz; the fifth: the file of the website's Screenshot button, 2400 px) and
on a drawn look-alike (tests\\helpers\\website_graph.py; the test sets, 13,297 look-alikes of 420 to 2000 px, PNG
and JPEG 85 to 20, with the stand-in for the text reader; STEEP_END for the forms of the screen copy): see
.claude\\notes\\benchmarks\\BENCHMARKS.md. The pale targets of item 10, and items 14 and 16, were measured on 2845e1a
and not again.

Known limits (the picture alone cannot tell; ok can be True with a curve that is not correct). "N dB at P points": the
largest difference from the true average, and the count of points (of about 470) more than 0.5 dB off (for a target:
1 dB off the true target). "Of K": the largest of the K look-alikes of that kind:
1. A second measurement in the color of the first, or in a near color that touches the band, is a part of the band
   (the curve is their middle): of 432, 404 with ok=True, 1.07 to 1.91 dB (1.91 dB at 474 points, #4a40b8, JPEG 60).
2. The legend's words along the curve are a part of the band. PNG, of 120 places for each size: 500 px 2.19 dB at 11
   points, 700 px 1.22 at 5, 900 px 1.32 at 1, 1200 px 0.74 at 2, 1600 px 0.92 at 2. The channels 2 to 4 dB apart (of
   648): 2.50 dB at 9 points (500 px, PNG). An orange or pink legend (of 144): 0.77 dB at 1 point. On the steep peaks
   of STEEP_END where the curves cross at 15 kHz: 1.79 dB at 2 points (1396 px), 1.43 dB at 3 points (1000 px).
3. The same in a light color (olive, yellow, light blue) in a JPEG, the legend near the steep part at 9 to 19 kHz (of
   1,458): 3.84 dB at 11 points (olive, 500 px, JPEG 85), 2.27 dB at 55 points (700 px, JPEG 30, one channel lost).
   The legend at 7 places (of 1,890): 2.34 dB at 20 points (#f4a6c8, 700 px, JPEG 50).
4. Three or more dB labels read wrongly that still give equal steps agree (a test of the curve's level would fail other
   websites' graphs): 60, 65, 70 as 80, 85, 90: 20.04 dB at all points; as 60, 70, 80: 11.67 dB at 441 points.
5. A JPEG moves the curve a few tenths of a dB at single points (no target and no legend on the curve; of 3,000, 500 to
   1800 px): PNG 0.44 dB or less, JPEG 85 to 20 0.92 dB at 2 points (JPEG 50, 600 px), 0.77 dB at 16 points (JPEG 30,
   700 px). A dark background (of 72, JPEG 60): 0.85 dB at 2 points.
6. A dB grid line next to a curve in a light color near the grid's color (#f4a6c8, #d9a05b) gets the curve's color in a
   JPEG and is a part of the band (of 2,178 in 8 light colors): 2.77 dB at 9 points (#d9a05b, 700 px, JPEG 40), 2.34 dB
   at 20 points (#f4a6c8, 700 px, JPEG 50), 2.09 dB at 11 points (#f4a6c8, 700 px, JPEG 85).
7. On a dB axis of 30 dB or less, channels 4.5 dB or more apart in a JPEG: a part of one channel is not read, and
   band()'s "apart" stays under 0.2 (0.07, 0.00: trace_single passes). Of 720: 3.78 dB at 57 points (orange, axis 45 to
   75 dB, 900 px, JPEG 30), 2.51 dB at 157 points (olive, yellow, 48 to 72 dB, 1300 px, JPEG 85). (trace_single's limit
   stays 0.2: at 0.1, 17 more wrong curves fail, but a correct curve of the channels 4.5 dB apart has 0.154.)
8. A target line that touches or comes near the band in a JPEG moves the curve there (of 1,028 with a target line):
   1.09 dB at 8 points (solid, 2 dB under, a dark background, 1000 px, JPEG 50), 0.99 dB at 7 points (dashed, 2 dB
   under, a dB axis of 32 to 72 dB, 700 px, JPEG 30).
9. The target line has no points where the band hides it, beside that, at each part's ends and on a short part. Its
   largest point error (of 884 near, across or level): 0.83 dB. Along gray text or 1 dB from its own name (of 144):
   1.62 dB at 26 points (dashed, level 48.6 dB, 1000 px, PNG), 6 of 144 above 1 dB. Of 1,593 other forms: out of the
   grid at the top next to the gray text 4.00 dB at 52 points (500 px, PNG), over the top grid line 1.47 dB at 1 point
   (81.2 dB, 800 px, PNG), steep (13 dB for each decade) and dashed 1.09 dB at 1 point (1300 px, JPEG 30). (A target
   that follows its own name where the curve is out of the grid from 9 kHz, a dB axis of 55 to 85 dB: 6.63 dB at 29
   points with all checks passed on 3462a94; now the curve check fails, and there is no target under MIN_TRACED.)
10. With few points left the target is None (the user adds it): 67 of 176 targets near or across the curve, 175 of 458
   with ok=True in a second set, and each target whose parts are shorter than 2 % of the width with gaps of 1 % or
   more between them (48 of 48; with gaps of 0.8 %: 30 of 48). Also 12 of 16 targets in a pale color.
11. A noisy picture (random noise with a standard deviation of 6 or 10 levels; 2 look-alikes) fails trace_single,
   which is not the true cause.
12. Some correct JPEG pictures fail trace_curve or trace_gaps (lost_channel, the text rule): of 2,040 with the channels
   1 to 6 dB apart, 924 give a correct curve with ok=True; of 1,890 in light colors, 522. The user traces the others.
13. A real page of 800 px (JPEG, a grid of 503 px) gives ok=False: the text reader reads one dB label and no frequency
   label. One read at 1000 px with the text reader: 0.3 to 0.9 s.
14. A dashed target line 1 dB from a dB grid line in a JPEG: in a gap between dashes, a target point is on the grid
   line: 1.06 dB at 2 of 180 points (dashes of 10 with gaps of 5, 1100 px, JPEG 30), 1 of 40 look-alikes.
15. On a drawn band only (not found on 13,557 look-alikes): the two channels more than 0.15 of the grid's height apart,
   each a piece of less than 25 % of the width beside the widest piece: band() keeps one of them ("apart" 0.179).
16. A solid target with two level parts (52 and 72 dB, 1600 px, JPEG 60; 1 of 455 with level parts) fails
   axes_db_labels, which is not the true cause: the dB rows are found two by two in the same position.
17. STEEP_END in a JPEG of quality 60 or less: the JPEG breaks the lines where the steep right curve crosses the dip
   of the left curve at 15 kHz: 1.11 dB at 3 points (1396 px, JPEG 30), 0.77 dB at 4 points (2234 px, JPEG 60), 0.65
   dB at 1 point (1396 px, JPEG 60).
18. A part with no curve of up to 1 % of the width (MAX_GAP; 2 % where band() left the columns out and the curve
   goes on evenly across them, straight_gap) is a straight line in the points: where the curve bends there, the line is off. The real screen copy has such a part of 7 columns at 15 kHz: a parabola through 3 columns
   on each side is 0.34 dB from the straight line (the true error is not known). The look-alike where the website
   draws the curves past the bottom dB grid line (no cut), a dB axis of 45.5 to 85.5 dB with the right channel 3 dB
   lower, or of 48.5 to 88.5 dB: ok=True, 0.57 to 0.66 dB at 2 to 4 points (800 and 1000 px; at 1396 px trace_gaps
   fails). Where the website cuts the curves there, a part of less than 0.6 % of the width next to the edge is such a
   line too (out_parts): 0.17 to 0.27 dB at 1 to 5 columns.

A target line alone (item 7; measured on the look-alike with curves=False and on target_graph, the true
words in place of the text reader; a real picture of a website's target, 2400 px: all checks pass, 461 points from
24.1 Hz to 18.5 kHz). "N dB at P points" here is against the true target line:
19. A gray, solid or dashed target line, 1000 to 2234 px, PNG and JPEG 85 and 60, dB axes of 30, 40 and 50 dB, light
   and dark (of 108): 107 pass, 0.32 dB or less at each point; the other one (dashed, 2234 px, JPEG 60, 35 to 85 dB)
   fails trace_curve. A thin line (1.2 units) or a pale one (#c8c8c8) (of 360 with five grays, two widths, a page):
   302 pass, 0.52 dB at 1 point (dashed, #c8c8c8, 1000 px, JPEG 60, a page); the others fail trace_curve.
20. target_graph (of 96, 1000 to 2400 px, PNG and JPEG 85 to 60, light and dark): 92 pass, 0.17 dB or less. At
   1000 px, JPEG 60, the watermark is the line with the most points (23.6 dB off, trace_curve fails); at 1200 px,
   JPEG 60, the dashes along the 0 dB band get its tint and the line stops at 3.8 kHz (trace_curve fails).
21. A target line alone that goes out of the grid at an end (of 96, steep exits at 15 kHz and at 25 to 40 Hz, cut or
   not): 45 pass, 0.25 dB or less; a dashed line that goes out steeply is lost before the edge (trace_curve fails).
22. No points on a label that the app read, a line width around it: where the line starts on a dB label (the real
   picture: the label 10 at 20 Hz), the first point is at 22 to 25 Hz. The website also fades the line in its last
   1.5 % (the real picture: the last point at 18.5 kHz). The app makes no values there; 3 Save's note gives the first
   and the last traced frequency. (The real picture shows the line in 3 columns between the characters of "10": the
   trimmed ends of target_ends, 7 columns there, take them, so points there are not possible.)
23. A target line in a color less than 25 levels from the color of the dB grid lines is not found (not measured). A
   level target on the 60 dB grid row from 20 Hz to 8 kHz was not found at 1000 and 1396 px (trace_curve fails); at
   2234 px it passes, 0.03 dB.
24. A picture with a measurement that a JPEG made pale (no strong color on half of the grid's columns) can be read as
   a target line alone: of 384 (8 colors, 500 to 800 px, JPEG 20 to 50), 29 give a target result, none with all
   checks passed (ALONE_GREY). For an entry of a measurement, no line alone is the result (trace_curve fails).
Items 25 to 30: a scan of 1,650 forms (families A, M, N, O, T, W, X, 600 to 3000 px, PNG and
JPEG 85 to 20, light and dark, a page), measured on the code of these items; "before" is the code before them.
25. Two target lines (of 190 with two different lines): 28 pass, 24 of them more than 1 dB from the true target and
   0.57 dB or less from the other line (the app follows only one of the two, or the second has less than SECOND_SHARE
   of the points, or points in less than SECOND_TENTHS of the tenths). Before: 147 passed, 113 more than 1 dB off.
   Two target lines that are the same except at one end (a bass shelf of -4 to 8 dB or a treble shelf of 5 dB, as
   the website's settings make; the final verification's family S, of 75): 54 pass, 49 of them more than 1 dB from
   the true target (15.58 dB at 234 points, 1396 px, JPEG 70) and 1.62 dB or less from one of the two lines (44 of
   them 0.5 dB or less from the second line). follow() from the second line follows only the part where the two
   lines are different, and that part is not a second line. A second line on a part of the width only (of 45): 38
   pass, 0.39 dB or less.
26. Gray dB grid lines (of 63): 12 pass, 0.50 dB at 1 point or less. Before: 23 passed, 3 of them a row, 10.2 to 25.0
   dB off at 389 to 464 points, and 1 a line on a row for a part, 5.1 dB at 229 points. 7 correct results are lost
   (a target line on a row there has no points: trace_curve or trace_gaps fails). The final verification's families
   ("before": the code before these items): soft dB bands in pure or tinted grays (G1, of 150): 69 pass, 0.40 dB or
   less; 17 correct results are lost. dB grid lines in other grays, under or over the line (G2, of 150): 42 pass;
   28 correct results are lost; 0.56 dB at 1 point, and 9.94 dB at all 464 points (#9ea3b0, 1800 px: the -8 dB row
   through the watermark is the result). dB grid lines in tinted grays of 10 to 30 levels (G3, of 120): 29 pass; 11
   correct results are lost; 1.46 dB at 2 points, and 15.35 dB at all 464 points (#9ea3b0 over a level target line,
   1000 px: a row is the result). A tint of 18 levels on the cream page (21 levels) is not gray for rows_are_grey.
   target_graph with soft bands in a blue gray (#bfc8d6, of 540 forms of target_graph): 4 pass 9.95 to 10.20 dB off
   at 269 to 307 points (1396 px, JPEG 85 and 70). A tried rule (a line in the color of the dB grid lines that is on
   one row for half of its points or more is a row) stopped these 6, but it gave 2 new results 4.38 and 9.79 dB off
   (the lighter edge of a row); with each color between the page's and the rows', it lost 4 correct results (a level
   pale target line on a row). Not in the code. On a white or a neutral gray page, ROW_GREY is the limit (600
   forms with dB grid lines of 0 to 20 levels): a white page (of 296), 92 pass, 30 of them more than 0.5
   dB off; a gray page, #ececec (of 159), 53 pass, 18 of them more than 0.5 dB off; 27.19 dB at most (a row is the
   result). The cream page (of 145): 30 pass, 1 of them 18.92 dB off.
27. A dotted line (dashes of 1 and 3, 3 and 6 units, of 114): 2 pass, 0.22 dB or less; the others fail.
28. Gray text along or across the target line (of 93): 39 pass, 0.57 dB at 2 points, 0.82 and 1.02 dB at 6 points.
   The name of the target and its settings in gray near the line (the final verification's family L, of 60): 30
   pass, 9 of them more than 0.5 dB off: 1.66 dB at 14 points, 1.61 dB at 11, 1.58 dB at 7 (each 700 px), 1.20 dB
   at 23.
29. A gray measurement next to a target line, an entry of a target (of 120 with a measurement): its channels are
   gray lines too, and trace_single fails, which is not the true cause: 11 correct results are lost. Before: 1.12 dB
   at 6 points with all checks passed.
30. A black, gray or pale measurement with no entry: the line alone follows one channel. Of 330, 5 pass as a target,
   3 of them 1.26 to 1.29 dB from the average of the channels at 47 to 52 points (the two channels are near, and
   second_line takes them as one line). For an entry of a measurement, none is a target result.
"""
import collections
import math
import re
import time

import numpy as np
from scipy import fft, ndimage

from ui import ocr
from ui.trace_core import INK, Tracer, db_num, fmt_hz, hz_num, join_words, sentences

# The frequency ticks of a CrinGraph graph (its graphtool.js: 2, 3, 4, 5, 6, 8, 10, 15 in each decade, and 20 kHz)
TICKS = [20, 30, 40, 50, 60, 80, 100, 150, 200, 300, 400, 500, 600, 800, 1000, 1500, 2000, 3000, 4000, 5000, 6000,
         8000, 10000, 15000, 20000]
LOGT = np.log10(np.array(TICKS, float) / 20.0)  # 0 .. 3
MIN_TRACED = 0.97   # of the grid's width: the curve must be on this much of it
MAX_GAP = 0.01      # of the grid's width: the longest part with no curve
# trace_gaps: a part with no curve of up to GAP_STRAIGHT of the width is no gap when the picture has the curve there
# (columns that band() left out; a part that the picture does not have stays a gap from MAX_GAP: the test of 1.2 %
# of the curve not in the picture) and the curve goes on evenly across it (straight_gap: one parabola through GAP_SIDE columns on each side, GAP_OFF dB). Measured on 1,500 look-alikes:
# GAP_OFF 0.25: 2 more read within 0.5 dB (7 and 13 columns where a channel was lost, 500 and 700 px); 0.4: 4 more;
# 0.6: one good picture 0.72 dB off; 1.0: 4 pictures 1.38 to 2.13 dB off (a steep peak in the part). GAP_STRAIGHT
# 0.03: as 0.02. With no such test, MAX_GAP 0.015 or 0.02: 3 and 5 pictures over 1 dB off. A straight line through
# the columns of each side in place of the parabola: none more (the parts are where the curve bends).
GAP_STRAIGHT, GAP_SIDE, GAP_OFF = 0.02, 5, 0.25
# of the grid's width: the curve must have values on this much of it, also where it goes out of the grid (approved
# by the user: real forms have 93 to 98 %, a curve to 7.6 kHz only passed before; BENCHMARKS.md; see
# trace_curve in auto_read)
MIN_IN_GRID = 0.9
MAX_BAND_DB = 6.0   # the difference between the two channels that 9 of 10 columns must stay under
STEP_TEXT = 4.0     # a short rise of the band's height, in line widths (height_steps; real pictures: under 3)
# and in pixels: a letter is higher than this, and a steep pair of thin lines (0.7 to 2.4 pixels) rises by less (on
# 1500 look-alikes 9 more were read with none wrong; with 12, one came out 0.84 dB off)
STEP_TEXT_PX = 8
# height_steps: a short rise of the band's height is no text when the height rises before it and falls after it by
# STEP_HUMP of the rise's own step or more (a narrow peak of one channel); text is where the middle of the first or
# the last line jumps LINE_JUMP line widths (and LINE_JUMP_PX pixels) in one column and is level in the next
# LINE_LEVEL columns, also across the columns left out at a crossing (the legend's words touch a channel: the curve 1.12 and 1.51 dB off for 5 to 8 points at 5 kHz,
# 500 px, and only the rise at 16 kHz refused those pictures). Measured on 1,500 look-alikes: 9 more read within
# 0.5 dB, 2 that passed 0.71 and 0.85 dB off refused, none wrong; LINE_JUMP 4: 14 good pictures refused; 8: both
# text pictures passed; STEP_HUMP with no LINE_JUMP: 2 wrong. Text as 4 lines for 2 to 4 columns, or 3 for 5: 27
# to 102 good pictures refused.
STEP_HUMP, LINE_JUMP, LINE_JUMP_PX, LINE_LEVEL = 0.5, 6.0, 6, 3
STEP_LINE = 2.5     # two lines this far apart, in line widths, that become one line suddenly (height_steps)
# A near piece of the band's color that band() keeps (the other channel, cut from the band by a JPEG break): at least
# this many pixels wide, one run of rows in this share of its columns (under NEAR_LONG_PX wide, and from there), and
# each column at most this many line widths high (less its slope); and the widest piece one run of rows in this share
# of the piece's columns (it lost the channel there). The legend's words of a 600 px graph are pieces of 16 to 19
# pixels with one run in 62 to 81 % of their columns (at 800 px and more each letter is a piece); the channels' pieces
# were 22 pixels or more with 83 to 100 % at 1000 px, but 46 to 84 % for pieces of 97 to 244 pixels at 1000 and
# 1400 px, JPEG 60 and 75 (a JPEG breaks a line of 4 pixels into two runs); the widest piece had one run in 94 to
# 100 % of their columns (a second measurement in a near color: 0 to 68 % for most of its pieces). Measured on the
# look-alike, JPEG 8 to PNG. (On 1500 look-alikes: 20 reads 3 more than 24 with none wrong, among them a
# channel's piece of 23 pixels at the grid's end, 800 px, JPEG 30; 14 gave a curve 4.6 dB off with all checks passed)
NEAR_PIECE_PX = 20
NEAR_LONG_PX = 72
# (a piece this wide or wider that starts 1 or 2 columns after a kept piece's last column, or ends that near before
# its first, 2 rows from it at most, is the same line after a JPEG break: on 1500 look-alikes 4 more were read, none
# wrong; from 4 pixels: the same)
JOIN_PIECE_PX = 8
NEAR_ONE_RUN = (0.85, 0.4)
NEAR_THICK = 4.0
# (a piece at least this many times as high as it is wide is a steep line, with NEAR_ONE_RUN's second share at any
# width: a JPEG broke a piece of 48 columns and 60 rows into two runs in 44 % of its columns, 1800 px, JPEG 50; a
# word is wider than it is high)
NEAR_STEEP = 1.0
NEAR_ALONE = 0.8
# A piece with under this share of the widest piece's hue (how far its pixels are from a gray, the median) is no
# piece of the curve (band())
PALE_PIECE = 0.4
# Two lines of the band this far apart, in dB, that become one line: lost_channel() leaves those columns out (nearer
# lines: the error of the middle is under half of that); with no dB axis, this share of the grid's width (about
# 0.8 dB on a website's usual 40 dB axis). And at least 1.5 line widths (two lines, not one line's edge)
LOST_DB = 1.0
LOST_APART = 0.008
# The ends of each part of the target line that find_target leaves out: this share of the grid's width, and at least
# 3 columns (target_ends)
TARGET_END = 0.003
# The same for a target line alone (no measurement): the parts of the line are apart by more than this share of the
# grid's width (find_target's alone)
ALONE_APART = 0.025
# A target line alone that goes out of the grid at an end: the columns of this share of the grid's width before the
# end have no points (line_alone)
EXIT_CUT = 0.01
# The longest part with no target line alone, of the grid's width (MAX_GAP for a measurement): a dashed line that a
# JPEG cut next to a frequency grid line lost one dash there (a gap of 1 to 1.2 % of the width, 1000 px, JPEG 60)
ALONE_GAP = 0.02
# A line alone is a target line only when its color is gray: the difference of its color's channels is under this
# (gray target lines alone, 1000 to 2400 px, PNG and JPEG 85 to 60: 3 to 16, the real picture 8; a measurement in a poor
# JPEG, 500 to 800 px, JPEG 20 to 50, read with no strong color: 5 to 45; 3 of them, 40 to 45, passed all checks as a
# target line: green 550 px, JPEG 40, 2.58 dB from the average of the channels)
ALONE_GREY = 25
# find_target(), a picture with no measurement: the line's pixels may be tinted this much more than
# trace_core's GREY (a dashed gray line on a dB grid line of a cream background, 1200 px, JPEG 50: its pixels'
# channels differ by 20, the background's own tint, and follow() found no line; 10 and 20 find the same lines)
ALONE_TINT = 10
# dB grid lines are gray when the difference of their color's channels is under this, or under the background's less
# 3 (rows_are_grey). On the website's cream page (21 levels) the second limit, 18, applies; on a white or a neutral
# gray page, this one. 600 look-alikes with dB grid lines of 0 to 20 levels on a white, a gray and the cream page:
# with 8, 175 pass, 49 of them more than 0.5 dB off; with 4, 8 more such results; with 12 or 16, 16 or
# 35 of them fail, but 7 or 17 correct results fail too; no form on the cream page changes (known limit 26).
# The user keeps the value 8
ROW_GREY = 8
# A second line alone with this share of the points of the line with the most points, apart from it, is a second
# target line (second_line)
SECOND_SHARE = 0.3
SECOND_TENTHS = 7
# measurement_colour(): a pixel has a strong color when its channels differ by this much or more
STRONG_COLOUR = 50
# then these limits, for a hue that is not the background's or one beside it (a white or gray background counts as
# red there: a pale red or orange curve on it is not found): a JPEG's thin line (600 px, JPEG 50:
# a green curve had 50 on 42 % of the columns, 36 on 83 %). Not for the background's hue: the dB grid lines of a cream
# background have 36 on all columns. (A picture with a target line alone has another hue at 36 on 8 % of the columns
# at most, its logo; at 30 on 80 %, 1396 px, JPEG 85.)
PALE_COLOUR = (42, 36)
# then PALE_LAST for such a hue, in the pixels whose tint (the pixel less its own mean) is PALE_TINT levels or more from
# the background's tint (a single pale curve, 500 to 600 px, JPEG 30 to 70: on 55 to 85 % of the columns; a picture
# with a target line alone, 500 to 2234 px, JPEG 50 to 85: its JPEG marks are 26 levels from the background's tint at
# most, on no column in 100)
PALE_LAST, PALE_TINT = 24, 25
# band(): a pixel is a gray, not the curve, when its distance from the grays is under GREY_NEARER of its distance
# from the line of the curve's colors; only for a curve color GREY_APART levels or more from the grays
GREY_NEARER = 0.4   # (0.3 to 0.5 trace the same number of the look-alikes; 0.7 loses pieces of a JPEG's curve)
GREY_APART = 30
# flat_beside_steep(): where the band has under TEXT_RUNS lines, the flat edge is text only when it is flat for
# TEXT_FLAT columns (a JPEG makes a steep line's edge level for 3 columns, and a channel at its dip beside a steep one
# is level for 3 to 4: on 1500 look-alikes 20 more were read with none wrong; with TEXT_FLAT for all columns, a
# letter's edge of 4 columns on the steep peaks was not found, 0.8 dB off, 1396 px)
TEXT_FLAT, TEXT_RUNS = 5, 3
# pale_lines(): a line of the band with under this share of the other line's hue, for PALE_LINE_COLS columns or more,
# is no channel (measured, 1500 look-alikes: pieces of the target line had 0.26 to 0.31, a lighter channel 0.33 and
# more; 0.35 took a channel's part out of one picture, 2400 px, JPEG 70; single columns are a JPEG's specks)
PALE_LINE, PALE_LINE_COLS = 0.32, 3
# lost_channel_run(): a line of the band is level when its middle moves this many rows or less from one column to the
# next (over up to LEVEL_BACK columns), and the other line moves this much more
LEVEL_MOVE = 0.5
# (and a line that was there for under NEAR_PIECE_PX columns and is lost for this many times as many is no channel,
# level or not: a piece of a grid line or of the target line. Measured on 1500 look-alikes: 3 gave one curve 1.16 dB
# off with all checks passed, 10 read 2 fewer than 5)
LONG_LOST = 5
LOST_CLOSING = 2.0
LEVEL_BACK = 12
# band(): how far a pixel can be beside the line of colors from the background to the curve's color, as a part of
# that line's length (and 10 levels). WIDE: for auto_read's reads of a picture whose curve failed its checks (a
# JPEG moves the pixels of a thin or pale line off that line of colors, and a channel had breaks or was not
# seen: of 1,500 look-alikes 35 more read with 0.2, 16 more with 0.32 after it, 3 more with 0.45; one of them
# alone read fewer: a picture that 0.2 reads failed with 0.25 or 0.32. As the limit of every picture's first
# read, 0.15 to 0.23 passed one or two pictures over 1 dB off, a channel lost at a steep part, and 3 or 4 of
# the pictures that 0.14 reads failed)
COVER_OFF, COVER_OFF_WIDE = 0.14, (0.2, 0.32, 0.45)
# measurement_colour's limit and tint for auto_read's second read of a picture read as a target line alone with a
# second line (trace_single fails): a curve that a small JPEG made paler than PALE_LAST (600 px, JPEG 30, a green
# curve: read with 18, 18; as the last limit of every picture's first read, the grid's lines were a measurement.
# A second step of 14, 14 read one more picture 0.9 dB off, 500 px, JPEG 30: not kept)
PALE_AGAIN = ((18, 18),)
# auto_read()'s last reads of a picture that failed a check of the curve: one limit looser in each, first with
# COVER_OFF, then with COVER_OFF_WIDE's first value; a read counts only with all checks passed and no channel lost.
# Measured on 1,500 look-alikes: 7 more read within 0.5 dB, none wrong. Each of these values for every first read
# passed 1 or 2 pictures over 1 dB off. Not in the list, wrong also as a last read: STEP_TEXT_PX 9 (1.12 dB off,
# 500 px, PNG), LOST_DB 1.5 (1.97 dB off, 500 px, JPEG 30); no more read: STEP_TEXT 5 (4 before STEP_HUMP, then
# none), NEAR_THICK 6, ENDS_ZONE 0.04, LOST_APART 0.012, NEAR_PIECE_PX 30, JOIN_PIECE_PX 12.
LOOSE_READS = (("STEP_LINE", 5.0), ("ENDS_ZONE", 0.02), ("TEXT_RUNS", 9))
# faded_ends: the end zone, of the width (0.02: 3 more look-alikes read, 5 fewer, one over 1 dB off; 0.04: 1 more,
# 2 fewer)
ENDS_ZONE = 0.03
WEAK_TICK = 0.1     # (weak_ticks)
LABELS_UP = 0.02    # (read_hz)
K_LOST = 2          # (votes; 0: not used)
SAME_ONCE = True    # (db_fit)
SMALL_GRID = 400.0  # (read_hz, read_db: a grid narrower than 600 px has its labels enlarged more, down to this
                    # width; a real page at 75 % size, 540 px: "100" was read as "tee")
HEAVY_LINES, HEAVY_ERR = 6, 1.0  # (heavy_fit; 0 lines: not used)
NARROW = True       # (narrow_err)
ROWS_KEPT = True    # (plot_with)
WEAK_ROWS = 2       # (uniform_rows; 0: not used)
FEW_TICKS = 10      # (plot_with: the fewest lines of a grid that has a line at some of the ticks only)
ALL_ENDS = ((0, 24),)  # (tick_fit: the grid from 20 Hz to 20 kHz; the places in TICKS)
FAINT_ENDS = ((0, 24), (1, 24), (0, 23), (1, 23))  # (plot_with: from 20 or 30 Hz to 15 or 20 kHz)
OWN_BG = 2.0        # (plot_with: levels between the picture's most common color and the color inside the grid)
OTHER_BGS, OTHER_BG_SHARE = 2, 0.05  # (other_backgrounds)
MAX_PEAKS = 150     # (more line positions than this: not a graph; the fit's time grows with the cube of the count)
# The ways a part of the picture is given to the text reader, in turn: (enlarged so many times, as dark text on white)
TREATMENTS = [(4, False), (6, True), (8, False), (3, True), (5, False), (8, True)]
# The same for each dB label by itself, when the strip of all dB labels did not give sufficient labels: 3 copies of
# the label side by side (measured on the real pictures: the most labels read, and no label read wrongly)
LABEL_TREATMENTS = [(10, True), (8, True), (7, True), (4, False)]
SHARP = "sharp"     # (read_strip's gray: in color, edges made stronger)
SHARP_TREATMENTS = [(4, SHARP), (6, SHARP), (8, SHARP)]  # (read_db's last reads; []: not used)
LABEL_COPIES = 3
# drawn_labels: the lowest score of the best dB axis and its lowest lead over the next one (None: not used; measured
# on 49 real pages as JPEG 60 and at 75 % size: the right axis was best 90 times of 97; the one wrong best axis had
# a score of 0.37 and a lead of 0.006)
DRAWN = (0.5, 0.03)
DRAWN_FONTS = ("Arial", "Segoe UI", "Verdana", "Tahoma")
DRAWN_ONE_LOOK = True  # (drawn_labels: all labels of an axis in one font and size; False: each label in its best.
# Measured as DRAWN: the lowest lead of a right axis that passes 0.034 -> 0.04, of the wrong one 0.006 -> 0.001)
draw_number = None  # (ui.trace_digits.number, put here by trace_core.auto_read; None: drawn_labels is not used)
MIN_LABELS = 3      # labels that agree, for each axis (and at most one against for each 3 that agree)
DB_STEPS = (-5, -10, -2.5, -2, -1)  # dB between grid lines (the first one wins when two fit equally)
# A usual dB axis of a graph of an IEM or headphone (SPL): its smallest span, and the lowest and highest values on it
# (CrinGraph's graphs show about 40 to 80 dB; a scale of 10 dB to 130 dB holds all usual levels, so the span is
# also at most 120 dB)
DB_MIN_SPAN = 15
DB_LOWEST, DB_HIGHEST = 10, 130
# The lowest value of the dB axis of a graph with only a target line: a CrinGraph website shows a target around 0 dB
# (a real picture: -20 dB to 20 dB, labels 20 to -20); the level of a target is relative (inferred)
DB_TARGET_LOWEST = -40
# Letters that the text reader gives for digits of the website's font (a zero with a line through it, and 5, 1, 8)
LOOSE = str.maketrans({"e": "0", "o": "0", "O": "0", "Q": "0", "@": "0", "ø": "0", "Ø": "0", "s": "5",
                       "S": "5", "t": "1", "l": "1", "I": "1", "i": "1", "|": "1", "B": "8"})

Check = collections.namedtuple("Check", "name ok reason")
AutoRead = collections.namedtuple("AutoRead", "ok tracer checks curve target points target_points plot seconds "
                                  "out_words target_only", defaults=("", False))


# ---------------------------------------------------------------- small parts
def background(rgb):
    """The most common color (16 levels on each channel, every second pixel), as the average of its pixels."""
    s = rgb[::2, ::2].reshape(-1, 3).astype(np.int64)
    keys = (s[:, 0] >> 4) << 8 | (s[:, 1] >> 4) << 4 | s[:, 2] >> 4
    k = np.bincount(keys).argmax()
    return s[keys == k].mean(0)


def other_backgrounds(rgb, bg):
    """The next most common colors of a picture (4 levels on each channel, every second pixel; at most OTHER_BGS of
    them, each on OTHER_BG_SHARE of the pixels or more and over OWN_BG levels from bg and from each other), the most
    common first."""
    s = rgb[::2, ::2].reshape(-1, 3).astype(np.int64)
    keys = (s[:, 0] >> 2) << 12 | (s[:, 1] >> 2) << 6 | s[:, 2] >> 2
    count = np.bincount(keys)
    out = []
    for k in np.argsort(count)[::-1][:8]:
        if count[k] < OTHER_BG_SHARE * len(keys) or len(out) >= OTHER_BGS:
            break
        c = s[keys == k].mean(0)
        if all(np.abs(c - o).max() > OWN_BG for o in [bg] + out):
            out.append(c)
    return out


def distance(rgb, c):
    return np.sqrt(((rgb.astype(np.float32) - np.asarray(c, np.float32)) ** 2).sum(-1))


def ridge(d, axis, r=2):
    """How much a pixel stands out from both neighbors r pixels away across a thin line (axis 1: a vertical line)."""
    a = np.roll(d, r, axis)
    b = np.roll(d, -r, axis)
    return d - np.maximum(a, b)


def runs(mask):
    """(start, end) of each run of True in a 1-D array (end not included)."""
    m = np.concatenate(([0], mask.astype(np.int8), [0]))
    e = np.flatnonzero(np.diff(m))
    return list(zip(e[::2], e[1::2]))


def peaks(p, thr, half=2):
    """Local maxima of a profile over thr, as positions between pixels (the centroid of the part over the base)."""
    out = []
    n = len(p)
    for i in range(1, n - 1):
        if p[i] >= thr and p[i] >= p[i - 1] and p[i] > p[i + 1]:
            a, b = max(0, i - half), min(n, i + half + 1)
            w = np.clip(p[a:b], 0, None)
            out.append((float((w * np.arange(a, b)).sum() / w.sum()), float(p[i])))
    return out


def strong_peaks(p, floor):
    """The peaks of a profile that are grid lines: over the noise, and at least a quarter of the 8th highest."""
    noise = float(np.median(np.abs(p))) * 1.4826
    px = peaks(p, max(floor, 4 * noise))
    hs = sorted((q[1] for q in px), reverse=True)
    if len(hs) >= 8:
        px = [q for q in px if q[1] >= 0.25 * hs[7]]
    return px, noise


def tick_fit(xs, min_span, ends=ALL_ENDS, least=15, extra=None):
    """The frequency ticks of a CrinGraph graph among line positions xs: x = a + b * log10(f / 20). ends: the ticks
    (their places in TICKS) that the first and the last line of the grid may be. extra: the most lines between the
    ends that are no tick (None: any number, each takes half a tick from the score). Returns {"a", "b", "hits",
    "extra", "err", "resid"} or None (fewer than least ticks, or under 2 of them when the fit is made finer)."""
    xs = np.asarray(sorted(xs), float)
    best = None
    for m, n in ends:
        part = (LOGT[n] - LOGT[m]) / 3
        for i in range(len(xs)):
            for j in range(len(xs) - 1, i, -1):
                span = (xs[j] - xs[i]) / part  # (from 20 Hz to 20 kHz)
                if span < min_span:
                    break
                tol = max(1.5, span * 0.004)
                pred = xs[i] + span / 3 * (LOGT - LOGT[m])
                dist = np.abs(pred[:, None] - xs[None, :]).min(1)
                hits = int((dist <= tol).sum())
                inside = int(((xs > xs[i] + tol) & (xs < xs[j] - tol)).sum())
                gone = inside - (hits - 2)  # lines between the ends that are no tick
                if extra is not None and gone > extra:
                    continue
                score = hits - 0.5 * max(0, gone)
                if best is None or score > best["score"]:
                    best = {"score": score, "hits": hits, "extra": gone, "a": pred[0], "b": span / 3}
    if not best or best["hits"] < least:
        return None
    a, b = best["a"], best["b"]
    for _ in range(2):
        pred = a + b * LOGT
        k = np.abs(pred[:, None] - xs[None, :]).argmin(1)
        ok = np.abs(pred - xs[k]) <= max(1.5, b * 0.012)
        if ok.sum() < 2:
            return None
        A = np.stack([np.ones(ok.sum()), LOGT[ok]], 1)
        (a, b), *_ = np.linalg.lstsq(A, xs[k][ok], rcond=None)
    resid = np.abs(a + b * LOGT[ok] - xs[k][ok])
    return {"a": float(a), "b": float(b), "hits": int(ok.sum()), "extra": best["extra"], "err": float(resid.max()),
            "resid": [float(v) for v in resid]}


def few_lines(fit, xs):
    """A grid with a line at some of the ticks only (under 22): FEW_TICKS or more of the line positions xs are at
    ticks of the fit, and no other line is between the first and the last of those. (The website draws 11 to 16 of
    the 25 lines in a graph about 700 px wide, and one website draws 12 at every size.)"""
    xs = np.asarray(sorted(xs), float)
    if fit["hits"] >= 22 or not len(xs):
        return False
    tol = max(1.5, 3 * fit["b"] * 0.004)
    off = np.abs(xs[:, None] - (fit["a"] + fit["b"] * LOGT)[None, :])
    at = off.min(1) <= tol
    if len(set(off.argmin(1)[at])) < FEW_TICKS:
        return False
    lo, hi = xs[at][0], xs[at][-1]
    return not (~at & (xs > lo) & (xs < hi)).any()


def heavy_fit(fit, px):
    """fit with a and b from its lines once more, each line weighted by its height (px: [(position, height)]). (In
    a JPEG of a real page the grid's light lines were found 1.5 to 3 px from their places and its heavy lines within
    0.5 px; with all lines alike the grid's 20 kHz was 2.7 px off, and a steep dip was read 1.7 dB off: 1600 px
    wide, JPEG 60.) Only when a line is over HEAVY_ERR pixels from its place: with every fit, 3 of 492 target lines
    of the look-alikes were not found. "err" and "resid" stay those of the lines alike; under HEAVY_LINES lines
    or 2 decades: fit."""
    if HEAVY_LINES <= 0 or len(px) < 2 or fit["err"] <= HEAVY_ERR:
        return fit
    xs, hs = np.array([q[0] for q in px]), np.array([q[1] for q in px])
    pred = fit["a"] + fit["b"] * LOGT
    k = np.abs(pred[:, None] - xs[None, :]).argmin(1)
    ok = np.abs(pred - xs[k]) <= max(1.5, fit["b"] * 0.012)
    if ok.sum() < HEAVY_LINES or np.ptp(LOGT[ok]) < 2:
        return fit
    b, a = np.polyfit(LOGT[ok], xs[k][ok], 1, w=hs[k][ok] / hs[k][ok].max())
    return dict(fit, a=float(a), b=float(b))


def narrow_err(fit, p, thr):
    """fit with "err" and "resid" from each line's three columns when a line is off by more than auto_read's
    limit and they are smaller so (peaks measures five columns: in a JPEG of a dark page a light line beside a
    noise peak was found 2.9 px from its place, by its three columns 0.4 px; 1400 px wide, JPEG 60). The lines
    are those within the fit's reach of a tick; with fewer of them than the fit has: fit."""
    if not NARROW or fit["err"] <= max(1.0, 0.002 * 3 * fit["b"]):
        return fit
    xs = np.array([q[0] for q in peaks(p, thr, 1)])
    if not len(xs):
        return fit
    pred = fit["a"] + fit["b"] * LOGT
    d = np.abs(pred[:, None] - xs[None, :]).min(1)
    d = d[d <= max(1.5, 3 * fit["b"] * 0.004)]
    if len(d) < fit["hits"] or d.max() >= fit["err"]:
        return fit
    return dict(fit, err=float(d.max()), resid=[float(v) for v in d])


def weak_ticks(p, px, noise, fit, min_span, ends=ALL_ENDS):
    """tick_fit once more with the weak peaks of the profile p at the fit's ticks: a peak over the noise and
    WEAK_TICK of the 8th highest of the strong peaks px, 1 pixel or 0.2 % of the grid's width or nearer to a tick
    that has no strong peak. (strong_peaks takes a quarter of the 8th highest, one of the 10 heavy lines of the
    website's grid: in a small JPEG its light lines were 18 to 25 % as high as those, 16 to 21 of the 25 lines were
    found, and the read failed at the grid, 500 to 700 px, JPEG 30 and 50.) Returns the new fit when it has more
    ticks and its error is within that distance, else fit."""
    hs = sorted((q[1] for q in px), reverse=True)
    if fit["hits"] >= len(LOGT) or len(hs) < 8:
        return fit
    tol = max(1.0, 0.002 * 3 * fit["b"])
    ticks, have = fit["a"] + fit["b"] * LOGT, np.array([q[0] for q in px])
    more = [x for x, _h in peaks(p, max(1.0, 4 * noise, WEAK_TICK * hs[7]))
            if np.abs(ticks - x).min() <= tol and np.abs(have - x).min() > tol]
    new = tick_fit(list(have) + more, min_span, ends) if more else None
    return new if new and new["hits"] > fit["hits"] and new["err"] <= max(tol, fit["err"]) else fit


def uniform_rows(py):
    """The dB grid lines among row peaks: the strong ones at one constant distance. Returns [(row, height)] with the
    rows from a straight-line fit (fitted again with the peaks near the median distance from the first fit only), or
    [] when there is no such set. Peaks under 3 rows from the first of them are one line (a line of 3 rows in a JPEG gave 2 or 3 peaks
    of nearly one height, the median distance was 1 row and no dB grid line was found: 2400 px, JPEG 50)."""
    one = []
    for q in sorted(py):
        if one and q[0] - one[-1][0][0] < 3:
            one[-1].append(q)
        else:
            one.append([q])
    py = [(sum(q[0] * q[1] for q in g) / sum(q[1] for q in g), max(q[1] for q in g)) for g in one]
    hs = sorted((q[1] for q in py), reverse=True)
    if len(hs) < 3:
        return []
    st = sorted(q for q in py if q[1] >= 0.4 * hs[2])
    # (a weak line between two grid lines that is just strong enough: a JPEG 60 of a real page made one of the light
    # lines between its dB lines 4.2 high where 3.8 passed, its place put two peaks at one step, and no dB grid line
    # was found. So with no set: once more without the weakest peak, WEAK_ROWS times at most)
    for _ in range(WEAK_ROWS + 1):
        out = _one_distance(st)
        if out or len(st) <= 3:
            return out
        st.remove(min(st, key=lambda q: q[1]))
    return []


def _one_distance(st):
    """uniform_rows for the peaks st, sorted by row."""
    gap = float(np.median(np.diff([q[0] for q in st])))
    if gap < 4:
        return []
    for _ in range(2):
        idx = np.array([round((q[0] - st[0][0]) / gap) for q in st], float)
        if len(set(idx)) < 2:
            return []
        k, p0 = np.polyfit(idx, [q[0] for q in st], 1)
        gap = float(k)
    if gap < 4:
        return []
    # a level line between two grid lines (a level target, or a level part of it) is a row peak too, and it moved
    # all the rows (two peaks 31 pixels off moved 9 rows by 5.7 pixels): fit again with only the peaks near the
    # median distance from the first fit
    pos = np.array([q[0] for q in st], float)
    res = pos - (p0 + gap * idx)
    inl = np.abs(res - float(np.median(res))) <= max(1.0, 0.05 * gap)
    if not inl.all() and inl.sum() >= 3 and len(set(idx[inl])) >= 2:
        k, p0 = np.polyfit(idx[inl], pos[inl], 1)
        gap = float(k)
        if gap < 4:
            return []
    keep = [(q, i) for q, i in zip(st, idx) if abs(p0 + gap * i - q[0]) <= max(1.0, 0.1 * gap)]
    if len(keep) < 3:
        return []
    return [(float(p0 + gap * i), q[1]) for q, i in keep]


# ---------------------------------------------------------------- the graph in the picture
def find_plot(rgb):
    """plot_with, and when that finds no grid, plot_with for each of the picture's next most common colors as the
    background (a small graph in a page of the website: the page was 249 and the graph 255, background() gave
    their mix, 248.8, the grid's light lines, 240 to 252, were as near to it as the graph's white, and no grid was
    found: a real page 1100 px wide, the graph 716 px, 2026-12-16)."""
    plot = plot_with(rgb)
    if plot["ok"] or getattr(rgb, "ndim", 0) != 3 or rgb.shape[2] < 3 or min(rgb.shape[:2]) < 40:
        return plot
    for c in other_backgrounds(rgb[..., :3], background(rgb[..., :3])):
        again = plot_with(rgb, c)
        if again["ok"]:
            return again
    return plot


def plot_with(rgb, bg=None):
    """The grid of a CrinGraph graph in a picture (the whole page, or the graph only). Returns {"ok": True, "x0",
    "x1" (the columns of 20 Hz and 20 kHz), "y0", "y1" (the rows where the frequency grid lines start and end),
    "fit" {"a", "b", "hits", "err", ...}, "vx" (the column peaks), "hy" [(row, height)] (the dB grid lines), "bg",
    "noise", "d" (each pixel's distance from the background)}, or {"ok": False, "why": "grid" | "ticks"}. It never
    raises, for a picture of any size. bg: the background's color when it is known (plot_with calls itself with the
    color inside the grid when that is not the picture's most common color)."""
    if getattr(rgb, "ndim", 0) != 3 or rgb.shape[2] < 3:  # (also None, or a list: not an array)
        return {"ok": False, "why": "grid", "n": 0}
    H, W = rgb.shape[:2]
    min_len = max(40, int(H * 0.15))
    if H < min_len or W < 40:
        return {"ok": False, "why": "grid", "n": 0}
    rgb = rgb[..., :3]
    own = bg is not None
    bg = bg if own else background(rgb)
    d = distance(rgb, bg)
    rv = ridge(d, 1)
    smooth = 21
    m = ndimage.uniform_filter1d(rv, smooth, axis=0, mode="nearest")
    noise = float(np.median(np.abs(m - np.median(m)))) * 1.4826
    on = m > max(1.2, 4 * noise)
    cols = [x for x in range(2, W - 2)
            if on[:, x].sum() >= min_len and max(b - a for a, b in runs(on[:, x])) >= min_len]
    if len(cols) < 8:
        return {"ok": False, "why": "grid", "n": len(cols)}
    count = on[:, cols].sum(1)
    rows = runs(count >= max(6, 0.5 * count.max()))
    if not rows:
        return {"ok": False, "why": "grid", "n": len(cols)}
    ya, yb = max(rows, key=lambda r: r[1] - r[0])
    if yb - ya < min_len:
        return {"ok": False, "why": "grid", "n": len(cols)}
    G = [x for x in cols if on[ya:yb, x].mean() >= 0.6]
    if len(G) < 8:
        return {"ok": False, "why": "grid", "n": len(G)}
    # the frequency grid lines, from the median of each column over the rows where the grid surely is
    mg = max(2, (yb - ya) // 20)
    prof = np.median(d[ya + mg:yb - mg], axis=0)
    p = prof - ndimage.median_filter(prof, 31, mode="nearest")
    px, noise = strong_peaks(p, 1.0)
    if len(px) > MAX_PEAKS:
        px = sorted(sorted(px, key=lambda q: -q[1])[:MAX_PEAKS])
    fit = tick_fit([q[0] for q in px], W * 0.3)
    hs = sorted((q[1] for q in px), reverse=True)
    if not fit and len(hs) >= 8:
        # (fewer than 15 ticks among the strong peaks: with the weak peaks too, as weak_ticks takes them. 13 or 14
        # of the grid's lines were strong peaks and the read failed at the grid, 500 px in a page, JPEG 30)
        weak = peaks(p, max(1.0, 4 * noise, WEAK_TICK * hs[7]))
        if len(weak) <= MAX_PEAKS:
            fit = tick_fit([q[0] for q in weak], W * 0.3)
    ends = ALL_ENDS
    if not fit:
        # (a page of the website: its own lines beside the graph were 6 to 60 times as high as the grid's light
        # lines, 2 to 13 against 70 to 137, so those were no strong and no weak peak; and two of six websites draw
        # no line at 20 Hz and at 20 kHz. Real pages 1100 to 1920 px wide, 2026-12-16)
        faint = peaks(p, max(1.0, 4 * noise))
        if len(faint) <= MAX_PEAKS:
            ends = FAINT_ENDS
            fit = tick_fit([q[0] for q in faint], W * 0.3, ends)
            if not fit:  # (few_lines)
                fit = tick_fit([q[0] for q in faint], W * 0.3, ends, FEW_TICKS, 0)
            px = faint if fit else px
            if fit and not 0 <= fit["a"] <= fit["a"] + 3 * fit["b"] <= W - 1:
                fit = None  # (its 20 Hz or 20 kHz is not in the picture: a screen copy cut into the grid)
    if not fit:
        return {"ok": False, "why": "ticks", "n": len(px), "y0": ya, "y1": yb}
    fit = weak_ticks(p, px, noise, fit, W * 0.3, ends)
    faint = peaks(p, max(1.0, 4 * noise))
    fit["few"] = len(faint) <= MAX_PEAKS and few_lines(fit, [q[0] for q in faint])
    fit = narrow_err(heavy_fit(fit, faint), p, max(1.0, 4 * noise))
    # the lines' ends: row by row, the share of the tick columns with a line where the line is there (a break of a few rows
    # allowed: a dB grid line or large text across the lines hides them)
    tc = np.clip(np.round(fit["a"] + fit["b"] * LOGT).astype(int), 2, W - 3)
    r = np.maximum(rv[:, tc], np.maximum(rv[:, tc - 1], rv[:, tc + 1]))
    med = np.median(r[ya:yb], axis=0)
    use = med > max(1.0, 2 * noise)
    if use.sum() < 6:
        use = med >= np.sort(med)[-6]
    # (not much stronger than the line either: the labels below the lines are darker than the lines, and the zeros
    # of the labels have a line through them, at the tick's column)
    over = ((r[:, use] > 0.35 * med[use]) & (r[:, use] < 2.5 * med[use] + 3)).mean(1) >= 0.5
    brk = max(2, int(math.ceil(0.012 * fit["b"])))  # (under the space between the lines' ends and the labels)
    y0 = min(ya + smooth, H - 1)
    while y0 > 0 and over[max(0, y0 - brk):y0].any():
        y0 -= 1
    y1 = max(yb - smooth, 0)
    while y1 < H - 1 and over[y1 + 1:y1 + 1 + brk].any():
        y1 += 1
    if y1 - y0 < 8:
        return {"ok": False, "why": "grid", "n": len(cols)}
    x0, x1 = fit["a"], fit["a"] + 3 * fit["b"]
    # the dB grid lines: rows between the lines' ends, from the median of each row between 20 Hz and 20 kHz
    xa, xb = max(0, int(round(x0)) + 3), min(W, int(round(x1)) - 3)
    if xb - xa < 8:
        return {"ok": False, "why": "ticks", "n": len(px), "y0": ya, "y1": yb}
    rp = np.median(d[y0:y1 + 1, xa:xb], axis=1)
    r = rp - ndimage.median_filter(rp, 31, mode="nearest")
    py, _ = strong_peaks(r, 1.0)
    py = uniform_rows([(q[0] + y0, q[1]) for q in py])
    plot = {"ok": True, "bg": bg, "d": d, "x0": x0, "x1": x1, "y0": y0, "y1": y1, "fit": fit, "vx": px, "hy": py,
            "noise": noise}
    if not own:
        # (a page of the website: the page was 250 and the graph 255, the most common color was their mix, 249.6,
        # and the dB grid lines, 245 to 247 at their middle, were nearer to it than the graph's white: no dB grid
        # line was found, and the light frequency lines were 2 to 5 high. Real pages 1100 to 1400 px, 2026-12-16)
        inner = background(rgb[y0:y1 + 1, xa:xb])
        if np.abs(inner - bg).max() > OWN_BG:
            again = plot_with(rgb, inner)
            full = lambda f: f["hits"] >= 22 or f["few"]  # noqa: E731  (auto_read's axes_grid)
            if again["ok"] and len(again["hy"]) >= len(py) and (full(again["fit"]) or not full(fit)) and \
                    (again["fit"]["hits"] >= fit["hits"] or not full(fit)):
                return again
            # (a JPEG of a dark page, 1100 px: from the graph's own color its light dB lines were lost in the noise
            # and its frequency lines were found, 22; from the page's color the dB lines, and 17 frequency lines)
            # (fewer rows from the graph's color, not only none: uniform_rows' WEAK_ROWS finds a few in that noise)
            if ROWS_KEPT and again["ok"] and full(again["fit"]) and not full(fit) and len(again["hy"]) < len(py) \
                    and len(py) >= 3 and abs(again["y0"] - y0) + abs(again["y1"] - y1) <= 0.05 * (y1 - y0):
                return dict(again, hy=py)
    return plot


# ---------------------------------------------------------------- the labels
def hz_loose(s):
    """hz_num, and when that fails the same with the letters that the text reader gives for the website's digits put
    back as digits ("Ht" or "H2" at the end: "Hz"). Returns (value, strict)."""
    v = hz_num(s)
    if v:
        return v, True
    m = re.fullmatch(r"(.+?)([kK]?)((?:H[zZt2])?)", s)
    if not m or not m.group(1):
        return None, False
    v = hz_num(m.group(1).translate(LOOSE) + m.group(2))
    return (v, False) if v else (None, False)


def db_loose(s):
    v = db_num(s)
    if v is not None:
        return v
    return db_num(s.translate(LOOSE))


def read_strip(rgb, ocr_words, x0, y0, x1, y1, k, gray, copies=1):
    """The words in a part of the picture, in picture coordinates: the part enlarged k times (cubic), as dark text on
    white when gray, with 24 px of edge, given to ocr_words. copies > 1: that many copies of the part side by side,
    with the background's color between them and around them (the text reader often reads no word of two digits
    alone, but reads a line of them); the words of each copy come back at the part's own place, a word across two
    copies is left out. (The tests replace this function.)"""
    H, W = rgb.shape[:2]
    x0, y0, x1, y1 = max(0, int(x0)), max(0, int(y0)), min(W, int(math.ceil(x1))), min(H, int(math.ceil(y1)))
    if x1 - x0 < 8 or y1 - y0 < 4:
        return []
    a = rgb[y0:y1, x0:x1].astype(np.float32)
    k = max(1.0, min(k, 6000 / max(x1 - x0, y1 - y0) / max(1, copies)))
    bgc = np.median(a.reshape(-1, 3), axis=0)
    # one 2-D zoom for each channel (a 3-D zoom with the factor 1 on the colors was 7 times slower)
    if gray == SHARP:
        # (the enlarged part with its edges made stronger: the dB labels of a real page at 75 % size, 6 px high,
        # were read so and in no other way)
        big = np.stack([ndimage.zoom(a[..., c], k, order=3) for c in range(3)], axis=2)
        soft = np.stack([ndimage.gaussian_filter(big[..., c], 3) for c in range(3)], axis=2)
        big = np.clip(big + 1.5 * (big - soft), 0, 255).astype(np.uint8)
        fill = np.clip(np.round(bgc), 0, 255).astype(np.uint8)
    elif gray:
        dd = np.sqrt(((a - bgc) ** 2).sum(2))
        dd = np.clip(dd / max(40.0, float(np.percentile(dd, 99.5))), 0, 1)
        one = np.clip(ndimage.zoom(255 * (1 - dd), k, order=3), 0, 255).astype(np.uint8)
        big = np.repeat(one[..., None], 3, axis=2)
        fill = np.full(3, 255, np.uint8)
    else:
        big = np.stack([np.clip(ndimage.zoom(a[..., c], k, order=3), 0, 255).astype(np.uint8) for c in range(3)],
                       axis=2)
        fill = np.clip(np.round(bgc), 0, 255).astype(np.uint8)
    pad = 24
    if copies <= 1:
        big = np.pad(big, ((pad, pad), (pad, pad), (0, 0)), mode="edge")
        return [dict(w, x0=x0 + (w["x0"] - pad) / k, x1=x0 + (w["x1"] - pad) / k,
                     y0=y0 + (w["y0"] - pad) / k, y1=y0 + (w["y1"] - pad) / k) for w in ocr_words(big)]
    h, cw = big.shape[:2]
    step = cw + max(8, h // 2)  # (from one copy to the next, in the enlarged picture)
    out = np.empty((h + 2 * pad, step * (copies - 1) + cw + 2 * pad, 3), np.uint8)
    out[:] = fill
    for i in range(copies):
        out[pad:pad + h, pad + i * step:pad + i * step + cw] = big
    words = []
    for w in ocr_words(out):
        i = int(((w["x0"] + w["x1"]) / 2 - pad) // step)
        dx = pad + i * step
        if not 0 <= i < copies or w["x0"] < dx - 2 or w["x1"] > dx + cw + 2:
            continue  # (outside the copies, or across two of them)
        words.append(dict(w, x0=x0 + (w["x0"] - dx) / k, x1=x0 + (w["x1"] - dx) / k,
                          y0=y0 + (w["y0"] - pad) / k, y1=y0 + (w["y1"] - pad) / k, copy=i))
    return words


def join_copies(ws):
    """join_words for each copy of a part by itself (read_strip's "copy": the copies are at one place)."""
    out = []
    for i in sorted({w.get("copy", 0) for w in ws}):
        out += join_words([w for w in ws if w.get("copy", 0) == i])
    return out


def votes(seen, a, b):
    """The frequency labels against the ticks: each label near a tick votes for the power of ten that its value gives
    against that tick. Returns {"shift", "agree" (the ticks of the winner), "against", "words", "other"}."""
    agree, other = {}, []
    tol_px = max(3.0, 0.012 * 3 * b)
    for s in seen.values():
        # the tick nearest the label's center ("20Hz" and "20kHz" sit inside the grid's ends: their own tolerance)
        lf = (s["x"] - a) / b
        i = int(np.abs(LOGT - lf).argmin())
        off = abs(lf - LOGT[i]) * b
        lim = tol_px * (4 if i in (0, len(TICKS) - 1) else 1)
        ratio = math.log10(s["v"] / TICKS[i])
        if off <= lim and abs(ratio - round(ratio)) < 0.02:
            agree.setdefault(round(ratio), []).append(dict(s, tick=TICKS[i]))
        else:
            other.append(s)
    if not agree:
        return {"shift": None, "agree": [], "against": 0, "words": [], "other": other}
    # (the "k" of a label not read: "1k" to "20k" were read as "1" to "20" and voted for a thousandth, 10 ticks
    # against the 9 under 1 kHz, a real dark page as JPEG 60; so also at 75 % size. They are labels of the vote
    # three powers higher when that has K_LOST ticks or more and they are all at 1 kHz or higher)
    for k in sorted(agree, reverse=True):
        low = agree.get(k - 3)
        if K_LOST and low and k in agree and len({q["tick"] for q in agree[k]}) >= K_LOST and \
                all(q["tick"] >= 1000 for q in low):
            agree[k] += agree.pop(k - 3)
    n = max(agree, key=lambda k: len({q["tick"] for q in agree[k]}))
    return {"shift": n, "agree": sorted({q["tick"] for q in agree[n]}), "other": other,
            "against": sum(len({q["tick"] for q in v}) for k, v in agree.items() if k != n), "words": agree[n]}


def read_hz(rgb, ocr_words, plot):
    """The frequency labels under the grid, compared with the ticks (see votes)."""
    a, b = plot["fit"]["a"], plot["fit"]["b"]
    h = max(16, 0.07 * 3 * b)
    seen = {}
    good = votes(seen, a, b)
    tries = 0
    # (the second time from LABELS_UP of the grid's width higher: light gray labels 4 rows under light lines were
    # taken for the lines' ends, the part began in the middle of the labels and no label was read, a real page)
    for up in (0, LABELS_UP * 3 * b):
        for k, gray in TREATMENTS:
            tries += 1
            k = k * 600.0 / max(SMALL_GRID, 3 * b)  # (a large picture needs less enlargement)
            for w in join_words(read_strip(rgb, ocr_words, a - 0.12 * b, plot["y1"] + 1 - up, a + 3.12 * b,
                                           plot["y1"] + h - up, max(1.0, k), gray)):
                v, strict = hz_loose(w["text"])
                if not v:
                    continue
                xc = (w["x0"] + w["x1"]) / 2
                seen.setdefault((round(xc / 4), v), {"v": v, "x": xc, "n": 0, "w": w, "strict": strict})["n"] += 1
            good = votes(seen, a, b)
            good["tries"] = tries
            if len(good["agree"]) >= 4:
                return good
        if good["shift"] is not None:
            break
    return good


def labels_ok(agree, against):
    return agree >= MIN_LABELS and against <= agree / 3


def row_votes(cands):
    """The vote of each dB grid row: the values read there the most times (a strict reading before a loose one with
    the same count). {row: [readings]}; two or more readings when the vote is equal."""
    rows = {}
    for q in cands:
        rows.setdefault(round(q["p"]), []).append(q)
    out = {}
    for r, qs in rows.items():
        top = max(q["n"] for q in qs)
        win = [q for q in qs if q["n"] == top]
        if len(win) > 1 and any(q["strict"] for q in win):
            win = [q for q in win if q["strict"]]
        out[r] = win
    return out


def db_fit(cands, gap):
    """dB = v0 + step * (rows from a label): the step (DB_STEPS: always falling downwards, a label read wrongly must
    not make a rising axis) and start that the most grid rows agree with. Each row has one vote (row_votes): it
    agrees when all of its vote agrees, it is against when its vote has a strict reading that does not agree (a
    reading that only the loose letters make a number is never against: the reader gave "oos" for "65"; rows
    against with one and the same value count once: an axis has each value at one row, and the reader gave "64" at
    two rows under four right labels, a real page at 75 % size). Returns
    {"pairs" (one reading for each row that agrees), "against", "rows", "step", "k", "v0", "wrong"}; with fewer than
    2 rows that agree, "pairs" is [] and "single" is the reading of the one row that was read (None for 0 rows or
    for rows that do not agree with each other)."""
    rows = row_votes(cands)
    best = None
    for win in rows.values():
        for c in win:
            for step in DB_STEPS:
                f = lambda p, c=c, step=step: c["v"] + step * (p - c["p"]) / gap
                agree, wrong = [], []
                for qs in rows.values():
                    ok = [q for q in qs if abs(f(q["p"]) - q["v"]) < 0.26 * abs(step)]
                    if len(ok) == len(qs):
                        agree.append(max(ok, key=lambda q: q["n"]))
                    elif any(q["strict"] for q in qs if q not in ok):
                        wrong.append(min(q["v"] for q in qs if q["strict"] and q not in ok))
                against = len(set(wrong)) if SAME_ONCE else len(wrong)
                if best is None or (len(agree), -against) > (len(best["pairs"]), -best["against"]):
                    best = {"pairs": sorted(agree, key=lambda q: q["p"]), "step": step, "against": against}
    if not best or len(best["pairs"]) < 2:
        one = list(rows.values())[0] if len(rows) == 1 else []
        return {"pairs": [], "single": one[0] if len(one) == 1 else None, "against": 0, "rows": len(rows),
                "wrong": cands}
    pr = best["pairs"]
    k, v0 = np.polyfit(np.array([q["p"] for q in pr]), np.array([q["v"] for q in pr]), 1)
    best.update(k=float(k), v0=float(v0), rows=len(rows), wrong=[q for q in cands if q not in pr])
    return best


def drawn_labels(rgb, plot, lines, gap):
    """The dB axis read with no text reader, for labels too small for it (6 px high on a real page at 75 % size: the
    reader gave "EPZ" and "ss"): numbers drawn in DRAWN_FONTS (draw_number) are compared with the part above each
    grid line (the largest normalized correlation at any place in the part), and each possible axis has the mean of
    its labels' scores. The axes: 5 or 10 dB for each grid line, the top line at 10 to 140 dB, a label at each line
    or at each second one, nothing under -40 dB (no axis of 1 or 2 dB for each line: on a blurred picture its
    one-digit numbers fit anywhere and scored highest on 8 of 9 pages; the axes around 0 dB are there so that a
    graph of differences gets its own axis, which axes_db_range refuses). The best axis is taken when DRAWN allows
    it.
    Returns a result like db_fit's with "drawn": (score, lead), or None."""
    if not (DRAWN and draw_number) or len(lines) < 3:
        return None
    x0, x1 = plot["x0"], plot["x1"]
    high = max(5, round(0.011 * (x1 - x0)))  # (about the height of the labels' font)
    up = 3 if high <= 10 else 2 if high <= 16 else 1
    px0, ph, pw = int(x0) + 2, int(1.25 * gap), int(x0 + 0.07 * (x1 - x0)) - int(x0) - 2
    if ph < 6 or pw < 8:
        return None
    d = distance(rgb, plot["bg"])
    tops = [int(r - 0.75 * gap) for r in lines]
    stack = []
    for t in tops:
        a = np.zeros((ph, pw), np.float32)
        got = d[max(0, t):max(0, t + ph), px0:px0 + pw]
        a[max(0, -t):max(0, -t) + got.shape[0], :got.shape[1]] = got
        a = np.clip(a / max(30.0, float(np.percentile(a, 99.5))), 0, 1)
        stack.append(ndimage.zoom(a, up, order=3).clip(0, 1))
    parts = np.array(stack, np.float32)
    R, H, W = parts.shape
    shape = (fft.next_fast_len(H, True), fft.next_fast_len(W, True))
    fp = fft.rfft2(parts, shape)
    i1 = np.pad(parts, ((0, 0), (1, 0), (1, 0))).astype(np.float64).cumsum(1).cumsum(2)
    i2 = np.pad(parts * parts, ((0, 0), (1, 0), (1, 0))).astype(np.float64).cumsum(1).cumsum(2)

    def match(t):
        """The correlation of one drawn number at each place of each part: (rows, places down, places across)."""
        h, w = t.shape
        t0 = t - t.mean()
        num = fft.irfft2(fp * np.conj(fft.rfft2(t0, shape)), shape)[:, :H - h + 1, :W - w + 1]
        box = lambda i: i[:, h:, w:] - i[:, :-h, w:] - i[:, h:, :-w] + i[:, :-h, :-w]
        var = box(i2) - box(i1) ** 2 / t.size
        # (a place with next to no ink has no label: there the division made a high score of rounding errors, and
        # a graph with no dB labels got an axis)
        flat = var < 0.0025 * t.size
        return np.where(flat, 0.0, num / np.sqrt(np.where(flat, 1.0, var) * (t0 ** 2).sum()))

    at = [round((r - lines[0]) / gap) for r in lines]
    if max(abs((r - lines[0]) / gap - k) for r, k in zip(lines, at)) > 0.15 or len(set(at)) < len(at):
        return None  # (a line between two grid lines: the parts of two lines would hold the same label)
    axes = []
    for step in (5, 10):
        for top in range(10, 141, 5):
            vals = [top - step * k for k in at]
            if min(vals) < -40:
                continue
            for every, first in ((1, 0), (2, 0), (2, 1)):
                rows = [i for i in range(R) if at[i] % every == first]
                if len(rows) >= 3:
                    axes.append((top, step, rows, vals))
    values = sorted({v for _, _, rows, vals in axes for v in (vals[i] for i in rows)})
    col = {v: j for j, v in enumerate(values)}
    sizes = [up * n for n in range(max(6, high - 2), high + 9)]
    looks = [(font, px) for font in DRAWN_FONTS for px in sizes]
    score = np.zeros((R, len(values), len(looks)))
    for v in values:
        for n, (font, px) in enumerate(looks):
            t = draw_number(str(v), font, px)
            if t is not None and t.shape[0] <= H and t.shape[1] <= W:
                score[:, col[v], n] = match(np.asarray(t, np.float32)).reshape(R, -1).max(1)
    if not score.any():
        return None
    marks = []
    for top, step, rows, vals in axes:
        each = score[rows, [col[vals[i]] for i in rows]]  # (labels, looks)
        if DRAWN_ONE_LOOK:
            by = each.mean(0)
            marks.append((float(by.max()), top, step, rows, vals, [int(by.argmax())] * len(rows)))
        else:
            marks.append((float(each.max(1).mean()), top, step, rows, vals, [int(n) for n in each.argmax(1)]))
    marks.sort(key=lambda q: -q[0])
    best = marks[0]
    drawn = {(i, best[4][i]): draw_number(str(best[4][i]), *looks[n]) for i, n in zip(best[3], best[5])}
    lead = best[0] - next((q[0] for q in marks if (q[1], q[2]) != (best[1], best[2])), 0.0)
    if best[0] < DRAWN[0] or lead < DRAWN[1]:
        return None
    pairs = []
    for i in best[3]:
        v, t = best[4][i], drawn.get((i, best[4][i]))
        if t is None:
            return None
        m = match(np.asarray(t, np.float32))[i]
        y, x = np.unravel_index(int(m.argmax()), m.shape)
        w = {"text": str(v), "x0": px0 + x / up, "x1": px0 + (x + t.shape[1]) / up,
             "y0": tops[i] + y / up, "y1": tops[i] + (y + t.shape[0]) / up}
        pairs.append({"p": lines[i], "v": float(v), "w": w, "strict": True, "n": 1})
    k, v0 = np.polyfit(np.array([q["p"] for q in pairs]), np.array([q["v"] for q in pairs]), 1)
    return {"pairs": pairs, "step": -best[2], "against": 0, "k": float(k), "v0": float(v0), "rows": len(lines),
            "wrong": [], "drawn": (best[0], lead)}


def read_db(rgb, ocr_words, plot):
    """The dB labels inside the grid at its left edge (each one just above its grid line). First the strip of all
    labels (TREATMENTS); when that does not give labels that pass (labels_ok), each label's part by itself
    (LABEL_TREATMENTS, LABEL_COPIES copies side by side). All readings vote, for each grid row (db_fit). Returns
    db_fit's result with "tries", or None when the grid has fewer than 3 dB grid lines."""
    lines = sorted(q[0] for q in plot["hy"])
    if len(lines) < 3:
        return None
    gap = float(np.median(np.diff(lines)))
    x0, x1 = plot["x0"], plot["x1"]
    xb = x0 + 0.07 * (x1 - x0)
    seen = {}

    def take(ws):
        """One reading of the text reader: each value read at a row counts once."""
        got = {}
        for w in join_copies(ws):
            v = db_loose(w["text"])
            if v is None:
                continue
            yc = (w["y0"] + w["y1"]) / 2
            below = [r for r in lines if -0.2 * gap < r - yc < 0.6 * gap]
            if not below:
                continue
            r = min(below, key=lambda r: abs(r - yc))
            q = got.setdefault((round(r), v), {"p": r, "v": v, "w": w, "strict": False})
            q["strict"] = q["strict"] or db_num(w["text"]) is not None
        for key, q in got.items():
            s = seen.setdefault(key, dict(q, n=0))
            s["n"] += 1
            s["strict"] = s["strict"] or q["strict"]

    def done(best):
        return labels_ok(len(best["pairs"]), best["against"])

    best, tries = None, 0
    for k, gray in TREATMENTS:
        tries += 1
        k = k * 600.0 / max(SMALL_GRID, x1 - x0)
        take(read_strip(rgb, ocr_words, x0 + 1, plot["y0"], xb, plot["y1"], max(1.0, k), gray))
        best = db_fit(list(seen.values()), gap)
        if done(best):
            break
    else:
        # (each label by itself: the reader reads more of the small labels so, measured on the real pictures.
        # Then each label's part with the grid line in its middle: some websites write the label on its line, and
        # of six light gray labels 7 px high only two were read above their lines, a real page 1100 px wide)
        for lo, hi, ways in ((0.7, 0.0, LABEL_TREATMENTS), (0.5, 0.5, LABEL_TREATMENTS), (0.7, 0.0, SHARP_TREATMENTS),
                             (0.5, 0.5, SHARP_TREATMENTS)):
            for k, gray in ways:
                tries += 1
                k = k * 600.0 / max(SMALL_GRID, x1 - x0)
                for r in lines:
                    take(read_strip(rgb, ocr_words, x0 + 1, r - lo * gap, xb, r + hi * gap, max(1.0, k), gray,
                                    LABEL_COPIES))
                best = db_fit(list(seen.values()), gap)
                if done(best):
                    break
            if done(best):
                break
    if not done(best):
        drawn = drawn_labels(rgb, plot, lines, gap)
        # (one number of the reader that differs from the drawn axis: the drawn axis is not taken. Its own labels
        # are no second opinion, so labels_ok's one against for each three would let it win against the reader)
        if drawn and not any(q["strict"] and abs(drawn["v0"] + drawn["k"] * q["p"] - q["v"]) >= 0.26 * abs(drawn["step"])
                             for q in seen.values()):
            best = drawn
    best["tries"] = tries
    return best


# ---------------------------------------------------------------- the curves
def measurement_colour(rgb, plot, pale=None):
    """The color of the measurement: the hue (twelve bins, with the two beside it) with a strong color in the most
    pixels of the grid, when that is on half of its columns or more; with the limit STRONG_COLOUR, then with each
    limit of PALE_COLOUR for the hues away from the background's, then PALE_LAST with PALE_TINT, then pale (a limit
    and a tint, or None), until one finds it.
    Returns {"colour", "share", "hue", "second"}
    (second: the share of the columns of the strongest other hue, far from the first) or None."""
    x0, x1, y0, y1 = int(plot["x0"]) + 2, int(plot["x1"]) - 1, int(plot["y0"]) + 2, int(plot["y1"]) - 1
    if x1 - x0 < 8 or y1 - y0 < 8:
        return None
    p = rgb[y0:y1, x0:x1].astype(np.int32)
    chroma = p.max(-1) - p.min(-1)
    hb = Tracer.hue_bins(p)
    bg_hue = int(Tracer.hue_bins(np.asarray(plot["bg"], np.int32).reshape(1, 1, 3))[0, 0])
    bg = np.asarray(plot["bg"], np.float32)
    tint = np.sqrt((((p - p.mean(-1, keepdims=True)) - (bg - bg.mean())) ** 2).sum(-1))
    for least, others, apart in ([(STRONG_COLOUR, False, 0)] + [(v, True, 0) for v in PALE_COLOUR]
                                 + [(PALE_LAST, True, PALE_TINT)] + ([(pale[0], True, pale[1])] if pale else [])):
        strong = (chroma >= least) & (plot["d"][y0:y1, x0:x1] >= INK) & (tint >= apart)
        # (a hue with the two beside it: two near colors, and a JPEG moves a thin line's hue across a bin's edge)
        near = lambda h, strong=strong: strong & ((hb == h) | (hb == (h + 1) % 12) | (hb == (h - 1) % 12))
        every = [int((strong & (hb == h)).sum()) for h in range(12)]
        own = list(every)
        if others:
            for k in (bg_hue - 1, bg_hue, bg_hue + 1):
                own[k % 12] = -1
        h = int(np.argmax(own))
        m = near(h)
        share = int(m.any(0).sum()) / (x1 - x0)
        if strong.sum() >= 20 and share >= 0.5:
            break
    else:
        return None
    # a second measurement: the strongest hue that shares no bin with the first hue's group, and its own group
    far = lambda k: min((k - h) % 12, (h - k) % 12)
    rest = [k for k in range(12) if far(k) >= 3]
    h2 = max(rest, key=lambda k: every[k])  # (also a hue of the background's: a second measurement can have it)
    m2 = strong & np.isin(hb, [k for k in ((h2 - 1) % 12, h2, (h2 + 1) % 12) if far(k) >= 2])
    second = int(m2.any(0).sum()) / (x1 - x0)
    dd = plot["d"][y0:y1, x0:x1][m]
    px = p[m][dd >= np.percentile(dd, 60)]
    return {"colour": tuple(float(v) for v in np.median(px, axis=0)), "share": share, "hue": h, "second": second}


def _piece_rows(lab, sl, i):
    """{column (in the part): (first row, last row)} of piece i (lab's label i + 1)."""
    s = sl[i]
    m = lab[s] == i + 1
    out = {}
    for j in range(m.shape[1]):
        r = np.flatnonzero(m[:, j])
        if len(r):
            out[s[1].start + j] = (int(r[0]) + s[0].start, int(r[-1]) + s[0].start)
    return out


def _gap_to(rows, ref):
    """The rows between a piece and the reference rows, in the columns of both: a list (0 where they overlap)."""
    return [max(0, ref[x][0] - b, a - ref[x][1]) for x, (a, b) in rows.items() if x in ref]


def _piece_cols(lab, sl, i):
    """{column (in the part): (runs of rows, height less the move of its middle from the column before, height of
    the first run)} of piece i (lab's label i + 1)."""
    m = lab[sl[i]] == i + 1
    out, last = {}, None
    for j in range(m.shape[1]):
        rs = runs(m[:, j])
        if not rs:
            last = None
            continue
        h, c = rs[-1][1] - rs[0][0], (rs[-1][1] + rs[0][0]) / 2
        out[sl[i][1].start + j] = (len(rs), h - (abs(c - last) if last is not None else 0.0), rs[0][1] - rs[0][0])
        last = c
    return out


def _piece_form(cols):
    """The form of a piece from _piece_cols: (the share of its columns that have one run of rows, the 90th percentile
    of the columns' height less their slope, the 10th percentile of the height of the first run). A line has one run
    in almost each column, as high as the line's width and its slope; a word has two or three runs in many columns
    (the strokes of its letters)."""
    if len(cols) < 2:
        return 0.0, math.inf, 1.0
    v = np.array(list(cols.values()), float)
    return float(np.mean(v[:, 0] == 1)), float(np.percentile(v[:, 1], 90)), float(np.percentile(v[:, 2], 10))


def _continued(solid, memory, long, edges=None):
    """The solid rows of each column that continue the band: a run of rows stays when it overlaps the rows of the
    band in the last `memory` columns before it (moved by the band's slope, plus 2 rows and half the slope), and only
    its part within them; at the first column, and after a column with no run that continues, all runs stay. A run
    that does not continue the band but continues itself (in each next column) for `long` columns is a line too (the
    other channel, after a faded end or a break): it stays from its first column (a track continues where the whole
    run touches it in the column before, also when only a part of the run is left out). Done from the left and from the
    right: a row stays when it stays both ways. Text that touches the curve starts a new run in a column beside the
    band, or makes a run longer than the band's rows, for a letter's width only: it goes.
    Each edge of the band that moves steadily (edge_slope: the edge of the whole run of solid rows that holds the kept
    edge, in the last 3 columns) also stays with its own slope: where one channel is steep and the other is not, the
    slope of the edge that moved less cut the steep channel off (a real screen copy: a channel lost on 6
    and 14 columns at 12 to 19 kHz). Text that touches the curve makes an edge jump once, or stay level: not steady.
    A run that comes into the grid at its top or bottom edge (edges: those rows of solid, where the website stops
    drawing a curve; None: the first and last row) and moves away from it is a line too (comes_in): a channel that goes
    out of the grid near 20 Hz or 20 kHz is a short track from that end."""
    H, W = solid.shape
    both = np.ones_like(solid)
    for way, order in ((1, range(W)), (-1, range(W - 1, -1, -1))):
        ok = np.zeros_like(solid)
        last = []  # [(column, first row, last row, top of its run, bottom of its run)] of the columns kept before
        tracks = []  # runs that do not continue the band, each [(column, start, end)] in sequence
        for x in order:
            rs = runs(solid[:, x])
            tracks = [tr for tr in tracks if tr[-1][0] == x - way]
            if not rs:
                continue
            last = [q for q in last if abs(x - q[0]) <= memory]
            if len(last) >= 2:
                # the slope (rows for each column to the right): of the edge that moved less (a line that goes or
                # comes back moves the other edge)
                (xa, aa, ba, _, _), (xb, ab, bb, _, _) = last[-2], last[-1]
                s = min((ab - aa) / (xb - xa), (bb - ba) / (xb - xa), key=abs)
            else:
                s = 0.0
            g = 2 + 0.5 * abs(s)
            if last:
                step = s * way  # (the rows that the middle moves from one column to the next, on this way)
                lo = min(a + s * (x - q) for q, a, *_ in last) + min(0.0, step) - g
                hi = max(b + s * (x - q) for q, _, b, *_ in last) + max(0.0, step) + g
                for k, sign in ((3, -1), (4, 1)):
                    e = edge_slope(last, k, x)
                    if e is not None:
                        lo, hi = (min(lo, e[0] - e[1]), hi) if sign < 0 else (lo, max(hi, e[0] + e[1]))
                keep = [(max(a, int(math.ceil(lo))), min(b - 1, int(math.floor(hi))) + 1) for a, b in rs
                        if b - 1 >= lo and a <= hi]
                keep = [(a, b) for a, b in keep if b > a]
            else:
                keep = []
            if not keep:
                keep = rs
            for a, b in keep:
                ok[a:b, x] = True
            # the runs (or parts) left out: each continues a track of the column before, or starts one
            for a, b in rs:
                part = [(a, b)] if not any(ka < b and a < kb for ka, kb in keep) else \
                    [(p, q) for p, q in ((a, keep[0][0]), (keep[-1][1], b)) if q - p > 0 and a <= p and q <= b]
                for p, q in part:
                    # (a track continues where the whole run touches its rows, not only the part left out: where
                    # edge_slope keeps a part of a run, the part left out of a steep line was beside the track,
                    # and the track of that line ended; a real picture, a JPEG, lost 6 columns at 17.7 to 18.8 kHz)
                    tr = next((tr for tr in tracks if tr[-1] is not None and tr[-1][0] == x - way
                               and tr[-1][1] - 1 <= b and a <= tr[-1][2] + 1 and len(tr) < long), None)
                    if tr is None:
                        tracks.append([(x, p, q)])
                    else:
                        tr.append((x, p, q))
                        if len(tr) >= long or comes_in(tr, edges or (0, H - 1)):
                            for tx, tp, tq in tr:
                                ok[tp:tq, tx] = True
                            keep = keep + [(p, q)]
                            tr.append(None)  # (done: it goes from the tracks)
            keep.sort()
            tracks = [tr for tr in tracks if len(tr) < long and tr[-1] is not None]
            t0, t1 = keep[0][0], keep[-1][1] - 1
            last.append((x, t0, t1, next(a for a, b in rs if a <= t0 < b), next(b - 1 for a, b in rs if a <= t1 < b)))
        both &= ok
    return both


def comes_in(track, edges):
    """For _continued: a track [(column, first row, end row)] of 3 or more columns whose first run touches the top or
    bottom edge row (edges: (top, bottom), 2.5 rows or nearer, or past it) and whose middle moves away from that edge
    by 1 row or more for each column (a line that comes into the grid there; a piece of a grid line in the curve's
    color is level). The track can start one column before that run: the tip of a steep line in a JPEG was 3.4 rows
    from the edge in its first column and at the edge in the next 6 (the line went from the band, no line touched
    the edge, and the result passed all checks 5.7 dB off at 5 points, 2400 px, JPEG 85). (2.5 rows: the edge is a
    dB grid line's fitted row, between pixels; a tip 2.05 rows from it was not seen, 6.3 dB off at 5 points with
    all checks passed, 2400 px, JPEG 70.)"""
    for tr in (track, track[1:]):
        if len(tr) < 3:
            return False
        (_, a, b), (_, p, q) = tr[0], tr[-1]
        move = ((p + q) - (a + b)) / 2 / (len(tr) - 1)
        if (a <= edges[0] + 2.5 and move >= 1) or (b - 1 >= edges[1] - 2.5 and move <= -1):
            return True
    return False


def edge_slope(last, k, x):
    """For _continued: the place of an edge of the band at column x, and its margin, when that edge moves steadily:
    in the last 3 columns (side by side) of last (k 3: the top of the run of solid rows that holds the band's top row;
    k 4: the bottom of the run that holds its bottom row), two moves in the same direction, the second at most 2 times
    the first and 2 rows (a sudden jump is text, or a line that comes back). Returns (row, margin) with the margin 2
    rows and half the slope, or None."""
    if len(last) < 3:
        return None
    (x1, *a), (x2, *b), (x3, *c) = last[-3:]
    if abs(x3 - x1) != 2 or abs(x - x3) != 1:
        return None
    m1, m2 = (b[k - 1] - a[k - 1]) / (x2 - x1), (c[k - 1] - b[k - 1]) / (x3 - x2)
    if m1 * m2 <= 0 or abs(m2) > 2 * abs(m1) + 2:
        return None
    return c[k - 1] + m2 * (x - x3), 2 + 0.5 * abs(m2)


def lost_channel(top, bot, nruns, c1, c2, lw, px_db=None, level=None):
    """The columns where the band lost one of its two channels (a JPEG break at a steep part): lost_channel_run on
    each part of the columns with a curve, the parts cut at the gaps longer than MAX_GAP of the width (a shorter gap
    is closed: a channel lost after a short gap, or after the columns that the text rule left out, is found). Returns
    a bool array (band() leaves these columns out: a gap is better than the middle of one channel).
    level: lost_channel_run's."""
    n = len(nruns)
    fin = np.isfinite(c1) & np.isfinite(top) & np.isfinite(bot)
    out = np.zeros(n, bool)
    idx = np.flatnonzero(fin)
    limit = max(3, int(MAX_GAP * n)) + 1
    cuts = [0] + [int(k) + 1 for k in np.flatnonzero(np.diff(idx) > limit)] + [len(idx)]
    for a, b in zip(cuts, cuts[1:]):
        part = idx[a:b]
        if len(part) >= 4:
            got = lost_channel_run(top[part], bot[part], nruns[part], c1[part], c2[part], lw, px_db, n, part, level)
            out[part[got]] = True
    return out


def lost_channel_run(top, bot, nruns, c1, c2, lw, px_db=None, full=None, cols=None, level=None):
    """lost_channel on one part with no long gap (cols: the columns of the part in the band; full: the band's width):
    the band was two lines apart for 3 columns (1.5 line widths, and LOST_DB with px_db pixels for each dB, else
    LOST_APART of the width, or more: nearer lines give a small error), and in the next column the two lines are not
    there (one line, or two runs of one line nearer than 0.6 times as far apart), with the band's middle not in the
    middle of the two lines (two lines that join at a steep part make one high run with its middle between them) and
    the band only as high as one line; from there until the two lines are there again (in 3 columns, two runs 1.5
    line widths or 0.6 times as far apart: a text or a junk run can start it, with lines that are nearer after it), or
    to the end of the part. Done from the left and from the right. Returns a bool array over the part.
    level, a dict: a line that is lost for more columns than it was there (4 or more), and that was level while the
    other one moved (LEVEL_MOVE), or that was there for 3 columns to under NEAR_PIECE_PX (a channel's piece that
    band() keeps is that wide or wider) and is lost for LONG_LOST times as many, was no channel: its columns go to
    level, {column: 0 or 1 (the first or the last line)}, and nothing is left out for it (band() takes that line out
    of the band)."""
    n = len(nruns)
    cols = np.arange(n) if cols is None else np.asarray(cols)
    fin = np.isfinite(c1) & np.isfinite(top) & np.isfinite(bot)
    two = fin & (nruns >= 2) & (c2 - c1 >= max(1.5 * lw, LOST_DB * px_db if px_db else LOST_APART * (full or n)))
    out = np.zeros(n, bool)
    for way in (1, -1):
        order = list(range(n)) if way == 1 else list(range(n - 1, -1, -1))
        i = 3
        while i < n:
            x = order[i]
            p = [order[i - 3], order[i - 2], order[i - 1]]  # (the 3 columns before, on this way)
            if not (fin[x] and two[p].all()):
                i += 1
                continue
            sep = float(np.median((c2 - c1)[p]))
            one_line = float(np.median((bot - top)[p])) - sep  # (the height of one of the two lines)
            # (two lines again: two runs 0.6 times as far apart, or 1.5 line widths and one line's height: a JPEG
            # splits one steep line into two runs nearer than its height)
            apart = min(0.6 * sep, max(1.5 * lw, one_line))
            back = lambda j, order=order, apart=apart: j < n and fin[order[j]] and nruns[order[j]] >= 2 and \
                c2[order[j]] - c1[order[j]] >= apart  # noqa: E731
            # the middle of the two lines at x: the median of the 3 columns' middles, each moved by the slope, the
            # median of the slopes of the 4 edges (a junk run in one column moves one edge only)
            slope = float(np.median([a_[p[2]] - a_[p[0]] for a_ in (top, bot, c1, c2)])) / (cols[p[2]] - cols[p[0]])
            middle = float(np.median((c1[p] + c2[p]) / 2 + slope * (cols[x] - cols[p])))
            if back(i) or abs((top[x] + bot[x]) / 2 - middle) < 0.3 * sep or bot[x] - top[x] >= one_line + 0.5 * sep:
                i += 1
                continue
            # (the two lines were closing by LOST_CLOSING line widths or more for each column, and at x they are one
            # line's height apart or nearer by that rate: they meet there, no channel is lost. The middle's slope
            # does not say where they meet when one line is level and the other steep: 7 columns of a crossing left
            # out, 600 px, PNG, in 6 look-alikes. Lines that close by 1.2 line widths for each column: a channel
            # lost, 1.25 dB off with all checks passed without this limit, 500 px, JPEG 30)
            closing = ((c2 - c1)[p[0]] - (c2 - c1)[p[2]]) / abs(cols[p[2]] - cols[p[0]])
            if closing >= LOST_CLOSING * lw and \
                    (c2 - c1)[p[2]] - closing * abs(cols[x] - cols[p[2]]) <= max(1.5 * lw, one_line):
                i += 1
                continue
            e = i
            while e < n and fin[order[e]] and not (back(e) and back(e + 1) and back(e + 2)):
                e += 1  # (until 3 columns with both lines: a fading line comes and goes)
            # not a channel: the line that is not there any more was level while the other one moved, and it is
            # lost for more columns than it was there (a dB grid line in the curve's hue or the top of the legend's
            # letters, beside a single curve for 14 and 6 columns: the curve was left out from there to the end of
            # the part, 126 of 600 columns, JPEG 85, and 230 of 1400, PNG)
            k = i - 1
            while k > 0 and two[order[k - 1]] and abs(cols[order[k - 1]] - cols[order[k]]) == 1:
                k -= 1
            long_lost = 3 <= i - k < NEAR_PIECE_PX and e - i >= LONG_LOST * (i - k)
            if level is not None and (4 <= i - k < e - i or long_lost):
                q = [order[j] for j in range(max(k, i - LEVEL_BACK), i)]
                # (rows for each column on this way: the fitted slope, and for the line that may be level also the
                # median of its steps, the nearer to 0 of the two: a JPEG moves a level line's middle up and down by
                # 2 rows, and a letter's first columns are not level)
                fit = [float(np.polyfit(np.arange(len(q)), a_[q], 1)[0]) for a_ in (c1, c2)]
                gone = 0 if abs(top[x] - top[q[-1]]) > abs(bot[x] - bot[q[-1]]) else 1
                flat = min(abs(fit[gone]), abs(float(np.median(np.diff([c1, c2][gone][q])))))
                at = [c1, c2][1 - gone][q[-1]] + fit[1 - gone]  # (where the line that stays is at x)
                if ((flat <= LEVEL_MOVE and abs(fit[1 - gone]) - flat >= LEVEL_MOVE and i - k >= 4) or long_lost) \
                        and top[x] - lw <= at <= bot[x] + lw:
                    # (and the columns before, where that line is nearer to the other one than `two` asks for: the
                    # band's height had a step there, and trace_steps failed)
                    row = float(np.median([c1, c2][gone][q]))
                    while k > 0 and nruns[order[k - 1]] >= 2 and abs(cols[order[k - 1]] - cols[order[k]]) == 1 \
                            and abs([c1, c2][gone][order[k - 1]] - row) <= max(2.0, lw):
                        k -= 1
                    for j in range(k, i):
                        level[int(cols[order[j]])] = gone
                    i += 1
                    continue
            for j in range(i, e):
                out[order[j]] = True
            i = e + 1
    return out


def flat_beside_steep(top, bot, lw, line=None, text_runs=None):
    """The columns where one edge of the band is flat (it moves 1 row or less in 3 columns) and the other moves 2 line
    widths or more for each column (in the 9 columns around them), and the band is TEXT_RUNS lines or more there or
    the edge is flat for TEXT_FLAT columns: the flat edge is a line of text (the legend's
    words are level) that touches the curve at a steep part; the two channels of a measurement are almost parallel,
    so both of their edges move. With 3 columns on each side (where the text's end touches the line). Returns a bool
    array (band() leaves these columns out). (The slope of 9 columns: a JPEG break can make an edge flat for 3
    columns where the curve moves 1.2 line widths for each column.)
    With line (band()'s runs, first, c1, c2): not where the flat edge is a channel at its peak or dip (line_edge).
    text_runs: in place of TEXT_RUNS."""
    n = len(top)
    out = np.zeros(n, bool)
    for x in range(4, n - 4):
        t, b = top[x - 1:x + 2], bot[x - 1:x + 2]
        if not (np.isfinite(t).all() and np.isfinite(b).all()):
            continue
        kt, kb = abs(top[x + 4] - top[x - 4]) / 8, abs(bot[x + 4] - bot[x - 4]) / 8  # (NaN: not compared)
        flat_top, flat_bot = np.ptp(t) <= 1 and kb >= 2 * lw, np.ptp(b) <= 1 and kt >= 2 * lw
        if line is not None and line[0][x - 1:x + 2].max() < (text_runs or TEXT_RUNS):
            h = int(TEXT_FLAT) // 2
            flat_top = flat_top and np.ptp(top[x - h:x + h + 1]) <= 1  # (NaN: not flat)
            flat_bot = flat_bot and np.ptp(bot[x - h:x + h + 1]) <= 1
        if line is not None and ((flat_top and line_edge(x, top, line, lw, True)) or
                                 (flat_bot and line_edge(x, bot, line, lw, False))):
            continue
        if flat_top or flat_bot:
            out[max(0, x - 3):x + 4] = True
    return out


def line_edge(x, edge, line, lw, at_top):
    """For flat_beside_steep: the flat edge at column x is a line of its own (a channel at its peak or dip, apart from
    the steep channel), not text: in the 3 columns around x the band has two or more lines, and the line at that edge
    is 0.75 to 2 line widths high (the strokes of the legend's letters are thinner than the curve's line, a letter's
    stem is higher); from x - K to x + K (K: 4 columns, or a line width if more) the move of that edge from one
    column to the next changes by less than a line width (a peak's edge bends smoothly; at the end of a word the edge
    jumps back to the curve). (A real screen copy:
    a dip of one channel where the other channel fell was cut as text, 14 columns.) line: (runs, first,
    c1, c2) of band()."""
    nruns, first, c1, c2 = line
    k = max(4, int(math.ceil(lw)))
    a, b = x - k, x + k + 1
    if a < 0 or b > len(edge) or not np.isfinite(edge[a:b]).all() or (nruns[x - 1:x + 2] < 2).any():
        return False
    high = (first - edge)[x - 1:x + 2] if at_top else 2 * (edge - c2)[x - 1:x + 2]
    return bool(np.abs(np.diff(edge[a:b], 2)).max() < 1.5 * lw and 0.75 * lw <= high.min() <= 2 * lw)


def faded_ends(top, nruns, c1, c2, lw, px_db=None, bot=None, zone=None):
    """The columns at the faded ends of the band that are one line: where the two channels are apart and one is faded
    more than the other, the band there is one line. Where the band just inside the end zone (3 % of the width) is two
    lines apart (2 line widths; with px_db pixels for each dB, LOST_DB as lost_channel if that is nearer, and at least
    1.5 line widths), from the end to the first column with both lines (their middles at least half as far apart as
    there). With bot (the band's bottom edge), of those columns only the ones from where a line is lost to the end:
    two channels that come together in the end zone are one line too, with no line lost (5 of 525 PNG look-alikes
    failed with a correct curve on 96 % of the width). A line is lost at a column where the two lines of the column
    before are not there (one line, or two runs under 0.6 times as far apart), and the band is lower than in the 3
    columns before by half their distance or more, and 1 row (two lines that come together, or join at a steep part,
    keep the band's height). zone: in place of ENDS_ZONE. Returns a bool array (band() leaves these columns out)."""
    n = len(top)
    fin = np.isfinite(top)
    out = np.zeros(n, bool)
    n_end = max(3, int((zone or ENDS_ZONE) * n))
    for direction in (1, -1):
        idx = np.flatnonzero(fin)[::direction]
        ref = idx[n_end:n_end + 10]
        if len(ref) < 4 or np.median(nruns[ref]) < 2:
            continue
        sep = float(np.median((c2 - c1)[ref]))
        least = min(2 * lw, max(1.5 * lw, LOST_DB * px_db)) if px_db else 2 * lw
        if sep < least:
            continue
        gone = []
        for x in idx[:n_end]:
            if nruns[x] >= 2 and c2[x] - c1[x] >= 0.5 * sep:
                break
            gone.append(int(x))
        if bot is not None and gone:
            apart, high = sep, [float(np.median((bot - top)[ref]))]  # (of the columns before, towards the end)
            lost = None
            for k, x in enumerate([int(q) for q in idx[len(gone):n_end][::-1]] + gone[::-1]):
                h = float(bot[x] - top[x])
                now = float(c2[x] - c1[x]) if nruns[x] >= 2 else 0.0
                if apart > 0 and now < 0.6 * apart and max(high[-3:]) - h >= max(1.0, 0.5 * apart):
                    lost = k
                    break
                apart = now
                high.append(h)
            first = n_end - len(gone)  # (the count of the zone's columns that stay with the old rule)
            gone = [] if lost is None else gone[:len(gone) - max(0, lost - first)]
        out[gone] = True
    return out


def short_parts(top):
    """The columns of each part of the curve of 1 or 2 columns with no curve on its two sides, or at an end of the band
    (top: NaN where there is no curve): not a part that the app can trust (between two cuts; measured at the grid's
    edge: one column between two gaps of 10 made a gap of 21 two gaps of 10, and the curve 0.5 dB off there). Returns
    a bool array."""
    out = np.zeros(len(top), bool)
    for a, b in runs(np.isfinite(top)):
        if b - a <= 2:
            out[a:b] = True
    return out


def steep_exit(solid, top, bot, edges, y0, lw):
    """The columns where a line of the band goes out of the grid steeply: from each column where the band touches the
    top or bottom edge (edges: (top, bottom) boundary rows of solid, the band's pixels; 1.5 rows or nearer), that
    line's run of rows (the first or the last run), and in the columns beside it, on both sides, the run nearest that
    edge that touches it, while the run is more than 4 line widths high; and that column at the edge, when a column
    beside it is so (a line that goes out of the grid slowly stays). Not where the line is near the edge (3 line
    widths) in the columns on both sides of the columns that touch it, and goes on for 2 line widths there: a peak or
    a dip that touches the edge and
    comes back (a dip 0.5 dB under the bottom dB grid line lost 41 columns, 1000 px). (A steep line's rows in a column
    reach far past its middle, and the edge cuts them: a real picture of the website, a channel that fell out of the
    grid at 18.7 kHz, and the look-alike: 1.5 dB off at 18.2 kHz with ok=True.) top, bot: the band's edges in the
    picture's rows (from y0). Returns a bool array."""
    n = solid.shape[1]
    out = np.zeros(n, bool)
    high = 4 * lw

    def col_runs(j):
        """The runs of column j, with the breaks of 1.5 line widths or less closed (a JPEG breaks a steep line; two
        level lines that close are 3.5 line widths high: not more than 4)."""
        out_ = []
        for a, b in runs(solid[:, j]):
            if out_ and a - out_[-1][1] <= 1.5 * lw:
                out_[-1] = (out_[-1][0], b)
            else:
                out_.append((a, b))
        return out_
    for at_top in (True, False):
        hit = (top - y0 <= edges[0] + 1.5) if at_top else (bot - y0 >= edges[1] - 1.5)

        def at_edge(j, at_top=at_top):
            """Column j has a run of rows 3 line widths or nearer to the edge (the line is there)."""
            rs = runs(solid[:, j]) if 0 <= j < n else []
            return bool(rs) and (rs[0][0] <= edges[0] + 3 * lw if at_top else rs[-1][1] - 1 >= edges[1] - 3 * lw)
        far = max(3, int(math.ceil(2 * lw)))

        def goes_on(j, way, at_top=at_top, far=far):
            """The run nearest the edge at column j continues for `far` columns on that way (each run touches the
            rows of the one before): the line itself, not the tip of a line that went out."""
            rs = col_runs(j) if 0 <= j < n else []
            for _ in range(far - 1):
                if not rs:
                    return False
                a_, b_ = rs[0] if at_top else rs[-1]
                j += way
                rs = [r for r in (col_runs(j) if 0 <= j < n else []) if r[0] <= b_ and a_ <= r[1]]
            return bool(rs)
        for a, b in runs(hit):
            # (the line is at the edge on both sides: its peak or dip touches it and comes back. And it goes on there
            # for 2 line widths: beside a steep line that goes out, the tip of the line's own width is at the edge on
            # both sides, and no exit was found: 5.3 dB off at 3 points with all checks passed, 2400 px, JPEG 50)
            if at_edge(a - 1) and at_edge(b) and goes_on(a - 1, -1) and goes_on(b, 1):
                hit[a:b] = False
        for x in np.flatnonzero(hit):
            rs = col_runs(x)
            if not rs:
                continue
            run = rs[0] if at_top else rs[-1]
            for way in (1, -1):
                a, b, j = run[0], run[1], x + way
                while 0 <= j < n:
                    # (the run nearest that edge that touches it: the same line, not the other channel)
                    nxt = [r for r in col_runs(j) if r[0] <= b and a <= r[1]]
                    if not nxt:
                        break
                    a, b = nxt[0] if at_top else nxt[-1]
                    if b - a <= high:
                        break
                    out[j] = out[x] = True  # (and the column at the edge: the edge cut the line there)
                    j += way
    return out


def grid_edges(plot, y0, y1, solid=None):
    """The rows (from row y0 of the picture; y1: the row after the band's last one) where a curve goes out of the
    grid at the top and at the bottom: the top and bottom dB grid lines (plot["hy"]) where the website does not draw
    a curve past them (solid: the band's pixels; no pixel more than 2 rows past that line), else the band's first and
    last row (also with fewer than 2 dB grid lines). Returns (top, bottom)."""
    rows = sorted(q[0] for q in plot.get("hy") or [])
    top, bot = 0.0, float(y1 - y0 - 1)
    if len(rows) >= 2:
        rt, rb = rows[0] - y0, rows[-1] - y0
        have = np.flatnonzero(solid.any(1)) if solid is not None else np.array([], int)
        if rt > top and not (len(have) and have[0] < rt - 2):
            top = rt
        if rb < bot and not (len(have) and have[-1] > rb + 2):
            bot = rb
    return top, bot


def band(rgb, plot, bg, colour, px_db=None, beside=None, loose=None):
    """The measurement curve(s) of one color as a band: at each column its top and bottom edge (between pixels: a
    pixel's center is its index) and the middle. Returns {"x0", "top", "bot", "mid", "first", "c1", "c2", "m1",
    "m2", "mruns", "touch", "runs", "lw", "cut", "clip", "full_top", "full_bot", "cover", "pieces", "apart"} or None:
    arrays over the grid's columns from x0, NaN where there is no curve (mid: the curve, average_rows; first: the
    bottom edge of the first line; c1, c2: the middles of the first and the last line; m1, m2, mruns: the same with
    the breaks of a JPEG closed, line_middles; touch: -1 or 1 where the band touched the grid's top or bottom edge
    before the cuts (grid_edges), else 0; clip: the edges (-1, 1: top, bottom) that are a dB grid line, where the
    website cut the curves (no pixel past it); runs: the count of lines in the column; lw: the line's width; cut:
    {"edge", "exit", "ends", "lost", "text", "alone", "clipped"}, the count of columns left out for each reason, and
    of the columns where rows were cut off (clipped: text that touches the curve, _continued); full_top, full_bot: the
    edges before the columns were left out (where the band hides a target line); cover: each pixel's share of the
    color; pieces: the count of pieces kept; apart: the share of the grid's columns with a piece of 2 % of the width
    or more that has the form of a line, is not on a dB grid row and is not kept: a channel or one more measurement
    apart from the band).
    A piece beside the widest piece (2 % of the width or more, not wide: under 25 %) is kept when the median of its
    distances to the wide pieces and to the pieces kept beside it, in its columns, is 0.15 of the grid's height or
    less, or when none of them is in its columns.
    Columns are left out where the band is one line near the grid's top or bottom row (a channel can go past it:
    edge; the edge: grid_edges), where a steep line goes out of the grid (steep_exit: exit), at the faded ends until
    both lines are there (faded_ends: ends), where text touches the curve at a steep
    part (flat_beside_steep: text), where one channel is lost on a stretch (lost_channel: lost), and each part of 1 or
    2 columns between columns with no curve (alone). A second line that was no channel (lost_channel's level) is
    taken out of the band in its columns. px_db: the pixels for each dB (from the dB labels), or None. beside: in place
    of COVER_OFF. loose: {"ENDS_ZONE" or "TEXT_RUNS": the value in its place} (auto_read's LOOSE_READS)."""
    x0, x1, y0, y1 = int(math.floor(plot["x0"])), int(math.ceil(plot["x1"])) + 1, int(plot["y0"]), int(plot["y1"]) + 1
    x0, x1 = max(0, x0), min(rgb.shape[1], x1)
    loose = loose or {}
    part = rgb[y0:y1, x0:x1].astype(np.float32)
    v = np.asarray(colour, np.float32) - np.asarray(bg, np.float32)
    vv = float((v * v).sum())
    if part.size == 0 or vv < 1:
        return None
    rel = part - np.asarray(bg, np.float32)
    alpha = (rel * v).sum(2) / vv  # how far from the background towards the color (0 .. 1)
    off = np.sqrt(((rel - alpha[..., None] * v) ** 2).sum(2))  # and how far beside that line of colors
    lim = 10 + (COVER_OFF if beside is None else beside) * math.sqrt(vv) * np.clip(alpha, 0, 1.3)
    cover = np.where(off <= lim, np.clip(alpha, 0, 1), 0.0)
    # not the pixels that are nearer to a gray than to the curve's color (a gray differs from the background by the
    # same amount in each channel: the target line, the grid lines, the labels). For a green or an olive curve a gray
    # is inside `lim`: pieces of the target line were a second line of the band that came and went (lost_channel left
    # out 985 of 1400 columns of a single curve, JPEG 70), and the vertical grid lines made the band higher where the
    # curve crossed them (trace_steps failed, 2400 px PNG)
    hue = None  # (how far each pixel is from a gray, for a curve with a hue)
    if float(np.linalg.norm(v - v.mean())) >= GREY_APART:
        hue = np.sqrt(((rel - rel.mean(2, keepdims=True)) ** 2).sum(2))
        cover[hue < GREY_NEARER * off] = 0.0
    solid = cover > 0.5
    lab, n = ndimage.label(solid, structure=np.ones((3, 3), int))
    if not n:
        return None
    sl = ndimage.find_objects(lab)
    spans = [s[1].stop - s[1].start for s in sl]
    wide = x1 - x0
    # the widest piece, the wide pieces, the pieces that continue it at the left and right (a faded end, a break at a
    # JPEG block), and the near pieces that have the form of a line (the other channel, cut from it by a break); this
    # leaves out the legend's text (each letter is a piece under 1 % wide; a word of a small picture can be one piece
    # of 2 to 3 %, but not of NEAR_PIECE_PX and with one run in most columns) and the logo
    order = np.argsort(spans)[::-1]
    keep = np.zeros(n + 1, bool)
    main = order[0]
    keep[main + 1] = True
    mrows = _piece_rows(lab, sl, main)
    near = 0.15 * (y1 - y0)
    mcols = lw_main = None
    wide_rows = []  # (the rows of each wide piece kept)
    waits = []  # (the near pieces that the test below looks at)
    # a piece with under PALE_PIECE of the widest piece's hue is no piece of the curve: where the gray target line
    # is near a green curve, a JPEG gives 30 to 55 columns of it a little of the curve's hue (0.23 to 0.28 of it;
    # the pieces of a curve: 0.55 and more), and they were a second line of the band that came and went (lost_channel
    # left out 476 and 928 of 1400 columns of a single curve, JPEG 70)
    pale = set()
    hue_main = float(np.median(hue[sl[main]][lab[sl[main]] == main + 1])) if hue is not None else 0.0
    for i in order[1:]:
        if spans[i] < 0.02 * wide:
            break
        if hue_main and float(np.median(hue[sl[i]][lab[sl[i]] == i + 1])) < PALE_PIECE * hue_main:
            pale.add(i)
            continue
        if spans[i] >= 0.25 * wide:
            keep[i + 1] = True
            wide_rows.append(_piece_rows(lab, sl, i))
            continue
        # (or with half of its columns or more beside it, and near it in the others: the widest piece ended at a
        # JPEG break 36 columns before the grid's end as one channel, and the piece from 5 columns before that had
        # both channels, joined: not kept as a near piece, which is one line, and the curve ended there, on 91 % of
        # the grid, 500 px, JPEG 70)
        past = max(0, sl[i][1].stop - sl[main][1].stop) + max(0, sl[main][1].start - sl[i][1].start)
        if not (sl[i][1].start >= sl[main][1].stop - 2 or sl[i][1].stop <= sl[main][1].start + 2) \
                and past >= 0.5 * spans[i]:
            gaps = _gap_to(_piece_rows(lab, sl, i), mrows)
            if gaps and float(np.median(gaps)) <= near:
                keep[i + 1] = True
                wide_rows.append(_piece_rows(lab, sl, i))
                continue
        if sl[i][1].start >= sl[main][1].stop - 2 or sl[i][1].stop <= sl[main][1].start + 2:
            # beside the widest piece, but in the columns of a wide piece: only near that piece (a JPEG cuts the
            # lighter channel into pieces, and a word of the legend far below the curve was a part of the band:
            # 10.9 dB off at 11 points, 800 px, JPEG 30). A piece kept here gives its rows to this test too (the
            # pieces come from the widest down): a word beside it is then tested against it
            gaps = [g for wr in wide_rows for g in _gap_to(_piece_rows(lab, sl, i), wr)]
            if not gaps or float(np.median(gaps)) <= near:
                keep[i + 1] = True
                wide_rows.append(_piece_rows(lab, sl, i))
            continue
        if spans[i] < NEAR_PIECE_PX:
            continue
        waits.append(i)
        gaps = _gap_to(_piece_rows(lab, sl, i), mrows)
        if not (len(gaps) >= 0.5 * spans[i] and float(np.median(gaps)) <= near):
            continue
        if mcols is None:
            mcols = _piece_cols(lab, sl, main)
            lw_main = max(1.0, _piece_form(mcols)[2])
        cols = _piece_cols(lab, sl, i)
        one, thick, _first = _piece_form(cols)
        # (and where the widest piece is one run of rows: where it has two, the two channels are there, and a third
        # line near them is a second measurement in a near color, not a channel; the columns of both are never none:
        # the test of the gaps above needs them)
        alone = [mcols[x][0] == 1 for x in cols if x in mcols]
        least = NEAR_ONE_RUN[0] if spans[i] < NEAR_LONG_PX and \
            sl[i][0].stop - sl[i][0].start < NEAR_STEEP * spans[i] else NEAR_ONE_RUN[1]
        if one >= least and thick <= NEAR_THICK * lw_main and np.mean(alone) >= NEAR_ALONE:
            keep[i + 1] = True
    # once more for the near pieces not kept, against the widest piece and the pieces kept beside it as one line (the
    # widest piece ended at a JPEG break 41 columns before the grid's end, and the rest of its channel was a kept
    # piece beside it; the lighter channel's piece of 59 columns had 19 of them at the widest piece, under half, and
    # was not kept: the curve was the darker channel alone there, 1.2 dB off at 36 points with all checks passed,
    # 700 px, JPEG 70)
    if wide_rows and any(not keep[i + 1] for i in waits):
        if mcols is None:
            mcols = _piece_cols(lab, sl, main)
            lw_main = max(1.0, _piece_form(mcols)[2])
        line = dict(mrows)
        for wr in wide_rows:
            for x, rows in wr.items():
                line.setdefault(x, rows)
        for i in waits:
            if keep[i + 1]:
                continue
            gaps = _gap_to(_piece_rows(lab, sl, i), line)
            if not (len(gaps) >= 0.5 * spans[i] and float(np.median(gaps)) <= near):
                continue
            cols = _piece_cols(lab, sl, i)
            one, thick, _first = _piece_form(cols)
            alone = [mcols[x][0] == 1 for x in cols if x in mcols]
            least = NEAR_ONE_RUN[0] if spans[i] < NEAR_LONG_PX and \
                sl[i][0].stop - sl[i][0].start < NEAR_STEEP * spans[i] else NEAR_ONE_RUN[1]
            if alone and one >= least and thick <= NEAR_THICK * lw_main and np.mean(alone) >= NEAR_ALONE:
                keep[i + 1] = True
    # a piece that goes on from the end of a kept piece, column to column and row to row (a JPEG break in a line):
    # a part of that line, at any width from JOIN_PIECE_PX, with NEAR_ONE_RUN's second share
    if JOIN_PIECE_PX:
        ends_of = {}

        def ends(j):
            if j not in ends_of:
                r = _piece_rows(lab, sl, j)
                xa, xb = min(r), max(r)
                ends_of[j] = (xa, r[xa], xb, r[xb])
            return ends_of[j]
        changed = True
        while changed:
            changed = False
            kept = [j for j in range(len(sl)) if keep[j + 1]]
            for i in order[1:]:
                if spans[i] < JOIN_PIECE_PX:
                    break
                if keep[i + 1] or i in pale:
                    continue
                xa, ra, xb, rb = ends(i)
                met = False
                for j in kept:
                    ja, rja, jb, rjb = ends(j)
                    for dx, (p0, p1), (q0, q1) in ((ja - xb, rb, rja), (xa - jb, ra, rjb)):
                        if 1 <= dx <= 2 and max(0, q0 - p1, p0 - q1) <= 2:
                            met = True
                if not met:
                    continue
                if mcols is None:
                    mcols = _piece_cols(lab, sl, main)
                    lw_main = max(1.0, _piece_form(mcols)[2])
                one, thick, _first = _piece_form(_piece_cols(lab, sl, i))
                if one >= NEAR_ONE_RUN[1] and thick <= NEAR_THICK * lw_main:
                    keep[i + 1] = True
                    changed = True
    # the pieces of 2 % of the width or more that are not kept and have the form of a line: a channel (or one more
    # measurement) apart from the band. Their share of the grid's columns goes to auto_read: trace_single fails at
    # 0.2 or more (the second channel 5.5 dB from the first on a dB axis of 30 dB, cut into pieces by a JPEG, was
    # not read: 3.7 dB off at all points, 900 px, JPEG 50)
    far = np.zeros(wide, bool)
    for i in order[1:]:
        if spans[i] < 0.02 * wide:
            break
        if keep[i + 1] or i in pale:
            continue
        # (not a piece on a dB grid row: a JPEG gives the grid line next to a light curve the curve's color)
        ra, rb = sl[i][0].start + y0, sl[i][0].stop - 1 + y0
        if any(ra >= q[0] - 2.5 and rb <= q[0] + 2.5 for q in plot.get("hy", [])):
            continue
        if mcols is None:
            mcols = _piece_cols(lab, sl, main)
            lw_main = max(1.0, _piece_form(mcols)[2])
        one, thick, _first = _piece_form(_piece_cols(lab, sl, i))
        if one >= NEAR_ONE_RUN[0] and thick <= NEAR_THICK * lw_main:
            far[sl[i][1]] = True
    own = keep[lab]
    own = ndimage.binary_dilation(own, np.ones((3, 3), bool)) & (cover > 0.08)  # with its soft edge pixels
    c = np.where(own, cover, 0.0)
    # in each column only the rows that continue the band of the columns beside it (text in the curve's color that
    # touches the curve is a part of its piece: here it goes); with the soft pixels next to the rows that stay
    solid = c > 0.5
    edges = grid_edges(plot, y0, y1, solid)
    # (the edges where the website cut the curves: grid_edges gave the top or bottom dB grid line there)
    hy = sorted(q[0] - y0 for q in plot.get("hy") or [])
    clip = tuple(s for s, e, r in ((-1, edges[0], hy[:1]), (1, edges[1], hy[-1:])) if len(hy) >= 2 and e == r[0])
    stay = _continued(solid, max(4, int(0.006 * wide)), max(6, int(0.015 * wide)), edges)
    near_stay = ndimage.binary_dilation(stay, np.ones((7, 1), bool))
    clipped = int((solid.any(0) & (solid & ~stay).any(0)).sum())
    c = np.where(stay | (~solid & near_stay), c, 0.0)
    nan = lambda: np.full(c.shape[1], np.nan)
    top, bot, first, c1, c2 = nan(), nan(), nan(), nan(), nan()
    nruns = np.zeros(c.shape[1], int)
    rows = np.arange(c.shape[0], dtype=float)

    def measure(x):
        col = c[:, x]
        nz = np.flatnonzero(col > 0.5)
        top[x] = bot[x] = first[x] = c1[x] = c2[x] = np.nan
        nruns[x] = 0
        if not len(nz):
            return
        a, b = nz[0], nz[-1]
        # the edge between pixels: from the first solid pixel and the two outside it, by how much of each is covered
        top[x] = a + 0.5 - float(col[max(0, a - 2):a + 1].sum()) + y0
        bot[x] = b - 0.5 + float(col[b:b + 3].sum()) + y0
        # the lines (two channels apart: the band is two lines): the bottom edge of the first one, and the middle of
        # the first and the last one (with their soft edges, up to the next line)
        brk = np.flatnonzero(np.diff(nz) > 1)
        e, nxt = (nz[brk[0]], nz[brk[0] + 1]) if len(brk) else (b, b + 3)
        first[x] = e - 0.5 + float(col[e:min(e + 3, nxt)].sum()) + y0
        nruns[x] = len(brk) + 1
        s0, s1 = max(0, a - 2), (min(e + 3, nxt) if len(brk) else b + 3)
        c1[x] = float((col[s0:s1] * rows[s0:s1]).sum() / col[s0:s1].sum()) + y0
        if len(brk):
            la = nz[brk[-1] + 1]
            s0, s1 = max(nz[brk[-1]] + 1, la - 2), b + 3
            c2[x] = float((col[s0:s1] * rows[s0:s1]).sum() / col[s0:s1].sum()) + y0
        else:
            c2[x] = c1[x]
    for x in range(c.shape[1]):
        measure(x)
    traced = np.isfinite(top)
    lw = float(np.percentile((first - top)[traced], 10)) if traced.any() else 1.0
    # a level line beside the curve that is no channel (lost_channel_run's level), or a line with little of the
    # curve's hue (pale_lines): out of the band in its columns
    no_channel = pale_lines(c, hue, nruns) if hue is not None else {}
    for x, gone in no_channel.items():
        nz = np.flatnonzero(c[:, x] > 0.5)
        brk = np.flatnonzero(np.diff(nz) > 1)
        if gone:
            c[nz[brk[0] + 1]:, x] = 0.0
        else:
            c[:nz[brk[-1]] + 1, x] = 0.0
        measure(x)
    no_channel = {}
    lost_channel(top, bot, nruns, c1, c2, lw, px_db, no_channel)
    for x, gone in no_channel.items():
        nz = np.flatnonzero(c[:, x] > 0.5)
        brk = np.flatnonzero(np.diff(nz) > 1)
        if len(brk):
            if gone:
                c[nz[brk[0] + 1]:, x] = 0.0
            else:
                c[:nz[brk[-1]] + 1, x] = 0.0
            measure(x)
    # (the line's width where the band's top is level: a JPEG breaks steep lines into short runs, and lw, from the
    # 10th percentile, was 2.8 rows for a line of 6.7, 2234 px, JPEG 60; measured the median here: 6.8)
    level = np.zeros_like(traced)
    level[1:-1] = np.abs(top[2:] - top[:-2]) <= 1
    lw_line = float(np.median((first - top)[level])) if level.sum() >= 10 else lw
    lw_line = max(lw, lw_line)
    m1, m2, mruns, steep = line_middles(c, lw_line, y0, [q[0] for q in plot.get("hy") or []])
    cut = {"edge": 0, "exit": 0, "ends": 0, "lost": 0, "text": 0, "alone": 0, "clipped": clipped}
    full_top, full_bot = top.copy(), bot.copy()  # (before the cuts: where the band hides a target line)

    def drop(m, why):
        m = m & np.isfinite(top)
        cut[why] += int(m.sum())
        for a_ in (top, bot, first, c1, c2, m1, m2):
            a_[m] = np.nan
        nruns[m] = 0
        mruns[m] = 0
    # at the grid's first or last row a part of the band can be past it (a channel that goes out of the grid): near
    # those columns, one line where the other channel (as far away as the lines are apart beside it) would be past the
    # grid's edge is left out (the other channel is out of the grid there). (The columns at the row themselves stay:
    # measured on 492 look-alikes, leaving them out made 23 correct curves fail and no wrong curve fail.)
    # (the edges: grid_edges, the website's top and bottom dB grid lines where it stops drawing the curves there)
    ea, eb = y0 + edges[0] - 0.5, y0 + edges[1] + 0.5
    at_edge = (top < ea + lw) | (bot > eb - lw)
    zone = max(4, int(0.05 * wide))
    edge_cols = np.flatnonzero(at_edge)
    if len(edge_cols):
        two = np.flatnonzero(nruns >= 2)
        out = np.zeros(c.shape[1], bool)
        for x in np.flatnonzero(np.isfinite(top) & (nruns == 1)):
            if not len(two) or np.abs(edge_cols - x).min() > zone:
                continue
            near_two = two[np.abs(two - x) <= zone]
            if not len(near_two):
                continue
            sep = float(np.median((c2 - c1)[near_two]))
            room = min(c1[x] - ea, eb - c1[x])  # (from the line to the nearer edge)
            out[x] = room < sep + lw
        drop(out, "edge")
    drop(steep_exit(c > 0.5, full_top, full_bot, (ea - y0, eb - y0), y0, lw_line), "exit")
    drop(faded_ends(top, nruns, c1, c2, lw, px_db, bot, loose.get("ENDS_ZONE")), "ends")
    # lost_channel before and after the text rule's cut, both: before it, it finds a channel lost in the text's
    # columns (orange, 1000 px, JPEG 30: 2.02 dB at 29 points with the second only); after it, a channel lost after
    # those columns where they were one high run (cyan, 1800 px, JPEG 20: 1.87 dB at 16 points with the first only)
    text = flat_beside_steep(top, bot, lw, (nruns, first, c1, c2), loose.get("TEXT_RUNS"))
    lost = lost_channel(top, bot, nruns, c1, c2, lw, px_db)
    drop(text, "text")
    drop(lost | lost_channel(top, bot, nruns, c1, c2, lw, px_db), "lost")
    drop(short_parts(top), "alone")
    return {"x0": x0, "top": top, "bot": bot, "mid": average_rows(top, bot, mruns, m1, m2, lw_line, steep),
            "first": first,
            "c1": c1, "c2": c2, "m1": m1, "m2": m2, "mruns": mruns,
            "touch": np.where(full_top <= ea + 1.5, -1, np.where(full_bot >= eb - 1.5, 1, 0)),
            "runs": nruns, "lw": lw, "cut": cut, "clip": clip, "full_top": full_top, "full_bot": full_bot, "cover": c,
            "pieces": int(keep.sum()), "apart": float(far.mean())}


def pale_lines(c, hue, nruns, least=None):
    """The columns where the band (its cover c, hue: how far each pixel is from a gray) is two lines or more and
    the first or the last line has under PALE_LINE of the other's hue (the median of each line's solid pixels over
    the columns of the stretch with two lines): {column: 0 or 1 (the first or the last line is the pale one)}. A
    JPEG gives the gray target line the curve's hue where the curve is near it, and that part of it joins the curve's
    piece where the curve crosses it (600 px, JPEG 50: the target line under a narrow peak was a second line of the
    band for 6 columns, and the peak was 1.3 dB lower at 4 points with all checks passed)."""
    least = PALE_LINE if least is None else least
    out = {}
    for a, b in runs(nruns >= 2):
        if b - a < PALE_LINE_COLS:
            continue
        h = ([], [])
        for x in range(a, b):
            nz = np.flatnonzero(c[:, x] > 0.5)
            brk = np.flatnonzero(np.diff(nz) > 1)
            if not len(brk):
                continue
            h[0].extend(hue[nz[:brk[0] + 1], x])
            h[1].extend(hue[nz[brk[-1] + 1:], x])
        if not (h[0] and h[1]):
            continue
        m = float(np.median(h[0])), float(np.median(h[1]))
        if min(m) < least * max(m):
            out.update(dict.fromkeys(range(a, b), int(m[1] < m[0])))
    return out


def line_middles(c, lw, y0, grid_rows=()):
    """The middles of the first and the last line in each column of the band's cover c (rows from y0 of the picture),
    where the breaks of 1.5 line widths or less between runs of rows are closed (a JPEG breaks a steep line into
    pieces; the middle of the first piece only was 19 rows off, 2234 px, JPEG 85), with their soft edges. Returns
    (m1, m2, count of lines, steep: the first or the last line more than 2 line widths high, and neither of them a
    line of 1.5 line widths or less on a dB grid row, grid_rows, in the picture's rows): NaN, 0 and False where the
    column has no band."""
    n = c.shape[1]
    m1, m2, count, steep = np.full(n, np.nan), np.full(n, np.nan), np.zeros(n, int), np.zeros(n, bool)
    high, on_row = np.zeros((2, n)), np.zeros(n, bool)
    rows = np.arange(c.shape[0], dtype=float)
    for x in range(n):
        col = c[:, x]
        nz = np.flatnonzero(col > 0.5)
        if not len(nz):
            continue
        brk = np.flatnonzero(np.diff(nz) > 1 + 1.5 * lw)
        count[x] = len(brk) + 1
        ends = [(nz[0], nz[brk[0]] if len(brk) else nz[-1]), (nz[brk[-1] + 1] if len(brk) else nz[0], nz[-1])]
        for k, (a, b) in enumerate(ends):
            s0, s1 = max(0, a - 2), b + 3
            if len(brk):  # (the soft edges up to the other line only)
                s0, s1 = (s0, min(s1, nz[brk[0] + 1])) if k == 0 else (max(s0, nz[brk[-1]] + 1), s1)
            w = col[s0:s1]
            m = float((w * rows[s0:s1]).sum() / w.sum()) + y0
            (m1 if k == 0 else m2)[x] = m
            high[k, x] = b - a + 1
            if b - a + 1 <= 1.5 * lw and any(abs(m - r) <= lw for r in grid_rows):
                on_row[x] = True  # (a level line on a dB grid row: maybe the grid line itself, in a JPEG)
    # a steep line: more than 2 line widths high, and its middle moves (from the column before to the one after) by
    # 0.12 of its height less a line width, and 1 row, or more (a letter's stem is high but does not move); and two
    # lines in 3 columns side by side or more. (The legend's words in the band, run.py's group B, 600 look-alikes:
    # 53 with ok=True above 0.5 dB with each two lines' middle, 42 with the band's edges only, 35 with this rule)
    for k, m in enumerate((m1, m2)):
        move = np.full(n, 0.0)
        move[1:-1] = np.abs(m[2:] - m[:-2]) / 2
        steep |= (high[k] > 2 * lw) & (np.nan_to_num(move) >= np.maximum(1.0, 0.12 * (high[k] - lw)))
    near = np.zeros(n, bool)  # (two lines for 3 columns side by side or more: a piece of a word is a line for 1 or 2)
    for a, b in runs(count >= 2):
        near[a:b] = b - a >= 3
    steep &= ~on_row & near
    return m1, m2, count, steep


def average_rows(top, bot, nruns, c1, c2, lw, steep=None):
    """The curve (the average of the two channels) at each column, in rows: where the band is two lines or more and
    one of them is steep (steep: line_middles; None: all columns), the middle of the first and the last line (c1, c2:
    a steep line's rows in a column reach far up and down from where the line is, so the band's edge is not a good
    place for it); else the middle of the band's edges (where both lines are level, the middles of the lines can be
    worse: a dB grid line in the band, 700 px, JPEG 40, 2.77 to 2.87 dB at 19.6 kHz); where
    it is one line more than 3 line widths high (two lines that cross at a steep part) for a short part (6 columns or
    2 line widths, the more of the two, or fewer, with two lines on both sides, their slopes 2 line widths or more
    apart on one side), a straight line between the two sides (the middle of the edges there was
    0.6 dB off the true average on the look-alike of a real picture, 1396 px); with two lines on one side only, NaN
    (0.75 dB off next to a part that the text rule left out). NaN where there is no band."""
    out = np.where((nruns >= 2) & (True if steep is None else steep), (c1 + c2) / 2, (top + bot) / 2)
    n = len(out)

    def apart(j, k):
        """The two lines' slopes from column j to k differ by 2 line widths or more (they cross)."""
        return 0 <= min(j, k) and max(j, k) < n and nruns[j] >= 2 and nruns[k] >= 2 and \
            abs((c1[k] - c1[j]) - (c2[k] - c2[j])) >= 2 * lw
    for a, b in runs((nruns == 1) & np.isfinite(top)):
        if b - a > max(6, 2 * lw) or float(np.max((bot - top)[a:b])) <= 3 * lw or \
                not (apart(a - 2, a - 1) or apart(b, b + 1)):
            continue
        if 0 < a and b < n and nruns[a - 1] >= 2 and nruns[b] >= 2:
            out[a:b] = out[a - 1] + (out[b] - out[a - 1]) * (np.arange(a, b) - a + 1) / (b - a + 1)
        else:
            out[a:b] = np.nan
    return out


def out_parts(inside, touch, clip=()):
    """The parts of the grid where the curve is out of the grid (above its top or below its bottom): inside, the
    columns with a curve; touch, -1 or 1 where the band touched the grid's top or bottom edge before band()'s cuts (0
    where not, NaN where there is no band); clip, the edges (-1, 1: top, bottom) where the website cut the curves
    (band()'s "clip"). An end part (from the first column to the first traced one, or from the last traced one to the
    end) with a column that touches an edge: the curve went out there, and the columns have no value (correct: they
    are not "not traced"). A part with no curve between two traced parts, with such a column (the curve went out and
    came back: no value is correct there, and points() would join the two sides with a straight line); at an edge in
    clip, also with such a column next to the part when the part is 0.6 % of the width or wider (one channel went
    out of the grid there, and the band was the other channel only: band() left out those columns, and the curve was
    0.72 dB off at 4 points across them, 1000 px). Returns (ends, middle): [(first column, end column (not
    included), -1 or 1 (top or bottom), the first and the last column that touches the edge)] each."""
    cols = np.flatnonzero(inside)
    n = len(inside)
    if not len(cols):
        return [], []
    touch = np.nan_to_num(np.asarray(touch, float))

    def side(a, e):
        t = np.flatnonzero(touch[a:e]) + a
        return (int(np.sign(touch[t[0]])), int(t[0]), int(t[-1])) if len(t) else None
    ends, middle = [], []
    for a, e in ((0, cols[0]), (cols[-1] + 1, n)):
        # (with the traced columns next to it: a steep line that goes out is left out a few columns before the edge)
        s = side(max(0, a - 1), min(n, e + 1))
        if e > a and s:
            ends.append((a, e) + s)
    for i in np.flatnonzero(np.diff(cols) > 1):
        a, e = cols[i] + 1, cols[i + 1]
        s = side(a, e)
        if not s:
            s = side(a - 1, e + 1)  # (the traced columns next to it, at an edge where the website cut the curves)
            # (and only a gap of 0.6 % of the width or more: a gap of a few columns is a straight line that is
            # nearly correct, 0.17 to 0.27 dB at 1 to 5 columns; the gaps that were wrong were 7 to 13 columns)
            s = s if s and s[0] in clip and e - a >= 0.006 * n else None
        if s:
            middle.append((a, e) + s)
    return ends, middle


def height_steps(b, loose=None):
    """Sudden steps of the band's height that are left after band() (b: its result): [(column of the picture,
    kind)]. "text": a run of 2 to L columns (L: 1.2 % of the width) higher than the columns on both sides of it by
    STEP_TEXT line widths or more, and STEP_TEXT_PX pixels or more (text that touches the curve; the curves of the real pictures stay under 3 line
    widths). "line": where the band was two lines STEP_LINE line widths or more apart, one line only from the next
    column or the one after it, for L columns or more, in the place of one of the two lines, and the band's height
    falls (a channel that is lost; two lines that meet come nearer to each other first, two lines that join at a steep
    part keep the height). Also "text": see STEP_HUMP's comment (the rise that is no text, the line that jumps).
    loose: {"STEP_TEXT" or "STEP_LINE": the value in its place} (auto_read's LOOSE_READS)."""
    top, bot, runs, c1, c2, lw = b["top"], b["bot"], b["runs"], b["c1"], b["c2"], b["lw"]
    h = bot - top
    n = len(h)
    L = max(3, int(0.012 * n))
    ok = np.isfinite(h)
    out = []
    loose = loose or {}
    step_text, step_line = loose.get("STEP_TEXT", STEP_TEXT), loose.get("STEP_LINE", STEP_LINE)
    for a in range(1, n - 2):
        if not (ok[a - 1] and ok[a]):
            continue
        for k in range(2, L + 1):
            e = a + k
            if e >= n or not (ok[e - 1] and ok[e]):
                break
            if h[a:e].min() - max(h[a - 1], h[e]) >= max(step_text * lw, STEP_TEXT_PX):
                # (a rise with a slope on both sides is the two lines' distance at a narrow peak of one of them, no
                # text: the band's height 37, 45, 54, 59, 60, 59, 54, 45, 35 rows at 16 kHz, 500 px)
                if a >= 2 and e + 1 < n and ok[a - 2] and ok[e + 1] and \
                        h[a - 1] - h[a - 2] >= STEP_HUMP * (h[a] - h[a - 1]) and \
                        h[e] - h[e + 1] >= STEP_HUMP * (h[e - 1] - h[e]):
                    continue
                out.append((a + b["x0"], "text"))
                break
    jump = max(LINE_JUMP * lw, LINE_JUMP_PX)
    for x in range(1, n - LINE_LEVEL):
        if not all(ok[j] and runs[j] >= 2 for j in range(x, x + LINE_LEVEL + 1)):
            continue
        # (the column before: also across the few columns that lost_channel left out at a crossing)
        p = next((j for j in range(x - 1, max(-1, x - 2 - LINE_LEVEL), -1) if ok[j]), None)
        if p is None or runs[p] < 2:
            continue
        for c, other in ((c1, c2), (c2, c1)):
            level = max(abs(c[j + 1] - c[j]) for j in range(x, x + LINE_LEVEL))
            if p == x - 1:
                found = abs(c[x] - c[p]) >= jump and level <= lw
            else:
                found = min(abs(c[x] - c1[p]), abs(c[x] - c2[p])) >= jump and level <= 1.5 * lw and \
                    min(abs(other[x] - c1[p]), abs(other[x] - c2[p])) <= 1.5 * lw
            if found:
                out.append((x + b["x0"], "text"))
                break
    for x in range(3, n - L):
        before = range(x - 3, x)
        if not all(ok[j] and runs[j] >= 2 and c2[j] - c1[j] >= step_line * lw for j in before):
            continue
        for s in (x, x + 1):
            after = range(s, s + L)
            # (the band's height falls by half the distance between the lines, or more: where two lines join at a
            # steep part of the curve, it does not)
            if s + L <= n and all(ok[j] and runs[j] == 1 for j in after) and \
                    h[s] <= h[x - 1] - 0.5 * (c2[x - 1] - c1[x - 1]) and \
                    min(abs(c1[s] - c1[x - 1]), abs(c1[s] - c2[x - 1])) <= lw and \
                    not any(meet(b, x, j) for j in range(x, s + 1)):
                out.append((s + b["x0"], "line"))
                break
    return out


def straight_gap(ys, a, e, lw, px_db=None):
    """The curve (ys: its row at each column, NaN with no curve) goes on evenly across the columns between a and e
    (the last column before a part with no curve and the first one after it), and the straight line that the points
    have there is the curve: one parabola fits the GAP_SIDE columns before the part and the GAP_SIDE columns after it
    within GAP_OFF dB (px_db pixels for each dB; with None, one line width lw), and in the part it is that near to
    the straight line from a to e."""
    k = GAP_SIDE
    if a - k + 1 < 0 or e + k > len(ys):
        return False
    x = np.r_[np.arange(a - k + 1, a + 1), np.arange(e, e + k)].astype(float)
    y = ys[x.astype(int)]
    if not np.isfinite(y).all():
        return False
    tol = GAP_OFF * px_db if px_db else lw
    fit = np.polyfit(x - a, y, 2)
    if float(np.abs(np.polyval(fit, x - a) - y).max()) > tol:
        return False
    g = np.arange(a + 1, e, dtype=float)
    line = ys[a] + (ys[e] - ys[a]) * (g - a) / (e - a)
    return float(np.abs(np.polyval(fit, g - a) - line).max()) <= tol


def meet(b, x, s):
    """For height_steps: the two lines of the band (b: band()'s result) in the columns x - 2 and x - 1, each moved by
    its own slope there to column s, are both in the rows of the one line at s (a line width more on each side): the
    two lines met (a steep line that comes down to the other at its dip; a real picture of the website: two lines 5
    line widths apart met in 2 columns at 11 kHz), and a channel is not lost."""
    c1, c2, lw = b["c1"], b["c2"], b["lw"]
    lo, hi = b["top"][s] - lw, b["bot"][s] + lw
    for c in (c1, c2):
        k = c[x - 1] - c[x - 2]
        if not lo <= c[x - 1] + k * (s - x + 1) <= hi:
            return False
    return True


def target_seeds(t, top, bot, lw):
    """Places where a thin line that is not the measurement and not a grid line crosses a column near the middle:
    [(x, y)], the nearest to the middle first."""
    box = t.box
    width = box["x1"] - box["x0"]
    mid = (box["x0"] + box["x1"]) >> 1
    ticks = [g["p"] for g in t.grid_x]
    rows = [line["pos"] for line in t.h_lines]
    out = []
    for k in range(80):
        x = mid + (1 if k % 2 else -1) * math.ceil(k / 2) * max(1, round(width / 100))
        if x < box["x0"] + 3 or x > box["x1"] - 3 or any(abs(x - p) < 3 for p in ticks):
            continue
        col = t.dbg[box["y0"]:box["y1"] + 1, x] > INK * INK
        e = np.diff(np.concatenate(([0], col.astype(np.int8), [0])))
        for a, b in zip(np.flatnonzero(e == 1) + box["y0"], np.flatnonzero(e == -1) - 1 + box["y0"]):
            a, b = int(a), int(b)
            y = (a + b) / 2
            if not (1 <= b - a + 1 <= max(4, 4 * lw)):
                continue
            if np.isfinite(top[x]) and top[x] - 2 <= y <= bot[x] + 2:
                continue  # (the measurement)
            if any(abs(y - r) <= 1.5 for r in rows) and b - a + 1 <= 2:
                continue  # (a dB grid line)
            out.append((x, y))
    return out


def _smooth_parts(xs, ys, lw, width, top=None, bot=None):
    """The points (columns xs, rows ys, in sequence) of a smooth line, without the parts that jump off it: cut where
    two points next to each other are more than 2 + 2 line widths + 0.3 of their distance apart in rows, or more than
    2 % of the width apart in columns; the longest part stays, then each other part (the longest first) whose end is
    near the line of the 10 nearest points that stay (3 rows + a line width + 15 % of the distance), and that is near
    them (2 % of the width) or long itself (3 % of the width: a short part far away, such as a label, is not the
    line). A long part far away also comes out from under the band (top, bot: the band's edges at each column, NaN
    where there is none): its end is 2 % of the width or less from the band, in rows and in columns (the line went
    under the band between the two parts; text far from the band is not the line: measured on the look-alikes, the
    line's parts 0 to 8 rows from the band, gray text 65 rows). Returns (xs, ys)."""
    if len(xs) < 3:
        return xs, ys
    room = max(8, 0.02 * width)

    def from_band(x, y):
        if top is None:
            return True
        cs = np.arange(max(0, int(x - room)), min(len(top), int(x + room) + 1))
        cs = cs[np.isfinite(top[cs])]
        return bool(len(cs)) and float(np.min(np.maximum(0, np.maximum(top[cs] - y, y - bot[cs])))) <= room
    jump = (np.abs(np.diff(ys)) > 2 + 2 * lw + 0.3 * np.diff(xs)) | (np.diff(xs) > room)
    cut = np.flatnonzero(jump) + 1
    parts = [(int(a), int(b)) for a, b in zip(np.concatenate(([0], cut)), np.concatenate((cut, [len(xs)])))]
    parts.sort(key=lambda p: xs[p[0]] - xs[p[1] - 1])
    keep = [parts[0]]
    for a, b in parts[1:]:
        ix = np.concatenate([np.arange(p, q) for p, q in keep])
        kx, ky = xs[ix], ys[ix]
        end = min((a, b - 1), key=lambda e: float(np.min(np.abs(kx - xs[e]))))  # (the end next to the line)
        near = np.argsort(np.abs(kx - xs[end]))[:10]
        if np.ptp(kx[near]) > 0:
            k1, k0 = np.polyfit(kx[near], ky[near], 1)
            pred = k1 * xs[end] + k0
        else:
            pred = float(np.mean(ky[near]))
        dist = float(np.min(np.abs(kx[near] - xs[end])))
        if abs(ys[end] - pred) <= 3 + lw + 0.15 * dist and (dist <= room or (
                xs[b - 1] - xs[a] >= max(10, 0.03 * width) and from_band(xs[end], ys[end]))):
            keep.append((a, b))
    ix = np.sort(np.concatenate([np.arange(p, q) for p, q in keep]))
    return xs[ix], ys[ix]


def target_ends(ys, width, apart=0.01):
    """The columns of the target's points ({column: row}) at the ends of each traced part (the parts apart by more
    than `apart` of the width, 1 %): the first and last TARGET_END of the width, at least 3 columns (follow() goes on
    past where the line goes under the band or ends, onto the band's soft pixels or a word: measured 3.3 dB off at one
    point, 500 px, JPEG 50; 1.3 dB at 4 points, 1200 px, JPEG 30), and all the columns of a part shorter than 4 times
    that or 2 % of the width. find_target leaves them out. With `apart` more than 1 % (a target line alone), also the
    first and the last piece of the line when it is short and more than 1 % of the width from the rest (follow() went
    from the line's end onto the dB label next to it: 2.22 dB at 9 points, a bass out of the grid, 1000 px, PNG).
    Returns a sorted list."""
    kx = sorted(ys)
    trim = max(3, int(math.ceil(TARGET_END * width)))
    out = []
    is_short = lambda p: p[-1] - p[0] + 1 < max(4 * trim, 0.02 * width)  # noqa: E731
    parts = np.split(np.array(kx, int), np.flatnonzero(np.diff(kx) > max(8, apart * width)) + 1) if kx else []
    for i, part in enumerate(parts):
        # (a short part is not the line: follow() went onto gray text near the band, 14 dB off at 1 point, 700 px)
        short = is_short(part)
        out += [int(x) for x in part if short or x - part[0] < trim or part[-1] - x < trim]
        if apart > 0.01 and not short:
            pieces = np.split(part, np.flatnonzero(np.diff(part) > max(8, 0.01 * width)) + 1)
            first_last = ({0} if i == 0 else set()) | ({len(pieces) - 1} if i == len(parts) - 1 else set())
            for k in first_last:
                if len(pieces) > 1 and is_short(pieces[k]):
                    out += [int(x) for x in pieces[k]]
    return sorted(set(out))


def find_target(t, top, bot, lw, alone=False):
    """target_line()'s result; in a picture with no measurement, the result with the line's pixels tinted up to
    ALONE_TINT more when that has more points by a tenth or more (or the only line)."""
    tg = target_line(t, top, bot, lw, alone)
    if alone and not np.isfinite(top).any():
        # (no measurement in the picture: no colored curve's soft edge can pass for the gray line)
        more = target_line(t, top, bot, lw, alone, ALONE_TINT)
        if more and (tg is None or len(more["ys"]) >= 1.1 * len(tg["ys"])):
            return more
    return tg


def target_line(t, top, bot, lw, alone=False, tint=0):
    """A second line: followed with the Tracer's own follow() (as a dashed line: it continues where the measurement
    hides it), with a color tolerance under its distance from the grid's color. Returns {"ys": {column: y},
    "hidden" (the columns with no point: where the band hides the line, 1.5 line widths beside those, the grid's
    faded ends, each part of 2 % of the width or more on a dB grid row, the ends of each traced part (target_ends),
    and each part of 2 % or more with no line),
    "colour" (the median of the line's pixels), "strong" (a strong color: a second measurement, not a target),
    "line" ({column: y} before the columns were hidden), "fade" (the columns of each faded end)} or
    None. A line whose color is less than 25 levels from the background's color is not used (JPEG marks).
    alone: the target line as the curve of the result, in a picture with no measurement (top and bot all NaN) or, for
    an entry of a target, beside the band of a measurement (top and bot of the band): the grid's faded ends and the
    parts on a dB grid row keep their points (no band hides the line, so follow() has no reason to go onto a grid
    line; the look-alike's target near the 60 dB grid line lost 11 % of the width there, and 6 % at the faded ends:
    on 84 %, 1000 px, PNG), except the parts on a row when the dB grid lines are gray (rows_are_grey); a seed in the
    color of the dB grid lines is not used; the result is the line with the most points, and its "second" is True
    when a second target line is apart from it (second_line) or a long line with a hue was followed (a pale
    measurement that measurement_colour did not find).
    tint: follow()'s, for the line's pixels.
    (Tracer.trace_at is not usable here: it took the color of the measurement near the target line.)"""
    box = t.box
    width = box["x1"] - box["x0"]
    if not t.grid_x or width < 10:
        return None
    rows = [line["pos"] for line in t.h_lines]
    # the grid's color: the median at the frequency grid lines
    gc = np.median(np.concatenate([t.px[box["y0"]:box["y1"], int(round(g["p"]))] for g in t.grid_x]), axis=0)
    # alone: also the dB grid lines' color, the median at their rows (a website can draw them as wide, soft bands:
    # a look-alike's band was traced as the target, 20.8 dB off at all points with all checks passed)
    hc, grey_rows = None, False
    if alone and rows:
        xs = np.arange(box["x0"] + 3, box["x1"] - 2, max(1, width // 200))
        hc = np.median(np.concatenate([t.px[int(round(r)), xs] for r in rows if 0 <= round(r) < t.H]), axis=0)
        grey_rows = rows_are_grey(t, rows, xs)
    tried, lines, cands = [], [], []
    pale_line = False
    for x, y in target_seeds(t, top, bot, lw)[:80]:
        if any(x in g and abs(g[x] - y) <= 3 for g in tried):
            continue
        if len(tried) >= 8:
            break
        ya, yb = max(0, int(math.floor(y - 2))), int(math.ceil(y + 2)) + 1
        col = t.px[ya:yb, x].astype(np.float32)
        c = col[int(np.argmax(((col - np.asarray(t.bg, np.float32)) ** 2).sum(1)))]
        dg = float(np.sqrt(((c - gc) ** 2).sum()))
        if dg < 25 and not alone:
            continue  # (the grid's own color: a piece of a grid line, or text in that color)
        # (alone: not the frequency grid lines' color, which a gray target line in a JPEG can be within 25 levels of:
        # 14 to 25 levels at 2234 px, JPEG 85, and the line was not found; the seeds are not on those lines, and
        # follow() along one gives one column. The dB grid lines' color instead: a seed on a dB band is not the line)
        if hc is not None:
            dh = float(np.sqrt(((c - hc) ** 2).sum()))
            if dh < 25:
                continue
            dg = max(25.0, min(dg, dh))
        tol = max(20.0, min(float(t.v["tol"]), 0.6 * dg))
        g = t.follow(x, round(y), tuple(int(v) for v in c), dashed=True, tol=tol, tint=tint)
        if not g or len(g) < 3:
            continue
        tried.append(g)
        cols = np.array(sorted(g))
        gy = np.array([g[k] for k in cols])
        inside = np.isfinite(top[cols]) & (gy >= top[cols] - 1.5) & (gy <= bot[cols] + 1.5)
        if cols[-1] - cols[0] >= 0.85 * width and len(cols) >= 0.35 * width and inside.mean() <= 0.5:
            # the line's color: the median of its pixels (not the seed's pixel only)
            yi = np.clip(np.round(gy).astype(int), 0, t.H - 1)
            pix = t.px[yi, cols].astype(np.float32)
            colour = np.median(pix, axis=0)
            if float(np.sqrt(((colour - np.asarray(t.bg, np.float32)) ** 2).sum())) < 25:
                continue  # (the background's color: JPEG marks beside a grid line or the band, not a line)
            strong = float(colour.max() - colour.min()) >= 50
            if alone and float(colour.max() - colour.min()) >= ALONE_GREY:
                # (alone: a gray line only, not a measurement that a poor JPEG made pale. Such a line is a second
                # curve of the picture: with a target line beside it, the picture was read as a target line alone,
                # 600 px, JPEG 30, a green curve that measurement_colour did not find)
                pale_line = True
                continue
            # the columns where the line is: its color (the median) within follow()'s tolerance in the pixel or the one
            # above or below; then the parts of the line between its jumps: the longest one, and the ones that
            # continue it (follow() can go onto the labels' or the grid's soft pixels, or onto the measurement where
            # the line is under it; the line itself is smooth)
            best = np.min([np.sqrt(((t.px[np.clip(yi + d, 0, t.H - 1), cols].astype(np.float32) - colour) ** 2).sum(1))
                           for d in (-1, 0, 1)], axis=0)
            good = best <= tol
            # where the band hides the line (the line in the band, or between two columns on the two sides of it),
            # and across a long part with no line: no points there (points() would join the two sides straight)
            m = max(1.5, lw)
            # (the band's faded ends hide the line too: there the band's first and last columns stand for it)
            bt, bb = top.copy(), bot.copy()
            fin = np.flatnonzero(np.isfinite(top))
            fade = max(3, int(0.015 * width))
            if len(fin):
                bt[max(0, fin[0] - fade):fin[0]], bb[max(0, fin[0] - fade):fin[0]] = top[fin[0]], bot[fin[0]]
                bt[fin[-1] + 1:fin[-1] + 1 + fade], bb[fin[-1] + 1:fin[-1] + 1 + fade] = top[fin[-1]], bot[fin[-1]]
            near = lambda x, y, bt=bt, bb=bb, m=m: np.isfinite(bt[x]) and bt[x] - m <= y <= bb[x] + m
            in_band = np.array([near(x, y) for x, y in zip(cols, gy)], bool)
            hidden = {int(x) for x in cols[good & in_band]}
            vx, vy = _smooth_parts(cols[good & ~in_band], gy[good & ~in_band], lw, width, bt, bb)
            for (xa, ya), (xb, yb) in zip(zip(vx[:-1], vy[:-1]), zip(vx[1:], vy[1:])):
                for x in range(int(xa) + 1, int(xb)):
                    if near(x, ya + (yb - ya) * (x - xa) / (xb - xa)):
                        hidden.add(x)
            # beside the hidden columns (where the line comes out from under the band, follow() can stay on the band's
            # soft pixels: measured 1.4 dB off at 2.4 line widths from the band) and at the grid's faded ends (the
            # line is faded there too: measured 1.2 dB off at 21 Hz): no points either
            side = max(2, int(math.ceil(1.5 * lw)))
            hx = np.array(sorted(hidden), int)
            for x in vx:
                x = int(x)
                if (len(hx) and np.abs(hx - x).min() <= side) or not (
                        alone or box["x0"] + fade <= x <= box["x1"] - fade):
                    hidden.add(x)
            line = {int(x): float(y) for x, y in zip(vx, vy)}  # (all of the line, for line_alone's edges)
            ys = {x: y for x, y in line.items() if x not in hidden}
            if alone:
                # (no points on a label that the app read, and a line width around it: follow() went from the line's
                # end onto the label "40" next to it, 1.22 dB off at 3 points, 1000 px, PNG; the real picture's line
                # starts on its label "10")
                for w in getattr(t, "label_words", []):
                    for x in [x for x, y in ys.items() if w["x0"] - lw <= x <= w["x1"] + lw
                              and w["y0"] - lw <= y <= w["y1"] + lw]:
                        del ys[x]
                        hidden.add(x)
            # a part on a dB grid row for 2 % of the width or more is the grid's line, not the line: follow() can go
            # onto it, or onto its soft edge in a JPEG, where the band hides the target line (measured: a level target
            # in the band's edge, 800 px, JPEG 60: the whole target 2.4 px from a grid row, 3.5 dB off), or from a pale
            # pixel of text (orange channels, 1000 px: a grid line was a target)
            # (alone: only when the dB grid lines are gray, rows_are_grey: a part on a row can be the row. On
            # gray dB grid lines a row was the line, 25 and 20 dB off at all points with all checks
            # passed, 800 and 1700 px; a pale line went onto the soft edge of a darker row for half of the width,
            # 5.1 dB off, 2600 px, JPEG 85)
            long_gap = max(12, int(0.02 * width))
            on = [x for x in sorted(ys) if rows and (grey_rows or not alone)
                  and min(abs(ys[x] - r) for r in rows) <= max(1.0, 1.5 * lw)]
            for part in np.split(np.array(on, int), np.flatnonzero(np.diff(on) > 3) + 1) if on else []:
                if part[-1] - part[0] >= long_gap:
                    for x in part:
                        del ys[int(x)]
                        hidden.add(int(x))
            # (alone: a dash that a JPEG lost next to a frequency grid line makes a gap of 1.5 to 2 % of the width,
            # and the dashes between two such gaps are one part of the line, not a short part)
            for x in target_ends(ys, width, ALONE_APART if alone else 0.01):
                del ys[x]
                hidden.add(x)
            # then each long part with no point (2 % of the width)
            kx = sorted(ys)
            for xa, xb in zip(kx, kx[1:]):
                if xb - xa > long_gap:
                    hidden.update(range(xa + 1, xb))
            found = {"ys": ys, "hidden": hidden, "colour": tuple(int(round(v)) for v in colour),
                     "strong": strong, "line": line, "fade": fade}
            if strong or len(ys) >= 0.2 * width:
                if not alone:
                    return found
                lines.append(found)
            elif alone:
                cands.append(found)
    if not lines:
        return None
    # (alone: the line with the most points, not the first one: the watermark's large gray text, in the gray of the
    # line and nearer the middle, was found first, 23.6 dB off, 1000 px, JPEG 85)
    best = max(lines, key=lambda g: len(g["ys"]))
    best["second"] = pale_line or second_line(best, [g for g in lines + cands if g is not best], lw, box)
    return best


def rows_are_grey(t, rows, xs):
    """True when the dB grid lines are drawn in a gray (they then look like a target line): their color, the median
    of the pixel farthest from the background's color in the 3 rows of each dB grid line at the columns xs, is
    25 levels or more from the background's color and has less color than it, ROW_GREY (a thin line in a JPEG gets
    the color of the background around it: gray dB grid lines on the cream page of the look-alike were 0 to 21 levels
    between their channels, the page 21, the website's usual dB grid lines 21 to 39, its soft bands 21 to 29)."""
    bg = np.asarray(t.bg, np.float32)
    picks = []
    for r in rows:
        ri = int(round(r))
        if 1 <= ri < t.H - 1:
            part = t.px[ri - 1:ri + 2, xs].astype(np.float32)
            picks.append(part[((part - bg) ** 2).sum(2).argmax(0), np.arange(len(xs))])
    if not picks:
        return False
    rc = np.median(np.concatenate(picks), axis=0)
    return float(np.sqrt(((rc - bg) ** 2).sum())) >= 25 and float(rc.max() - rc.min()) < max(
        ROW_GREY, float(bg.max() - bg.min()) - 3)


def second_line(best, others, lw, box):
    """True when one of the other lines that find_target followed (alone) is a second target line: SECOND_SHARE of
    the points of the best line or more, points in SECOND_TENTHS of the tenths of the grid's width or more (not the
    watermark or a word), and apart from the best line (less than half of its points within 2 line widths and 2 rows
    of the best line's row at that column, between its columns a straight line). Two targets on one graph: the line
    with the most points was the result, 16 dB off at all points with all checks passed (a scan: 113 of
    157 results more than 1 dB off)."""
    x0, width = box["x0"], max(1, box["x1"] - box["x0"])
    lx = np.array(sorted(best["line"]), float)
    ly = np.array([best["line"][int(x)] for x in lx])
    for g in others:
        ys = g["ys"]
        if len(ys) < SECOND_SHARE * len(best["ys"]):
            continue
        if len({min(9, max(0, int(10 * (x - x0) / width))) for x in ys}) < SECOND_TENTHS:
            continue
        # (the best line's row at each of its columns, and between them: a second follow() of the same line has
        # other columns; a thin line, 1000 px, was a second target line with half of its columns shared)
        gx = np.array(sorted(ys), float)
        dy = np.abs(np.array([ys[int(x)] for x in gx]) - np.interp(gx, lx, ly))
        if np.count_nonzero(dy <= 2 * lw + 2) < 0.5 * len(ys):
            return True
    return False


def line_width(t, seeds):
    """The width in rows of a thin line with no band beside it (a picture with only a target line: band() gives the
    width of a measurement's line): the median height of the run of drawn pixels at each seed of target_seeds, or 2
    with no seed."""
    hs = []
    for x, y in seeds:
        col = t.dbg[:, x] > INK * INK
        a = e = int(round(y))
        if not 0 <= a < t.H or not col[a]:
            continue
        while a > 0 and col[a - 1]:
            a -= 1
        while e < t.H - 1 and col[e + 1]:
            e += 1
        hs.append(e - a + 1)
    return float(np.median(hs)) if hs else 2.0


def line_alone(tg, lw, t, lo_c, hi_c, pw, hz_at, out_of, f1):
    """The checks of a target line that is the curve of the result (find_target's tg; lw: its width; the columns
    lo_c to hi_c of the grid, pw its width; hz_at(column from lo_c), out_of(side): words; f1: the first frequency).
    trace_curve: the share of the grid's width with the line, MIN_TRACED and MIN_IN_GRID as for a measurement. The
    gaps of a dashed line (ALONE_GAP or less) and the ends that find_target trims (target_ends, near the grid's edges)
    count as line; a part at an end where the line goes out of the grid at its top or bottom (out_parts: the line
    touches the top or bottom dB grid line where nothing is drawn past it, else the grid's first or last row) has no
    value, as for a measurement, and the columns of EXIT_CUT before it have no points (drop). trace_gaps: the longest
    part with no line, ALONE_GAP; a part out of the grid in the middle fails it. Returns {"checks", "out_words",
    "drop" (the columns with no points)}."""
    n = max(0, hi_c - lo_c)
    cols = np.array(sorted(x - lo_c for x in tg["ys"] if lo_c <= x < hi_c), int)
    inside = np.zeros(n, bool)
    if len(cols):
        inside[cols] = True
        for a, e in zip(cols[:-1], cols[1:]):
            if e - a - 1 <= ALONE_GAP * pw:  # (the gaps of a dashed line)
                inside[a:e] = True
    # where the line touches the grid's top or bottom edge (the dB grid line where nothing is drawn past it)
    line = tg["line"]
    lx = np.array(sorted(x for x in line if lo_c <= x < hi_c), int)
    touch = np.full(n, np.nan)
    if len(lx):
        ly = np.array([line[x] for x in lx])
        rows = sorted(h["pos"] for h in t.h_lines)
        top_e, bot_e = float(t.box["y0"]), float(t.box["y1"])
        if len(rows) >= 2:
            top_e = rows[0] if ly.min() >= rows[0] - 2 else top_e
            bot_e = rows[-1] if ly.max() <= rows[-1] + 2 else bot_e
        touch[lx - lo_c] = np.where(ly - lw / 2 <= top_e + 1.5, -1, np.where(ly + lw / 2 >= bot_e - 1.5, 1, 0))
    if len(cols):
        room = tg["fade"] + max(3, int(math.ceil(TARGET_END * pw))) + 2  # (the faded ends)
        if cols[0] <= room:
            inside[:cols[0]] = True
        if n - 1 - cols[-1] <= room:
            inside[cols[-1]:] = True
    ends, middle = out_parts(inside, touch)
    # the columns next to an end out of the grid (EXIT_CUT of the width): no points there (the line steep to the edge,
    # and follow() went onto gray text there: 2.70 dB at 3 points, out at the top at 14.8 kHz, 1000 px, PNG)
    cut = max(3, int(math.ceil(EXIT_CUT * pw)))
    drop = set()
    for a, e, _side, _e0, _e1 in ends:
        near = cols[(cols >= e) & (cols < e + cut)] if a == 0 else cols[(cols < a) & (cols >= a - cut)]
        drop.update(int(x) + lo_c for x in near)
    cols = np.array([x for x in cols if x + lo_c not in drop], int)
    got = float(inside.mean()) if n else 0.0
    gone = sum(q[1] - q[0] for q in ends + middle) / n if n else 0.0
    mid = sum(q[1] - q[0] for q in middle) / n if n else 0.0
    pct = min(100, int(got * 100))
    curve_ok = got + gone >= MIN_TRACED and got + mid >= MIN_IN_GRID
    words = []
    for a, e, side, e0, e1 in ends:
        if a == 0:
            first = int(cols[cols >= e][0]) if (cols >= e).any() else e
            words.append(f"From {fmt_hz(f1)} to {hz_at(e1)}, the target curve goes {out_of(side)} the grid. Traced "
                         f"from {hz_at(first)}.")
        else:
            last = int(cols[cols < a][-1]) if (cols < a).any() else a - 1
            words.append(f"At {hz_at(e0)}, the target curve goes {out_of(side)} the grid. Traced to {hz_at(last)}.")
    words = sentences(words)
    checks = [Check("trace_curve", curve_ok, sentences([f"The target line is on {pct} % of the width of the grid."
                                                        if curve_ok else
                                                        f"Target curve covers only {pct}% of the grid width", words]))]
    on = np.flatnonzero(inside)
    gap = int(np.diff(on).max()) - 1 if len(on) > 1 else 0
    if middle:
        a, e, side, _t0, _t1 = middle[0]
        checks.append(Check("trace_gaps", False, f"Between {hz_at(a - 1)} and {hz_at(e)}, the target curve goes "
                            f"{out_of(side)} the grid and can't be traced"))
    else:
        fine = gap <= ALONE_GAP * pw
        # ("{n}-pixel": an adjective, the same form for one pixel)
        checks.append(Check("trace_gaps", fine, "All of the target line is traced." if fine
                            else f"Missed a {gap}-pixel gap in the target curve"))
    return {"checks": checks, "out_words": words, "drop": drop}


# ---------------------------------------------------------------- the words of the checks (what the user reads)
def _count(n, one, more):
    return f"{n} {one if n == 1 else more}"


def _agree_words(n, m, what, more="", ok=True):
    """'3 frequency labels match the grid, and 1 doesn't.' (a count of one in the singular; more: words after "the
    grid"). Not ok (labels_ok): 'Only 2 ... Need at least 3 matching labels.', or with too many against, '... Too
    many mismatched labels.'"""
    s = _count(n, f"{what} label matches", f"{what} labels match") + " the grid" + more
    s += f", and {m} {'doesn' if m == 1 else 'don'}'t." if m else "."
    if ok:
        return s
    if n < MIN_LABELS:
        return f"Only {s} Need at least {MIN_LABELS} matching labels."
    return s + " Too many mismatched labels."


def traced_range_words(pts, f1, f2):
    """3 Save's sentence for a target line alone with no end out of the grid: the first and the last traced frequency
    of its points pts [(Hz, dB)], when one of them is not at its end of the frequency axis f1 to f2 (in the words of
    fmt_hz); else "". (The line has no points under a label or where the website fades it, and the app makes no
    values there. The real picture: 24.1 Hz to 18.5 kHz; its line shows from 20 Hz to 20 kHz.)"""
    if pts and (fmt_hz(pts[0][0]) != fmt_hz(f1) or fmt_hz(pts[-1][0]) != fmt_hz(f2)):
        return f"Target traced from {fmt_hz(pts[0][0])} to {fmt_hz(pts[-1][0])}"
    return ""


def db_range_check(lo, hi, target):
    """axes_db_range for the dB axis lo to hi: usual for a graph of an IEM or headphone (DB_LOWEST to DB_HIGHEST), or
    with target, for a graph of a target (from DB_TARGET_LOWEST: a website shows a target around 0 dB)."""
    usual = DB_MIN_SPAN <= hi - lo and (DB_TARGET_LOWEST if target else DB_LOWEST) <= lo and hi <= DB_HIGHEST
    return Check("axes_db_range", usual, f"Detected dB range is {lo:g} to {hi:g} dB." + (
        "" if usual else " Unusual range for a target graph." if target
        else " Unusual range for an IEM or headphone graph."))


def axes_words(checks, db_axis):
    """1 Axes' note after the automatic read: with both axis checks OK (the frequency axis is then always 20 Hz to
    20 kHz) and the dB axis db_axis (lo, hi), "Axes: 20 Hz to 20 kHz, -10 to 30 dB"; else the reasons of the two
    checks (the window shows the first failed check's message there in place of these words: an axis check that
    fails is always the first failed check, as the axes' checks come first)."""
    got = [c for c in checks if c.name in ("axes_hz_range", "axes_db_range")]
    if db_axis and len(got) == 2 and all(c.ok for c in got):
        return f"Axes: 20 Hz to 20 kHz, {db_axis[0]:g} to {db_axis[1]:g} dB"
    return sentences([c.reason for c in got])


# trace_kind: the kind of curve in the picture against the kind of the website's entry (auto_read's want)
KIND_TARGET = "The image has a target line and no measurement curve."
KIND_TARGET_BESIDE = "The image has a target line and a measurement curve. The app traced only the target line."
KIND_NOT_TARGET = "Hide the measurement curve on the graph to trace the target alone"
# trace_single of a target line alone (find_target's "second")
ONE_TARGET = "The image has one target line."
MORE_TARGETS = "Multiple target curves found. Show only one target on the graph."
# trace_curve when the picture has no measurement in a strong color: for no entry or an entry of a measurement (one
# more sentence when the app found a gray line), and for an entry of a target
NO_STRONG_CURVE = "No colored measurement curve found"
ONLY_GREY_LINE = "If only a target is shown, enable the measurement on the graph"
NO_TARGET_LINE = "No target curve found"


def _read_labels(fn, rgb, ocr_words, plot):
    """fn(rgb, ocr_words, plot) (read_hz or read_db), with the text reader's errors caught. Returns (result, why_not):
    why_not None when the labels were read; else the words after "Couldn't read ... labels." ("" with no
    text reader; the user text of ocr.Unavailable as a sentence of its own; a fixed sentence for other errors)."""
    if ocr_words is None:
        return None, ""
    try:
        return fn(rgb, ocr_words, plot), None
    except ocr.Unavailable as e:
        why = str(e).strip()
        return None, (" " + why[:1].upper() + why[1:] + ("" if why.endswith((".", "!", "?")) else ".")) if why else ""
    except Exception:  # noqa: BLE001 - any other error of the text reader: a fixed reason, no error
        return None, " Windows OCR returned an error"


# ---------------------------------------------------------------- all of it
def auto_read(rgb, ocr_words=None, jpeg=False, name="Traced graph", want=None):
    """read_once, and more reads until one passes all checks, has a measurement, and its band lost no channel
    (band()'s cut "lost" 0: with a wide limit a channel lost at a steep part was not seen as lost, 1.4 dB off at 2
    points with all checks passed, 1200 px, JPEG 30): that read is the result, else the first one. When only the
    curve's checks fail (trace_curve, trace_gaps, trace_steps; not after a target line alone): with each of
    COVER_OFF_WIDE in place of COVER_OFF, then with each limit of LOOSE_READS, then with each of those and
    COVER_OFF_WIDE's first value. When it is a target line alone and only trace_single fails (a second line: a pale
    measurement): with each of PALE_AGAIN. The text reader reads each part of the picture once for all reads. (A
    picture that fails is read up to 10 times: 2400 px took 10 s for 4 reads in place of 4 s for one.)"""
    memo = {}

    def words(a):
        key = (a.shape, hash(a.tobytes()))
        if key not in memo:
            memo[key] = ocr_words(a)
        return memo[key]
    first = read_once(rgb, ocr_words and words, jpeg, name, want)
    failed = {c.name for c in first.checks if not c.ok}
    if first.target_only and failed == {"trace_single"}:
        ways = [{"pale": v} for v in PALE_AGAIN]
    elif first.ok or first.target_only or failed - {"trace_curve", "trace_gaps", "trace_steps"}:
        return first
    else:
        ways = [{"beside": v} for v in COVER_OFF_WIDE] + [{"loose": {k: v}} for k, v in LOOSE_READS] + \
            [{"loose": {k: v}, "beside": COVER_OFF_WIDE[0]} for k, v in LOOSE_READS if COVER_OFF_WIDE]
    for way in ways:
        seen = dict(way)
        second = read_once(rgb, ocr_words and words, jpeg, name, want, seen)
        b = seen.get("band")
        if second.ok and not second.target_only and b and not b["cut"]["lost"]:
            return second
    return first


def read_once(rgb, ocr_words=None, jpeg=False, name="Traced graph", want=None, wide=None):
    """A picture of a graph from a CrinGraph website (the whole page or the graph only; H x W x 3 uint8, already
    scaled to trace_core.MAX_PIXELS) read with no help: see the module's docstring. ocr_words: ui.ocr.words, or None
    (no label is read); an error from it (ocr.Unavailable) becomes a reason. The caller's array is not changed.
    want: the kind of the website's entry ("target", "measurement") or None (a picture of the user: either kind).
    Never raises for a picture that is not a graph (also None, or an array of 1, 2 or 4 dimensions): the check
    "axes_plot" fails, and the Tracer has the whole picture, loaded as Tracer.load does. Returns AutoRead(ok, tracer,
    checks, curve, target, points, target_points, plot, seconds, out_words, target_only): ok when every check passes;
    tracer: a new Tracer (never None); checks: [Check(name, ok, reason)]; curve: tracer.curves[0] when it has data;
    target: the curve marked "target" or None (also None when the curve is on less than MIN_TRACED of the grid,
    unless it is out of the grid only at its ends and passes trace_curve); points and
    target_points: [(Hz, dB)] or None (the dB axis is not known); plot: the crop's box in the picture {"x0", "y0",
    "x1", "y1"} or None; out_words: the sentences of trace_curve about an end of the curve out of the grid ("At 18.7
    kHz, a channel curve goes below the grid. Traced to 17.8 kHz."), or "";
    for a target line alone with no end out of the grid, "Target traced from 24.1 Hz to 18.5 kHz"
    when the line does not reach an end of the frequency axis. target_only: the curve is the target line alone (item
    7 of the module's docstring): its label is "Target" and it has the mark "target"; target and target_points are
    None.
    wide: None, or a dict for auto_read's other reads: "beside" is band()'s limit in place of COVER_OFF, "loose"
    is band()'s and height_steps' (one of LOOSE_READS), "pale" is measurement_colour's; the band goes to "band"
    (None with no measurement; not there when the grid was not found).
    Runs in the caller's thread and touches no window."""
    t0 = time.perf_counter()
    try:
        rgb = np.asarray(rgb)
        if rgb.ndim == 3 and rgb.shape[2] > 3:
            rgb = rgb[..., :3]  # (RGBA: the color channels)
        rgb = np.ascontiguousarray(rgb, np.uint8)
    except (TypeError, ValueError):
        rgb = np.zeros((0, 0, 3), np.uint8)  # (None, or no array of numbers: not a picture)
    checks = []

    def add(key, ok, text):
        checks.append(Check(key, bool(ok), text))

    def result(t, curve=None, target=None, points=None, target_points=None, crop=None, out_words=""):
        return AutoRead(all(c.ok for c in checks), t, checks, curve, target, points, target_points, crop,
                        time.perf_counter() - t0, out_words)

    plot = find_plot(rgb)
    if not plot["ok"]:
        add("axes_plot", False, "No graph grid found" if plot["why"] == "grid"
            else "Grid lines don't match the expected graph layout")
        t = Tracer()
        if rgb.ndim == 3 and rgb.shape[2] == 3 and rgb.shape[0] and rgb.shape[1]:
            t.load(rgb.copy(), name, jpeg)
        return result(t)
    H, W = rgb.shape[:2]
    fit = plot["fit"]
    pw = plot["x1"] - plot["x0"]
    # the part of the picture to keep: the grid, with its labels below and a small margin
    mx, below = 0.05 * pw, max(18.0, 0.07 * pw)
    cx0, cy0 = max(0, int(plot["x0"] - mx)), max(0, int(plot["y0"] - 0.04 * pw))
    cx1, cy1 = min(W, int(math.ceil(plot["x1"] + mx)) + 1), min(H, int(math.ceil(plot["y1"] + below)) + 1)
    crop_box = {"x0": cx0, "y0": cy0, "x1": cx1, "y1": cy1}
    add("axes_plot", True, f"The app found the graph in the image. Its grid is {round(pw)} pixels wide.")
    lim = max(1.0, 0.002 * pw)
    good_lines = sum(1 for e in fit["resid"] if e <= lim)
    grid_ok = (fit["hits"] >= 22 or fit.get("few")) and fit["err"] <= lim
    add("axes_grid", grid_ok,
        f"{fit['hits']} of 25 frequency grid lines are in the positions of a graph from the website." if grid_ok
        else f"Found only {good_lines} of 25 expected frequency grid lines")

    # the labels (on the whole picture: the positions are those of find_plot), each axis in its own try: an error at
    # the dB labels does not lose the frequency labels
    hz, hz_not = _read_labels(read_hz, rgb, ocr_words, plot)
    db, db_not = _read_labels(read_db, rgb, ocr_words, plot)
    shift = hz["shift"] if hz else None
    n_agree = len(hz["agree"]) if hz and shift is not None else 0
    n_against = hz["against"] if hz and shift is not None else 0
    hz_ok = labels_ok(n_agree, n_against)
    if hz_not is not None:
        add("axes_hz_labels", False, "Couldn't read frequency labels." + hz_not)
    elif not n_agree:
        add("axes_hz_labels", False, "Couldn't read frequency labels. Try a larger image.")
    else:
        add("axes_hz_labels", hz_ok, _agree_words(n_agree, n_against, "frequency", ok=hz_ok))
    k10 = 10.0 ** shift if hz_ok else 1.0
    f1, f2 = 20 * k10, 20000 * k10
    if not hz_ok:
        # (no words: the check fails only with axes_hz_labels, which fails before it and
        # gives the cause; 1 Axes shows the values of the blue lines)
        add("axes_hz_range", False, "")
    elif shift == 0:
        add("axes_hz_range", True, "The frequency axis is 20 Hz to 20 kHz.")
    else:
        add("axes_hz_range", False, f"Detected frequency range is {fmt_hz(f1)} to {fmt_hz(f2)}; expected 20 Hz to "
            "20 kHz")

    rows = sorted(q[0] for q in plot["hy"])
    d_at, db_slope, db_words = None, None, []
    if db and len(db["pairs"]) >= 2:
        pr = db["pairs"]
        v0, db_slope = db["v0"], db["k"]
        d_at = lambda p: v0 + db_slope * p
        db_words = [q["w"] for q in pr]
        db_ok = labels_ok(len(pr), db["against"])
        add("axes_db_labels", db_ok,
            _agree_words(len(pr), db["against"], "dB", f" ({abs(db['step']):g} dB per grid line)", db_ok))
    elif db and db.get("single") and len(rows) >= 2:
        q, gap = db["single"], float(np.median(np.diff(rows)))
        db_slope = -5 / gap
        d_at = lambda p: q["v"] + db_slope * (p - q["p"])
        db_words = [q["w"]]
        add("axes_db_labels", False, "Only one dB label read; assumed 5 dB per grid line")
    elif db and db.get("rows", 0) >= 2:
        add("axes_db_labels", False, "Detected dB labels don't match each other")
    elif db_not is not None:
        add("axes_db_labels", False, "Couldn't read dB labels." + db_not)
    else:
        add("axes_db_labels", False, "Couldn't read dB labels. Try a larger image.")
    db_axis = None  # ((lo, hi): the dB axis, for the target line alone)
    if d_at and len(rows) >= 2:
        lo, hi = round(d_at(rows[-1]), 2) + 0.0, round(d_at(rows[0]), 2) + 0.0  # (+ 0.0: no "-0")
        db_axis = lo, hi
        # (an entry of a target: the range and the words of a graph of a target, also when the read fails)
        checks.append(db_range_check(lo, hi, want == "target"))
    else:
        d_at = None
        # (no words: the check fails only with axes_db_labels, which fails before it
        # and gives the cause: read_db gives no labels for fewer than 3 dB grid lines)
        add("axes_db_range", False, "")

    # the Tracer's state, on the part of the picture with the graph
    t = Tracer()
    t.load(np.array(rgb[cy0:cy1, cx0:cx1], np.uint8, copy=True), name, jpeg)
    lx, ly = (lambda x: x - cx0), (lambda y: y - cy0)
    tick_px = [lx(fit["a"] + fit["b"] * v) for v in LOGT]
    line = lambda p: {"pos": float(p), "a": int(math.floor(p)), "b": int(math.ceil(p))}
    t.v_lines = [line(p) for p in tick_px]
    t.h_lines = [line(ly(r)) for r in rows]
    t.grid_x = [{"p": float(p), "v": f * k10} for p, f in zip(tick_px, TICKS)]
    t.box = {"x0": int(round(tick_px[0])), "x1": int(round(tick_px[-1])), "y0": int(ly(plot["y0"])),
             "y1": int(ly(plot["y1"]))}
    t.cal.update(x1=tick_px[0], x2=tick_px[-1])
    t.v.update(f1=f"{f1:g}", f2=f"{f2:g}", every=True)
    if len(rows) >= 2:
        t.cal.update(y1=ly(rows[0]), y2=ly(rows[-1]))
        if d_at:
            t.v.update(d1=f"{round(d_at(rows[0]), 2):g}", d2=f"{round(d_at(rows[-1]), 2):g}")
    # (the green boxes of the window: the labels that the app used, in the crop's coordinates)
    used = [q["w"] for q in (hz or {}).get("words", [])] + db_words
    t.label_words = [dict(w, x0=lx(w["x0"]), x1=lx(w["x1"]), y0=ly(w["y0"]), y1=ly(w["y1"])) for w in used]
    t.axis_note = t.detect_note = axes_words(checks, db_axis)
    t.fit_settings()

    # traced columns between the first and the last tick; and the columns where the curve is out of the grid (out_parts)
    ca, cb = int(math.ceil(tick_px[0])), int(math.floor(tick_px[-1]))
    lo_c, hi_c = max(0, ca), min(t.W, cb + 1)
    hz_at = lambda c: fmt_hz(20 * k10 * 10 ** ((c + lo_c + cx0 - fit["a"]) / fit["b"]))  # noqa: E731
    out_of = lambda side: "above" if side < 0 else "below"  # noqa: E731
    n_axes = len(checks)  # (the checks of the axes: the same for the target line alone)

    def target_alone(tg, lw):
        """The target line as the curve of the result (line_alone's checks). Returns (checks, points, out_words): the
        tracer has the line as its only curve, "Target", marked "target"."""
        got = line_alone(tg, lw, t, lo_c, hi_c, pw, hz_at, out_of, f1)
        curve = t.curves[0]
        t.curves[:] = [curve]
        t.cur = 0
        curve["ys"][:] = np.nan
        for gx, gy in tg["ys"].items():
            if gx not in got["drop"]:
                curve["ys"][gx] = gy
        tg["hidden"] |= got["drop"]
        curve.update(label="Target", colour=tg["colour"], target=True)
        points = None
        if t.calib():
            k = t.calib()
            try:
                # (no points where the band hides the line, or across a long part with no line: find_target)
                points = [(f, v) for f, v in t.points(curve["ys"])[0]
                          if int(round(k.x_at(f))) not in tg["hidden"]] or None
            except ValueError as e:
                got["checks"].append(Check("trace_points", False, str(e)))
        return got["checks"], points, got["out_words"]

    def as_target(tg, lw, beside=None):
        """The result for the target line alone: the axes' checks, trace_kind, trace_single (find_target's "second":
        a second target line), then line_alone's checks. beside: True when the picture has a measurement too (an
        entry of a target: trace_kind's words)."""
        checks[n_axes:], (more, pts, words) = [], target_alone(tg, lw)
        if db_axis:  # (the dB axis of a graph of a target: also around 0 dB, DB_TARGET_LOWEST)
            checks[:] = [db_range_check(*db_axis, True) if c.name == "axes_db_range" else c for c in checks]
            t.axis_note = t.detect_note = axes_words(checks, db_axis)
        checks.append(Check("trace_kind", True, KIND_TARGET if beside is None else KIND_TARGET_BESIDE))
        one = not tg.get("second")
        checks.append(Check("trace_single", one, ONE_TARGET if one else MORE_TARGETS))
        checks.extend(more)
        if not words:  # (an end out of the grid: its own words tell where the app traced the line)
            words = traced_range_words(pts, f1, f2)
        return AutoRead(all(c.ok for c in checks), t, checks, t.curves[0], None, pts, None, crop_box,
                        time.perf_counter() - t0, words, True)

    # the measurement: the band of its color, and the middle of the band
    mc = measurement_colour(rgb, plot, wide and wide.get("pale"))
    b = band(rgb, plot, plot["bg"], mc["colour"], 1 / abs(db_slope) if d_at and db_slope else None,
             wide and wide.get("beside"), wide and wide.get("loose")) if mc else None
    if wide is not None:
        wide["band"] = b
    if not b or not np.isfinite(b["top"]).any():
        # no measurement: a picture with only a target line (a target of the website), or no curve
        nan = np.full(t.W, np.nan)
        lw = line_width(t, target_seeds(t, nan, nan, 2.0)[:40])
        tg = find_target(t, nan, nan, lw, alone=True)
        grey = bool(tg) and not tg["strong"]
        # (an entry of a measurement: no line alone is the result, as before the target line alone. A gray line of a
        # measurement that the app cannot read was traced as "Target", and the words told that it had only a target)
        if grey and want != "measurement":
            return as_target(tg, lw)
        add("trace_curve", False, NO_TARGET_LINE if want == "target" else
            sentences([NO_STRONG_CURVE, ONLY_GREY_LINE if grey else ""]))
        # (an entry of a measurement and a gray line alone: the status line shows only the first failed check. For
        # the website's graph of a target, that was axes_db_range (-20 dB to 20 dB), and the user did not see that the
        # graph showed only a target: that check gets the sentence too. The user approved this rule for
        # now)
        first = next(i for i, c in enumerate(checks) if not c.ok)
        if grey and checks[first].name != "trace_curve":
            checks[first] = checks[first]._replace(reason=sentences([checks[first].reason, ONLY_GREY_LINE]))
        return result(t, crop=crop_box)
    xs = np.arange(len(b["mid"])) + b["x0"] - cx0
    keep = (xs >= 0) & (xs < t.W)

    def crop_cols(a, dy=-cy0):
        out = np.full(t.W, np.nan)
        out[xs[keep]] = a[keep] + dy
        return out
    top, bot, c1, c2 = crop_cols(b["top"]), crop_cols(b["bot"]), crop_cols(b["c1"]), crop_cols(b["c2"])
    runs = crop_cols(b["runs"].astype(float), 0)
    lw = b["lw"]
    curve = t.curves[0]
    curve["ys"][:] = crop_cols(b["mid"])
    curve["colour"] = tuple(int(round(v)) for v in mc["colour"])
    curve["label"] = "Average"
    inside = np.isfinite(curve["ys"][lo_c:hi_c])
    touch = crop_cols(b["touch"].astype(float), 0)[lo_c:hi_c]
    ends, middle = out_parts(inside, touch, b["clip"])
    got = float(inside.mean()) if len(inside) else 0.0
    # (the parts out of the grid in the middle too: there trace_gaps fails with its own reason, and the user reads it)
    gone = sum(q[1] - q[0] for q in ends + middle) / len(inside) if len(inside) else 0.0
    # (and for MIN_IN_GRID: a wide part out of the grid in the middle made trace_curve fail first, and the status line
    # did not show the true reason, the reason of trace_gaps; trace_gaps always fails with such a part)
    mid = sum(q[1] - q[0] for q in middle) / len(inside) if len(inside) else 0.0
    pct = min(100, int(got * 100))
    curve_ok = got + gone >= MIN_TRACED and got + mid >= MIN_IN_GRID
    out_words = []  # (the sentences about the ends out of the grid: trace_curve's reason, and 3 Save's note)
    for a, e, side, e0, e1 in ends:
        if a == 0:
            out_words.append(f"From {fmt_hz(f1)} to {hz_at(e1)}, a channel curve goes {out_of(side)} the grid. "
                             f"Traced from {hz_at(e)}.")
        else:
            out_words.append(f"At {hz_at(e0)}, a channel curve goes {out_of(side)} the grid. Traced to {hz_at(a - 1)}.")
    out_words = sentences(out_words)
    add("trace_curve", curve_ok, sentences([f"The curve is on {pct} % of the width of the grid." if curve_ok else
                                            f"Curve covers only {pct}% of the grid width", out_words]))
    cols = np.flatnonzero(inside)
    ys = curve["ys"][lo_c:hi_c]
    px_db = 1 / abs(db_slope) if d_at and db_slope else None
    drawn = np.isfinite(crop_cols(b["full_top"])[lo_c:hi_c])  # (a band there before band()'s cuts)
    gap = 0
    for i in range(len(cols) - 1):
        g = int(cols[i + 1] - cols[i]) - 1
        if MAX_GAP * pw < g <= GAP_STRAIGHT * pw and drawn[cols[i] + 1:cols[i + 1]].all() and \
                straight_gap(ys, int(cols[i]), int(cols[i + 1]), lw, px_db):
            continue
        gap = max(gap, g)
    if middle:
        a, e, side, _t0, _t1 = middle[0]
        add("trace_gaps", False, f"Between {hz_at(a - 1)} and {hz_at(e)}, a channel curve goes {out_of(side)} the "
            "grid and can't be traced")
    else:
        # ("{n}-pixel": an adjective, the same form for one pixel)
        add("trace_gaps", gap <= MAX_GAP * pw, "All of the curve is traced." if gap <= MAX_GAP * pw else
            f"Missed a {gap}-pixel gap in the curve")
    traced = np.flatnonzero(np.isfinite(top))
    # the difference between the channels at each column: where they are apart (two lines), the distance between the
    # middles of the two lines (the same for either channel the higher one: the edges of a lighter line are thinner);
    # where they touch (one line), the band's height over one line's width (lw: the 10th percentile of the first
    # line's width, from band)
    apart = np.where(runs[traced] >= 2, c2[traced] - c1[traced], np.clip((bot - top)[traced] - lw, 0, None))
    if d_at:
        e90 = round(float(np.percentile(apart, 90)) * abs(db_slope), 1)
        add("trace_band", e90 <= MAX_BAND_DB,
            f"The difference between the left and right curves is {e90:.1f} dB or less on most of the curve."
            if e90 <= MAX_BAND_DB
            else f"Left/right difference is {e90:.1f} dB. The image may contain multiple measurements.")
    else:
        # (no words: with no dB axis, axes_db_labels failed before this check and gives
        # the cause)
        add("trace_band", False, "")
    steps = height_steps(b, wide and wide.get("loose"))
    if steps:
        at = fmt_hz(20 * k10 * 10 ** ((steps[0][0] - fit["a"]) / fit["b"]))
        add("trace_steps", False, f"Sudden left/right jump at {at}. Colored text or a missed channel curve may cause "
            "this.")
    else:
        add("trace_steps", True, "The difference between the left and right curves has no sudden steps.")
    # a second line: the target line (gray), or one more measurement (a strong color: not one device)
    tg = find_target(t, crop_cols(b["full_top"]), crop_cols(b["full_bot"]), lw)
    target = None
    # (no target line when the curve is on less than MIN_TRACED of the grid, as before the parts out of the grid: a dB
    # axis of 55 to 85 dB, the curve out of the grid at 7.4 kHz, gave a target 6.6 dB off at 29 points that followed
    # its own name, known limit 9. But a target stays when the curve passes trace_curve (MIN_IN_GRID) and is out of
    # the grid only at its ends: a bass roll-off under the grid, 94 % of the width, lost targets 0.03 to 0.16 dB off.
    # (A rule that also asked for the target line on both sides of each end kept none of them: the target line stops
    # before the high end.) tg stays for trace_single: a strong line is one more measurement)
    if tg and not tg["strong"] and (got >= MIN_TRACED or curve_ok and not middle):
        target = t.new_curve(1)
        target.update(label="Target", colour=tg["colour"], target=True)
        for gx, gy in tg["ys"].items():
            target["ys"][gx] = gy
        t.curves.append(target)
    single = mc["second"] < 0.5 and not (tg and tg["strong"]) and b["apart"] < 0.2
    add("trace_single", single, "The image has one measurement." if single else
        "Multiple measurements detected; traced the most prominent one")
    points = target_points = None
    if t.calib():
        try:
            points = t.points(curve["ys"])[0]
        except ValueError as e:
            add("trace_points", False, str(e))
        if target is not None:
            try:
                # (no points where the band hides the target line: points() would join its two sides with a straight
                # line there)
                k = t.calib()
                target_points = [(f, v) for f, v in t.points(target["ys"])[0]
                                 if int(round(k.x_at(f))) not in tg["hidden"]] or None
            except ValueError:
                target_points = None  # (the target is not a part of the checks)
    if want == "target":
        # (an entry of a target: the target line alone is the result when its own checks pass, also beside the
        # measurement; else the user removes the measurement from the website's graph and makes a new picture. The
        # line found again as a line alone: its faded ends and its parts on a dB grid row keep their points; the band
        # hides it where it is near)
        # (without the target curve of the tracer: follow() leaves out the runs on the other curves)
        kept, t.curves[:] = t.curves[:], [c for c in t.curves if not c.get("target")]
        ta = None
        if tg:
            ftop, fbot = crop_cols(b["full_top"]), crop_cols(b["full_bot"])
            # (the width of the target line itself, not of the measurement's line: band()'s lw)
            tw = line_width(t, target_seeds(t, ftop, fbot, lw)[:40])
            ta = find_target(t, ftop, fbot, tw, alone=True)
        t.curves[:] = kept
        if ta and not ta["strong"] and all(c.ok for c in line_alone(ta, tw, t, lo_c, hi_c, pw, hz_at, out_of,
                                                                     f1)["checks"]):
            return as_target(ta, tw, beside=True)
        checks.insert(n_axes, Check("trace_kind", False, KIND_NOT_TARGET))
    return result(t, curve if Tracer.has_data(curve) else None, target, points, target_points, crop_box, out_words)
