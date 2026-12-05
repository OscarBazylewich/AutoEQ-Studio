"""The settings boxes (ui\\forms.py): lists read and shown back as AutoEQ Local read and showed them, and
the limits (a value's range, whole numbers, a pair's order, clamping) as AutoEQ Local's limits.js. Moved from
selftest.py's qt_checks. Then their look in Windows 11's (the checkers' findings, 2026-10-23), drawn themed in a Python
of their own: a fold's chevrons and its fill when pointed at, its chevron and content at a card's inset, and one label
column for a whole form. And a form made in two halves (Form.add_sections, 2026-10-24: Make an EQ makes Advanced so,
one half per step of its build) the same as one made at once. Last, a form with tabs (More settings, the review of
2026-11-10): the tab it starts on, each tab's height, the names a screen reader says, a pair's width and its tags.
Then “custom ↺” clicked with the caret in its box, and a number box's steps (↑ ↓ and the wheel)."""
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from helpers import qt, session, subproc
from ui import forms

COVERS = ("ui.forms", "ui.theme_sheet")  # (reached through another Python: its code names them as text)


def test_lists_read_and_shown_back(check):
    got = (forms.parse_list("4-7", True), forms.parse_list("6, 4 4", True), forms.parse_list("1-99", True),
           forms.parse_list("2.5, x", False), forms.fmt_list([4, 5, 6, 7]), forms.fmt_list([2, 3.5]),
           forms.number_text(5e-05))
    # was selftest.py:304
    check("settings boxes: lists read as AutoEQ Local reads them (\"4-10\", \"4, 6, 8\"), and shown back",
          forms.parse_list("4-7", True) == [4, 5, 6, 7] and forms.parse_list("6, 4 4", True) == [4, 6]
          and forms.parse_list("1-99", True) is None and forms.parse_list("2.5, x", False) is None
          and forms.fmt_list([4, 5, 6, 7]) == "4-7" and forms.fmt_list([2, 3.5]) == "2, 3.5"
          and forms.number_text(5e-05) == "0.00005",
          got)


def test_limits(check):
    L = forms.Limits({"a.0": {"min": 20, "max": 20000, "unit": "Hz"}, "a.1": {"min": 20, "max": 20000, "unit": "Hz"},
                      "n": {"min": 1, "max": 32, "int": True, "list": True}}, [("a.0", "a.1", True)])
    get = {"a.0": 100, "a.1": 1000}.get
    got = (L.check("a.0", 10, get), L.check("n", [1.5], get), L.check("a.0", 1000, get), L.check("a.1", 100, get),
           L.check("a.0", 500, get), L.clamp("n", [0, 40, 5]), L.clamp("a.0", 5))
    # was selftest.py:312
    check("settings boxes: limits as AutoEQ Local's limits.js (range, whole numbers, a pair's order, clamping)",
          L.check("a.0", 10, get)[0] == "range" and L.check("n", [1.5], get)[0] == "range"
          and L.check("a.0", 1000, get)[0] == "pair" and L.check("a.1", 100, get)[0] == "pair" and L.check("a.0", 500, get) is None
          and L.clamp("n", [0, 40, 5]) == [1, 5, 32] and L.clamp("a.0", 5) == 20, got)


# A fold (as Settings) holding a form in three sections (as Advanced: one row hidden until it applies, its label the
# longest), and a button marked as a fold (as the Target card's Adjust), themed, dark and light, read back from pictures
FOLD = r'''
import json, sys
sys.path.insert(0, sys.argv[1])
from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import QApplication, QLabel, QToolButton, QVBoxLayout, QWidget
qapp = QApplication([])
from ui import theme, theme_sheet, theme_tokens
from ui.forms import Fold, Form, Limits
theme.accent_palette = lambda: theme_tokens.DEFAULT_ACCENT
''' + "{shapes}" + r'''


def pump():
    for _ in range(5):
        qapp.processEvents()


shown = {"wide": False}
out = {"card": theme_sheet.CARD}
for dark in (True, False):
    theme.apply(qapp, dark=dark, contrast=False)
    t = theme.tokens()
    holder = QWidget()
    lay = QVBoxLayout(holder)
    fold = Fold("Settings")
    form = Form([("Best fit", [("Filter counts to try", [("best_fit.filter_counts", "intlist")]),
                               ("Shelf", [("best_fit.low_shelf", "check")])]),
                 ("Website", [("Which website to copy", [("site.profile", "choice", [("a", "listener800")])]),
                              ("Around (Hz)", [("site.norm_hz", "num")])]),
                 ("Saved files", [("Extra headroom (dB)", [("export.extra_headroom", "num")]),
                                  ("Impulse response sample rate", [("export.convolution_rate", "num")],
                                   lambda: shown["wide"])])],
                Limits({}, []), lambda p: None, lambda p, v: None, lambda p: None, lambda s: None)
    fold.add(form)
    adjust = QToolButton()
    adjust.setText("Adjust")
    adjust.setCheckable(True)
    adjust.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
    theme.mark(adjust, fold=True)
    lay.addWidget(fold)
    lay.addWidget(adjust, 0, Qt.AlignLeft)
    holder.resize(700, 400)
    shown["wide"] = False
    form.refresh()
    holder.show()
    pump()
    res = out["dark" if dark else "light"] = {}
    # the chevrons, closed and open (the fold's, and the Adjust button's arrow, set as eq_settings sets it)
    for name, btn, set_open in (("fold", fold.btn, fold.btn.setChecked),
                                ("adjust", adjust, lambda on: adjust.setArrowType(Qt.DownArrow if on else Qt.RightArrow))):
        for on in (False, True):
            set_open(on)
            pump()
            img = holder.grab().toImage()
            at = btn.mapTo(holder, QPoint(0, 0))
            bg = img.pixelColor(at.x() + btn.width() - 2, at.y() + 2)
            found = runs(img, at.x(), at.x() + btn.width(), at.y() + 2, at.y() + btn.height() - 2, bg)
            box = ink_box(img, found[0][0], at.y(), found[0][1] + 1, at.y() + btn.height(), bg) if found else None
            res[f"{name} {'open' if on else 'closed'}"] = open_side(img, box, bg, "down" if on else "right")
    # pointed at: Windows 11's fill
    fold.btn.setChecked(True)
    fold.btn.setAttribute(Qt.WA_UnderMouse, True)
    fold.btn.update()
    pump()
    img = holder.grab().toImage()
    at = fold.btn.mapTo(holder, QPoint(0, 0))
    res["pointed"] = [img.pixelColor(at.x() + 1, at.y() + fold.btn.height() // 2).name(), t["subtle_hover"]]
    fold.btn.setAttribute(Qt.WA_UnderMouse, False)
    fold.btn.update()
    pump()
    # where the chevron and the content start, from the fold's own left edge
    img = fold.grab().toImage()
    bg = img.pixelColor(fold.width() // 2, 3)
    at = fold.btn.mapTo(fold, QPoint(0, 0))
    found = runs(img, at.x(), at.x() + fold.btn.width(), at.y() + 2, at.y() + fold.btn.height() - 2, bg)
    labels = {}
    for lab in form.findChildren(QLabel):
        if lab.isVisible() and lab.text():
            p = lab.mapTo(fold, QPoint(0, 0))
            box = ink_box(img, p.x(), p.y(), p.x() + lab.width(), p.y() + lab.height(), bg)
            labels[lab.text()] = box and box[0]
    boxes = {path: f.box.mapTo(fold, QPoint(0, 0)).x() for path, f in form.fields.items() if f.isVisible()}
    shown["wide"] = True  # (the hidden row shows: nothing else moves)
    form.refresh()
    pump()
    res.update(chevron_x=found and found[0][0], labels=labels, boxes=boxes,
               boxes_after=[f.box.mapTo(fold, QPoint(0, 0)).x() for f in form.fields.values() if f.isVisible()])
    holder.close()
    holder.deleteLater()
    pump()
print(json.dumps(out))
'''


def test_folds_as_windows_11(check, shapes):
    out = subproc.run_python(FOLD.replace("{shapes}", shapes), session.SESSION.app)
    d = out.data or {}
    seen = [d.get(m) or {} for m in ("dark", "light")]
    # (2026-10-23: Qt's small filled triangles, and no fill when pointed at)
    check("folds: Windows 11's chevrons (pointing right when closed, down when open), the fold's and the Target "
          "card's Adjust's, and a fill when pointed at, as Windows 11's expanders; light and dark",
          len(seen) == 2 and all(all(m.get(f"{n} {s}") is True for n in ("fold", "adjust") for s in ("closed", "open"))
                                 and m.get("pointed", [0, 1])[0] == m.get("pointed", [0, 1])[1] for m in seen),
          d or out.stderr[-300:])
    inset = d.get("card", 0) + 1  # (inside its 1 px border)
    # (the card's padding, the fold's margins and its button's put the arrow 10 px in and the content 8 px further)
    check("folds: a fold's chevron and its content start at a card's inset (theme_sheet's CARD), as a card's title and "
          "content do; light and dark",
          len(seen) == 2 and all(0 <= (m.get("chevron_x") or -9) - inset <= 4
                                 and all(abs(x - inset) <= 2 for x in (m.get("labels") or {"": -9}).values())
                                 for m in seen), d or out.stderr[-300:])
    # (the section headings sat 3 px right of the labels under them: Qt's own indent for a label with padding. The UI
    # audit, 2026-11-08: each label directly above its box, the boxes in columns that start at the same places, so a
    # row that shows moves no box before it)
    check("settings boxes: each label is directly above its box, a section's first box starts where the form's first "
          "does, a row that shows moves no other box, the section headings in line with the labels under them",
          len(seen) == 2 and all(abs(m["labels"]["Filter counts to try"] - m["boxes"]["best_fit.filter_counts"]) <= 2
                                 and abs(m["labels"]["Which website to copy"] - m["boxes"]["site.profile"]) <= 2
                                 and m["boxes"]["best_fit.filter_counts"] == m["boxes"]["site.profile"]
                                 == m["boxes"]["export.extra_headroom"]
                                 and set(m["boxes"].values()) <= set(m.get("boxes_after") or [])
                                 and all(abs(m["labels"][h] - m["labels"][first]) <= 1
                                         for h, first in (("Best fit", "Filter counts to try"),
                                                          ("Website", "Which website to copy"),
                                                          ("Saved files", "Extra headroom (dB)")))
                                 for m in seen), d or out.stderr[-300:])


def test_a_form_made_in_two_halves(qapp, check):
    from PySide6.QtWidgets import QLabel, QWidget
    shown = {"rate": False}
    sections = [("Best fit", [("Filter counts to try", [("best_fit.filter_counts", "intlist")]),
                              ("Q from", [("best_fit.q_min", "num")])]),
                ("Website", [("Which website to copy", [("site.profile", "choice", [("a", "listener800")])]),
                             ("Frequency from", [("site.freq_low", "num"), ("site.freq_high", "num")])]),
                ("Saved files", [("", [("export.apo", "check")]),
                                 ("Impulse response sample rate", [("export.convolution_rate", "num")],
                                  lambda: shown["rate"])]),
                ("History", [("History keeps", [("history.keep", "choice", [("saved", "Saved")])],
                              lambda: shown["rate"])])]
    told = []

    def make(parts):
        form = forms.Form(parts[0], forms.Limits({}, []), lambda p: None, lambda p, v: told.append((p, v)),
                          lambda p: told.append(("back", p)), lambda s: None)
        for more in parts[1:]:
            form.add_sections(more)
        form.refresh()
        return form

    def seen(form):
        labels = [lab.text() for lab in form.findChildren(QLabel)]
        return {"fields": list(form.fields), "names": [f.box.accessibleName() for f in form.fields.values()],
                "labels": labels, "rows": len(form.rows), "widgets": len(form.findChildren(QWidget)),
                "shown": [w.isVisibleTo(form) for widgets, _show in form.rows for w in widgets]}
    whole, halves = make([sections]), make([sections[:2], sections[2:]])
    try:
        a, b = seen(whole), seen(halves)
        halves.fields["export.apo"].box.setChecked(True)  # (a box of the second half, ticked: said to the form's owner)
        check("settings boxes: a form made in two halves (add_sections) is the one made at once: the same boxes, names "
              "for a screen reader, labels, rows shown and hidden, and its boxes' changes said to the form's owner",
              a == b and b["rows"] == 8 and told == [("export.apo", True)], (a, b, told))
    finally:
        from helpers import qt
        qt.close(whole)
        qt.close(halves)


def _tab_form(sections, shown=None):
    """A form with tabs (as More settings) in a closed fold, in a window of its own (a dialog: never a stray)."""
    from PySide6.QtWidgets import QDialog, QVBoxLayout
    dlg = QDialog()
    lay = QVBoxLayout(dlg)
    fold = forms.Fold("More settings", sub=True)
    form = forms.Form(sections, forms.Limits({}, []), lambda p: None, lambda p, v: None, lambda p: None,
                      lambda s: None, tabs=True)
    fold.add(form)
    lay.addWidget(fold)
    lay.addStretch(1)  # (as the page: the room under the cards is a stretch)
    return dlg, fold, form


def test_tabs_start_on_a_tab_that_applies(qapp, check):
    from helpers import qt
    method = {"best_fit": False}
    dlg, fold, form = _tab_form([("Best fit", [("Q from", [("best_fit.q_min", "num")], lambda: method["best_fit"])]),
                                 ("Website", [("Around (Hz)", [("site.norm_hz", "num")])])])
    try:
        form.refresh()  # (as the page's build does: the fold closed, nothing shown yet)
        closed = (form.pages.currentIndex(), [b.text() for b in form.tab_btns.values() if b.isChecked()])
        dlg.show()
        fold.btn.setChecked(True)
        qt.pump(50)
        opened = (form.pages.currentIndex(), [b.text() for b in form.tab_btns.values() if b.isChecked()],
                  form.pages.currentWidget().isVisible())
        # (2026-11-10: with a saved method other than Best fit, More settings opened on Best fit's empty page, no tab
        # selected: the form changed tab only while it showed, and it is closed at the start)
        check("settings boxes: a form with tabs, refreshed while its fold is closed, goes to the first tab that applies: "
              "opened, that tab is selected and its page shows",
              closed == (1, ["Website"]) and opened == (1, ["Website"], True), (closed, opened))
    finally:
        qt.close(dlg)


def test_a_tab_as_high_as_its_own_page(qapp, check):
    from helpers import qt
    tall = [(f"Value {i}", [(f"best_fit.v{i}", "num")]) for i in range(12)]
    dlg, fold, form = _tab_form([("Best fit", tall), ("This PC", [("CPU cores", [("performance.cores", "num")])])])
    try:
        form.refresh()
        fold.btn.setChecked(True)
        dlg.resize(600, 400)
        dlg.show()
        qt.pump(50)
        tall_h = form.pages.height()
        form.show_tab(1)
        qt.pump(50)
        page = form.pages.currentWidget()
        own = page.layout().totalHeightForWidth(form.pages.width())
        short_h = form.pages.height()
        form.show_tab(0)
        qt.pump(50)
        back = form.pages.height()
        # (2026-11-10: Qt's stack is as high as its highest page, so History and This PC had up to 330 px of empty room
        # above Calculate)
        check("settings boxes: each tab's page is as high as its own settings (a short tab is not as high as the "
              "highest), and the tall tab is as high as before when it shows again",
              abs(short_h - own) <= 2 and short_h < tall_h / 3 and back == tall_h, (tall_h, short_h, own, back))
    finally:
        qt.close(dlg)


def test_tick_boxes_named_by_their_words(qapp, check):
    from PySide6.QtGui import QAccessible
    from helpers import qt
    form = forms.Form([("Saved files", [("", [("export.apo", "check")]),
                                        ("Shelf", [("best_fit.low_shelf", "check")]),
                                        ("Around (Hz)", [("site.norm_hz", "num")])])],
                      forms.Limits({}, []), lambda p: None, lambda p, v: None, lambda p: None, lambda s: None)
    try:
        form.fields["export.apo"].box.setText("Equalizer APO / squig.link filters (.txt)")
        form.fields["best_fit.low_shelf"].box.setText("Low shelf")

        def said(path):
            iface = QAccessible.queryAccessibleInterface(form.fields[path].box)
            return iface.text(QAccessible.Name) if iface is not None else ""
        names = {p: said(p) for p in form.fields}
        # (2026-11-10: a tick box without a label was named by its setting's path, "export.apo")
        check("settings boxes: a screen reader says a tick box's own words (never the setting's path), and a box's "
              "label",
              names == {"export.apo": "Equalizer APO / squig.link filters (.txt)",
                        "best_fit.low_shelf": "Low shelf", "site.norm_hz": "Around (Hz)"}, names)
    finally:
        qt.close(form)


def test_pairs_and_long_words(qapp, check):
    from PySide6.QtCore import QPoint
    from helpers import qt
    long_words = "Convolution impulse response: Viper4Android, JamesDSP, EasyEffects, Roon, foobar2000 (.wav)"
    dlg, fold, form = _tab_form([("Best fit", [("Filters from (Hz)", [("a.0", "num"), ("a.1", "num")]),
                                               ("Layout", [("best_fit.layout", "choice", [("x", "Parametric")])]),
                                               ("", [("export.convolution", "check")])])])
    try:
        form.fields["export.convolution"].box.setText(long_words)
        form.refresh({"a.0": "yours", "a.1": "auto", "best_fit.layout": "auto"})  # (both of the pair's tags shown)
        fold.btn.setChecked(True)
        dlg.resize(1100, 400)
        dlg.show()
        qt.pump(50)
        x = lambda w, right=False: w.mapTo(form, QPoint(w.width() if right else 0, 0)).x()
        a, b = form.fields["a.0"], form.fields["a.1"]
        long_box = form.fields["best_fit.layout"].box
        pair = x(b.box, True) - x(a.box)
        tags = sorted((x(t), x(t, True)) for t in (a.tag, b.tag))
        boxes = [(x(f.box), x(f.box, True)) for f in (a, b)]
        on_box = [t for t in tags for bx in boxes if t[0] < bx[1] and bx[0] < t[1]]
        conv = form.fields["export.convolution"].box
        # (UI-RULES 26: a pair as wide as a LONG box, so the tags are in one column; it was 11 px narrower, and a
        # "from" box's tag sat between its box and "to", 2026-11-10)
        check("settings boxes: a \"from … to\" pair is exactly as wide as one long box, its tags after it in the tags' "
              "column (never on a box), and a tick box's long words are not cut when the form is wide enough",
              pair == forms.LONG == x(long_box, True) - x(long_box) and not on_box
              and tags[0][0] >= boxes[1][1] and tags[0][0] - boxes[1][1] == x(form.fields["best_fit.layout"].tag) - x(long_box, True)
              and conv.width() >= conv.sizeHint().width(),
              (pair, forms.LONG, tags, boxes, conv.width(), conv.sizeHint().width()))
    finally:
        qt.close(dlg)


def test_a_pair_both_automatic_shows_one_tag(qapp, check):
    from helpers import qt
    dlg, fold, form = _tab_form([("Best fit", [("Gain from (dB)", [("best_fit.gain_min", "num"),
                                                                   ("best_fit.gain_max", "numlist")])])])
    try:
        fold.btn.setChecked(True)
        dlg.resize(1100, 400)
        dlg.show()
        lo, hi = form.fields["best_fit.gain_min"], form.fields["best_fit.gain_max"]
        seen = {}
        for name, tags in (("both auto", {"best_fit.gain_min": "auto", "best_fit.gain_max": "auto"}),
                           ("from custom", {"best_fit.gain_min": "yours", "best_fit.gain_max": "auto"}),
                           ("to custom", {"best_fit.gain_min": "auto", "best_fit.gain_max": "yours"}),
                           ("both custom", {"best_fit.gain_min": "yours", "best_fit.gain_max": "yours"}),
                           ("only to", {"best_fit.gain_max": "auto"}),
                           ("both auto again", {"best_fit.gain_min": "auto", "best_fit.gain_max": "auto"})):
            form.refresh(tags)
            qt.pump(20)
            seen[name] = [t.text() for t in (lo.tag, hi.tag) if t.isVisible()]
        # (Gemini's finding 7, 2026-11-27: Gain from (dB) showed "automatic automatic")
        check("settings boxes: a pair with both values automatic shows one “automatic”; with one value custom, each "
              "box keeps its own tag, so “custom ↺” resets only its box",
              seen == {"both auto": ["default"], "from custom": ["custom ↺", "default"],
                       "to custom": ["default", "custom ↺"], "both custom": ["custom ↺", "custom ↺"],
                       "only to": ["default"], "both auto again": ["default"]}, seen)
    finally:
        qt.close(dlg)


def test_a_group_ends_its_row_and_a_number_with_its_list(qapp, check):
    from PySide6.QtCore import QPoint
    from helpers import qt
    dlg, fold, form = _tab_form([("Saved files", [("", [("export.apo", "check")]),
                                                  ("", [("export.graphic", "check")], None, {"ends_row": True}),
                                                  ("More headroom (dB)", [("export.extra_headroom", "num")]),
                                                  ("Q from", [("best_fit.q_min", "num"), ("best_fit.q_max", "numlist")])])])
    try:
        form.refresh()
        fold.btn.setChecked(True)
        dlg.resize(1600, 400)
        dlg.show()
        qt.pump(50)
        pos = lambda p: form.fields[p].mapTo(form, QPoint(0, 0))
        apo, report, head = pos("export.apo"), pos("export.graphic"), pos("export.extra_headroom")
        lo, hi = form.fields["best_fit.q_min"].box, form.fields["best_fit.q_max"].box
        # (the control audit, 2026-11-27: the settings of the files sat beside the last file type, in its row)
        check("settings boxes: after a cell that ends its group's row, the next cell starts a row at the left, though "
              "the width holds more cells", apo.y() == report.y() and head.y() > report.y() and head.x() == apo.x(),
              (apo, report, head))
        check("settings boxes: a “from” number and its list of “to” values are one pair as wide as one long box (the "
              "number short)", lo.width() == forms.SHORT
              and lo.width() + hi.width() + forms.PAIR_TO + 2 * forms.PAIR_GAP == forms.LONG, (lo.width(), hi.width()))
    finally:
        qt.close(dlg)


def test_a_box_is_described_by_its_tooltip(qapp, check):
    # (the owner's rule of 2026-11-24: a screen reader reads a control's tooltip after its name. A box of the settings
    # had its line of Help as the description, without the limits of its tooltip, a review of the text survey found.
    # The box sets no description, and Qt gives the tooltip: helpers.qt.description)
    from helpers import qt
    form = forms.Form([("Saved files", [("", [("export.apo", "check")]),
                                        ("Shelf", [("best_fit.low_shelf", "check")]),
                                        ("More headroom (dB)", [("export.extra_headroom", "num")]),
                                        ("Fit range (Hz)", [("scoring.band_hz.0", "num"), ("scoring.band_hz.1", "num")]),
                                        ("Layout", [("best_fit.layout", "choice", [("x", "Parametric")])])])],
                      forms.Limits({"export.extra_headroom": {"min": 0, "max": 24, "unit": "dB"}}, []), lambda p: None,
                      lambda p, v: None, lambda p: None, lambda s: None)
    try:
        lines = {p: forms.help_of(p) for p in form.fields}
        got = {p: qt.description(f.box) for p, f in form.fields.items()}
        tips = {p: f.box.toolTip() for p, f in form.fields.items()}
        check("settings boxes: a screen reader reads the tooltip of a box, with its limits, after its name; nothing for "
              "a box with no tooltip",
              got == tips and lines["export.extra_headroom"] and lines["scoring.band_hz.1"] and lines["export.apo"] == ""
              and tips["export.apo"] == "" and lines["best_fit.layout"] == ""
              and tips["export.extra_headroom"].startswith(lines["export.extra_headroom"] + "\nAllowed: "), (got, tips))
    finally:
        qt.close(form)


# ---------------------------------------------------------------- “custom ↺”, and a number box's steps
COUNTS, Q = "best_fit.filter_counts", "best_fit.q_min"


class _Boxes:
    """Two settings (a list box, then a number box) in a form with eq.settings' limits, in a dialog of its own, shown
    and active. Like the page: a value set is stored and the form refreshed with its tag "custom ↺"; a click on the
    tag stores the automatic value again, the tag "default"."""

    def __init__(self, key_steps=None):
        from PySide6.QtWidgets import QDialog, QVBoxLayout
        from eq import settings
        self.auto = {COUNTS: [1, 2, 3]}
        self.S = {COUNTS: [4, 5, 6], Q: 0.5, "best_fit.q_max": [1, 2]}
        self.tags = {COUNTS: "auto"}
        self.dlg = QDialog()
        lay = QVBoxLayout(self.dlg)
        self.form = forms.Form([("Best fit", [("Filter counts to try", [(COUNTS, "intlist")]),
                                              ("Q from", [(Q, "num")])])],
                               forms.Limits(settings.LIMITS, settings.LIMIT_PAIRS), self.S.get, self.changed,
                               self.make_auto, lambda s: None, key_steps=key_steps)
        lay.addWidget(self.form)
        self.form.refresh(self.tags)
        self.counts, self.q = self.form.fields[COUNTS], self.form.fields[Q]
        self.dlg.resize(600, 400)
        self.dlg.show()
        self.dlg.activateWindow()
        qt.pump(100)

    def changed(self, path, value):
        if self.S.get(path) == value:  # (as the page: the same value is no change)
            return
        self.S[path] = value
        self.tags[path] = "yours"
        self.form.refresh(self.tags)

    def make_auto(self, path):
        self.S[path] = self.auto[path]
        self.tags[path] = "auto"
        self.form.refresh(self.tags)

    def typed(self, box, keys):
        """The caret in box (all its text selected), then keys typed as real keys."""
        box.setFocus(Qt.TabFocusReason)
        box.selectAll()
        QTest.keyClicks(box, keys)
        qt.pump(20)


def test_custom_tag_clicked_with_the_caret_in_the_box(qapp, check):
    b = _Boxes()
    try:
        one = b.counts
        b.typed(one.box, "4-9")
        before = (one.tag.text(), b.S[COUNTS])
        QTest.mouseClick(one.tag, Qt.LeftButton)
        qt.pump(20)
        box = (b.S[COUNTS], one.box.text(), one.tag.text(), one.box.hasFocus())
    finally:
        qt.close(b.dlg)
    # (the critique of feature 4, 2026-11-24: the tag takes no focus on a click, and the box kept your value under
    # "default", so your next key made it yours again)
    check("settings boxes: a mouse click on “custom ↺” with the caret in a list's box shows the automatic value in "
          "the box", before == ("custom ↺", [4, 5, 6, 7, 8, 9]) and box == ([1, 2, 3], "1-3", "default", True),
          (before, box))


def test_custom_tag_clicked_in_a_number_box(qapp, check):
    from PySide6.QtWidgets import QDialog, QVBoxLayout
    S, tags = {"site.norm_hz": 1000}, {"site.norm_hz": "yours"}
    dlg = QDialog()
    lay = QVBoxLayout(dlg)
    form = None

    def make_auto(p):
        S[p] = 500
        tags[p] = "auto"
        form.refresh(tags)
    form = forms.Form([("Website", [("Around (Hz)", [("site.norm_hz", "num")])])], forms.Limits({}, []), S.get,
                      lambda p, v: S.__setitem__(p, v), make_auto, lambda s: None)
    lay.addWidget(form)
    try:
        form.refresh(tags)
        dlg.show()
        dlg.activateWindow()
        qt.pump(50)
        f = form.fields["site.norm_hz"]
        f.box.setFocus(Qt.TabFocusReason)
        f.box.selectAll()
        QTest.keyClicks(f.box, "123")
        QTest.mouseClick(f.tag, Qt.LeftButton)
        qt.pump(20)
        got = (S["site.norm_hz"], f.box.text(), f.tag.text(), f.box.hasFocus())
        check("settings boxes: a mouse click on “custom ↺” with the caret in a number box shows the automatic value",
              got == (500, "500", "default", True), got)
    finally:
        qt.close(dlg)


def _wheel(box, delta):
    from PySide6.QtCore import QPoint, QPointF
    from PySide6.QtGui import QWheelEvent
    ev = QWheelEvent(QPointF(5, 5), QPointF(box.mapToGlobal(QPoint(5, 5))), QPoint(0, 0), QPoint(0, delta),
                     Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False)
    QApplication.sendEvent(box, ev)
    qt.pump(10)


def test_number_boxes_step_with_the_keys_and_the_wheel(qapp, check):
    # (the debate's T44, 2026-11-28: ↑ ↓, and the wheel while the box has the focus, step every settings number box,
    # with no − and + beside it)
    b = _Boxes(key_steps={Q: 0.1})
    try:
        q = b.q
        q.box.setFocus(Qt.TabFocusReason)
        qt.pump(20)
        QTest.keyClick(q.box, Qt.Key_Up)
        QTest.keyClick(q.box, Qt.Key_Up)
        keys = (q.box.text(), b.S[Q])
        _wheel(q.box, -120)
        wheel = q.box.text()
        b.counts.box.setFocus(Qt.TabFocusReason)
        qt.pump(20)
        _wheel(q.box, 120)  # (the box without the focus: the wheel does not change it)
        no_focus = (q.box.text(), b.S[Q])
        buttons = (hasattr(q, "minus"), hasattr(q, "plus"))
    finally:
        qt.close(b.dlg)
    got = (keys, wheel, no_focus, buttons)
    check("settings boxes: ↑ ↓ and the wheel (only while the box has the focus) step a number box by its step, with "
          "no − and +", got == (("0.7", 0.7), "0.6", ("0.6", 0.6), (False, False)), got)


def test_a_step_stays_within_its_limits_and_its_pair(qapp, check):
    # (Q from 0.03 to 27, and below the lowest "to" value, here 1: a step that would pass one of them changes nothing)
    b = _Boxes(key_steps={Q: 0.1})
    try:
        q = b.q
        got = []
        for start, key in ((0.9, Qt.Key_Up), (0.03, Qt.Key_Down)):
            b.S[Q] = start
            q.show_value(start, force=True)
            q.box.setFocus(Qt.TabFocusReason)
            qt.pump(20)
            QTest.keyClick(q.box, key)
            got.append((q.box.text(), b.S[Q], q.box.property("bad")))
    finally:
        qt.close(b.dlg)
    check("settings boxes: ↑ in a “from” box one step under its lowest “to” value, and ↓ in a box at its lowest "
          "limit, leave the number as it is", got == [("0.9", 0.9, None), ("0.03", 0.03, None)], got)


def test_a_step_on_a_bad_text_at_a_limit_shows_the_value_in_use(qapp, check):
    # (a review of 2026-11-29: "abc" in a box whose setting is at its limit stayed after ↓, with its bad mark)
    b = _Boxes(key_steps={Q: 0.1})
    try:
        q = b.q
        b.S[Q] = 0.03  # (Q's minimum)
        q.show_value(0.03, force=True)
        b.typed(q.box, "abc")
        bad_before = q.box.property("bad")
        QTest.keyClick(q.box, Qt.Key_Down)
        got = (bad_before, q.box.text(), q.box.property("bad"), b.S[Q])
    finally:
        qt.close(b.dlg)
    check("settings boxes: ↓ in a box with a bad text (abc) whose value is at its limit shows the value in use, its bad "
          "mark gone", got == (True, "0.03", None, 0.03), got)
