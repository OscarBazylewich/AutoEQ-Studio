"""Make an EQ's Settings, one row with four sections (ui\\eq_settings.py over ui\\forms.py), on a page opened with a
saved Website AutoEQ method (out in 1.7.16: it loads as Best fit): the sections it shows, no tick box's words cut, the
tick boxes' names and words. A page of its own (the eq_screen fixture's opens with Best fit), offline. Until
2026-12-06 the sections after the first were More settings, a second row with a tab for each."""
import pytest

from helpers import eqpage, qt


@pytest.fixture(scope="module")
def one_set(tmp_path_factory):
    s = eqpage.open_screen(str(tmp_path_factory.mktemp("settings_sections")), settings={"mode": "site_single"})
    yield s
    eqpage.close_screen(s)


def _headings(page):
    from PySide6.QtWidgets import QLabel
    st = page.settings
    return [w.text() for form in (st.form, st.adv_form) for w in form.findChildren(QLabel)
            if w.property("role") == "section" and w.isVisibleTo(page)]


def test_settings_shows_its_four_sections(one_set, check):
    from PySide6.QtCore import QPoint
    from PySide6.QtWidgets import QCheckBox, QPushButton
    page = one_set.page
    st = page.settings
    st.fold.btn.setChecked(True)
    qt.pump(100)
    try:
        heads = _headings(page)
        y = lambda w: w.mapTo(st.fold, QPoint(0, 0)).y()
        order = [y(st.form.fields["scoring.band_hz.0"]), y(st.adv_form.fields["best_fit.gain_min"]),
                 y(st.adv_form.fields["export.apo"]), y(st.adv_form.fields["performance.cores"])]
        tabs = [b.text() for b in st.fold.findChildren(QPushButton) if b.isCheckable() and b is not st.fold.btn]
        cut = [c.text() for c in st.fold.findChildren(QCheckBox) if c.isVisible() and c.width() < c.sizeHint().width()]
    finally:
        st.fold.btn.setChecked(False)
    check("settings: settings saved with a Website AutoEQ method open as Best fit, and Settings shows its four "
          "sections one under the other (Fit, Limits, Saved files, Computer), with no tabs",
          page.S["mode"] == "best_fit" and heads == ["Fit", "Limits", "Saved files", "Computer"]
          and order == sorted(order) and len(set(order)) == 4 and tabs == [], (page.S["mode"], heads, order, tabs))
    # (the convolution file's words were cut at every width, 2026-11-10)
    check("settings: no tick box's words are cut", not cut, cut)


def test_tick_boxes_say_their_words(one_set, check):
    from PySide6.QtGui import QAccessible
    page = one_set.page
    names = {}
    for form in (page.settings.form, page.settings.adv_form):
        for path, f in form.fields.items():
            if f.kind == "check":
                iface = QAccessible.queryAccessibleInterface(f.box)
                names[path] = (iface.text(QAccessible.Name) if iface is not None else "", f.box.text())
    wrong = {p: n for p, n in names.items() if n[0] != n[1] or not n[0]}
    # (2026-11-10: a setting's path, as "export.apo", was what a screen reader said)
    check("settings: a screen reader says each tick box's own words (never a setting's path or its tooltip)",
          # (9: History's tick box went to the History window, 2026-11-27; "An HTML report" went, 2026-12-03; the
          # tick box of Start from your filters went, 2026-12-04)
          len(names) >= 9 and not wrong, wrong or len(names))

