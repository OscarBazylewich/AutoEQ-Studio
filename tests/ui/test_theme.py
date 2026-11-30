"""The app's look (ui\\theme.py, theme_tokens.py, theme_sheet.py, icons.py: Windows 11's, 2026-10-23): Windows'
contrast themes followed (and left again), checked buttons drawn as checked, text that keeps 4.5:1 on what it sits on
whatever Windows' accent colour, the accent followed (also when it changes while the app runs), the graph's colours
told apart (the dataviz skill's checks, tests\\helpers\\palette.py), Windows 11's symbols beside buttons' words, and
the shared parts the checkers' findings of 2026-10-23 were about: a menu's notes readable, Windows 11's chevrons on
menu buttons and submenus, a card's title in a fold title's size, and a card's title and content at one inset.
The first two moved from selftest.py's contrast_checks and eq_checks.py's review_checks.

Those that apply the theme do it in a Python of their own: applying it restyles the whole application and, once per
process, installs the theme's screen-reader names for good, which would make the accessibility test of this folder
laxer. The rest only read the colours.
"""
from helpers import session, subproc

COVERS = ("ui.theme", "ui.theme_tokens", "ui.theme_sheet", "ui.icons")
# a few of Windows' accent colours as its palettes (Light 3 … Dark 3; the yellow and red as Windows has them, near
# enough), to try the text's contrast on
ACCENTS = {"blue (Windows' default)": ("#99ebff", "#4cc2ff", "#0091f8", "#0078d4", "#005fb8", "#003e92", "#001a68"),
           "yellow": ("#ffe8a3", "#ffd25c", "#ffc41f", "#ffb900", "#d69b00", "#9e7200", "#694c00"),
           "red": ("#ffb3b8", "#ff7a82", "#f5424e", "#e81123", "#b80d1c", "#8a0a15", "#5c070e"),
           "green": ("#9ff0a4", "#6ccb5f", "#3aa53b", "#107c10", "#0e6b0e", "#0b5a08", "#073f05"),
           "purple": ("#d9c2ff", "#c19ff2", "#a383db", "#8764b8", "#6b4c99", "#513a77", "#3b2a57"),
           "grey": ("#d9d9d9", "#b3b3b3", "#8c8c8c", "#767676", "#5e5e5e", "#454545", "#2e2e2e")}
TEXT_ON = (("ink", "bg"), ("ink", "card"), ("ink", "field"), ("ink", "menu"), ("ink", "subtle_hover"),
           ("ink2", "bg"), ("ink2", "card"), ("muted", "bg"), ("muted", "card"), ("muted", "field"),
           ("muted", "subtle_sel"), ("muted", "menu"), ("sel_ink", "sel"), ("on_accent", "accent"),
           ("accent_text", "card"), ("accent_text", "accent_soft"), ("warn", "warn_bg"), ("warn", "card"),
           ("err", "card"), ("good", "card"), ("good", "pill"))

CONTRAST = r'''
import json, sys
sys.path.insert(0, sys.argv[1])
from PySide6.QtWidgets import QApplication
qapp = QApplication([])
from ui import theme
hc = dict(theme.LIGHT, bg="#000000", card="#000000", ink="#ffffff", muted="#ffffff", field="#000000",
          accent="#1aebff", on_accent="#000000", btn="#1aebff", on_btn="#000000", on_sel="#000000", c1="#1aebff",
          sel="#1aebff", sel_ink="#000000")
theme.apply(qapp, dark=False, contrast=hc)
css, pal = qapp.styleSheet(), qapp.palette()
on = (theme.tokens()["bg"], "color: #000000" in css and "#1aebff" in css,
      pal.color(pal.ColorRole.HighlightedText).name(), pal.color(pal.ColorRole.Window).name())
theme.apply(qapp, dark=False, contrast=False)
back = theme.tokens()["bg"] == theme.LIGHT["bg"] and "#1aebff" not in qapp.styleSheet()
real = theme.system_tokens()
print(json.dumps({"on": on, "back": back, "real": real}))
'''

# (the fill of a checked and of a plain button, drawn: a point inside the button, left of its words and clear of the
# rounded corners. Only the text of the style sheet was looked at before 2026-11-25, and that passed with the checked
# colours broken.)
CHECKED = r'''
import json, sys
sys.path.insert(0, sys.argv[1])
from PySide6.QtWidgets import QApplication, QPushButton
qapp = QApplication([])
from ui import theme
out = {}
for name, dark in (("dark", True), ("light", False)):
    theme.apply(qapp, dark=dark)
    fills = []
    for on in (True, False):
        b = QPushButton("Trace")
        b.setCheckable(True)
        b.setChecked(on)
        b.resize(120, 32)
        img = b.grab().toImage()
        fills.append(img.pixelColor(6, img.height() // 2).name())
        b.deleteLater()
    out[name] = {"checked": fills[0], "plain": fills[1], "accent": theme.tokens()["accent"],
                 "field": theme.tokens()["field"]}
print(json.dumps(out))
'''


QUESTION = r'''
import json, sys, time
sys.path.insert(0, sys.argv[1])
from PySide6.QtWidgets import QApplication, QMessageBox
qapp = QApplication([])
from ui import theme


def pump(sec):
    end = time.time() + sec
    while time.time() < end:
        qapp.processEvents()
        time.sleep(0.01)


def state(box):
    focus = box.focusWidget()
    return [box.defaultButton().text().replace("&", ""), focus.text().replace("&", "") if focus else None]
theme.apply(qapp, dark=False)
box = QMessageBox(QMessageBox.Question, "Delete", "Delete it?", QMessageBox.Yes | QMessageBox.No)
box.setDefaultButton(QMessageBox.No)
box.show()
box.activateWindow()
pump(0.3)
out = {"as it opens": state(box)}
theme.apply(qapp, dark=True)
pump(0.3)
out["after dark"] = state(box)
theme.apply(qapp, dark=False)
pump(0.3)
out["after light"] = state(box)
box.close()
print(json.dumps(out))
'''


def test_open_question_keeps_its_default(check):
    # (2026-11-27: Windows changed light/dark while “Delete … and its file?” was open, and Yes became the default)
    out = subproc.run_python(QUESTION, session.SESSION.app)
    d = out.data or {}
    check("theme: a Yes/No question that is open keeps No as its default, with the focus, when the look changes "
          "(Yes became the default, and Enter would have deleted)",
          bool(d) and all(v == ["No", "No"] for v in d.values()), d or out.stderr[-300:])


def test_contrast_theme_followed_and_left(check):
    # (Windows' contrast themes: the app's colours become Windows' own for it, here a stand-in set; white text on a
    # button only where the theme says so; and back)
    out = subproc.run_python(CONTRAST, session.SESSION.app)
    d = out.data or {}
    on, back, real = tuple(d.get("on") or ()), d.get("back"), d.get("real") or {}
    # was selftest.py:864
    check("contrast: with a Windows contrast theme on, the app takes its colours (window, text, highlight, the text "
          "on a highlighted button), and goes back after; this PC's theme colours are read",
          on == ("#000000", True, "#000000", "#000000") and back and all(v.startswith("#") and len(v) == 7
                                                                        for v in real.values()),
          (on, back) if d else out.stderr[-300:])


def test_checked_buttons_drawn_checked(check):
    # (dark, then light: the light theme as the old check found it after the EQ screen went dark and back,
    # eq_checks.py lines 1805-1808. Each theme: a checked button is filled with the accent, a plain one is not.)
    out = subproc.run_python(CHECKED, session.SESSION.app)
    d = out.data or {}
    drawn = bool(d) and all(v["checked"] == v["accent"] and v["plain"] != v["accent"] for v in d.values())
    # was eq_checks.py:1815
    check("review: checked buttons are drawn as checked (the tracer's tools, Listen's versions)",
          drawn, d or out.stderr[-300:])


def test_text_keeps_contrast(check):
    from ui import theme_tokens
    low = []
    for name, accent in ACCENTS.items():
        for dark in (False, True):
            t = theme_tokens.build(dark, accent)
            low += [(name, "dark" if dark else "light", a, b, round(theme_tokens.contrast(t[a], t[b]), 2))
                    for a, b in TEXT_ON if theme_tokens.contrast(t[a], t[b]) < 4.5]
    check("theme: text keeps 4.5:1 on what it sits on (the window, cards, boxes, menus, chosen rows, the accent, "
          "warnings), light and dark, whatever Windows' accent colour (blue, yellow, red, green, purple, grey)",
          not low, low[:6])


ACCENT_FOLLOWED = r'''
import json, sys
sys.path.insert(0, sys.argv[1])
from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication, QWidget
qapp = QApplication([])
from ui import theme, theme_tokens
green = ("#9ff0a4", "#6ccb5f", "#3aa53b", "#107c10", "#0e6b0e", "#0b5a08", "#073f05")
now = [theme_tokens.DEFAULT_ACCENT]
theme.accent_palette = lambda: now[0]  # (stands in for Windows' setting)
theme.apply(qapp)  # (following Windows)
before = theme.tokens()["accent"]
w = QWidget()
w.show()
now[0] = green  # (the accent changed in Windows' Settings: Windows tells the app's windows)
QCoreApplication.sendEvent(w, QEvent(QEvent.ThemeChange))
for _ in range(20):
    qapp.processEvents()
want = theme_tokens.build(theme.dark(), green)["accent"]
print(json.dumps({"before": before, "after": theme.tokens()["accent"], "want": want,
                  "was": theme_tokens.build(theme.dark())["accent"], "sheet": want in qapp.styleSheet()}))
'''


def test_accent_follows_windows(monkeypatch, check):
    import winreg

    from ui import theme, theme_tokens

    class Key:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False
    green = bytes.fromhex("9ff0a400" "6ccb5f00" "3aa53b00" "107c1000" "0e6b0e00" "0b5a0800" "073f0500" "f7630c00")
    monkeypatch.setattr(winreg, "OpenKey", lambda *a, **k: Key())
    monkeypatch.setattr(winreg, "QueryValueEx", lambda k, name: (green, winreg.REG_BINARY))
    pal = theme.accent_palette()
    light, dark = theme_tokens.build(False, pal), theme_tokens.build(True, pal)
    monkeypatch.setattr(winreg, "QueryValueEx", lambda k, name: (b"\x00" * 8, winreg.REG_BINARY))
    short = theme.accent_palette()

    def missing(*a, **k):
        raise OSError(2, "The system cannot find the file specified")
    monkeypatch.setattr(winreg, "OpenKey", missing)
    unread = theme.accent_palette()
    out = subproc.run_python(ACCENT_FOLLOWED, session.SESSION.app)
    d = out.data or {}
    check("theme: the accent is Windows' own (its palette's Dark 1 in light, Light 2 in dark, as Windows 11's apps; "
          "Windows' default blue when it can't be read), followed when it changes while the app runs; the graph never "
          "takes it",
          pal[4] == "#0e6b0e" and light["accent"] == light["c1"] == "#0e6b0e" and dark["accent"] == "#6ccb5f"
          and short == unread == theme_tokens.DEFAULT_ACCENT and light["with_eq"] == theme_tokens.GRAPH_LIGHT["with_eq"]
          and d.get("before") == d.get("was") and d.get("after") == d.get("want") != d.get("was") and d.get("sheet"),
          (pal, light["accent"], dark["accent"], d or out.stderr[-300:]))


def test_graph_colours_told_apart(check):
    from helpers import palette
    from ui import theme_tokens as T
    found = {}
    for mode, g, base in (("light", T.GRAPH_LIGHT, T.BASE_LIGHT), ("dark", T.GRAPH_DARK, T.BASE_DARK)):
        main_ok, main = palette.check([g["meas"], g["with_eq"], g["c2"]], mode, base["card"], "all")
        extra_ok, extra = palette.check([g["c3"], g["c5"], g["c4"], g["c2"]], mode, base["card"], "adjacent")
        found[mode] = (main_ok and all(state == "PASS" for _, state, _ in main), extra_ok,
                       round(palette.contrast(g["tgt"], base["card"]), 2), [r for r in main + extra if r[1] != "PASS"])
    check("graph: its colours told apart as the dataviz checks say: measurement, with the EQ and the EQ by any two "
          "(colour-blind eyes too, and 3:1 on the card), the extra curves next to each other, the dashed target 3:1; "
          "light and dark",
          all(m and e and tgt >= 3 for m, e, tgt, _ in found.values()), found)


ICONS = r'''
import gc, json, sys, weakref
sys.path.insert(0, sys.argv[1])
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication, QPushButton
qapp = QApplication([])
if sys.argv[2] == "windows10":  # (Windows 10's icon font, Segoe MDL2 Assets: as if Segoe Fluent Icons weren't there)
    real = QFontDatabase.families
    QFontDatabase.families = staticmethod(lambda *a: [f for f in real(*a) if f != "Segoe Fluent Icons"])
from ui import icons, theme


def colour(b):  # (the symbol's fullest pixel: its colour, give or take the rounding of a blended pixel)
    img = b.icon().pixmap(b.iconSize()).toImage()  # (its own size: 22 x 16, the symbol and the room after it)
    seen = [img.pixelColor(x, y) for x in range(img.width()) for y in range(img.height())]
    best = max(seen, key=lambda c: c.alpha()) if seen else None
    return best.name() if best is not None and best.alpha() > 200 else None
theme.apply(qapp, dark=False, contrast=False)
b = QPushButton("Find…")
icons.put(b, "find")
light, text = colour(b), b.text()
theme.apply(qapp, dark=True, contrast=False)
dark = colour(b)
ref = weakref.ref(b)
del b
gc.collect()
gone = ref() is None
theme.apply(qapp, dark=False, contrast=False)  # (redrawn without the button that's gone)
print(json.dumps({"fluent icons": "Segoe Fluent Icons" in QFontDatabase.families(),
                  "light": light, "dark": dark, "text": text, "gone": gone,
                  "ink": [theme.LIGHT["ink"], theme.DARK["ink"]]}))
'''


def _near(a, b, most=2):
    """Two colours (#rrggbb) the same to within `most` in each of red, green and blue."""
    return bool(a and b) and all(abs(int(a[i:i + 2], 16) - int(b[i:i + 2], 16)) <= most for i in (1, 3, 5))


def test_icons_beside_the_words(check):
    # (with Windows 11's icon font and with Windows 10's, as GitHub's machine may have: there the symbol's fullest
    # pixel read #1a1a1a for the text's #1b1b1b, its blend's rounding, and the old exact match failed: 2026-10-23)
    got = {}
    for font in ("windows11", "windows10"):
        out = subproc.run_python(ICONS, session.SESSION.app, font)
        got[font] = out.data or {"error": out.stderr[-300:]}
    # (the Windows 10 run hides Segoe Fluent Icons: if that stood-in stopped working, both runs would try Windows 11's
    # font and pass, so it's part of the check, 2026-10-23; the Windows 11 run uses whichever font this PC has)
    check("icons: Windows 11's symbol beside a button's words (the words unchanged), in the theme's text colour and "
          "drawn again when the theme changes; it never keeps its button",
          all(_near(d.get("light"), (d.get("ink") or [None])[0]) and _near(d.get("dark"), (d.get("ink") or [0, None])[1])
              and d.get("text") == "Find…" and d.get("gone") is True for d in got.values())
          and got["windows10"].get("fluent icons") is False, got)


# A menu as the app's (a note that can't be chosen, an item, a submenu) and two buttons with a menu (one with a symbol,
# as Add a profile, one without, as Retry from these filters), dark and light, read back from their pictures
MENUS = r'''
import json, sys
sys.path.insert(0, sys.argv[1])
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QMenu, QPushButton, QVBoxLayout, QWidget
qapp = QApplication([])
from ui import icons, theme, theme_tokens
theme.accent_palette = lambda: theme_tokens.DEFAULT_ACCENT
''' + "{shapes}" + r'''
out = {}
for dark in (True, False):
    theme.apply(qapp, dark=dark, contrast=False)
    holder = QWidget()
    lay = QVBoxLayout(holder)
    menu = QMenu(holder)
    note = menu.addAction("No presets yet: presets save all settings, not files")
    note.setEnabled(False)
    menu.addAction("Save as a preset…")
    sub = menu.addMenu("Try for 5 minutes on")
    sub.addAction("Headphones")
    menu.resize(menu.sizeHint())
    img = menu.grab().toImage()
    g = menu.actionGeometry(note)
    bg = img.pixelColor(g.left() + 3, g.center().y())
    text = max((img.pixelColor(x, y) for x in range(g.left(), g.right()) for y in range(g.top(), g.bottom())),
               key=lambda c: theme_tokens.contrast(c.name(), bg.name()))
    g = menu.actionGeometry(sub.menuAction())
    arrow = ink_box(img, g.right() - 30, g.top() + 2, g.right(), g.bottom() - 1, bg)
    res = out["dark" if dark else "light"] = {"note": round(theme_tokens.contrast(text.name(), bg.name()), 2),
                                              "submenu": open_side(img, arrow, bg, "right")}
    buttons = []
    for words, symbol in (("Add a profile", "add"), ("Retry from these filters", None)):
        b = QPushButton(words)
        if symbol:
            icons.put(b, symbol)
        m = QMenu(b)
        m.addAction("Import an EQ file…")
        b.setMenu(m)
        lay.addWidget(b, 0, Qt.AlignLeft)  # (as wide as it asks to be: its words and its chevron, nothing more)
        buttons.append(b)
    holder.show()
    for _ in range(5):
        qapp.processEvents()
    for b in buttons:
        img = b.grab().toImage()
        bg = img.pixelColor(img.width() // 2, 2)
        found = runs(img, 3, img.width() - 3, 4, img.height() - 4, bg)
        if len(found) < 2:
            res[b.text()] = found
            continue
        box = ink_box(img, found[-1][0], 3, found[-1][1] + 1, img.height() - 3, bg)
        res[b.text()] = {"chevron": open_side(img, box, bg, "down"), "gap": found[-1][0] - found[-2][1] - 1,
                         "after": img.width() - 1 - found[-1][1]}
    holder.close()
    holder.deleteLater()
    for _ in range(3):
        qapp.processEvents()
print(json.dumps(out))
'''


def test_menus_notes_and_chevrons(check, shapes):
    out = subproc.run_python(MENUS.replace("{shapes}", shapes), session.SESSION.app)
    d = out.data or {}
    seen = [d.get(m) or {} for m in ("dark", "light")]
    # (2026-10-23: a menu's notes, Presets' “No presets yet”, Use on device's “Run first”, were in the grey of an item
    # that can't be chosen: 2.5:1 on the menu in light, 3.2:1 in dark)
    check("menus: a note in a menu (an item that can't be chosen: Presets' “No presets yet”, Use on device's “Run "
          "first”, the tray's device playing) is readable, 4.5:1 on the menu, light and dark",
          len(seen) == 2 and all((m.get("note") or 0) >= 4.5 for m in seen),
          [m.get("note") for m in seen] if d else out.stderr[-300:])
    # (Qt's small filled triangles were on Use on device, Retry from these filters and the submenu; Add a profile had
    # a rule of its own)
    check("menus: a button with a menu (Add a profile, Use on device, Retry from these filters) shows Windows 11's "
          "chevron, clear of its words and its edge, and a menu's submenu Windows 11's chevron pointing right; light "
          "and dark",
          len(seen) == 2 and all(m.get("submenu") is True and all(
              isinstance(m.get(k), dict) and m[k]["chevron"] is True and m[k]["gap"] >= 5 and m[k]["after"] >= 10
              for k in ("Add a profile", "Retry from these filters")) for m in seen), d or out.stderr[-300:])


# A card (a QGroupBox, as Make the EQ: a label and a button on it) beside a fold's title size, dark and light: its
# title's size as drawn and where its title and content start
CARDS = r'''
import json, sys
sys.path.insert(0, sys.argv[1])
from PySide6.QtCore import QPoint
from PySide6.QtGui import QFont, QFontMetrics
from PySide6.QtWidgets import QApplication, QGroupBox, QLabel, QPushButton, QVBoxLayout, QWidget
qapp = QApplication([])
from ui import theme, theme_sheet, theme_tokens
theme.accent_palette = lambda: theme_tokens.DEFAULT_ACCENT
''' + "{shapes}" + r'''
out = {"card": theme_sheet.CARD}
for dark in (True, False):
    theme.apply(qapp, dark=dark, contrast=False)
    holder = QWidget()
    lay = QVBoxLayout(holder)
    box = QGroupBox("Make the EQ")
    v = QVBoxLayout(box)
    words = QLabel("Your EQ app")
    run = QPushButton("Run")
    v.addWidget(words)
    v.addWidget(run)
    lay.addWidget(box)
    holder.resize(600, 300)
    holder.show()
    for _ in range(5):
        qapp.processEvents()
    img = box.grab().toImage()
    bg = img.pixelColor(box.width() // 2, 4)
    title = ink_box(img, 10, 3, box.width() - 10, 38, bg)  # (inside the card's round corners)
    at = words.mapTo(box, QPoint(0, 0))
    ink = ink_box(img, at.x(), at.y(), at.x() + words.width(), at.y() + words.height(), bg)
    f = QFont(box.font())
    sizes = {}
    for pt in (10.5, 12):
        f.setPointSizeF(pt)
        sizes[str(pt)] = QFontMetrics(f).horizontalAdvance("Make the EQ")
    out["dark" if dark else "light"] = {
        "box_pt": box.font().pointSizeF(), "words_pt": words.font().pointSizeF(), "run_pt": run.font().pointSizeF(),
        "title_width": title and title[2] - title[0] + 1, "widths": sizes, "title_x": title and title[0],
        "words_x": ink and ink[0], "run_x": run.mapTo(box, QPoint(0, 0)).x()}
    holder.close()
    holder.deleteLater()
    for _ in range(3):
        qapp.processEvents()
print(json.dumps(out))
'''


def test_cards_titles_and_insets(check, shapes):
    out = subproc.run_python(CARDS.replace("{shapes}", shapes), session.SESSION.app)
    d = out.data or {}
    seen = [d.get(m) or {} for m in ("dark", "light")]
    # (2026-10-23: Qt ignores a size on QGroupBox::title, which takes the box's own font: Make the EQ's title was
    # drawn at 10.5 pt beside Settings' 11 pt; the UI audit, 2026-11-08: one height for each type of title, 16 px)
    check("cards: a card's title in a fold's title size (12 pt, 16 px: Qt draws it in the card's own size), what's on "
          "the card still in 10.5 pt; light and dark",
          len(seen) == 2 and all(m.get("box_pt") == 12 and m.get("words_pt") == m.get("run_pt") == 10.5
                                 and abs((m.get("title_width") or 0) - m["widths"]["12"]) <= 2
                                 < abs((m.get("title_width") or 0) - m["widths"]["10.5"]) for m in seen),
          d or out.stderr[-300:])
    inset = d.get("card", 0) + 1  # (inside its 1 px border)
    # (the card's padding and Qt's own layout margin put its content 9 px right of its title)
    check("cards: a card's title and its content start at one inset (theme_sheet's CARD), the content's words and "
          "controls under the title's; light and dark",
          len(seen) == 2 and all(abs((m.get("title_x") or 0) - inset) <= 2 and abs((m.get("words_x") or 0) - inset) <= 2
                                 and m.get("run_x") == inset for m in seen), d or out.stderr[-300:])


ICONS_ONE_EACH = r'''
import json, sys
sys.path.insert(0, sys.argv[1])
import shiboken6
from PySide6.QtCore import QSize
from PySide6.QtWidgets import QApplication, QPushButton, QWidget
qapp = QApplication([])
from ui import icons, theme
theme.apply(qapp, dark=False, contrast=False)
holder = QWidget()
play = QPushButton("Play", holder)
for name in ("play", "stop", "play", "stop"):  # (Listen's Play / Stop: each press gives the button the other one)
    icons.put(play, name)
entries = [n for ref, n in icons._shown.values() if ref() is play]
for _ in range(3):  # (the device panel, made again on each change: its buttons deleted, new ones given symbols)
    rows = [QPushButton("Rename…", holder) for _ in range(4)]
    for b in rows:
        icons.put(b, "rename")
    for b in rows:
        shiboken6.delete(b)
icons.put(QPushButton("Check again", holder), "refresh")
listed = len(icons._shown)
gone = QPushButton("Gone", holder)
icons.put(gone, "remove")
with_gone = len(icons._shown)
shiboken6.delete(gone)  # (deleted by Qt: its entry goes at once, before any other put or theme change)
at_once = len(icons._shown)
import time
many = [QPushButton(str(i), holder) for i in range(2400)]
draw, icons._draw = icons._draw, lambda b, n: None  # (the bookkeeping only: the drawing is the same for any structure)
t = time.perf_counter()
for b in many[:200]:  # (200 symbols put while there are few)
    icons.put(b, "add")
first = time.perf_counter() - t
for b in many[200:2200]:
    icons.put(b, "add")
t = time.perf_counter()
for b in many[2200:]:  # (200 more while there are 2,200)
    icons.put(b, "add")
second = time.perf_counter() - t
icons._draw = draw
for b in many:
    shiboken6.delete(b)
for ref, _ in list(icons._shown.values()):  # (every button gone: the next theme change lets go of them all)
    if ref() is not None and shiboken6.isValid(ref()):
        shiboken6.delete(ref())
theme.apply(qapp, dark=True, contrast=False)
emptied = len(icons._shown)
again = QPushButton("Play", holder)
icons.put(again, "stop")
theme.apply(qapp, dark=False, contrast=False)
asked = sum(1 for fn in theme._state["listeners"] if fn is icons._redraw)
size = QSize(22, 16)
shown = again.icon().pixmap(size).toImage() == icons.glyph("stop", theme.tokens()["ink"]).pixmap(size).toImage()
print(json.dumps({"entries": entries, "listed": listed, "emptied": emptied, "asked": asked, "shown": shown,
                  "with_gone": with_gone, "at_once": at_once, "first": first, "second": second}))
'''


def test_icons_one_entry_per_button(check):
    # (2026-10-23, the restyle's stage 2: each put() added an entry, so Listen's Play / Stop added one per press and
    # the device panel 4 or 5 on each change until the theme changed; once the list had emptied, the theme was asked
    # again and drew every symbol twice on each change)
    out = subproc.run_python(ICONS_ONE_EACH, session.SESSION.app)
    d = out.data or {}
    check("icons: a button given another symbol keeps only the new one (Listen's Play and Stop), buttons that are gone "
          "are let go of when the next symbol is put (the device panel makes its buttons again on each change), and "
          "the theme is asked once to tell of a change",
          d.get("entries") == ["stop"] and d.get("listed") == 2 and d.get("emptied") == 0 and d.get("asked") == 1
          and d.get("shown") is True, d or out.stderr[-300:])
    # (2026-11-10: put() scanned the whole list of symbols on each call, a cost that grew with the square of the
    # buttons; now a dict, and a deleted button's entry goes with its destroyed signal)
    check("icons: a button that Qt deletes is let go of at once (not only at the next symbol put), and put() does not "
          "get slower as there are more buttons (200 puts among 2,200 symbols take not much longer than among a few)",
          d.get("with_gone") == 3 and d.get("at_once") == 2
          and d.get("second", 1) < 3 * d.get("first", 0) + 0.002, d or out.stderr[-300:])


# A quiet button (a row's ✕) on a card, on a row pointed at and on a chosen row (the colours the lists fill those rows
# with), pointed at and pressed, light and dark: its fill, the row's colour beside it, the text's colour, the old fill
QUIET = r'''
import json, sys
sys.path.insert(0, sys.argv[1])
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication, QFrame, QHBoxLayout, QPushButton
qapp = QApplication([])
from ui import theme
out = {}
for look in ("light", "dark"):
    theme.apply(qapp, dark=look == "dark", contrast=False)
    t = theme.tokens()
    for under in ("card", "subtle_hover", "sel"):  # (a card; a row pointed at; a chosen row)
        row = QFrame()
        row.setObjectName("row")
        row.setStyleSheet("QFrame#row { background: %s; border: none; }" % t[under])
        lay = QHBoxLayout(row)
        lay.setContentsMargins(12, 6, 12, 6)
        b = QPushButton("✕", row)
        theme.mark(b, quiet=True)
        lay.addWidget(b)
        lay.addStretch(1)
        row.resize(160, 44)
        row.show()
        qapp.processEvents()
        b.setAttribute(Qt.WA_UnderMouse, True)  # (the mouse on it, as Qt tells a button)
        mid = QPointF(b.rect().center())
        QApplication.sendEvent(b, QMouseEvent(QEvent.MouseMove, mid, QPointF(b.mapToGlobal(mid)), Qt.NoButton,
                                              Qt.NoButton, Qt.NoModifier))
        for state, old in (("pointed at", "subtle_hover"), ("pressed", "subtle_press")):
            b.setDown(state == "pressed")
            b.update()
            qapp.processEvents()
            img = row.grab().toImage()
            fill = img.pixelColor(b.mapTo(row, QPoint(4, b.height() // 2)))  # (inside it, beside its ✕)
            back = img.pixelColor(row.width() - 4, row.height() // 2)          # (the row's own colour)
            out[f"{look}, {under}, {state}"] = {"fill": fill.getRgb()[:3], "under": back.getRgb()[:3],
                                                "ink": t["ink"], "old": t[old]}
        row.deleteLater()
        qapp.processEvents()
print(json.dumps(out))
'''


def _laid_over(under, ink, alpha):
    """A colour (#rrggbb) at alpha (of 255) laid over under ([r, g, b]), as it's drawn."""
    return [round(u * (1 - alpha / 255) + int(ink[k:k + 2], 16) * alpha / 255) for u, k in zip(under, (1, 3, 5))]


def test_quiet_buttons_fill_shows_on_any_row(check):
    # (2026-10-24, left from the restyle: a quiet button's fill, pointed at, was an opaque grey, the colour a list fills
    # a row pointed at with and nearly a chosen row's, so on such a row it showed nothing; Find… and the tracer each
    # had a rule of their own laying the text's colour over the row's. Now the shared rule does, as Windows 11 fills
    # its quiet buttons)
    out = subproc.run_python(QUIET, session.SESSION.app)
    seen = {}
    for name, d in (out.data or {}).items():
        want = _laid_over(d["under"], d["ink"], 15 if name.endswith("pointed at") else 10)
        old = [int(d["old"][k:k + 2], 16) for k in (1, 3, 5)]
        seen[name] = {"laid over": all(abs(a - b) <= 2 for a, b in zip(d["fill"], want)),
                      "shows": max(abs(a - b) for a, b in zip(d["fill"], d["under"])) >= 5,
                      "as before on a card": ", card, pointed at" not in name
                      or all(abs(a - b) <= 5 for a, b in zip(d["fill"], old))}
    # (pressed, it's lighter than pointed at now, as Windows 11's quiet buttons and Find…'s ✕ were: the old pressed
    # grey was darker than the pointed-at one)
    check("theme: a quiet button (a row's ✕) pointed at or pressed shows a fill of its own wherever it is: on a card, "
          "on a row pointed at and on a chosen row (the text's colour at 6 %, 4 % pressed, laid over what's under it, "
          "as Windows 11's), light and dark; pointed at on a card it looks as before",
          len(seen) == 12 and all(all(v.values()) for v in seen.values()), seen or out.stderr[-300:])


# A list with its first row chosen, light, dark and in a contrast theme (Windows' own colours): the colour at the
# row's left edge (the accent's bar) and its fill
BARS = r'''
import json, sys
sys.path.insert(0, sys.argv[1])
from PySide6.QtWidgets import QApplication, QListWidget
qapp = QApplication([])
from ui import theme
out = {}
for look in ("light", "dark", "contrast"):
    theme.apply(qapp, dark=look == "dark", contrast=theme.system_tokens() if look == "contrast" else False)
    t = theme.tokens()
    lst = QListWidget()
    lst.addItems(["Headphones", "Speakers"])
    lst.resize(240, 120)
    lst.show()
    lst.setCurrentRow(0)
    qapp.processEvents()
    img = lst.viewport().grab().toImage()
    r = lst.visualItemRect(lst.item(0))
    out[look] = {"bar": img.pixelColor(r.left() + 1, r.center().y()).name(),
                 "fill": img.pixelColor(r.right() - 6, r.center().y()).name(), "accent": t["accent"]}
    lst.deleteLater()
    qapp.processEvents()
print(json.dumps(out))
'''


def test_chosen_rows_bar_in_sight(check):
    # (2026-10-24, left from the restyle: in a contrast theme the accent is Windows' highlight colour, which is also the
    # chosen row's fill, so the bar beside a chosen row (Devices' list, Find…'s, every list's) wasn't there to see)
    from ui import theme_tokens
    out = subproc.run_python(BARS, session.SESSION.app)
    d = out.data or {}
    seen = {look: dict(v, contrast=round(theme_tokens.contrast(v["bar"], v["fill"]), 2)) for look, v in d.items()}
    check("theme: a chosen row's bar keeps 3:1 on the row's fill, in a contrast theme too (in the chosen row's text "
          "colour there: the accent is the row's own colour); light and dark keep the accent's",
          set(seen) == {"light", "dark", "contrast"} and all(v["contrast"] >= 3 for v in seen.values())
          and all(seen[look]["bar"] == seen[look]["accent"] for look in ("light", "dark")), seen or out.stderr[-300:])


# A screen's controls made inside theme.building(): the app-wide filter off meanwhile (a symbol-only button polished
# in the step isn't named yet), each control named all the same once the step is over (polished during it, or after
# it by Qt), and the filter back after a step that ended in an error
BUILDING = r'''
import json, sys
sys.path.insert(0, sys.argv[1])
from PySide6.QtWidgets import QApplication, QLineEdit, QPushButton, QVBoxLayout, QWidget
qapp = QApplication([])
from ui import theme
theme.apply(qapp, dark=False, contrast=False)

def button(parent, tip):
    b = QPushButton("✕", parent)
    b.setToolTip(tip)
    parent.layout().addWidget(b)
    return b
root = QWidget()
QVBoxLayout(root)
with theme.building(root):
    early = button(root, "Delete from the app.")
    early.ensurePolished()  # (as sizeHint() can, inside a step)
    in_step = early.accessibleName()
    late = button(root, "Remove it from this device")
    box = QLineEdit(root)
    box.setPlaceholderText("Search the help…")
    root.layout().addWidget(box)
after_step = early.accessibleName()
root.show()
qapp.processEvents()
try:
    with theme.building(root):
        raise ValueError("a step's error")
except ValueError:
    pass
again = QPushButton("↺", root)
again.setToolTip("Find axes again")
root.layout().addWidget(again)
again.show()
qapp.processEvents()
print(json.dumps({"in the step": in_step, "after it": after_step, "polished after": late.accessibleName(),
                  "box": box.accessibleName(), "after an error": again.accessibleName(),
                  "depth": theme._state.get("building")}))
'''


def test_building_takes_the_filter_off_and_back(check):
    # (2026-10-24: Make an EQ's build sent ~27,000 events through the app-wide filter that names controls for a
    # screen reader, 43 % of the build's time; its steps now run with it off. Names must come out the same)
    out = subproc.run_python(BUILDING, session.SESSION.app)
    d = out.data or {}
    check("theme: while a screen is built (theme.building) the screen-reader naming filter is off, and every control "
          "is named all the same once the step is over (polished during it or after it); after a step that ends in an "
          "error the filter is back",
          d.get("in the step") == "" and d.get("after it") == "Delete from the app"
          and d.get("polished after") == "Remove it from this device" and d.get("box") == "Search the help"
          and d.get("after an error") == "Find axes again" and d.get("depth") == 0, d or out.stderr[-300:])


WARM_SYMBOLS = r'''
import json, sys
sys.path.insert(0, sys.argv[1])
from PySide6.QtGui import QFont, QFontMetrics
from PySide6.QtWidgets import QApplication
qapp = QApplication([])
from ui import theme
theme.apply(qapp, dark=False, contrast=False)
measured, weights = [], []  # (what warm_symbols measures, and the weights it sets: recorded on the way)
real_advance, real_weight = QFontMetrics.horizontalAdvance, QFont.setWeight
QFontMetrics.horizontalAdvance = lambda self, text, *a: (measured.append(text), real_advance(self, text, *a))[1]
QFont.setWeight = lambda self, w: (weights.append(int(w.value) if hasattr(w, "value") else int(w)), real_weight(self, w))[1]
out = {"before": theme.symbols_ready(), "first": theme.warm_symbols()}
out.update(measured=list(measured), weights=list(weights), again=theme.warm_symbols(), after=theme.symbols_ready(),
           symbols=theme.SYMBOLS, normal=int(QFont.Normal.value), semibold=int(QFont.DemiBold.value))
print(json.dumps(out))
'''


def test_symbols_looked_up_once(check):
    # (2026-10-24: the symbols the app's font lacks cost ~0.2 s the first time one is measured, once per run; the
    # window looks them up ahead at a quiet moment, ui\window.py)
    out = subproc.run_python(WARM_SYMBOLS, session.SESSION.app)
    d = out.data or {}
    sym = d.get("symbols", "")
    check("theme: the symbols the app's font lacks (✕ ✓ ▶ ↺ ⇄ ▾ ▴) are looked up once per run, ahead when asked "
          "(theme.warm_symbols): measured with the app's font, plain and semibold; not again",
          d.get("before") is False and d.get("first") is True and d.get("again") is False and d.get("after") is True
          and set("✕✓▶↺⇄▾▴") <= set(sym) and d.get("measured") == [sym, sym]
          and d.get("weights") == [d.get("normal"), d.get("semibold")], d or out.stderr[-300:])


# A table on a card with both scroll bars, light and dark: the colour of the square where they meet and of the
# vertical bar's track beside it, with the theme's sheet and with its corner rule made red (the rule reaches it)
CORNER = r'''
import json, sys
sys.path.insert(0, sys.argv[1])
from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QApplication, QGroupBox, QTableWidget, QVBoxLayout
qapp = QApplication([])
from ui import theme
RULE = "QAbstractScrollArea::corner { background: transparent; }"
out = {}
for look in ("light", "dark"):
    theme.apply(qapp, dark=look == "dark", contrast=False)
    sheet = qapp.styleSheet()
    for kind in ("now", "red"):
        qapp.setStyleSheet(sheet if kind == "now" else sheet.replace(RULE, RULE.replace("transparent", "#ff0000")))
        card = QGroupBox("Card")
        lay = QVBoxLayout(card)
        table = QTableWidget(40, 12, card)
        lay.addWidget(table)
        card.resize(260, 200)
        card.show()
        for _ in range(5):
            qapp.processEvents()
        img = card.grab().toImage()
        v, h = table.verticalScrollBar(), table.horizontalScrollBar()
        # (the bars are in containers of their own: their places mapped from the bars themselves)
        corner = QPoint(v.mapTo(card, QPoint(v.width() // 2, 0)).x(), h.mapTo(card, QPoint(0, h.height() // 2)).y())
        track = v.mapTo(card, QPoint(v.width() // 2, v.height() - 4))
        out[f"{look}, {kind}"] = {"corner": img.pixelColor(corner).name(), "track": img.pixelColor(track).name(),
                                  "bars": v.isVisible() and h.isVisible(), "rule": RULE in sheet}
        card.deleteLater()
        qapp.processEvents()
    qapp.setStyleSheet(sheet)
print(json.dumps(out))
'''


def test_scroll_corner_as_the_bars(check):
    # (2026-11-10: the square where two scroll bars meet had Qt's own colour, not the bars' see-through track)
    out = subproc.run_python(CORNER, session.SESSION.app)
    d = out.data or {}
    now = {look: d.get(f"{look}, now") or {} for look in ("light", "dark")}
    check("theme: the square where two scroll bars meet is see-through, as the bars' track beside it (it had Qt's own "
          "colour), light and dark",
          all(v.get("bars") and v.get("rule") and v.get("corner") == v.get("track") for v in now.values())
          and all((d.get(f"{look}, red") or {}).get("corner") == "#ff0000" for look in ("light", "dark")),
          d or out.stderr[-300:])


THEME_CHANGE = r'''
import json, sys
sys.path.insert(0, sys.argv[1])
from PySide6.QtWidgets import QApplication, QLabel, QPushButton, QVBoxLayout, QWidget
qapp = QApplication([])
from ui import theme
styles, sheets = [], []
real_style, real_sheet = qapp.setStyle, qapp.setStyleSheet
qapp.setStyle = lambda s: (styles.append(s), real_style(s))[1]
qapp.setStyleSheet = lambda s: (sheets.append(theme._state.get("building")), real_sheet(s))[1]
theme.apply(qapp, dark=False, contrast=False)
root = QWidget()
QVBoxLayout(root)
before = QPushButton("✕", root)
before.setToolTip("Delete from the app.")
root.layout().addWidget(before)
root.show()
qapp.processEvents()
light = qapp.styleSheet()
theme.apply(qapp, dark=True, contrast=False)
dark = qapp.styleSheet()
theme.apply(qapp, dark=False, contrast=False)
late = QPushButton("↺", root)
late.setToolTip("Find axes again")
root.layout().addWidget(late)
late.show()
qapp.processEvents()


class Style:  # (records what theme.mark asks of a control's style)
    def __init__(self):
        self.asked = []

    def unpolish(self, w):
        self.asked.append("unpolish")

    def polish(self, w):
        self.asked.append("polish")


shown = QLabel("shown", root)
root.layout().addWidget(shown)
shown.show()
qapp.processEvents()
new = QLabel("new")  # (just made: Qt polishes it at the next turn of the event loop, or as it shows)
new_style, shown_style = Style(), Style()
new.style, shown.style = (lambda: new_style), (lambda: shown_style)
theme.mark(new, role="muted")
theme.mark(shown, role="muted")
print(json.dumps({"styles": styles, "sheets": sheets, "changed": light != dark, "back": qapp.styleSheet() == light,
                  "before": before.accessibleName(), "late": late.accessibleName(),
                  "depth": theme._state.get("building"), "new": new_style.asked, "shown": shown_style.asked,
                  "props": [new.property("role"), shown.property("role")]}))
'''


def test_theme_change_restyles_once(check):
    # (2026-11-10: a theme change with the window and Make an EQ open took ~0.9 s; Qt's style set again restyled every
    # control a second time, and the restyle's events, ~100,000, each went through the naming filter)
    out = subproc.run_python(THEME_CHANGE, session.SESSION.app)
    d = out.data or {}
    check("theme: a theme change restyles the controls once: Fusion set at the first apply only, the stylesheet set "
          "with the screen-reader naming filter off (theme.building), and the filter back after it (a control made "
          "later is named)", d.get("styles") == ["Fusion"] and d.get("sheets") == [1, 1, 1] and d.get("changed")
          and d.get("back") and d.get("before") == "Delete from the app" and d.get("late") == "Find axes again"
          and d.get("depth") == 0, d or out.stderr[-300:])
    check("theme: mark() leaves a control that is not polished yet to Qt's own polish (done once, at the next turn of "
          "the event loop or as it shows), and polishes again one that is", d.get("new") == [] and d.get("shown") == ["unpolish", "polish"]
          and d.get("props") == ["muted", "muted"], d or out.stderr[-300:])
