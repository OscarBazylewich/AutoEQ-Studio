"""Trace a graph image (AutoEQ Local's tracer window, natively; the workings are ui/trace_core.py): a picture of a
frequency-response graph (a maker's sheet, a review's screenshot) becomes a measurement or a target.

- the picture (open, drop or paste it): the four calibration lines (red: dB, blue: Hz) dragged onto grid lines, the
  traces drawn over it, zoom (wheel, + / -, Show all) and move (Move, Space or the right button); the Hz and dB under
  the pointer
- the side: Automatic settings (switch, About these settings), 1 Axes (the four values, Align with grid lines, Follow
  all grid lines, Find axes again, Read labels), 2 Trace (Trace automatically; Curves: the curves with their
  names, Add a curve; Trace manually: Click curve, Draw, Erase, Move, then Smooth, Undo, Redo, Clear; Line
  settings: Color tolerance, Dashed or dotted line),
  3 Save (Name, Points per octave, "The graph shows": the type of the graph, SHOWS, and for the 2 types with a
  difference from a target "Target of the graph"; the range; one add button whose name follows the type, Add as
  measurement or Add as target; Save .txt…; Add the target line as target…, shown only with a target line that the
  automatic read found; a gray line that tells what the add does for the type, what_words)
- keys: T D E H tools, A Trace automatically, S Smooth, F Show all, + - zoom, Delete clears, Ctrl+Z / Ctrl+Shift+Z
  / Ctrl+Y, arrows move a selected line (Shift: 10 px), Ctrl+V pastes a picture; a key of a tab's control shows that tab
  first (the tools, A, S, Delete, Undo and Redo: 2 Trace; the arrows: 1 Axes). While the automatic read runs, no key
  changes the tracer (only Ctrl+V: a new picture), and the picture and the side take no input.
- the message line (what the tracer did; empty otherwise) under the side, in sight on every tab; a message about a
  step that ended (say) while a picture loads or the automatic read runs ends with the words of that wait; behind a
  message box (box: an error of the picture, the disk or the service, and a question), nothing or the wait's words
  show in place of such a message; what to do first before an add or a save, and the gaps after one, in a bubble at
  the button (tell)
- the load of a picture (load_image): one of SYNC_PIXELS or less at once; a larger one in a thread (prepared: the scale,
  picture_mark, the stage's QImage and Tracer.load in a new Tracer, which Tracer.take then takes), while `loading` is
  True: the status line says so, and the picture, the side and Guide take no input. A load that Remove image drops
  before No to its question gives the status line its words of before the load again (IDLE for a message about a step
  that ended: say), or the read's while it operates (status_after_load). A new picture or Remove image meanwhile wins
  (load_token); a close meanwhile counts as a close after the picture came; an automatic read of the picture before that
  ends meanwhile waits for the load's end (late_read), and goes when the picture changes. In the thread, no one call
  keeps Python's lock for long (the window's thread waits for it): rgb_of draws in strips of STRIP_ROWS rows,
  stage_image copies with NumPy.
- a picture from a website (Find…'s Use on an entry that the app cannot download, ui/eq_page_files.py's
  trace_from_website): load_image(..., entry=) with its database entry (its words on one line: picture_wait's
  clean_entry). The name is the entry's with its tag; "The graph shows" goes to "A measurement" (a website's graph
  is not compensated), or to "A target line" for an entry from Find a target (select_shows);
  read_graph runs trace_core.auto_read in a thread and take_read takes its answer: all checks OK, 3 Save with the
  traced curve (and the target line, marked); else the tab of the first check that failed, with its reason. The add
  names the website in the file's first line and sends the entry as the source record (its rig). The entry belongs
  to the picture: it stays when the window closes, but a new picture after the close does not take it (kept_entry);
  Remove image and a new picture clear it. The same picture again (picture_mark: Ctrl+V after the screen copy, or the
  key two times or held, also after a close) while the tracer has its entry, nothing was added from it, and its read
  runs or ended (OK or not: the user's changes stay) changes nothing (the status line says so, and that the read
  continues while it operates). With Find… for a target ("Targets and measurements"), the entry has "as": "target",
  "The graph shows" goes to "A target line", so the add button is Add as target and 3 Save's note says to click it,
  until the user selects a different type or the picture changes (select_shows; the mark is not in the source
  record). A picture with only a target line (the read's target_only: its one curve "Target", marked): 3 Save's note
  says that the app traced the target, "The graph shows" goes to "A target line" (not for Find… for a measurement,
  "as": "measurement"), "A measurement" also adds it, and Add the target line as target… does not show. The read
  gets want, the entry's kind: "target" (the target line alone, also beside a measurement) or
  "measurement" (a gray line alone is not the curve: trace_curve fails, 2 Trace). A failed trace_kind, or a failed
  trace_single of a target line alone (two target lines), tells to copy a new picture. unadded_curves(): the curves
  that the user traced or changed and did not add (a new picture from a website stops for them; the automatic
  read's own curves do not count, but a curve of it is the user's work after users_work: a typed axis value, a moved
  line, a changed value of 3 Save …); changed_picture(): no curve, but users_work, also on a picture of the user (it
  stops too). The entry's words show as plain text (never rich text; the top row's tooltip too:
  picture_wait.plain_tip), and 3 Save's note has 80 characters of the name and of the site at most
  (picture_wait.heading_name: a long name does not make the side wider).
sample_image() draws AutoEQ Local's sample graph (an IEM's two channels and a dashed target) for checks and the tour.

The look is Windows 11's, as the rest of the app (2026-10-23): the picture on a card, the tools as one group, Windows
11's symbols beside the main actions' words; the window's own rules are theme_sheet.py's tracer part (by the
objectNames and the tr* properties set here). The tracer's marks on the picture keep their colours (the red and blue
lines, the green boxes: the Guide and Help name them): they're drawn on the graph's own picture, not on the app.
"""
import html
import math
import os

import numpy as np
import paths
from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QIcon, QImage, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QComboBox, QFileDialog, QFrame, QGridLayout,
                               QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QScrollArea, QSlider,
                               QStackedWidget, QStyle, QStyleOptionFrame, QToolButton, QVBoxLayout, QWidget)

import textfile
from ui import help_window, icons, placed, tasks, theme
from ui.forms import Fold, Limits, help_of
from ui import trace_core as tc
from ui.search_combo import SearchCombo
from ui.theme_sheet import CARD
from ui.window_parts import fit_to_screen

RED, BLUE, GREEN = "#d93025", "#1a73e8", "#16a34a"
STROKES = ["#ff00d4", "#00a8e8", "#ff8a00", "#8e44ff", "#00b35f", "#e6b800"]
# (the tools: key, name, tooltip. Click curve, Draw and Erase have no tooltip: the text survey, 2026-11-24, the
# Guide step Trace manually gives their keys T, D and E)
TOOLS = [("trace", "Click curve", ""),
         ("draw", "Draw", ""),
         ("erase", "Erase", ""),
         ("pan", "Move", "Pan image: drag, Space+drag, or right-drag (H)")]
TOOL_SYMBOLS = {"trace": "trace", "draw": "pen", "erase": "erase", "pan": "move"}  # (icons.GLYPHS' names)
# (the settings' width: room for 10.5 pt text and symbols. 528, not 500: 3 Save's row "Save from (Hz)" with two boxes
# as wide as "20000" and two tags "your value ↺" (now "custom ↺", which is narrower) needs 513 px, also with the side's
# scroll bar, 2026-11-11. 544, not
# 528: the longest choice of "The graph shows", "A measurement as the difference from a target", needs 286 px and had
# 280 px with the side's scroll bar, so it ended in "…" at the smallest size of the window; now 296 px, 2026-11-16.
# 534 is enough at a display scale of 100 % (the fourth choice, "A target line as the difference from a target",
# needs 264 px). The 10 px more are for larger scales: Windows' text measure (GDI) gives 291 px for the longest
# choice at 150 % and 200 % and 293 px at 24 px text (171 %), and a label column 2 to 3 px wider. Not measured in the
# app at those scales)
SIDE = 544
RADIUS = 8  # (the picture's card: a card's corners, as theme_sheet's)
# (the message line has no words of the selected tool: the text survey, 2026-11-24. Where the tool's words showed, the
# message line is empty now, IDLE)
IDLE = ""
# (the automatic read of a picture from a website: the picture is not a graph; the read stopped with an error)
# (NOT_GRAPH and CORRECT_STEP: the words of the whole message in the text survey, with their end periods; the survey's
# items of the two lines alone have none, but the message always shows them after the cause)
NOT_GRAPH = "Copy a new graph image and paste it here (Ctrl+V)."
NBSP = "\N{NO-BREAK SPACE}"  # (between a tab's number and its name: the name stays on one line)
READ_ERROR = f"Couldn't auto-trace this image. Complete 1{NBSP}Axes and 2{NBSP}Trace manually, then go to 3{NBSP}Save."
CORRECT_STEP = f"Fix this step, then go to 3{NBSP}Save."  # (after a check of the automatic read that is not OK)
READ_FAILED = "Couldn't auto-trace this image."  # (the start of the message after a check that is not OK)
# (a picture of more pixels than this loads in a thread: its load stopped the window for 286 ms at 3840 x 2160 and
# 580 ms at 16 MP; a smaller one loads at once, measured 40 ms or less, 2026-11-11: .claude/notes/benchmarks)
SYNC_PIXELS = 1_000_000
# (rgb_of draws the scaled picture in strips of this many rows: each draw keeps Python's lock for 10 ms or less, at
# 8000 x 6000 too; 256 rows took 42 ms in all at 6000 x 4000, one draw 40 ms, 2026-11-12)
STRIP_ROWS = 256
LOADING = "Opening image…"
READING = "Analyzing graph…"
HAS_PICTURE = "Image loaded"  # (the same picture of a website again: take_picture)
NO_CLIPBOARD = "No image on clipboard. Copy a graph image first."  # (Ctrl+V with no picture: here and the wait window)
# ("The graph shows": the types of graph, in the order of the list (also A to Z). One question in place of the list
# "Frequency response (not compensated)" / "Difference from <target>" and the two buttons Add as measurement and Add
# as target: the user did not know what the list was for, 2026-11-16. The fourth type is the list's "Difference from
# <target>" with Add as target of before: some graph websites show a target as the difference from a different target)
SHOWS = (("measurement", "A measurement"), ("difference", "A measurement as the difference from a target"),
         ("target", "A target line"), ("target_difference", "A target line as the difference from a target"))
DIFFERENCES = ("difference", "target_difference")  # (the types with "Target of the graph": the app adds that target)
AS_TARGET = ("target", "target_difference")  # (the types whose add button is Add as target)
# (a difference from a target with no target to add: the gray line of 3 Save, and the box of the add and of Save .txt…)
SELECT_TARGET = "Choose a target under “Target of the graph” to add it to the curve"
NO_TARGETS = "No targets available. Add one on Make an EQ via Find… or Add… next to Target."
IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg", ".jfif", ".webp", ".bmp", ".gif", ".tif", ".tiff")
IMAGES = "Images (*.png *.jpg *.jpeg *.jfif *.webp *.bmp *.gif *.tif *.tiff)"


def picture_mark(rgb):
    """A mark that is the same only for the same picture: its size and two checksums of all its pixels (CRC-32 and
    Adler-32: on the window's thread, measured 0.8 to 1.2 ms for 3840 x 2160, where blake2b took 28 to 31 ms)."""
    import zlib
    a = np.ascontiguousarray(rgb)
    return a.shape, zlib.crc32(a), zlib.adler32(a)


def clean_entry_of(entry):
    """picture_wait.clean_entry (looked up at the call: that module is the wait window's)."""
    from ui.picture_wait import clean_entry
    return clean_entry(entry)


def _no_focus(root):
    """Buttons and tick boxes that don't take the keyboard when clicked: Space stays the picture's (hold it to move
    the picture), as do the tracer's other keys. Text boxes, lists and sliders keep it."""
    for kind in (QPushButton, QCheckBox, QToolButton):
        for w in root.findChildren(kind):
            w.setFocusPolicy(Qt.NoFocus)


def _range_tip(line, allowed):
    """A value box's tooltip: its Help line (help_of), then "Allowed: …" on a line of its own. With no Help line
    (the text survey, 2026-11-24, removed the lines of Top, Bottom, Left, Right and Save from … to) only "Allowed:
    …", with no empty first line."""
    return "\n".join(p for p in (line, f"Allowed: {allowed}") if p)


def _box_help_key(key):
    """The Help key of a value box (d1, d2, f1, f2, fmin, fmax): the two boxes of Save from … to share "#tr-fmin".
    One function for the tooltip made with the box and the one put back after a bad value."""
    return "#tr-fmin" if key in ("fmin", "fmax") else f"#tr-{key}"


def _label(text="", role=None, wrap=True):
    lab = QLabel(text)
    lab.setWordWrap(wrap)
    if role:
        theme.mark(lab, role=role)
    return lab


class _Note(QLabel):
    """A muted note under a card's controls that takes no room while it says nothing (no empty row at the card's
    foot)."""

    def __init__(self):
        super().__init__("")
        self.setWordWrap(True)
        theme.mark(self, role="muted")
        self.hide()

    def setText(self, text):
        super().setText(text)
        self.setVisible(bool(text))


class _Elided(QLabel):
    """A one-line label that never widens its window: a text longer than its room is cut in its middle ("…"), the whole
    text in its tooltip and its name for a screen reader (the picture's name: a long file name made the tracer wider
    than the screen, 2026-11-10)."""

    def __init__(self):
        super().__init__("")
        # (a name from a website's list with "<b>" or "<img>" showed bold or a picture)
        self.setTextFormat(Qt.PlainText)
        self.whole = ""

    def setText(self, text):
        from ui.picture_wait import plain_tip  # (the tooltip shows the name's characters, as the label does)
        self.whole = text or ""
        self.setToolTip(plain_tip(self.whole))
        self.setAccessibleName(self.whole)
        self.updateGeometry()
        self._fit()

    def sizeHint(self):
        self.ensurePolished()
        return QSize(self.fontMetrics().horizontalAdvance(self.whole) + 4, super().sizeHint().height())

    def minimumSizeHint(self):
        self.ensurePolished()
        return QSize(min(self.sizeHint().width(), self.fontMetrics().horizontalAdvance("M…") * 4),
                     super().minimumSizeHint().height())

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._fit()

    def _fit(self):
        QLabel.setText(self, self.fontMetrics().elidedText(self.whole, Qt.ElideMiddle, max(0, self.width() - 2)))


class _RangeBox(QLineEdit):
    """A box of "Save from (Hz)": never narrower than its widest value, "20000", needs (at the smallest size of the
    window the side's scroll bar took its room, and the "to" box cut the first pixels of "20000", 2026-11-11). The
    width is the style's for that text, as QLineEdit's own size hint works it out."""
    WIDEST = "20000"

    def minimumSizeHint(self):
        s = super().minimumSizeHint()
        self.ensurePolished()
        opt = QStyleOptionFrame()
        self.initStyleOption(opt)
        tm, cm = self.textMargins(), self.contentsMargins()
        # (the text, 1 px for the cursor, QLineEdit's 2 px at each side, the text and contents margins)
        w = (self.fontMetrics().horizontalAdvance(self.WIDEST) + 1 + 4 + tm.left() + tm.right() + cm.left()
             + cm.right())
        need = self.style().sizeFromContents(QStyle.CT_LineEdit, opt, QSize(w, s.height()), self).width()
        return QSize(max(s.width(), need), s.height())


def _dot(colour, size=16):
    """A curve's coloured dot (its trace's colour on the picture), for the button that selects it."""
    pm = QPixmap(size * 2, size * 2)  # (drawn at twice the size: sharp at 125 % and 150 %)
    pm.setDevicePixelRatio(2)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(colour))
    p.drawEllipse(QRectF(size * 0.2, size * 0.2, size * 0.6, size * 0.6))
    p.end()
    return QIcon(pm)


def _name_curve_buttons(pick, delete, label, i):
    """A curve's dot and ✕ named with the curve's name for a screen reader ("Select curve L", "Remove curve L"), again
    when it's renamed: every row's were read alike ("Trace into this curve", "Delete this curve"), 2026-10-23. (✕ is
    Remove: Undo brings the curve back, .claude/notes/UI-RULES.md 10.)"""
    name = label or str(i + 1)
    pick.setAccessibleName(f"Select curve {name}")
    delete.setAccessibleName(f"Remove curve {name}")


def _symbol_only(button, name):
    """Windows 11's symbol `name` alone on a button (no words: its tooltip names it for a screen reader)."""
    button.setText("")
    theme.mark(button, trIcon=True)  # (theme_sheet's tracer part centres the symbol)
    icons.put(button, name)


def rgb_of(img):
    """A QImage as an RGB NumPy array (transparent parts on white), scaled down to MAX_PIXELS at most. The scale is
    drawn in strips of STRIP_ROWS rows of the result (a clip rectangle for each strip: the same pixels as one draw).
    One draw kept Python's lock for 40 ms at 6000 x 4000 and 50 ms at 8000 x 6000 (QPainter does not let it go), and
    the window's thread waited for it while a load ran in a thread, 2026-11-12. Each strip is made white first, in
    the same draw: one fill of all the new picture kept the lock for 8 ms at 16 MP)."""
    w, h = img.width(), img.height()
    k = min(1.0, math.sqrt(tc.MAX_PIXELS / max(1, w * h)))
    W, H = max(1, round(w * k)), max(1, round(h * k))
    out = QImage(W, H, QImage.Format_RGB888)
    white = QColor("white")
    for y in range(0, H, STRIP_ROWS):
        p = QPainter(out)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.setClipRect(0, y, W, min(STRIP_ROWS, H - y))
        p.fillRect(0, y, W, min(STRIP_ROWS, H - y), white)
        p.drawImage(QRectF(0, 0, W, H), img)
        p.end()
    a = np.frombuffer(out.constBits(), np.uint8, count=out.bytesPerLine() * H).reshape(H, out.bytesPerLine())
    return a[:, :W * 3].reshape(H, W, 3).copy()


def stage_image(rgb):
    """An RGB array (H x W x 3) as the QImage that the stage draws (its own copy of the pixels). NumPy copies the
    pixels into the new QImage: QImage.copy kept Python's lock for 10 ms at 16 MP, 2026-11-12."""
    h, w = rgb.shape[:2]
    out = QImage(w, h, QImage.Format_RGB888)
    dst = np.frombuffer(out.bits(), np.uint8, count=out.bytesPerLine() * h).reshape(h, out.bytesPerLine())
    np.copyto(dst[:, :w * 3], np.asarray(rgb, np.uint8).reshape(h, w * 3))
    return out


def prepared(qimg, name, jpeg, v, ta):
    """The slow part of a load, with no window (in a thread for a picture of more than SYNC_PIXELS): the picture as
    RGB (rgb_of), its picture_mark, the stage's QImage, and a new Tracer that loaded it, from copies of the window's
    values v and automatic settings ta (the window's Tracer.take then takes its state: the same state as a load in
    the window's Tracer). Returns {"rgb", "mark", "qimg", "tracer", "error"}: error is what Tracer.load raised."""
    import traceback
    rgb = rgb_of(qimg)
    t = tc.Tracer()
    t.v.update(v)
    t.ta.update(ta)
    out = {"rgb": rgb, "mark": picture_mark(rgb), "qimg": stage_image(rgb), "tracer": t, "error": None}
    try:
        t.load(rgb, name, jpeg)
    except Exception as e:  # noqa: BLE001 - a picture whose axes trip the reader: said by the window
        traceback.print_exc()
        out["error"] = e
    return out


def sample_image():
    """AutoEQ Local's sample graph (squiglink's style): an IEM's left and right channel and a dashed target. Returns
    (QImage, {"curves": [[(x, y)…] per channel], "target": [(x, y)…], "db": dB at a height, "hz": Hz at a column})."""
    inks = ["#e8743b", "#2f9e5b"]  # (not the traces' own colours, so a trace shows on top of its curve)
    Wd, Hd, L, R, T, B, lo, hi = 1200, 720, 96, 40, 76, 84, 40, 90
    img = QImage(Wd, Hd, QImage.Format_RGB888)
    img.fill(QColor("white"))
    g = QPainter(img)
    X = lambda f: L + (math.log10(f) - math.log10(20)) / 3 * (Wd - L - R)
    Y = lambda v: T + (hi - v) / (hi - lo) * (Hd - T - B)

    def line(x0, y0, x1, y1, col, w=1.0, dash=None):
        pen = QPen(QColor(col), w)
        if dash:
            pen.setDashPattern([d / w for d in dash])
        pen.setCapStyle(Qt.FlatCap)
        g.setPen(pen)
        g.drawLine(QPointF(x0, y0), QPointF(x1, y1))
    for d in (10, 100, 1000, 10000):  # minor frequency lines (20, 30 … 90, 200 …)
        for k in range(2, 10):
            if d * k <= 20000:
                x = round(X(d * k)) + 0.5
                line(x, T, x, Hd - B, "#eeeeee")
    for v in range(lo, hi + 1, 5):
        y = round(Y(v)) + 0.5
        line(L, y, Wd - R, y, "#d0d0d0")
    major = [20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000]
    for f in major:
        x = round(X(f)) + 0.5
        line(x, T, x, Hd - B, "#d0d0d0")
    font = QFont("Arial")
    font.setPixelSize(22)
    g.setFont(font)
    g.setPen(QColor("#333333"))
    for f in major:
        t = f"{f // 1000}k" if f >= 1000 else str(f)
        g.drawText(QRectF(X(f) - 60, Hd - B + 12, 120, 30), Qt.AlignHCenter | Qt.AlignTop, t)
    for v in range(lo, hi + 1, 10):
        g.drawText(QRectF(0, Y(v) - 15, L - 12, 30), Qt.AlignRight | Qt.AlignVCenter, str(v))
    font.setBold(True)
    font.setPixelSize(24)
    g.setFont(font)
    g.drawText(QPointF(L, 44), "Sample IEM")
    font.setBold(False)
    font.setPixelSize(18)
    g.setFont(font)
    g.setPen(QColor("#666666"))
    g.drawText(QPointF(Wd / 2 - 60, Hd - 18), "Frequency (Hz)")
    g.setRenderHint(QPainter.Antialiasing)
    fq = [20 * 1000 ** (i / 479) for i in range(480)]
    l2 = math.log2
    iem = lambda f: (62 + 6 / (1 + (f / 140) ** 2) + 9 * math.exp(-(l2(f / 2700) ** 2) / 0.7)
                     - 7 * math.exp(-(l2(f / 7800) ** 2) / 0.06) + 4 * math.exp(-(l2(f / 12500) ** 2) / 0.12)
                     - 7 * max(0, l2(f / 15000)))
    chans = [lambda f: iem(f) + 0.6 * math.sin(l2(f) * 2.3), lambda f: iem(f) - 0.8 + 0.9 * math.sin(l2(f) * 3.1 + 1)]
    tgt = lambda f: 60 + 4 / (1 + (f / 100) ** 2) + 8 * math.exp(-(l2(f / 3000) ** 2) / 1.3) - 3 * max(0, l2(f / 10000))

    def path(pts, col, w, dash=None):
        pen = QPen(QColor(col), w)
        pen.setJoinStyle(Qt.RoundJoin)
        if dash:
            pen.setDashPattern([d / w for d in dash])
            pen.setCapStyle(Qt.FlatCap)
        g.setPen(pen)
        pp = QPainterPath(QPointF(*pts[0]))
        for p in pts[1:]:
            pp.lineTo(QPointF(*p))
        g.drawPath(pp)
    # (dashes with wide gaps: a plain trace stops at the first one, “Dashed or dotted line” bridges them)
    tp = [(X(f), Y(tgt(f))) for f in fq]
    path(tp, "#888888", 2.5, [12, 34])
    pts = []
    for k, fn in enumerate(chans):
        p = [(X(f), Y(fn(f))) for f in fq]
        pts.append(p)
        path(p, inks[k], 3)
    g.setPen(QColor("#333333"))
    for i, (t, col, dash) in enumerate((("Left", inks[0], None), ("Right", inks[1], None), ("Target", "#888888", [10, 8]))):
        x, y = Wd - R - 330 + i * 110, 40
        line(x, y - 6, x + 30, y - 6, col, 3, dash)
        g.setPen(QColor("#333333"))
        g.drawText(QPointF(x + 38, y), t)
    g.end()
    return img, {"curves": pts, "target": tp, "db": lambda y: hi - (y - T) / (Hd - T - B) * (hi - lo),
                 "hz": lambda x: 20 * 10 ** ((x - L) / (Wd - L - R) * 3), "chans": chans, "tgt": tgt}


# ---------------------------------------------------------------- the picture
class Stage(QWidget):
    """The picture, the calibration lines and the traces; zoom, move and the tools."""

    def __init__(self, win):
        super().__init__()
        self.win, self.t = win, win.t
        self.view = {"s": 1.0, "ox": 0.0, "oy": 0.0, "auto": True}  # auto: keep fitting until zoomed or moved
        self.qimg = None
        self.drag = self.hover = self.mouse = self.sel_line = None
        self.space = False
        self.setMouseTracking(True)
        self.grabGesture(Qt.PinchGesture)  # (a touch screen: two fingers pinch to zoom and drag the picture)
        self.setFocusPolicy(Qt.ClickFocus)
        self.setMinimumSize(420, 320)
        # the empty stage: what to do (inside the dashed drop zone paintEvent draws)
        self.empty = QWidget(self)
        ev = QVBoxLayout(self.empty)
        ev.setAlignment(Qt.AlignCenter)
        ev.setSpacing(10)
        head = QLabel("Drag a frequency response graph here")
        head.setObjectName("trDropHead")
        head.setAlignment(Qt.AlignCenter)
        ev.addWidget(head)
        row = placed(ev, QHBoxLayout())
        row.addStretch(1)
        row.addWidget(QLabel("or paste (Ctrl+V), or"))
        self.choose_btn = choose = QPushButton("Open image…")  # (the header's words for it: one act, one name)
        theme.mark(choose, primary=True)  # (the one thing to do here)
        icons.put(choose, "open")
        choose.clicked.connect(win.choose_image)
        row.addWidget(choose)
        row.addStretch(1)
        sub = _label("PNG, JPG, WebP, BMP, GIF, or TIFF", "muted")
        sub.setAlignment(Qt.AlignCenter)
        ev.addWidget(sub)
        self._zoom_bar()
        self.update_empty()  # (no picture yet: the drop zone, without the zoom bar)

    def _zoom_bar(self):
        """Zoom out, Show all, zoom in: a small bar floating at the picture's corner (as Windows 11's flyouts)."""
        self.zoom_box = QFrame(self)
        self.zoom_box.setObjectName("trZoom")
        zl = QHBoxLayout(self.zoom_box)
        zl.setContentsMargins(3, 3, 3, 3)
        zl.setSpacing(2)
        self.zoom_btns = {}
        # (no tooltips: the text survey, 2026-11-24. The two symbol-only buttons keep their names for a screen reader,
        # which theme's _reader_name took from their tooltips before)
        for key, text, name, fn in (("out", "", "Zoom out (-)", lambda: self.zoom(0.8)),
                                    ("fit", "Show all", "", self.fit_now),
                                    ("in", "", "Zoom in (+)", lambda: self.zoom(1.25))):
            b = QPushButton(text)
            if name:
                b.setAccessibleName(name)
            b.setFocusPolicy(Qt.NoFocus)
            b.clicked.connect(fn)
            theme.mark(b, quiet=True, trCompact=True)
            if text:
                icons.put(b, "fit")
            else:
                _symbol_only(b, "zoom_" + key)
            zl.addWidget(b)
            self.zoom_btns[key] = b

    def set_image(self, rgb, qimg=None):
        """The picture to show: rgb (H x W x 3), or qimg, its QImage that stage_image() made (in the thread of a
        load)."""
        self.qimg = qimg if qimg is not None else stage_image(rgb)
        self.drag = self.hover = self.sel_line = None
        self.fit()
        self.update_empty()

    def clear_image(self):
        self.qimg = None
        self.drag = self.hover = self.sel_line = self.mouse = None
        self.view["auto"] = True
        self.update_empty()

    def update_empty(self):
        self.empty.setVisible(self.qimg is None)
        self.zoom_box.setVisible(self.qimg is not None)
        # (the top row's Open image… only beside Remove image, with a picture: with none, the drop zone's Open
        # image… is the one; two showed: Gemini's finding 15, 2026-11-27)
        top = getattr(self.win, "open_btn", None)
        if top is not None:
            top.setVisible(self.qimg is not None)
        self.update()

    def resizeEvent(self, e):
        self.empty.setGeometry(self.rect())
        self.zoom_box.adjustSize()
        self.zoom_box.move(self.width() - self.zoom_box.width() - 12, self.height() - self.zoom_box.height() - 12)
        if self.view["auto"]:
            self.fit()
        super().resizeEvent(e)

    # view
    def fit(self):
        v, t = self.view, self.t
        v["auto"] = True
        if not t.W or self.width() < 30:
            return
        v["s"] = min((self.width() - 20) / t.W, (self.height() - 20) / t.H)
        v["ox"], v["oy"] = (self.width() - t.W * v["s"]) / 2, (self.height() - t.H * v["s"]) / 2
        self.update()

    def fit_now(self):
        self.fit()

    def zoom(self, f, at=None):
        v = self.view
        sx, sy = at or (self.width() / 2, self.height() / 2)
        x, y = self.to_img(sx, sy)
        v["auto"] = False
        v["s"] = min(max(v["s"] * f, 0.05), 40)
        v["ox"], v["oy"] = sx - x * v["s"], sy - y * v["s"]
        self.update()

    def to_img(self, sx, sy):
        v = self.view
        return (sx - v["ox"]) / v["s"], (sy - v["oy"]) / v["s"]

    def to_scr(self, x, y):
        v = self.view
        return x * v["s"] + v["ox"], y * v["s"] + v["oy"]

    def line_at(self, sx, sy):
        best, bd = None, 6
        for key in ("y1", "y2"):
            d = abs(self.to_scr(0, self.t.cal[key])[1] - sy)
            if d < bd:
                bd, best = d, key
        for key in ("x1", "x2"):
            d = abs(self.to_scr(self.t.cal[key], 0)[0] - sx)
            if d < bd:
                bd, best = d, key
        return best

    # drawing
    def paintEvent(self, _e):
        """A card (as the app's: its colours, border and corners, in the theme in use), the picture on it (outlined,
        so a white picture's edge shows), the lines, labels and traces; without a picture, a dashed drop zone."""
        p = QPainter(self)
        tk = theme.tokens()
        p.setRenderHint(QPainter.Antialiasing)
        card = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(QColor(tk["line"]), 1))
        p.setBrush(QColor(tk["card"]))
        p.drawRoundedRect(card, RADIUS, RADIUS)
        t = self.t
        if self.qimg is None or not t.has_image:
            zone = QColor(tk["strong"])
            zone.setAlphaF(0.6)
            pen = QPen(zone, 1.5)
            pen.setDashPattern([4, 3])
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(card.adjusted(12, 12, -12, -12), 4, 4)
            return
        inside = QPainterPath()
        inside.addRoundedRect(card.adjusted(0.5, 0.5, -0.5, -0.5), RADIUS - 0.5, RADIUS - 0.5)
        p.setClipPath(inside)  # (a zoomed picture stays inside the card's corners)
        s = self.view["s"]
        p.setRenderHint(QPainter.SmoothPixmapTransform, s < 2)
        ix0, iy0 = self.to_scr(0, 0)
        ix1, iy1 = self.to_scr(t.W, t.H)
        p.drawImage(QRectF(ix0, iy0, ix1 - ix0, iy1 - iy0), self.qimg)
        p.setPen(QPen(QColor(tk["stroke_bottom"]), 1))
        p.setBrush(Qt.NoBrush)
        p.drawRect(QRectF(ix0 - 0.5, iy0 - 0.5, ix1 - ix0 + 1, iy1 - iy0 + 1))
        k = t.calib()
        font = QFont(self.font())
        font.setPixelSize(12)
        font.setWeight(QFont.DemiBold)

        def label(text, x, y, col):
            p.setFont(font)
            w = p.fontMetrics().horizontalAdvance(text) + 8
            if x + w > min(ix1, self.width()) - 2:  # (at the right edge: on the line's left)
                x -= w + 6
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(col))
            p.drawRoundedRect(QRectF(x, y - 9, w, 18), 3, 3)
            p.setPen(QColor("white"))
            p.drawText(QRectF(x, y - 9, w, 18), Qt.AlignCenter, text)
        for key, horiz, val, unit in (("y1", True, "d1", "dB"), ("y2", True, "d2", "dB"), ("x1", False, "f1", "Hz"),
                                      ("x2", False, "f2", "Hz")):
            col = RED if horiz else BLUE
            on = self.hover == key or (self.drag and self.drag.get("line") == key) or self.sel_line == key
            pen = QPen(QColor(col), 2.5 if on else 1.5)
            if not on:
                pen.setDashPattern([6 / 1.5, 4 / 1.5])
            p.setPen(pen)
            v = str(t.v[val]).strip()
            text = f"Enter {unit}" if v == "" else f"{v} {unit}"
            if horiz:
                y = self.to_scr(0, t.cal[key])[1]
                p.drawLine(QPointF(ix0, y), QPointF(ix1, y))
                label(text, max(4, ix0 + 4), y, col)
            else:
                x = self.to_scr(t.cal[key], 0)[0]
                p.drawLine(QPointF(x, iy0), QPointF(x, iy1))
                label(text, x + 3, min(iy1, self.height()) - 14, col)
        # gridlines used between the main lines (uneven axes): small ticks with their values
        if k:
            small = QFont(self.font())
            small.setPixelSize(11)
            p.setFont(small)
            fm = p.fontMetrics()
            top, left = self.to_scr(0, t.box["y0"])[1], self.to_scr(t.box["x0"], 0)[0]
            edge = -math.inf
            p.setPen(QPen(QColor(BLUE), 1.5))
            for a in k.ax[1:-1]:
                x = self.to_scr(a["p"], 0)[0]
                txt = tc.fmt_hz(a["v"]).replace(" Hz", "").replace(" kHz", "k")
                p.drawLine(QPointF(x, top), QPointF(x, top + 10))
                if x + 2 > edge:
                    p.drawText(QPointF(x + 2, top + 20), txt)
                    edge = x + 2 + fm.horizontalAdvance(txt) + 4
            edge = -math.inf
            p.setPen(QPen(QColor(RED), 1.5))
            for a in k.ay[1:-1]:
                y = self.to_scr(0, a["p"])[1]
                p.drawLine(QPointF(left, y), QPointF(left + 10, y))
                if y - 12 > edge:
                    p.drawText(QPointF(left + 13, y + 4), f"{round(a['v'], 2):g}")
                    edge = y
        p.setPen(QPen(QColor(GREEN), 1.5))
        p.setBrush(Qt.NoBrush)
        for w in t.label_words:
            a, b = self.to_scr(w["x0"] - 2, w["y0"] - 2)
            c, d = self.to_scr(w["x1"] + 2, w["y1"] + 2)
            p.drawRect(QRectF(a, b, c - a, d - b))
        # the traces (gaps of up to 40 px, e.g. over gridlines or between dashes, joined as they will be when saved)
        order = [i for i in range(len(t.curves)) if i != t.cur] + ([t.cur] if t.curves else [])
        for i in order:
            ys = t.curves[i]["ys"]
            xs = np.flatnonzero(np.isfinite(ys))
            if not len(xs):
                continue
            pen = QPen(QColor(STROKES[i % len(STROKES)]), 2.5 if i == t.cur else 1.5)
            pen.setJoinStyle(Qt.RoundJoin)
            p.setOpacity(1 if i == t.cur else 0.75)
            p.setPen(pen)
            path, last = QPainterPath(), -99
            for x in xs:
                sx, sy = self.to_scr(x + 0.5, ys[x] + 0.5)
                if x - last > 40:
                    path.moveTo(sx, sy)
                else:
                    path.lineTo(sx, sy)
                last = x
            p.drawPath(path)
        p.setOpacity(1)
        if self.drag and self.drag["kind"] == "erase":
            d = self.drag
            a, b = self.to_scr(d["x0"], d["y0"])
            c, e = self.to_scr(d["x1"], d["y1"])
            p.setPen(QPen(QColor(RED), 1))
            p.setBrush(QColor(217, 48, 37, 38))
            p.drawRect(QRectF(a, b, c - a, e - b))
        # the Hz and dB under the pointer
        if self.mouse and k:
            mx, my = self.to_img(*self.mouse)
            f, v = k.hz_at(mx), k.db_at(my)
            hz = f"{f / 1000:.{1 if f >= 10000 else 2}f} kHz" if f >= 1000 else f"{f:.{1 if f < 100 else 0}f} Hz"
            text = f"{hz} · {'+' if v >= 0 else ''}{v:.1f} dB"
            p.setFont(font)
            w = p.fontMetrics().horizontalAdvance(text) + 16
            box = QRectF(12.5, 12.5, w, 26)  # (as Windows 11's tooltips: the menu's colour, a thin border, 4 px corners)
            p.setPen(QPen(QColor(tk["stroke"]), 1))
            p.setBrush(QColor(tk["menu"]))
            p.drawRoundedRect(box, 4, 4)
            p.setPen(QColor(tk["ink"]))
            p.drawText(box, Qt.AlignCenter, text)

    # the mouse
    def mousePressEvent(self, e):
        t, win = self.t, self.win
        if not t.has_image:
            return
        sx, sy = e.position().x(), e.position().y()
        if e.button() in (Qt.MiddleButton, Qt.RightButton) or self.space or win.tool == "pan":
            self.drag = {"kind": "pan", "sx": sx, "sy": sy, "ox": self.view["ox"], "oy": self.view["oy"]}
            self.setCursor(Qt.ClosedHandCursor)
            return
        line = self.line_at(sx, sy)
        if line and win.tool != "draw":
            self.drag = {"kind": "line", "line": line, "from": t.cal[line]}
            self.sel_line = line
            self.update()
            return
        self.sel_line = None
        x, y = self.to_img(sx, sy)
        if win.tool == "trace" and e.source() == Qt.MouseEventSynthesizedBySystem:
            # (a finger: a tap traces, a finger that moves drags the picture, as AutoEQ Local's)
            self.drag = {"kind": "tap", "x": x, "y": y, "sx": sx, "sy": sy, "ox": self.view["ox"], "oy": self.view["oy"]}
        elif win.tool == "trace":
            win.say(t.trace_at(x, y))
            win.changed()
        elif win.tool == "draw":
            t.push_undo()
            t.draw_segment(x, y, x, y)
            self.drag = {"kind": "draw", "x": x, "y": y}
            win.changed()
        elif win.tool == "erase":
            self.drag = {"kind": "erase", "x0": x, "y0": y, "x1": x, "y1": y}

    def mouseMoveEvent(self, e):
        sx, sy = e.position().x(), e.position().y()
        self.mouse = (sx, sy)
        t, win, d = self.t, self.win, self.drag
        if not d:
            h = self.line_at(sx, sy) if t.has_image else None
            self.hover = h
            self.setCursor(Qt.OpenHandCursor if self.space or win.tool == "pan" else
                           (Qt.SizeVerCursor if h[0] == "y" else Qt.SizeHorCursor) if h and win.tool != "draw" else
                           Qt.CrossCursor)
            self.update()
            return
        x, y = self.to_img(sx, sy)
        if d["kind"] == "tap" and (sx - d["sx"]) ** 2 + (sy - d["sy"]) ** 2 > 64:
            d["kind"] = "pan"
        if d["kind"] == "pan":
            self.view.update(auto=False, ox=d["ox"] + sx - d["sx"], oy=d["oy"] + sy - d["sy"])
        elif d["kind"] == "line":
            t.move_line(d["line"], y if d["line"][0] == "y" else x, self.view["s"])
            win.lines_moved()
        elif d["kind"] == "draw":
            t.draw_segment(d["x"], d["y"], x, y)
            d["x"], d["y"] = x, y
            win.update_ui()
        elif d["kind"] == "erase":
            d["x1"], d["y1"] = x, y
        self.update()

    def mouseReleaseEvent(self, _e):
        d = self.drag
        self.drag = None
        if d and d["kind"] == "tap":
            self.win.say(self.t.trace_at(d["x"], d["y"]))
            self.win.changed()
        elif d and d["kind"] == "erase":
            self.t.erase(d["x0"], d["y0"], d["x1"], d["y1"])
            self.win.changed()
        elif d and d["kind"] == "draw":
            self.win.changed()
        elif d and d["kind"] == "line":
            self.win.fit_and_show()
        self.setCursor(Qt.CrossCursor)
        self.update()

    def leaveEvent(self, _e):
        self.mouse = None
        if not self.drag:
            self.hover = None
        self.update()

    def event(self, e):
        from PySide6.QtCore import QEvent
        if e.type() == QEvent.Gesture:
            g = e.gesture(Qt.PinchGesture)
            if g is not None and self.t.has_image:
                self.drag = None  # (a second finger: what the first one began doesn't happen)
                c = self.mapFromGlobal(g.centerPoint().toPoint())
                f = g.scaleFactor()
                if f and f > 0:
                    self.zoom(f, (c.x(), c.y()))
                dp = g.centerPoint() - g.lastCenterPoint()  # (two fingers that move drag the picture)
                self.view.update(auto=False, ox=self.view["ox"] + dp.x(), oy=self.view["oy"] + dp.y())
                self.update()
                e.accept()
                return True
        return super().event(e)

    def wheelEvent(self, e):
        if not self.t.has_image:
            return
        self.zoom(1.0015 ** e.angleDelta().y(), (e.position().x(), e.position().y()))


# ---------------------------------------------------------------- the window
class TraceWindow(QWidget):
    def __init__(self, page):
        super().__init__(None, Qt.Window)
        self.page = page
        self.setWindowTitle("Trace a graph image - AutoEQ Studio")  # (a window of its own: the app's name, UI-RULES 3)
        fit_to_screen(self, (1320, 860))  # (within the screen's room: a laptop's at 150 % is 1280 x 672)
        self.setAcceptDrops(True)
        self.t = tc.Tracer()
        # (a picture from a website, eq_page_files.trace_from_website: its database entry, for the name, the file's
        # first line and the source record; whether the picture's curves went into the app; the last automatic read's
        # result: None with no read)
        self.entry = None
        self.added = False
        self.read_ok = None
        self.read_target = False  # (the last read was OK with the target line alone: "The graph shows" a target line)
        self.reading_graph = False
        self.loading = False  # (a large picture loads in a thread: load_image)
        # (the status line and the control with the focus when the last picture came while no load in a thread ran,
        # load_image: status_after_load and focus_after_load use them)
        self.status_kept = ""
        self.said = None  # (the last text of say(): a message about a step that ended, load_image)
        self.focus_kept = None
        # (a control that the user selected while a read ran or a picture loaded: eventFilter; focus_picture keeps
        # the focus there. chosen_load: load_token at that time, take_picture. busy: one of the two ran at the last
        # change, _inputs)
        self.chosen_meanwhile, self.chosen_load, self.busy = None, 0, False
        self.load_token = 0  # (the last load_image: a late answer of a load before it is dropped)
        self.late_read = None  # (an automatic read that ended while a picture loads: read_graph)
        self.picture_mark = None  # (picture_mark() of the picture that came)
        self.graph_token = 0
        # (3 Save's note after an automatic read that passed, up to the name of the add button, and whether the
        # picture has a target line next to the measurement: auto_words)
        self.auto_note, self.auto_line = "", False
        self.was_closed = False  # (closed since the last picture: a new picture does not take the entry)
        self.closes = self.load_closes = 0  # (the closes of the window; the count when the last load started)
        self.renamed = False  # (a curve renamed by the user since the last picture: the user's work)
        # (3 Save's values that the user changed since the last picture, each with its value before the user's first
        # change: user_edited; and the value of "The graph shows" with "Target of the graph" before a selection of
        # the user: save_value("shows"))
        self.edited = {}
        self.shows_value = ("measurement", "")
        st = page.sw.s.get("trace") or {}
        if isinstance(st.get("enabled"), bool):
            self.t.ta["enabled"] = st["enabled"]
        self.tool = "trace"
        self.limits = Limits((page.meta or {}).get("limits", {}), [])
        v = QVBoxLayout(self)
        v.setContentsMargins(CARD, CARD, CARD, CARD)  # (Windows 11's roomier edges, as every window's)
        v.setSpacing(10)
        head = placed(v, QHBoxLayout())
        head.setSpacing(8)
        # (no large title: the title bar says "Trace a graph image", as Help's says its name. The picture's name in bold
        # where the title was, its size in gray beside it, or "No image". The UI audit, 2026-11-08)
        self.file_lab = _Elided()
        theme.mark(self.file_lab, role="heading")  # (bold, a card title's size)
        head.addWidget(self.file_lab)
        self.size_lab = _label("", "muted", wrap=False)
        head.addWidget(self.size_lab, 1)
        self.show_name()
        # (the picture's own actions together, Remove last; then Guide apart at the right end, as the top bar's: it sat
        # between them, UI-RULES 14 and 28)
        self.open_btn = opn = QPushButton("Open image…")
        opn.clicked.connect(self.choose_image)
        icons.put(opn, "open")
        head.addWidget(opn)
        head.addSpacing(12)  # (Remove set apart, as every row's: UI-RULES 14)
        self.remove_btn = QPushButton("Remove image")
        self.remove_btn.clicked.connect(self.remove_image)
        icons.put(self.remove_btn, "remove")
        head.addWidget(self.remove_btn)
        for b in (opn, self.remove_btn):  # (on while a read runs or a picture loads: the focus that the user gives
            b.installEventFilter(self)  # them then stays, eventFilter)
        head.addSpacing(16)
        self.guide_btn = QPushButton("Guide")  # (Windows 11's symbol, as the top bar's Guide)
        self.guide_btn.setToolTip("Uses a sample graph if none is open")
        self.guide_btn.clicked.connect(self.start_guide)
        icons.put(self.guide_btn, "guide")
        head.addWidget(self.guide_btn)
        body = placed(v, QHBoxLayout(), 1)
        body.setSpacing(12)
        self.stage = Stage(self)
        body.addWidget(self.stage, 1)
        side_scroll = QScrollArea()
        side_scroll.setWidgetResizable(True)
        side_scroll.setFrameShape(QFrame.NoFrame)
        side_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        side_scroll.setFixedWidth(SIDE)
        self.side_scroll = side_scroll
        side = QWidget()
        sv = QVBoxLayout(side)
        sv.setContentsMargins(0, 0, 6, 0)
        sv.setSpacing(8)
        sv.addWidget(self._auto_box())
        # (one step at a time: the tabs 1 Axes, 2 Trace and 3 Save, and the step's card under them, so the side does not
        # scroll. The Automatic settings card stays above them, as it is for all the steps. The UI audit, 2026-11-08)
        tabs = placed(sv, QHBoxLayout())
        tabs.setSpacing(20)
        self.tab_btns = []
        for i, name in enumerate(("1  Axes", "2  Trace", "3  Save")):
            b = QPushButton(name)
            b.setCheckable(True)
            theme.mark(b, nav=True, flush=True)
            b.clicked.connect(lambda _=False, i=i: self.show_tab(i))
            tabs.addWidget(b)
            self.tab_btns.append(b)
        tabs.addStretch(1)
        self.pages = QStackedWidget()
        for box in (self._axes_box(), self._trace_box(), self._save_box()):
            page = QWidget()  # (the card at its own height, not the tallest card's)
            pv = QVBoxLayout(page)
            pv.setContentsMargins(0, 0, 0, 0)
            pv.addWidget(box)
            pv.addStretch(1)
            self.pages.addWidget(page)
        sv.addWidget(self.pages)
        sv.addStretch(1)
        side_scroll.setWidget(side)
        _no_focus(side)
        # (the tracer's message line under the side, outside its scrolling part: in sight on every tab. It was in 2
        # Trace's card, so a value moved to its limit, an empty clipboard or Remove image said nothing on 1 Axes and
        # 3 Save, 2026-11-10. As wide as the side: a long message wraps, the window never grows)
        col = placed(body, QVBoxLayout())
        col.setSpacing(6)
        col.addWidget(side_scroll, 1)
        self.status = _label("", "muted")  # (what the tracer did, and the words of a wait)
        self.status.setFixedWidth(SIDE)
        col.addWidget(self.status)
        for w, key in ((self.auto_on, "#tr-auto-on"), (self.snap, "#tr-snap"), (self.every, "#tr-every"),
                       (self.tol, "#tr-tol"), (self.ppo, "#tr-ppo"), (self.fmin, "#tr-fmin"), (self.fmax, "#tr-fmin"),
                       (self.name, "#tr-name"), (self.dashed, "#tr-dashed"), (self.shows, "#tr-shows"),
                       (self.comp, "#tr-comp"),
                       *((self.boxes[k], "#tr-" + k) for k in ("d1", "d2", "f1", "f2"))):
            help_window.tag(w, key)
        self.set_tool("trace")
        self.show_tab(0)
        self.show_values()
        self.render_auto_settings()
        self.update_ui()

    def show_tab(self, i):
        """The side's step i (0: Axes, 1: Trace, 2: Save): its tab lit and its card shown."""
        self.pages.setCurrentIndex(i)
        for k, b in enumerate(self.tab_btns):
            b.setChecked(k == i)

    def show_name(self, name="", size=None):
        """The picture's name in bold at the top and its size (w, h) in gray beside it; "No image" without one."""
        self.file_lab.setText(name or ("Image" if size else "No image"))
        self.size_lab.setText(f"{size[0]}×{size[1]}" if size else "")

    # ---------------------------------------------------------------- the side
    def _tag(self, key):
        b = QToolButton()
        theme.mark(b, tag=True)
        b.clicked.connect(lambda: self.make_auto(key))
        self.tags[key] = b
        return b

    def _auto_box(self):
        self.tags = {}
        box = QFrame()
        theme.mark(box, card=True)
        v = QVBoxLayout(box)
        # (a card frame's padding leaves 4 px for its layout's margin, theme_sheet's cards part, as a fold card's: with
        # Qt's own 9 px its content started 5 px further in than the cards under it, 2026-10-23)
        v.setContentsMargins(4, 2, 4, 4)
        top = placed(v, QHBoxLayout())
        self.auto_on = QCheckBox("Automatic settings")
        self.auto_on.setObjectName("trAutoOn")  # (the card's heading: semibold, theme_sheet's tracer part)
        self.auto_on.setToolTip(help_of("#tr-auto-on"))
        self.auto_on.toggled.connect(self.auto_switched)
        top.addWidget(self.auto_on)
        self.auto_state = _label("", "muted", wrap=False)
        top.addWidget(self.auto_state, 1)
        why = Fold("About these settings")
        why.setObjectName("trWhy")  # (flat inside this card: no card in a card)
        why.layout().setContentsMargins(0, 0, 0, 0)
        self.why = why
        self.auto_notes = _label("")
        self.auto_notes.setTextFormat(Qt.RichText)
        why.body_lay.addWidget(self.auto_notes)
        why.body_lay.addWidget(_label("Active settings", "muted"))  # (no label's colon: UI-RULES 15)
        self.auto_eff = _label("")
        self.auto_eff.setTextFormat(Qt.RichText)
        why.body_lay.addWidget(self.auto_eff)
        self.auto_manual = _label("")
        self.auto_manual.setTextFormat(Qt.RichText)
        self.auto_manual.linkActivated.connect(lambda k: self.make_auto(None if k == "*" else k))
        why.body_lay.addWidget(self.auto_manual)
        why.body_lay.addWidget(_label("Settings auto-adjust per image. Edited values are marked “custom” and kept.",
                                      "muted"))
        v.addWidget(why)
        return box

    def _card(self):
        """A step's card (its tab is its title): a card frame, its content at a card's inset, as the Automatic settings
        card's."""
        box = QFrame()
        theme.mark(box, card=True)
        v = QVBoxLayout(box)
        v.setContentsMargins(4, 4, 4, 4)  # (the card's padding and these 4 px: the same inset as the card above)
        return box, v

    def _axes_box(self):
        box, v = self._card()
        v.addWidget(_label("Align red lines to two dB grid lines and blue lines to two frequency grid lines, then enter "
                           "their values", "muted"))
        # (two rows with their labels in a column at the left, as 3 Save's form; Top, Bottom, Left and Right small and
        # gray in the row, the boxes' full names for a screen reader. The UI audit, 2026-11-08)
        g = placed(v, QGridLayout())
        g.setColumnStretch(2, 1)
        g.setColumnStretch(4, 1)
        self.boxes, self.box_limits = {}, {}  # (box_limits: each value box's key of Limits)
        rows = (("Red lines (dB)", (("d1", "Top", "Top red line (dB)", "trace.db"),
                                    ("d2", "Bottom", "Bottom red line (dB)", "trace.db"))),
                ("Blue lines (Hz)", (("f1", "Left", "Left blue line (Hz)", "trace.hz"),
                                     ("f2", "Right", "Right blue line (Hz)", "trace.hz"))))
        for r, (label, pair) in enumerate(rows):
            g.addWidget(_label(label, wrap=False), r, 0)
            for c, (key, short, text, lim) in enumerate(pair):
                g.addWidget(_label(short, "muted", wrap=False), r, 1 + 2 * c)
                b = QLineEdit()
                b.setAccessibleName(text)
                self.box_limits[key] = lim
                b.setToolTip(self.box_tip(key))
                b.textEdited.connect(lambda _t, k=key, lim=lim: self.value_typed(k, lim))
                b.editingFinished.connect(lambda k=key, lim=lim: self.value_left(k, lim))
                g.addWidget(b, r, 2 + 2 * c)
                self.boxes[key] = b
        checks = placed(v, QHBoxLayout())
        self.snap = QCheckBox("Align with grid lines")
        self.snap.setToolTip(help_of("#tr-snap"))
        self.snap.setChecked(True)
        self.snap.toggled.connect(lambda on: self.t.v.__setitem__("snap", on))
        self.every = QCheckBox("Follow all grid lines")
        self.every.setToolTip(help_of("#tr-every"))
        self.every.setChecked(True)
        self.every.toggled.connect(self.every_changed)
        checks.addWidget(self.snap)
        checks.addWidget(self.every)
        checks.addStretch(1)
        btns = placed(v, QHBoxLayout())
        self.detect_btn = detect = QPushButton("Find axes again")
        detect.setToolTip("Move the red and blue lines to the grid again")
        detect.clicked.connect(self.detect_again)
        self.ocr_btn = QPushButton("Read labels")
        self.ocr_btn.setToolTip("Fill the 4 values from the axis labels")
        self.ocr_btn.clicked.connect(self.read_again)
        btns.addWidget(detect)
        btns.addWidget(self.ocr_btn)
        btns.addStretch(1)
        self.axis_note = _Note()
        v.addWidget(self.axis_note)
        return box

    def _trace_box(self):
        # (automatic first, the button the Guide says to use first: no heading, the button is its name. Then, each
        # with its heading, "Curves", "Trace manually" (the tools and the edit row, Clear set apart) and "Line
        # settings": Color tolerance and Dashed or dotted line act on Trace automatically and on Click curve, so
        # they are not under the automatic button, where they were until 1.7.14 (the user, 2026-12-03))
        box, v = self._card()
        # Trace automatically with the colour it traced beside it
        row = placed(v, QHBoxLayout())
        self.auto_btn = QPushButton("Trace automatically")
        theme.mark(self.auto_btn, primary=True)
        self.auto_btn.setToolTip("Auto-detect and trace a curve; click again for the next one (A)")
        self.auto_btn.clicked.connect(self.auto_trace)
        icons.put(self.auto_btn, "run")
        row.addWidget(self.auto_btn)
        # (its words before the swatch: alone, a gray colour (a gray target line traced) read as an empty box, a
        # control with nothing in it; faults seen in the pictures, 2026-11-27)
        self.swatch_lab = _label("Traced color", "muted", wrap=False)
        row.addWidget(self.swatch_lab)
        self.swatch = QLabel()
        self.swatch.setObjectName("trSwatch")  # (its frame: theme_sheet's tracer part; its colour: the traced one)
        self.swatch.setFixedSize(18, 18)
        self.swatch.setToolTip("Curve color to trace")
        row.addWidget(self.swatch)
        row.addStretch(1)
        self.curves_head = QLabel("Curves")
        theme.mark(self.curves_head, role="section")
        v.addWidget(self.curves_head)
        self.curves_box = QWidget()
        self.curves_lay = QVBoxLayout(self.curves_box)
        self.curves_lay.setContentsMargins(0, 0, 0, 0)
        self.curves_lay.setSpacing(2)
        v.addWidget(self.curves_box)
        row = placed(v, QHBoxLayout())
        self.add_btn = QPushButton("Add a curve")  # (verb first, UI-RULES 15; Windows 11's +)
        self.add_btn.clicked.connect(self.add_curve)
        icons.put(self.add_btn, "add")
        row.addWidget(self.add_btn)
        self.curves_note = _label("", "muted")
        row.addWidget(self.curves_note, 1)
        self.manual_head = QLabel("Trace manually")  # (a section title in the card: UI-RULES 26)
        theme.mark(self.manual_head, role="section")
        v.addWidget(self.manual_head)
        tools = placed(v, QHBoxLayout())
        tools.setSpacing(0)  # (one group: theme_sheet's tracer part rounds only its two ends; the one on is filled in
        # the accent, as Windows 11's toggle buttons: UI-RULES 8)
        self.tool_btns = {}
        group = QButtonGroup(self)
        for n, (key, text, tip) in enumerate(TOOLS):
            b = QPushButton(text)
            b.setCheckable(True)
            if tip:
                b.setToolTip(tip)
            b.clicked.connect(lambda _=False, k=key: self.set_tool(k))
            theme.mark(b, trTool="first" if n == 0 else "last" if n == len(TOOLS) - 1 else "mid")
            icons.put(b, TOOL_SYMBOLS[key])
            group.addButton(b)
            tools.addWidget(b)
            self.tool_btns[key] = b
        tools.addStretch(1)
        row = placed(v, QHBoxLayout())
        self.edit_btns = {}
        for key, text, tip, fn in (("smooth", "Smooth", "Smooth the selected curve (S)", self.smooth),
                                   ("undo", "Undo", "Undo (Ctrl+Z)", self.undo), ("redo", "Redo", "Redo (Ctrl+Shift+Z)", self.redo),
                                   ("clear", "Clear", "Clear the selected curve (Delete)", self.clear)):
            if key == "clear":
                row.addSpacing(12)  # (Clear set apart, as every row's: UI-RULES 14)
            b = QPushButton(text)  # (no symbols in this row: Smooth and Clear have none, UI-RULES 9)
            b.setToolTip(tip)
            b.clicked.connect(fn)
            row.addWidget(b)
            self.edit_btns[key] = b
        row.addStretch(1)
        self.lines_head = QLabel("Line settings")
        theme.mark(self.lines_head, role="section")
        v.addWidget(self.lines_head)
        self.lines_note = _label("For Trace automatically and Click curve", "muted")
        v.addWidget(self.lines_note)
        # (the tolerance on a row of its own: the slider's room at 10.5 pt text)
        row = placed(v, QHBoxLayout())
        row.addWidget(_label("Color tolerance", wrap=False))
        self.tol = QSlider(Qt.Horizontal)
        self.tol.setAccessibleName("Color tolerance")
        self.tol.setRange(8, 128)
        self.tol.setToolTip(help_of("#tr-tol"))
        self.tol.valueChanged.connect(self.tol_moved)
        row.addWidget(self.tol, 1)
        row.addWidget(self._tag("tol"))
        row = placed(v, QHBoxLayout())
        self.dashed = QCheckBox("Dashed or dotted line")
        self.dashed.setToolTip(help_of("#tr-dashed"))
        self.dashed.toggled.connect(self.dashed_changed)
        row.addWidget(self.dashed)
        row.addWidget(self._tag("dashed"))
        row.addStretch(1)
        return box

    def _save_box(self):
        box, v = self._card()
        g = placed(v, QGridLayout())
        g.addWidget(_label("Name", wrap=False), 0, 0)
        self.name = QLineEdit()
        self.name.setToolTip(help_of("#tr-name"))
        self.name.textEdited.connect(self.name_typed)
        g.addWidget(self.name, 0, 1, 1, 3)
        g.addWidget(_label("Points per octave", wrap=False), 1, 0)
        self.ppo = SearchCombo()
        for n in (12, 24, 48, 96):
            self.ppo.addItem(str(n), n)
        self.ppo.sort_items()
        self.ppo.setToolTip(help_of("#tr-ppo"))
        self.ppo.activated.connect(self.ppo_changed)
        g.addWidget(self.ppo, 1, 1)
        g.addWidget(self._tag("ppo"), 1, 2)
        g.addWidget(_label("The graph shows", wrap=False), 2, 0)
        self.shows = SearchCombo()
        for key, words in SHOWS:  # (sentence case, as every choice: 15; their order is also A to Z: 22)
            self.shows.addItem(words, key)
        self.shows.setToolTip(help_of("#tr-shows"))
        self.shows.activated.connect(self.shows_selected)  # (the user's selection only)
        self.shows.setMinimumContentsLength(16)  # (the longest choice doesn't widen the side)
        self.shows.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        g.addWidget(self.shows, 2, 1, 1, 3)
        # (the target of a graph that shows a difference: a row that shows only for those 2 types, show_graph_type)
        self.comp_lab = _label("Target of the graph", wrap=False)
        g.addWidget(self.comp_lab, 3, 0)
        self.comp = SearchCombo()
        self.comp.setToolTip(help_of("#tr-comp"))
        self.comp.activated.connect(self.shows_selected)
        self.comp.setMinimumContentsLength(16)  # (a long target name doesn't widen the side)
        self.comp.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        g.addWidget(self.comp, 3, 1, 1, 3)
        g.addWidget(_label("Save from (Hz)", wrap=False), 4, 0)
        rng = placed(g, QHBoxLayout(), 4, 1, 1, 3)
        rng.setSpacing(4)  # (not 6: two boxes as wide as "20000" and their tags fit the side with its scroll bar)
        self.fmin, self.fmax = _RangeBox(), _RangeBox()
        for key, b in (("fmin", self.fmin), ("fmax", self.fmax)):
            b.setMaximumWidth(80)
            self.box_limits[key] = "trace.save"
            b.setToolTip(self.box_tip(key))
            b.textEdited.connect(lambda _t, k=key: self.value_typed(k, "trace.save"))
            b.editingFinished.connect(lambda k=key: self.value_left(k, "trace.save"))
            self.boxes[key] = b
        rng.addWidget(self.fmin)
        rng.addWidget(self._tag("fmin"))
        rng.addWidget(_label("to", wrap=False))
        rng.addWidget(self.fmax)
        rng.addWidget(self._tag("fmax"))
        rng.addStretch(1)
        btns = placed(g, QHBoxLayout(), 5, 0, 1, 4)
        # (one add button, in the accent: its name follows "The graph shows", show_graph_type)
        self.save_btn = QPushButton("Add as measurement")
        theme.mark(self.save_btn, primary=True)
        self.save_btn.clicked.connect(lambda: self.save(self.add_kind()))
        icons.put(self.save_btn, "add")
        self.download_btn = QPushButton("Save .txt…")
        self.download_btn.clicked.connect(self.save_txt)
        icons.put(self.download_btn, "save")  # (every button in the row with its symbol, UI-RULES 9)
        for b in (self.save_btn, self.download_btn):
            btns.addWidget(b)
        btns.addStretch(1)
        self.save_btns = btns
        # (what the add does for the selected type of graph, in gray under its row: what_words)
        self.save_what = _Note()
        g.addWidget(self.save_what, 6, 0, 1, 4)
        # (the target line that the automatic read found in a picture from a website: a row of its own under the
        # buttons, shown only with such a line)
        line_row = placed(g, QHBoxLayout(), 7, 0, 1, 4)
        self.save_line = QPushButton("Add the target line as target…")
        self.save_line.setToolTip(help_of("#tr-target-line"))  # (its Help line: one text for both)
        self.save_line.clicked.connect(self.add_target_line)
        icons.put(self.save_line, "add")
        help_window.tag(self.save_line, "#tr-target-line")
        line_row.addWidget(self.save_line)
        line_row.addStretch(1)
        self.save_line.hide()
        self.save_note = _Note()
        self.save_note.setTextFormat(Qt.PlainText)  # (it names an entry of a website's list: never rich text)
        g.addWidget(self.save_note, 8, 0, 1, 4)
        g.setColumnStretch(3, 1)
        return box

    # ---------------------------------------------------------------- showing the state
    def show_values(self):
        """The tracer's values into the boxes (not the one being typed in)."""
        tv = self.t.v
        for key, b in self.boxes.items():
            if not b.hasFocus():
                b.setText(str(tv[key]))
                theme.mark(b, bad=False)
                b.setToolTip(self.box_tip(key))  # (not the message of a bad value the box had)
        for w, on in ((self.snap, tv["snap"]), (self.every, tv["every"]), (self.dashed, tv["dashed"])):
            w.blockSignals(True)
            w.setChecked(bool(on))
            w.blockSignals(False)
        self.tol.blockSignals(True)
        self.tol.setValue(int(tv["tol"]))
        self.tol.blockSignals(False)
        self.ppo.setCurrentIndex(max(0, self.ppo.findData(int(tv["ppo"]))))
        if not self.name.hasFocus():
            self.name.setText(tv["name"])
        self.axis_note.setText(getattr(self.t, "axis_note", "") if self.t.has_image else "")

    def render_auto_settings(self):
        t, ta = self.t, self.t.ta
        on = ta["enabled"]
        self.auto_on.blockSignals(True)
        self.auto_on.setChecked(on)
        self.auto_on.blockSignals(False)
        self.auto_state.setText("Off" if not on else "Auto-adjusted" if t.has_image else "No image")
        esc = lambda s: s.replace("&", "&amp;").replace("<", "&lt;")
        notes = [(k, x) for k, x in ta["notes"].items() if x]
        if on:
            items = "".join(f"<li><i>custom</i> · Auto: {esc(x)}</li>" if t.is_custom(k)
                            else f"<li>{esc(x)}</li>" for k, x in notes) or "<li>Open an image to auto-adjust settings</li>"
        else:
            items = "<li>Auto settings are off</li>"
        self.auto_notes.setText(f"<ul style='margin-left: -24px'>{items}</ul>")
        tv = t.v
        eff = [("Color tolerance", tv["tol"], "tol"), ("Points per octave", tv["ppo"], "ppo"),
               ("Save range", f"{tv['fmin']}–{tv['fmax']} Hz", "fmin"),
               ("Dashed or dotted line", "yes" if tv["dashed"] else "no", "dashed")]
        def whose(k):
            return f" <i>{'custom' if t.is_custom(k) else 'auto'}</i>" if on and k else ""
        self.auto_eff.setText("<br>".join(f"{a}: <b>{esc(str(b))}</b>" + whose(k) for a, b, k in eff))
        mine = sorted(ta["manual"])
        self.auto_manual.setVisible(on and bool(mine))
        self.auto_manual.setText("Custom values: " + ", ".join(
            f"{tc.NAMES[k]} <a href='{k}'>↺</a>" for k in mine) + " · <a href='*'>Reset all to auto</a>")
        for k, b in self.tags.items():
            yours = t.is_your_value(k)
            b.setVisible(on)
            b.setEnabled(yours)
            b.setText("custom ↺" if yours else "automatic")
            b.setToolTip("Click to reset to automatic" if yours else "Edit to make it custom")

    def update_ui(self):
        t = self.t
        cur = t.curves[t.cur] if t.curves else None
        has = bool(cur and t.has_data(cur))
        anything = any(t.has_data(c) for c in t.curves)
        self.edit_btns["undo"].setEnabled(bool(t.undo_stack))
        self.edit_btns["redo"].setEnabled(bool(t.redo_stack))
        self.edit_btns["smooth"].setEnabled(has)
        self.edit_btns["clear"].setEnabled(has)
        img = t.has_image
        for b in (self.add_btn, self.auto_btn, self.save_btn, self.save_line, self.download_btn, self.detect_btn,
                  self.ocr_btn):
            b.setEnabled(img and (b is not self.ocr_btn or not getattr(self, "reading", False)))
        self.remove_btn.setVisible(img)
        need = "" if not img else f"To save, enter the red dB line values on 1{NBSP}Axes and check the blue Hz values" \
            if not t.calib() else "Trace a curve to save it" if not anything else None
        # (the target line of a picture from a website: its button while a curve has the "target" mark; a line that
        # the user changed lost the mark, trace_core.user_edit, and is a measurement curve: said, not silent)
        # (not for a target line alone: Add as target adds it, and a second button for it would be the same)
        self.save_line.setVisible(img and any(c.get("target") and t.has_data(c) for c in t.curves)
                                  and any(not c.get("target") and t.has_data(c) for c in t.curves))
        changed_line = next((c for c in t.curves if c.get("website_line") and not c.get("target") and t.has_data(c)),
                            None)
        self.show_graph_type()  # (the gray line follows the number of curves; the note below, the add button's name)
        if need or not getattr(self, "saved_note", False):  # ("Added …", "Saved …": kept until something is needed)
            self.saved_note = False
            self.save_note.setText(need or (
                f"Edited curve “{changed_line['label']}” will be included in Add as measurement. To save it as a target "
                "instead, select it, choose “A target line” under “The graph shows”, and click Add as target. To "
                f"exclude it, click ✕ on 2{NBSP}Trace."
                if changed_line else self.auto_words()))
        colour = cur and cur["colour"]
        self.swatch.setVisible(bool(colour))
        self.swatch_lab.setVisible(bool(colour))
        if colour:  # (the colour traced: the picture's own, set here; its frame follows the theme, from the sheet)
            self.swatch.setStyleSheet(f"background: rgb{tuple(int(c) for c in colour)};")
        for k in ("d1", "d2"):
            self.boxes[k].setPlaceholderText("Enter dB" if img else "")
        self.stage.update()

    def select_shows(self):
        """The app's selection in "The graph shows" when it knows the type of the picture: "A target line" for an
        entry from Find a target ("as": "target") and for a read of a target line alone (read_target; not for Find…
        for a measurement, "as": "measurement"); "A measurement" for each other picture from a website (a website's
        graph is not compensated, and the target of the picture before must not go into its curve: "Target of the
        graph" has no target again). A picture of the user keeps the selection, but not a target line: the next
        picture is a measurement again, as the add button was Add as measurement again before 2026-11-16 ("A target
        line as the difference from a target" becomes "A measurement as the difference from a target": the
        difference and its target stay, as before that date). The user can select a different type after it
        (shows_selected). The app never selects "A target line as the difference from a target" itself."""
        e = self.entry or {}
        as_target = e.get("as") == "target" or (self.read_target and e.get("as") != "measurement")
        now = self.shows.currentData()
        if self.entry:
            self.comp.setCurrentIndex(-1)  # (no target: its gray placeholder)
        mine = {"target": "measurement", "target_difference": "difference"}.get(now, now)
        self.set_shows("target" if as_target else "measurement" if self.entry else mine)

    def set_shows(self, kind):
        """A type of graph (a key of SHOWS) into "The graph shows", as the app's own selection (not the user's:
        shows_selected)."""
        self.shows.setCurrentIndex(max(0, self.shows.findData(kind)))
        self.shows_value = self.save_value("shows")
        self.show_graph_type()

    def add_kind(self):
        return "target" if self.shows.currentData() in AS_TARGET else "measurement"

    def show_graph_type(self):
        """What follows "The graph shows": "Target of the graph" in sight only for the 2 types with a difference from
        a target, the name of the add button, and the gray line under its row (also the button's description for a
        screen reader)."""
        kind = self.shows.currentData()
        for w in (self.comp_lab, self.comp):
            w.setVisible(kind in DIFFERENCES)
        self.save_btn.setText("Add as target" if kind in AS_TARGET else "Add as measurement")
        words = self.what_words()
        self.save_what.setText(words)
        self.save_btn.setAccessibleDescription(words)

    def what_words(self):
        """The gray line of 3 Save: what the add does for the selected type of graph. Add as measurement saves each
        measurement curve (more than one: one device); Add as target saves one curve, the selected one. A difference
        from a target (of a measurement or of a target line) with no target to add: what to do first."""
        t = self.t
        kind = self.shows.currentData()
        if kind in DIFFERENCES and not self.comp.currentData():
            return SELECT_TARGET if self.comp.count() > 0 else NO_TARGETS
        if kind in AS_TARGET:
            one = sum(map(t.has_data, t.curves)) <= 1
            if kind == "target_difference":
                return ("Adds the graph's target to the curve and saves the result as a new target" if one else
                        f"Adds the graph's target to the curve selected in 2{NBSP}Trace and saves it as a new target")
            return ("Saves the curve as a target without altering it" if one else
                    f"Saves only the curve selected in 2{NBSP}Trace as a target, without altering it")
        many = sum(1 for c in t.curves if t.has_data(c) and not c.get("target")) > 1
        if kind == "difference":
            return ("Adds the selected target to each curve and saves them as one measurement" if many else
                    "Adds the selected target to the curve and saves it as a measurement")
        return ("Saves all curves as one measurement without altering them" if many else
                "Saves the curve as a measurement without altering it")

    def auto_words(self):
        """3 Save's note after an automatic read that passed: auto_note, then the name of the add button at this
        moment (it follows "The graph shows") and, for a picture with a target line next to the measurement
        (auto_line), what the button of that line adds. (The note told the user to click Add as target while Add as
        measurement was the accent button, 2026-11-11.)"""
        if not self.auto_note:
            return ""
        as_target = self.add_kind() == "target"
        return (self.auto_note + ("Add as target." if as_target else "Add as measurement.")
                + ("" if not self.auto_line else
                   " A target line was also detected: use “Add the target line as target…” to save it instead of the "
                   "Average curve." if as_target else
                   " A target line was also detected; use “Add the target line as target…” to save it."))

    def render_curves(self):
        lay, t = self.curves_lay, self.t
        while lay.count():
            w = lay.takeAt(0).widget()
            if w:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        self.curve_rows = []
        for i, c in enumerate(t.curves):
            row = QFrame()
            self.curve_rows.append(row)
            theme.mark(row, trRow="chosen" if i == t.cur else "")  # (chosen: as a chosen list row, the accent's bar)
            h = QHBoxLayout(row)
            h.setContentsMargins(8, 3, 4, 3)
            h.setSpacing(6)
            pick = QPushButton()
            pick.setIcon(_dot(STROKES[i % len(STROKES)]))
            pick.setIconSize(QSize(16, 16))
            theme.mark(pick, quiet=True, trCompact=True)
            pick.setToolTip("Select this curve for tracing")
            pick.clicked.connect(lambda _=False, i=i: self.select_curve(i))
            h.addWidget(pick)
            name = QLineEdit(c["label"])
            name.setAccessibleName(f"Curve {i + 1}'s name")
            name.setMaxLength(12)
            name.setToolTip("Curve name (used in filenames, e.g. L, R)")
            name.installEventFilter(self)
            name.setProperty("curve", i)
            h.addWidget(name, 1)
            n = int(np.isfinite(c["ys"]).sum())
            h.addWidget(_label(f"{n} px" if n else "empty", "muted", wrap=False))
            x = QPushButton("✕")
            x.setToolTip("Remove curve")
            theme.mark(x, quiet=True, trCompact=True)
            x.clicked.connect(lambda _=False, i=i: self.remove_curve(i))
            h.addWidget(x)
            _name_curve_buttons(pick, x, c["label"], i)

            def renamed(s, c=c, pick=pick, x=x, i=i):
                c["label"] = s.strip()
                _name_curve_buttons(pick, x, c["label"], i)
                self.renamed = True  # (the user's work: unadded_curves)
                if c.get("target"):  # (a renamed target line is a measurement curve: the core does not see a rename)
                    self.t.user_edit(i)
                    self.show_curves_note()
                    self.update_ui()
            name.textEdited.connect(renamed)
            lay.addWidget(row)
        _no_focus(self.curves_box)
        self.show_curves_note()

    def show_curves_note(self):
        """2 Trace's note for more than one curve that Add as measurement saves (not the marked target line of a
        picture from a website: that one is not saved with them)."""
        t = self.t
        self.curves_note.setText("Saved as one measurement: one file per curve, named after each curve (e.g. L, R)"
                                 if sum(1 for c in t.curves if t.has_data(c) and not c.get("target")) > 1 else "")

    def eventFilter(self, obj, e):
        from PySide6.QtCore import QEvent
        if e.type() == QEvent.FocusIn and self.busy and (obj is self.open_btn or obj is self.remove_btn) \
                and e.reason() in (Qt.TabFocusReason, Qt.BacktabFocusReason, Qt.MouseFocusReason,
                                   Qt.ShortcutFocusReason):
            self.chosen_meanwhile = obj  # (the user's: Tab, a click or a shortcut. Not Qt's own focus when the window
            # opens, which Find…'s way gives to Open image…, measured 2026-11-15: focus_picture)
            self.chosen_load = self.load_token  # (the load of that time: a new picture after it drops the record)
        if e.type() == QEvent.FocusIn and obj.property("curve") is not None and obj.property("curve") != self.t.cur:
            # (the curve whose name is being typed becomes the selected one; its row isn't rebuilt under the click)
            self.t.cur = int(obj.property("curve"))
            for i, row in enumerate(getattr(self, "curve_rows", [])):
                theme.mark(row, trRow="chosen" if i == self.t.cur else "")
            self.update_ui()
        return super().eventFilter(obj, e)

    def changed(self):
        """After a trace or an edit: the curves, the buttons and the picture."""
        self.saved_note = False
        self.render_curves()
        self.show_values()  # (a trace may have ticked Dashed or dotted line or raised the tolerance)
        self.render_auto_settings()
        self.update_ui()

    def fit_and_show(self):
        self.t.fit_settings()
        self.show_values()
        self.render_auto_settings()
        self.update_ui()

    def say(self, text):
        """A message about a step that ended in the status line: a paste, a value changed to its limit, Add a curve,
        Trace automatically, Clear, a click on a curve. A load that starts does not keep it (load_image), and a message
        box does not show next to it (box). While a picture loads, LOADING follows it; while the automatic read
        operates (and no picture loads), READING. Ctrl+V with an empty clipboard then wrote only its message, and the
        status line did not tell that the load or the read continues (2026-11-15). A message with no end period is
        joined to them with " · " ("Image loaded · Analyzing graph…"), one with a period with a space: the owner's
        words of the text survey, 2026-11-24 (no period before " · ")."""
        if text:
            wait = LOADING if self.loading else READING if self.reading_graph else ""
            self.said = f"{text}{' ' if text.endswith('.') else ' · '}{wait}" if wait else text
            self.status.setText(self.said)

    def box(self, kind, title, text, *buttons):
        """Each message box of the tracer, for an error or a question (kind: "warning" or "question"; buttons:
        the buttons of a question and its default). Behind the box, the status line does not show a message of
        say() about a step that ended: it is empty, or it shows the words of the load or of the read while one operates.
        HAS_PICTURE showed next to a box that says the file is not a picture, and a person can think that the message is
        about the file (the verifier of round 8, 2026-11-16)."""
        if self.status.text() == self.said:
            self.status.setText(LOADING if self.loading else READING if self.reading_graph else IDLE)
        return getattr(QMessageBox, kind)(self, title, text, *buttons)

    def tell(self, button, text):
        """What to do first before an add or a save, a problem of the traced curves, or the gaps that a good add or
        save drew straight: in a bubble at the button that was clicked (UI-RULES 25), not in a box that waits for OK.
        The words can name a curve or a website's entry: never read as rich text."""
        from PySide6 import QtGui
        from ui import bubble
        bubble.tell(button, f"<span>{html.escape(text)}</span>" if QtGui.Qt.mightBeRichText(text) else text)

    def start_guide(self):
        from ui import guide
        self.tour = guide.start_trace(self)

    # ---------------------------------------------------------------- the picture
    def choose_image(self):
        f, _ = QFileDialog.getOpenFileName(self, "A graph to trace", os.path.expanduser("~"), IMAGES + ";;All files (*)")
        if f:
            self.open_file(f)

    def open_file(self, path, entry=None):
        img = QImage(path)
        if img.isNull():
            self.box("warning", "Trace",
                     "Can't read this image file. Supported formats: PNG, JPG, WebP, BMP, GIF, TIFF.")
            return
        name = os.path.splitext(os.path.basename(path))[0]
        self.load_image(img, name, os.path.splitext(path)[1].lower() in (".jpg", ".jpeg", ".jfif"), entry)

    def kept_entry(self):
        """The entry a picture pasted or dropped here keeps: the present one only when nothing was added from the
        picture before, its automatic read was not OK (the user gives a better picture of the same graph) and the
        window was not closed since (after a close, a new picture is a picture of yours)."""
        return self.entry if (self.entry and not self.added and self.read_ok is False
                              and not self.was_closed) else None

    def users_work(self):
        """The user changed the picture's curves, axes or 3 Save's values since it came: an undo or redo step (a curve
        traced or changed), a curve renamed, a value typed on 1 Axes, a red or blue line moved, or (`edited`) the Name
        box, "The graph shows" (with "Target of the graph"), "Points per octave" or the range to save changed: its
        value is not the value before the user's first change of it (a row selected again, or a name typed back, is
        no change, 2026-11-12).
        (Each new picture, the automatic read's take() and a label read set the typed and moved flags back, so they
        are the user's own after the read; the automatic read and the automatic settings set the values of 3 Save
        with no signal of the user: they are not in `edited`. A changed name, setting or range did not count, and a
        new Use replaced it with no message, 2026-11-11.)"""
        t = self.t
        return bool(t.undo_stack or t.redo_stack or self.renamed or any(t.typed.values()) or any(t.moved.values())
                    or any(self.save_value(k) != was for k, was in self.edited.items()))

    def user_edited(self, what, before):
        """A value of 3 Save that the user changed (what: "name", "shows", "ppo" or "range"; before: its value before
        this change, as save_value gives it): users_work compares the value with the one before the first change."""
        self.edited.setdefault(what, before)

    def save_value(self, what):
        """A value of 3 Save as users_work compares it: the Name box, "The graph shows" (the type and, for a
        difference from a target, that target: a target in the hidden list changes nothing), "Points per octave", or
        the range to save as two numbers (a text that is not a number as it is)."""
        tv = self.t.v

        def number(x):
            try:
                return float(str(x).strip().replace(",", "."))
            except ValueError:
                return str(x)
        if what == "range":
            return number(tv["fmin"]), number(tv["fmax"])
        if what == "shows":
            kind = self.shows.currentData()
            return kind, (self.comp.currentData() or "") if kind in DIFFERENCES else ""
        return tv[what]

    def shows_selected(self, _i):
        """A selection of the user in "The graph shows" or in "Target of the graph" (the same row again too): the
        row of the target, the add button's name and the two notes follow it."""
        self.user_edited("shows", self.shows_value)
        self.shows_value = self.save_value("shows")
        self.update_ui()

    def unadded_curves(self):
        """The number of curves with data that the user traced or changed and did not add: a new picture from a
        website would replace them (Find…'s Use stops for them). A picture from a website whose curves only the
        automatic read made, with no work of the user (users_work), has none: a new Use replaces it."""
        t = self.t
        n = sum(map(t.has_data, t.curves))
        if not n or self.added:
            return 0
        if self.entry and self.read_ok is not None and not self.users_work():
            return 0
        return n

    def changed_picture(self):
        """A picture with no curve that the user changed (users_work: a typed axis value, a moved line, a changed
        value of 3 Save …): a new Use would replace that work too. For a picture from a website, only after its
        automatic read (the read told the user to correct a step); a picture of the user too (it was replaced with no
        message, 2026-11-11). A picture with no change is replaced."""
        t = self.t
        if not t.has_image or any(map(t.has_data, t.curves)) or (self.entry and self.read_ok is None):
            return False
        return self.users_work()

    def load_image(self, qimg, name="Traced graph", jpeg=False, entry=None):
        """A picture into the tracer. entry: the database entry of a picture from a website (/api/db/entry's): its
        name with its tag is the picture's name, "The graph shows" goes to the type of the entry (select_shows: a
        website's graph is not compensated), and the automatic read (read_graph) replaces the label read.
        A picture of SYNC_PIXELS or less loads at once. A larger one loads in a thread (prepared): until it is
        there, `loading` is True, the status line says so, and the picture and the side take no input, as during the
        automatic read (the picture before stays in sight). A new picture or Remove image meanwhile wins: the late
        answer is not taken. A load that Remove image drops writes the words of before it again, but not a message of
        say(): IDLE (status_after_load)."""
        self.load_token += 1
        token = self.load_token
        self.load_closes = self.closes  # (a close while it loads is a close after the picture came)
        shown = self.entry_name(entry) if entry else name
        t = self.t
        v, ta = dict(t.v), dict(t.ta, manual=set(t.ta["manual"]), notes=dict(t.ta["notes"]))
        if not self.loading:  # (a load that starts during a load: the status line says LOADING)
            # (a message of say() about a step that ended does not come back after the load: IDLE. HAS_PICTURE
            # showed next to the box that says the picture could not open, 2026-11-15)
            now = self.status.text()
            self.status_kept = IDLE if now == self.said else now
            self.focus_kept = self.focusWidget()  # (before the load turns the picture and the side off)
        if qimg.width() * qimg.height() <= SYNC_PIXELS:
            # (take_picture turns the inputs on: a load in a thread that this picture drops is a wait too, and the
            # same picture again then gives a focus, focus_after_load. No control had the focus, the verifier of
            # round 8, 2026-11-16)
            try:
                res, err = prepared(qimg, shown, jpeg, v, ta), None
            except Exception as e:  # noqa: BLE001 - as in tasks.background: the box of a large picture follows
                import traceback
                traceback.print_exc()
                res, err = None, e
            self.picture_loaded(token, res, err, name, entry)
            return
        self._set_loading(True)
        self.status.setText(LOADING)
        tasks.background(lambda: prepared(qimg, shown, jpeg, v, ta),
                         lambda res, err: self.picture_loaded(token, res, err, name, entry), owner=self)

    def _set_loading(self, on):
        self.loading = on
        self._inputs()

    def picture_loaded(self, token, res, err, name, entry):
        """The answer of a load (prepared's dict, or err: what stopped it) into the window, as load_image's
        docstring says; dropped when a new picture or Remove image came after it (token). Then an automatic read
        that ended during the load (late_read) is taken, only if its picture stays (graph_token)."""
        if token != self.load_token:
            return
        late, self.late_read = self.late_read, None
        self.take_picture(res, err, name, entry)
        if late is not None:
            late()

    def take_picture(self, res, err, name, entry):
        """picture_loaded's work: the picture (or the error) into the window."""
        self._set_loading(False)
        if err is not None:  # (its traceback is in the app's log: tasks.background or load_image wrote it)
            self.status.setText(IDLE)  # (the picture before stays)
            self.box("warning", "Trace", f"Couldn't open image ({err})")
            return
        rgb, mark = res["rgb"], res["mark"]
        if ((entry is None or entry is self.entry) and self.entry and self.t.has_image and mark == self.picture_mark
                and not self.added and (self.read_ok is not None or self.reading_graph)):
            # (the picture that the tracer has from the website, again: Ctrl+V after the screen copy, the key two
            # times, or after a close of the tracer. As a picture of yours it would replace the automatic result, the
            # name and the rig; after a read that was not OK (kept_entry), a new read would remove the user's changes.
            # While its read operates, the words of the read follow (say): the status line did not tell that the read
            # continues, 2026-11-15)
            self.say(HAS_PICTURE)
            self.focus_after_load()
            return
        if self.chosen_load != self.load_token:
            # (a new picture: a control selected before its load was for the read or the load before. Open image…
            # kept the focus after it opened a new picture, and Space opened the file window again, 2026-11-15)
            self.chosen_meanwhile = None
        self.picture_mark = mark
        self.sample_open = False  # (a picture of yours: the Guide's sample, set again by the Guide, isn't on any more)
        self.entry = clean_entry_of(entry)  # (its words on one line: they go into the file's first line)
        self.read_target = False
        self.select_shows()
        self.added = False
        self.read_ok = None
        self.auto_note, self.auto_line = "", False
        self.was_closed = self.closes != self.load_closes
        self.renamed = False
        self.edited = {}
        self.graph_token += 1  # (an automatic read still running for the picture before is dropped)
        self._reading_graph(False)
        if entry:
            name = self.entry_name()
        e = res["error"]
        if e is None:
            self.t.take(res["tracer"])  # (Tracer.load's state, made by prepared)
        else:  # (a picture whose axes trip the reader: said, the tracer left empty)
            had = self.focusWidget()
            self.t.unload()
            self.stage.clear_image()
            self.show_name()
            self.changed()
            self.status.setText(IDLE)  # (not LOADING of a large picture)
            # (the full path of the app's log, as the other messages that name it: an installed copy keeps its data
            # out of the program's folder, so "data\app.log" was not where the file is)
            self.box("warning", "Trace", f"Couldn't detect graph axes ({e}). Send the image and {paths.LOG} to "
                     "report this issue.")
            self.focus_open_image(had)
            return
        h, w = rgb.shape[:2]
        self.show_name(name if name != "Traced graph" else "", (w, h))  # (pasted or dropped: "Image")
        self.show_tab(0)  # (a new picture: its axes first)
        self.stage.set_image(rgb, res["qimg"])
        self.saved_note = False
        self.status.setText(IDLE)
        self.fill_comp()
        self.show_values()
        self.changed()
        chosen = self.chosen_meanwhile  # (focus_picture clears it)
        self.focus_picture()
        if not entry:
            self.read_labels()
            return
        self.read_graph()
        if chosen is not None and self.busy and chosen is self.focusWidget():
            # (the automatic read follows the load at once: for the user, one wait. A control selected while the
            # picture loaded stays selected for the end of the read; the read cleared it, and the focus went from
            # Remove image to the picture, 2026-11-15)
            self.chosen_meanwhile = chosen

    def entry_name(self, entry=None):
        """The name of a picture from a website (entry: the window's when None): the entry's name and its database's
        tag, as a downloaded entry's."""
        e = clean_entry_of(entry if entry is not None else self.entry) or {}
        return f"{e.get('name', '')} ({e.get('tag', '')})" if e.get("tag") else e.get("name", "")

    def source_note(self):
        """The part of a traced file's first line that names the website and the entry's link (on one line: a line
        end in a list's words would make data lines)."""
        e = clean_entry_of(self.entry)
        return f" (an image from {e.get('site')}: {e.get('link')})" if e and e.get("link") else ""

    def _reading_graph(self, on):
        """While the automatic read runs, the picture and the side take no input (take() then replaces the tracer's
        state: the user's work would go)."""
        self.reading_graph = on
        self._inputs()

    def _inputs(self):
        """The picture, the side and Guide take input only while no automatic read runs and no picture loads. Such a
        time begins with no control selected in it (eventFilter); busy is set after the picture and the side go off,
        so Qt's own move of their focus is not taken as the user's."""
        busy = self.reading_graph or self.loading
        for w in (self.stage, self.side_scroll, self.guide_btn):
            w.setEnabled(not busy)
        if busy and not self.busy:
            self.chosen_meanwhile = None
        self.busy = busy

    def read_graph(self):
        """The automatic read of a picture from a website (trace_core.auto_read) off the window's thread; its answer
        taken into the window's tracer: all checks OK, 3 Save with the traced curve; else the tab of the first check
        that failed, with its reason (the user corrects that step); an error, 1 Axes and the labels read."""
        t = self.t
        if not t.has_image or not self.entry:
            return
        from ui import ocr
        rgb, jpeg, name, entry = t.px.copy(), bool(t.ta["jpeg"]), self.entry_name(), self.entry
        # (an entry of a target: the read looks for the target line alone, also beside a measurement. An entry of a
        # measurement: the read does not take a gray line alone as the curve)
        kind = entry.get("kind")
        want = {"want": kind} if kind in ("target", "measurement") else {}
        self.graph_token += 1
        token = self.graph_token
        t.label_token += 1  # (a label read still running is dropped)
        self.reading = False
        self._reading_graph(True)
        self.status.setText(READING)
        self.update_ui()

        def done(res, err):
            if token != self.graph_token:  # (another picture, or the picture removed, meanwhile)
                return
            if self.loading:
                # (a new picture loads: the read waits for the load's end, and goes when the picture changes. It went
                # into the tracer during the load, with 3 Save and its own words in the status line, 2026-11-12)
                self.late_read = lambda: done(res, err)
                return
            self._reading_graph(False)
            if err is not None:  # (its traceback is in the app's log: tasks.background wrote it; no Python words here)
                self.read_ok = False
                self.show_tab(0)
                self.status.setText(READ_ERROR)
                self.read_labels()
                self.focus_picture()
                return
            self.take_read(res, entry)
            self.focus_picture()
        tasks.background(lambda: tc.auto_read(rgb, ocr.words, jpeg, name, **want), done, owner=self)

    def focus_picture(self):
        """The focus on the picture, when there is one and it takes input: the tracer's keys then act on it (Space
        moves it; A, S, Delete…). Each new picture, the end of each automatic read (whatever tab it shows) and the
        tracer that opens (open_trace, not when it was open behind Make an EQ) come here. Open image…, the first
        control for Qt, had it in each way that the tracer opens with a picture (Find…, a picture or a picture file
        pasted, Trace a graph image… with a picture), and Space opened the file window. After a read, no control had
        it when it began with the focus on the picture or in the side: the read turns them off (all measured,
        2026-11-15). Not 3 Save's main button: the side's buttons take no focus so that Space stays the picture's
        (with the focus, Add as measurement took Space and added the curve, measured). A control that the user
        selected while a read ran or a picture loaded (Tab or a click on Open image… or Remove image: they stay on)
        keeps the focus, as after Calculate's run. But a new picture that comes after that read or load gets it
        (take_picture drops the record). A large picture that loads and does not change the picture also comes here
        (focus_after_load)."""
        if self.busy:  # (the picture takes no input: the end of the read or of the load comes here again)
            return
        chosen, self.chosen_meanwhile = self.chosen_meanwhile, None
        f = self.focusWidget()
        if f is not None and f is chosen and f.isEnabled() and f.isVisible():
            return
        if self.t.has_image and self.stage.isVisible():
            self.stage.setFocus(Qt.OtherFocusReason)

    def focus_after_load(self):
        """The focus after a load that does not change the picture: the same picture of a website again (HAS_PICTURE,
        also a small one that drops a load in a thread), or a load that Remove image dropped before No to its question
        (remove_image). A load in a thread turned the picture off, and no control had the focus after it (measured,
        2026-11-15; the small picture, 2026-11-16). As for a new picture, focus_picture: a control that the user
        selected during the load keeps it, else the picture has it. But a control that had the focus when the load
        started and still has it keeps it (Open image… or Remove image: the load does not turn them off), because
        nothing changed: the picture took it, and Space then did not push that control (the verifier of round 8,
        2026-11-16; 87b3f09 kept it there)."""
        had, self.focus_kept = self.focus_kept, None
        f = self.focusWidget()
        if f is not None and f is had and f is not self.stage and f.isEnabled() and f.isVisible():
            if not self.busy:  # (a read that still operates needs the record of a selection for its end)
                self.chosen_meanwhile = None  # (the record of the load goes, as in focus_picture)
            return
        self.focus_picture()

    def status_after_load(self):
        """The status line after a load that Remove image dropped (Yes then writes its own words). While the
        automatic read operates, the words of the read (a read that ended during the load writes its own words next:
        late_read). Else the words of the status line when the load started (status_kept: for example, the instruction
        of a read that was not OK). A message of say() about a step that ended does not come back: IDLE (load_image)."""
        self.status.setText(READING if self.reading_graph else self.status_kept)

    def take_read(self, r, entry):
        """auto_read's answer (an AutoRead) into the window: the tracer's state taken (a crop of the picture: the
        stage, the name, the size, the values and the settings shown again), then the tab that the result needs.
        entry: the one the read was for (the window's can go meanwhile: its close)."""
        t = self.t
        e = entry or {}
        only = bool(getattr(r, "target_only", False))  # (the picture has only a target line: its curve is that line)
        if r.target is not None:
            r.target["website_line"] = True  # (this curve was the target line: said when the user changes it)
        t.take(r.tracer)
        self.stage.set_image(t.px)
        self.show_name(t.src_name, (t.W, t.H))
        self.read_ok = bool(r.ok)
        self.read_target = only and r.ok
        # (Find… for a target, "Targets and measurements": the user wants the entry's curve as a target; the target
        # line of the picture is then a second target, said apart from it (auto_words). A target line alone: a
        # target, unless Find… for a measurement wants it as a measurement)
        self.select_shows()
        if r.ok:
            # (the site in quotation marks: a cut site ended in "…" and then the period of the sentence, 2026-11-12)
            site = e.get("site", "")
            # (a curve that goes out of the grid: where, and to where the app traced it, in the words of trace_curve;
            # the saved measurement ends there. The instruction then starts a new line: these words can be several
            # sentences, and the new line keeps the instruction easy to find)
            out = getattr(r, "out_words", "")
            # (the name of the add button and the words about a target line follow "The graph shows": auto_words)
            self.auto_note = (f"Traced {'target' if only else 'graph for'} "
                              f"“{self.note_name(e.get('name', ''))}”"
                              + (f" from “{self.note_name(site)}”." if site else ".")
                              + (f" {out}\n" if out else " ")
                              + "Verify it against the image, then click ")
            self.auto_line = r.target is not None
            self.status.setText(IDLE)
            self.show_tab(2)
        else:
            first = next(c for c in r.checks if not c.ok)
            not_graph = first.name == "axes_plot"
            # (not a graph: nothing to correct on a step, a new picture is necessary; the label read then gives 1 Axes
            # its own note, as for any picture). The instruction to correct a step starts a new line: the reason of
            # trace_curve has up to 5 sentences, and the new line keeps the instruction easy to find
            # (trace_kind: the picture has the other kind of curve than the entry; trace_single of a target line
            # alone: two target lines. The reason tells what to change on the website, then a new picture)
            new = first.name == "trace_kind" or (only and first.name == "trace_single")
            # (tc.sentences: a cause with no end period gets one before the instruction on the same line, "No graph
            # grid found. Copy a new graph image …")
            text = tc.sentences([READ_FAILED, first.reason] + ([NOT_GRAPH] if not_graph else [])) + (
                "" if not_graph else "\n" + NOT_GRAPH if new else "\n" + CORRECT_STEP)
            axes = first.name.startswith("axes")
            if axes and not not_graph:
                t.axis_note = t.detect_note = text  # (also on 1 Axes; a label read starts from it)
            self.show_tab(0 if axes else 1)
            self.status.setText(text)
        self.show_values()
        self.changed()
        self.settle_layout()
        if not r.ok and r.checks and next(c for c in r.checks if not c.ok).name == "axes_plot":
            self.read_labels()  # (not a graph of the website: today's way for a picture)

    def settle_layout(self):
        """The layouts' requests done at once, before the window paints: after the automatic read, 3 Save's note had
        19 to 38 px of the 76 px that it needs when it showed, and all of it only 2 or 3 turns of the event loop later
        (about 10 ms; measured 2026-11-11), as each turn worked out one more level of the wrapped words' heights.
        A few passes: each one can ask for one more."""
        from PySide6.QtCore import QEvent
        for _ in range(4):
            QApplication.sendPostedEvents(None, QEvent.LayoutRequest)

    def note_name(self, name):
        """A name as 3 Save's note shows it: the wait window's rule for a long name (picture_wait.heading_name: 80
        characters at most, and no word wider than the note). A name of 500 characters with no space, of an entry or
        of a file, made the side wider than the window."""
        from ui.picture_wait import heading_name
        self.save_note.ensurePolished()  # (its font, from the style sheet)
        return heading_name(name, self.save_note.fontMetrics(), self.note_room())

    def note_room(self):
        """The width of 3 Save's note when the side is at its narrowest (the side's scroll bar shows): the side's width
        less the insets of the side and of 3 Save's card."""
        card = self.save_note.parentWidget()
        card.ensurePolished()
        inset = 0
        for m in (self.side_scroll.widget().layout().contentsMargins(), card.contentsMargins(),
                  card.layout().contentsMargins()):
            inset += m.left() + m.right()
        return SIDE - inset - self.side_scroll.verticalScrollBar().sizeHint().width()

    def remove_image(self):
        """Remove image: the picture and its curves go (a question first when it has curves). A picture that loads
        meanwhile is dropped first: the question is about the picture in sight (an automatic read of it that ended
        during the load goes in when it stays, late_read). Then the focus as with no picture: focus_open_image. After
        No, a dropped load gives the focus as a load that does not change the picture (focus_after_load), but Remove
        image keeps it when it had it, as after No with no load (and no record of a selection stays). A dropped load
        gives the status line its words of before the load (status_after_load)."""
        t = self.t
        had = self.focusWidget()
        late = None
        # (the load turned the picture off: focus_after_load after No. Remove image with the focus was the user's: Qt
        # does not move the focus there when the load turns a control off, measured 2026-11-15)
        dropped = self.loading and had is not self.remove_btn
        if self.loading:
            self.load_token += 1
            late, self.late_read = self.late_read, None
            self._set_loading(False)
            self.status_after_load()  # (not LOADING)
        if not t.has_image:
            return
        if any(map(t.has_data, t.curves)) and self.box(  # (No the default: the curves can't be had back)
                "question", "Remove image", "Remove this image and its traced curves?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            if late is not None:
                late()
            elif dropped:
                # (Remove image pushed with no move of the focus, as a screen reader pushes it, during the load of a
                # large picture, then No: no control had the focus. The verifier of round 5, 2026-11-15. Space on
                # Remove image, which had the focus before the load, moved the focus to the picture: the verifier of
                # round 6, 2026-11-15)
                self.focus_after_load()
            else:
                # (Remove image keeps the focus, but not as a selection of the dropped load: after Tab to Remove image
                # during the load, Space and No, Trace a graph image… left the focus on Remove image, not on the
                # picture, measured 2026-11-15)
                self.chosen_meanwhile = None
            return
        self.entry, self.added, self.read_ok, self.auto_note, self.auto_line = None, False, None, "", False
        self.read_target = False
        self.select_shows()
        self.picture_mark = None
        self.was_closed = self.renamed = False
        self.edited = {}
        self.graph_token += 1  # (an automatic read still running is dropped)
        self._reading_graph(False)
        t.unload()  # (also the typed values and moved lines: trace_core)
        t.v.update(d1="", d2="", f1="", f2="", name="")
        t.ta.update(notes={}, dashed_found=False, last_ocr=None, last_trace=None)
        if t.ta["enabled"] and not t.is_your_value("dashed"):
            t.v["dashed"] = False
        self.reading = False
        self.stage.clear_image()
        self.show_name()
        self.saved_note = False
        self.save_note.setText("")
        self.show_values()
        self.changed()
        self.status.setText("Image removed")
        self.focus_open_image(had)

    def focus_open_image(self, had):
        """The focus when the tracer has no picture (after Remove image, or a picture whose axes the reader cannot
        read): on Open image…, as in a new tracer, unless had (the
        control with the focus before) is a different control of the user and keeps it. Remove image hides: Qt gave
        the focus to Guide, and Space started the Guide. Or the empty picture kept it, and Space did nothing (both
        measured, 2026-11-15). A hidden had does not keep it: after Yes to Remove image, Remove image hid while the
        message box of Qt was the active window, so Qt did not move the focus, and when the tracer was the active
        window again, Qt gave it to Guide (measured with a real box, round 10, 2026-11-16)."""
        # (had went when Remove image hid or a row of the curves was made again; the order of the tests keeps a
        # deleted control away from isVisibleTo and isAncestorOf)
        if (had is None or had is not self.focusWidget() or not had.isVisibleTo(self)
                or self.stage.isAncestorOf(had)):  # (also True for the picture itself)
            # (the drop zone's Open image… while the top row's is hidden: with no picture shown)
            (self.open_btn if self.open_btn.isVisibleTo(self) else self.stage.choose_btn).setFocus(Qt.OtherFocusReason)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() or e.mimeData().hasImage():
            e.acceptProposedAction()

    def dropEvent(self, e):
        md = e.mimeData()
        entry = self.kept_entry()
        for u in md.urls():
            if u.isLocalFile():
                self.open_file(u.toLocalFile(), entry)
                return
        if md.hasImage():
            self.load_image(QImage(md.imageData()), entry=entry)

    def paste(self):
        img = QApplication.clipboard().image()
        if img.isNull():
            self.say(NO_CLIPBOARD)
            return
        self.load_image(img, entry=self.kept_entry())

    def closeEvent(self, e):
        # (the entry belongs to the picture, which stays: an add after the window opens again still names the website
        # and records the source. The next picture is a picture of yours, unless it comes from a website again.)
        self.was_closed = True
        self.closes += 1
        super().closeEvent(e)

    # ---------------------------------------------------------------- axes
    def value_typed(self, key, lim):
        b, t = self.boxes[key], self.t
        text = b.text().strip().replace(",", ".")
        before = self.save_value("range")  # (the range before this change: users_work)
        # (the box's own tooltip, as made with it: back after a bad value is corrected or emptied. A screen reader
        # reads the tooltip of the moment: help_window.tag sets no description)
        own_tip = self.box_tip(key)
        if text == "":
            t.v[key] = ""
            theme.mark(b, bad=False)
            b.setToolTip(own_tip)
        else:
            try:
                x = float(text)
                bad = self.limits.check(lim, x, lambda _k: None)
            except ValueError:
                bad = ("bad", "Enter a number")
            theme.mark(b, bad=bool(bad))
            b.setToolTip(bad[1] if bad else own_tip)
            if bad:
                return
            t.v[key] = text
        if key in ("d1", "d2", "f1", "f2"):
            t.typed[key[0]] = True
            t.fit_settings()
        else:
            t.mark_your_value(key)
            self.user_edited("range", before)
        self.show_values()  # (points per octave and the range follow the axes' values; the box typed in is left be)
        self.render_auto_settings()
        self.update_ui()

    def box_tip(self, key):
        """A value box's own tooltip (not the message of a bad value): its Help line and its limits."""
        return _range_tip(help_of(_box_help_key(key)), self.limits.text(self.box_limits[key]))

    def value_left(self, key, lim):
        """Leaving a box with a value past its limits: moved to the limit (said)."""
        b = self.boxes[key]
        try:
            x = float(b.text().strip().replace(",", "."))
        except ValueError:
            return
        y = self.limits.clamp(lim, x)
        if y != x:
            b.setText(f"{y:g}")
            self.value_typed(key, lim)
            self.say(f"Adjusted to {y:g} (allowed: {self.limits.text(lim)})")

    def lines_moved(self):
        self.show_values()
        self.update_ui()

    def every_changed(self, on):
        self.t.v["every"] = on
        self.update_ui()

    def detect_again(self):
        t = self.t
        if not t.has_image:
            return
        try:
            t.detect()
        except Exception as e:  # noqa: BLE001 - (as on loading)
            import traceback
            traceback.print_exc()
            self.box("warning", "Trace", f"Couldn't detect axes ({e})")
            return
        t.typed = {"d": False, "f": False}
        self.fit_and_show()
        self.read_labels()

    def read_again(self):
        self.t.typed = {"d": False, "f": False}
        self.read_labels()

    def read_labels(self):
        """The axis labels read with Windows' text reader, off the window's thread; the values filled in after."""
        t = self.t
        if not t.has_image:
            return
        from ui import ocr
        before = getattr(t, "detect_note", t.axis_note)  # (not the last reading's note: it added up)
        # (tc.sentences: the note of the automatic read, "Axes: 20 Hz to 20 kHz, -10 to 30 dB", has no end period)
        self.axis_note.setText(tc.sentences([before, "Reading axis labels…"]))
        t.moved = {"d": False, "f": False}
        t.label_token += 1
        self.reading = True
        self.update_ui()

        def done(res, err):
            if t.label_token != token:  # (another picture, or read again, meanwhile)
                return
            self.reading = False
            if err is not None:
                # (ocr.Unavailable's words end with a period: it goes, as the sentence has its own)
                t.axis_note = tc.sentences([before, f"Couldn't read axis labels: {str(err).rstrip('.')}. Enter the "
                                                    "values manually."])
            else:
                t.use_labels(res, before)
            self.show_values()
            self.render_auto_settings()
            self.update_ui()
        token = t.label_token
        tasks.background(lambda: t.read_labels(ocr.words), done, owner=self)

    # ---------------------------------------------------------------- trace
    def set_tool(self, key):
        self.tool = key
        for k, b in self.tool_btns.items():
            b.setChecked(k == key)
        self.status.setText(IDLE)

    def select_curve(self, i):
        self.t.cur = i
        self.changed()

    def add_curve(self):
        if self.t.has_image:
            self.say(self.t.add_curve())
            self.changed()

    def remove_curve(self, i):
        self.t.remove_curve(i)
        self.changed()

    def auto_trace(self):
        self.say(self.t.auto_trace())
        self.changed()

    def smooth(self):
        self.t.smooth()
        self.changed()

    def undo(self):
        self.t.undo()
        self.changed()

    def redo(self):
        self.t.redo()
        self.changed()

    def clear(self):
        self.say(self.t.clear())
        self.changed()

    def tol_moved(self, v):
        self.t.v["tol"] = v
        self.t.mark_your_value("tol")
        self.render_auto_settings()

    def dashed_changed(self, on):
        self.t.v["dashed"] = on
        self.t.mark_your_value("dashed")
        self.render_auto_settings()

    def name_typed(self, text):
        self.user_edited("name", self.t.v["name"])
        self.t.v["name"] = text

    def ppo_changed(self, _i):
        self.user_edited("ppo", self.t.v["ppo"])
        self.t.v["ppo"] = self.ppo.currentData()
        self.t.mark_your_value("ppo")
        self.render_auto_settings()

    # ---------------------------------------------------------------- automatic settings
    def _save_trace_settings(self):
        """The automatic settings' switch into the app's settings, written half a second after the last change,
        without redrawing the other screens (as Listen's)."""
        ta, sw = self.t.ta, self.page.sw
        sw.s["trace"] = {"enabled": ta["enabled"]}
        if not hasattr(self, "_save_timer"):
            self._save_timer = QTimer(self, singleShot=True, interval=500, timeout=sw.save)
            QApplication.instance().aboutToQuit.connect(sw.save)
        self._save_timer.start()

    def auto_switched(self, on):
        self.t.ta["enabled"] = on
        self._save_trace_settings()
        self.fit_and_show() if on else self.render_auto_settings()

    def make_auto(self, k):
        self.t.make_auto(k)
        self.fit_and_show()

    # ---------------------------------------------------------------- save
    def fill_comp(self):
        """"Target of the graph": the targets of the app, one of which a graph may show the difference from. Nothing
        is selected at first, and the box shows its gray placeholder "Select target…" (not a row of the list): the app
        does not know the target of a graph, so the user selects it (the first target of the list would go into the
        curve with no selection). With no target in the app, the list is off and its placeholder says so."""
        was = self.comp.currentData()
        targets = (getattr(self.page, "inputs", None) or {}).get("targets", [])
        self.comp.clear()
        self.comp.setPlaceholderText("Select target…" if targets else "No targets available")
        for n in targets:
            self.comp.addItem(os.path.splitext(n)[0], n)
        self.comp.sort_items()
        self.comp.setCurrentIndex(self.comp.findData(was) if was else -1)
        self.comp.setEnabled(bool(targets))
        self.shows_value = self.save_value("shows")  # (not a selection of the user: shows_selected)
        self.show_graph_type()

    def follow_targets(self):
        """Make an EQ shows its files again (EqFiles.show_inputs: a target added, deleted or moved, here or there):
        "Target of the graph" gets the targets of the app when they are not the ones in the list. The same targets
        change nothing: filled again, an open list lost the row that the arrow keys had marked (measured,
        2026-11-17; Make an EQ also shows its files again when the database lists come)."""
        targets = (getattr(self.page, "inputs", None) or {}).get("targets", [])
        if sorted(targets) != sorted(self.comp.itemData(i) for i in range(self.comp.count())):
            self.fill_comp()

    def compensation(self):
        """A graph that shows the difference from a target (compensated; a measurement or a target line): that
        target's curve, to add back, and the words for the file's first line. (None, "") for the other types of
        graph. A difference with no target selected: an error with the words of what to do first."""
        if self.shows.currentData() not in DIFFERENCES:
            return None, ""
        name = self.comp.currentData()
        if not name:
            raise ValueError(SELECT_TARGET if self.comp.count() > 0 else NO_TARGETS)
        S = self.page.S
        # (as it is: the site's graph smoothing off, which would round off its peaks; its level is evened out later)
        r = self.page.svc.call("/api/preview", {"src": "app", "kind": "target", "names": [name],
                                                "settings": dict(S, site=dict(S["site"], smooth_level=0))})
        if r.get("error"):
            raise ValueError(r["error"])
        f = [20.0]
        while f[-1] < 20000:
            f.append(f[-1] * 2 ** (1 / 48))  # (squiglink's grid)
        lf, vals = np.log(f), np.asarray(r["vals"], float)
        return (lambda x: float(np.interp(math.log(x), lf, vals))), \
            f" (the graph showed the difference from {os.path.splitext(name)[0]}: the app added this target)"

    def outputs(self, only_current=False, name=None):
        """The files to save (trace_core's outputs; name: in place of the Name box's). A picture from a website: their
        first line also names the website and the entry's link."""
        comp, note = self.compensation()
        return self.t.outputs(only_current, comp, note + self.source_note(), name=name)

    def source(self, name):
        """The source record of an add from a picture from a website (eq.service records it for the files: their rig
        is the database's), with `name`: the entry's for a measurement, the target's own for a target."""
        e = self.entry
        return dict({k: v for k, v in e.items() if k != "as"}, name=name) if e and e.get("site_url") else None

    def save(self, kind, outs=None, title=None, at=None):
        """Into the app: a measurement (the traced curves as one device, made the one in use) or a target. outs: the
        files to add (none: the window's curves, as outputs() makes them); title: the title of the service's error
        box; at: the button that was clicked (its bubble's place; none: the add button)."""
        page = self.page
        at = at or self.save_btn
        title = title or f"Add as {kind}"
        # (a target line alone, as a measurement: outputs() leaves out a curve with the "target" mark, unless it is the
        # selected one and the only one to save)
        alone = not any(self.t.has_data(c) and not c.get("target") for c in self.t.curves)
        try:
            outs = outs if outs is not None else self.outputs(kind == "target" or alone)
        except (ValueError, ArithmeticError) as e:
            self.tell(at, str(e))
            return
        # (all channels in one go: one number for the set when names are taken, so they stay one device)
        body = {"kind": kind, "files": [{"name": o["file"], "content": o["text"]} for o in outs], "settings": page.S}
        src = self.source(self.entry["name"] if kind == "measurement" and self.entry else
                          os.path.splitext(outs[0]["file"])[0])
        if src:
            body["source"] = src
        r = page.svc.call("/api/files/add", body)
        if r.get("error"):
            self.box("warning", title, r["error"])
            return
        self.added = True
        names, page.S, inputs = r["names"], r["settings"], r["inputs"]
        if kind == "measurement" and inputs:  # a traced graph is a device of its own: exactly its files in use
            page.S["files"]["excluded"] = [m["name"] for m in inputs["measurements"] if m["name"] not in names]
            page.svc.call("/api/settings", {"settings": page.S})
        st = page.svc.call("/api/state")
        if "inputs" in st:
            page.S = st["settings"]
            page.show_inputs(st["inputs"])
            page.show_settings()
            page.load_curves()
        what = "target" if kind == "target" else f"{len(names)}-curve measurement" if len(names) > 1 else "measurement"
        shown = "”, “".join(self.note_name(os.path.splitext(n)[0]) for n in names)
        self.saved_note = True
        self.save_note.setText(f"Added {what} “{shown}”. Close this window to view it on the graph, or keep tracing."
                               + (" (Only the selected curve was added: targets hold one curve.)"
                                  if kind == "target" and title == "Add as target"
                                  and sum(map(self.t.has_data, self.t.curves)) > 1 else ""))
        gaps = self.t.gaps_text(outs)
        if gaps:
            self.tell(at, gaps)

    def add_target_line(self):
        """Add the target line as target…: the curve that the automatic read marked as the target line, added as a
        target under the name that the user gives (Add as measurement leaves it out)."""
        from ui.window_parts import ask_text  # (looked up here: the tests answer it)
        t = self.t
        i = next((i for i, c in enumerate(t.curves) if c.get("target") and t.has_data(c)), None)
        if i is None:
            return
        title = "Add the target line as target"
        name, ok = ask_text(self, title, "Name of the target", f"Target from {t.src_name}", "Add")
        if not ok or not name.strip():
            return
        was = t.cur
        t.cur = i  # (outputs' "only the selected curve" is this one)
        try:
            outs = self.outputs(True, name=name.strip())
        except (ValueError, ArithmeticError) as e:
            self.tell(self.save_line, str(e))
            return
        finally:
            t.cur = was
        self.save("target", outs, title, self.save_line)

    def save_txt(self):
        """The traced curves as .txt files wherever you choose: the measurement curves, or a target line alone (as
        the add of a measurement, save: the box said "Trace a curve first." for a traced target line, 2026-11-16)."""
        alone = not any(self.t.has_data(c) and not c.get("target") for c in self.t.curves)
        try:
            outs = self.outputs(alone)
        except (ValueError, ArithmeticError) as e:
            self.tell(self.download_btn, str(e))
            return
        start = os.path.join(os.path.expanduser("~"), "Downloads")
        if len(outs) == 1:
            path, _ = QFileDialog.getSaveFileName(self, "Save the traced curve", os.path.join(start, outs[0]["file"]),
                                                  "Text (*.txt)")
            paths = [path] if path else []
        else:
            folder = QFileDialog.getExistingDirectory(self, "A folder for the traced curves", start)
            paths = [os.path.join(folder, o["file"]) for o in outs] if folder else []
            there = [os.path.basename(p) for p in paths if os.path.exists(p)]
            if there and self.box("question", "Save .txt", "These files already exist in this folder:\n\n" + "\n".join(there)
                                  + "\n\nReplace them?", QMessageBox.Yes | QMessageBox.No,
                                  QMessageBox.No) != QMessageBox.Yes:
                return
        for path, o in zip(paths, outs):
            try:
                textfile.write_atomic(path, o["text"])
            except OSError as e:  # (a folder you can't write to, a file another program holds: said, not silent)
                # (an error that ends with a period loses it: no ".." before the instruction)
                self.box("warning", "Trace", f"Couldn't save {os.path.basename(path)}: {str(e).rstrip('.')}. Try another "
                         "folder.")
                return
        if paths:  # (said here, under the buttons, as Add as measurement's: never in the window behind, UI-RULES 7)
            files = ", ".join(self.note_name(os.path.basename(p)) for p in paths)
            self.save_note.setText(f"Saved {files}")
            self.saved_note = True  # (kept until something changes, as "Added …": the next redraw wiped it at once)
            gaps = self.t.gaps_text(outs)
            if gaps:
                self.tell(self.download_btn, gaps)

    # ---------------------------------------------------------------- keys
    def keyPressEvent(self, e):
        st = self.stage
        typing = isinstance(QApplication.focusWidget(), (QLineEdit, QComboBox))
        key, mods = e.key(), e.modifiers()
        if (self.reading_graph or self.loading) and not (mods & Qt.ControlModifier and key == Qt.Key_V):
            # (the automatic read runs or a picture loads: no key changes the tracer, but a new picture)
            return super().keyPressEvent(e)
        if key == Qt.Key_Space and not typing:
            if not e.isAutoRepeat():
                st.space = True
            return
        if typing:
            return super().keyPressEvent(e)
        # (a key whose control is on a tab shows that tab first, so you see what it changed: Undo and Redo are 2
        # Trace's, the arrows move a line of 1 Axes. They acted on a hidden tab, 2026-11-10. Ctrl+V, F, + and - are
        # the picture's own: no tab changes)
        ctrl = bool(mods & Qt.ControlModifier)
        if ctrl and key in (Qt.Key_Z, Qt.Key_Y):
            if self.t.has_image:
                self.show_tab(1)
            self.redo() if key == Qt.Key_Y or mods & Qt.ShiftModifier else self.undo()
            return
        if ctrl and key == Qt.Key_V:
            if not e.isAutoRepeat():  # (a held key: one paste)
                self.paste()
            return
        if ctrl or mods & Qt.AltModifier:
            return super().keyPressEvent(e)
        if st.sel_line and key in (Qt.Key_Up, Qt.Key_Down, Qt.Key_Left, Qt.Key_Right):
            d = (10 if mods & Qt.ShiftModifier else 1) / max(1, st.view["s"]) * (-1 if key in (Qt.Key_Up, Qt.Key_Left) else 1)
            if (st.sel_line[0] == "y") == (key in (Qt.Key_Up, Qt.Key_Down)):
                self.show_tab(0)  # (the line's values are 1 Axes')
                self.t.cal[st.sel_line] += d
                self.t.moved["d" if st.sel_line[0] == "y" else "f"] = True
                self.fit_and_show()
            return
        acts = {Qt.Key_T: lambda: self.set_tool("trace"), Qt.Key_D: lambda: self.set_tool("draw"),
                Qt.Key_E: lambda: self.set_tool("erase"), Qt.Key_H: lambda: self.set_tool("pan"),
                Qt.Key_A: self.auto_trace, Qt.Key_S: self.smooth, Qt.Key_F: st.fit_now,
                Qt.Key_Plus: lambda: st.zoom(1.25), Qt.Key_Equal: lambda: st.zoom(1.25), Qt.Key_Minus: lambda: st.zoom(0.8),
                Qt.Key_Backspace: self.clear, Qt.Key_Delete: self.clear}
        if key in acts and self.t.has_image:
            if key not in (Qt.Key_F, Qt.Key_Plus, Qt.Key_Equal, Qt.Key_Minus):
                self.show_tab(1)  # (a key of the Trace step: its card shown, where the curves change)
            acts[key]()
            return
        super().keyPressEvent(e)

    def keyReleaseEvent(self, e):
        if e.key() == Qt.Key_Space and not e.isAutoRepeat():
            self.stage.space = False
        super().keyReleaseEvent(e)
