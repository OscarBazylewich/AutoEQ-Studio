"""Make an EQ and its windows hold every control that they made (helpers.qt.outside): a row's layout that is filled
but never put into the window leaves its controls out of sight, and the tests that use such a control directly do not
see it (ui\\__init__.py's placed() puts a layout into its window as it is made)."""
from helpers import qt


def test_make_an_eq_holds_its_controls(eq_screen, check):
    page = eq_screen.page
    check("ui: every control that Make an EQ keeps is in the page (Save filters and its row too)",
          qt.outside(page) == [] and page.isAncestorOf(page.save_btn) and page.isAncestorOf(page.app_combo),
          qt.outside(page))


def test_find_and_sources_hold_their_controls(eq_screen, check):
    from ui.picker import Picker
    from ui.sources_window import Sources
    page = eq_screen.page
    pk, src = Picker(page, "measurement"), Sources(page)
    try:
        found = {"Find…": qt.outside(pk), "Sources": qt.outside(src),
                 "in": (pk.isAncestorOf(pk.q), pk.isAncestorOf(pk.anykind), src.isAncestorOf(src.url))}
    finally:
        for w in (pk, src):
            w.reject()
            w.deleteLater()
        qt.pump(50)
    check("ui: every control that Find… and Sources keep is in the window (the search box and the address box too)",
          found == {"Find…": [], "Sources": [], "in": (True, True, True)}, found)
