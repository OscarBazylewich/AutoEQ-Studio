"""Make an EQ's Settings fold (ui\\eq_settings.py over ui\\forms.py): a value of your own used and marked "yours", a
wrong one red and not used, one past a limit moved to it, a value handed back to the automatic settings, a website's
profile setting its values, the automatic settings off; and the Search line (one search, said with its time).

Moved from eq_checks.py's ui_checks (lines 1491-1527) and search_checks (2303-2321). The first five are one chain, as
there: they share Best fit's filter counts box (made yours, then handed back) and Scoring's "to" box (left red, then
shown again), so they run in this order on one page (the eq_screen fixture). Offline throughout: the old checks went
online here (line 1490), which nothing in them needs."""
import json

import pytest


@pytest.fixture(scope="module")
def fold(eq_screen):
    """The Settings fold as the old checks had it at line 1493: your EQ app back to Equalizer APO (line 1491), and the
    fields the chain shares (filled in by its tests)."""
    eq_screen.page.choose_app("apo")
    return {"st": eq_screen.page.settings}


def test_value_of_your_own_and_a_wrong_one(eq_screen, fold, check):
    page, st = eq_screen.page, fold["st"]
    st.auto_switched(True)  # (the starting settings have them off, as the old part's copy had)
    page.refresh_auto()
    f = fold["f"] = st.form.fields["best_fit.filter_counts"]
    f.box.setText("4-8")
    f._typed()
    yours = (page.S["best_fit"]["filter_counts"], "best_fit.filter_counts" in page.S["auto"]["manual"], f.tag.text())
    f.box.setText("4-x")
    f._typed()
    wrong = (f.box.property("bad"), page.S["best_fit"]["filter_counts"])
    # was eq_checks.py:1503
    check("ui: settings: a value of your own is used and marked yours; a wrong one is red and not used",
          yours == ([4, 5, 6, 7, 8], True, "custom ↺") and wrong == (True, [4, 5, 6, 7, 8]), (yours, wrong))


def test_past_a_limit_and_to_below_from(eq_screen, fold, check):
    page, st, said = eq_screen.page, fold["st"], eq_screen.said
    b = st.form.fields["scoring.band_hz.0"]
    b.box.setText("5")
    b._typed()
    b._edit_finished()
    hi = fold["hi"] = st.form.fields["scoring.band_hz.1"]
    hi.box.setText("10")
    hi._typed()
    # was eq_checks.py:1512
    check("ui: settings: past a limit it moves to the limit on leaving (said); a “to” below its “from” is red",
          page.S["scoring"]["band_hz"][0] == 20 and any("Adjusted to 20" in s for s in said) and hi.box.property("bad"),
          (page.S["scoring"]["band_hz"], said[-1:]))


def test_handing_a_value_back(eq_screen, fold, check):
    page, st, f, hi = eq_screen.page, fold["st"], fold["f"], fold["hi"]
    hi.show_value(page.S["scoring"]["band_hz"][1])
    st.make_auto("best_fit.filter_counts")
    # was eq_checks.py:1517
    check("ui: settings: handing a value back gives it to the automatic settings again (auto tag)",
          "best_fit.filter_counts" not in page.S["auto"]["manual"] and f.tag.text() == "default", page.S["auto"]["manual"])


def test_website_profile(eq_screen, fold, check):
    # (feature 5, 2026-11-26: the list has every website, and the values come with the curves, eq.site_values: a
    # choice copies no preset, and a value typed is yours, the choice kept)
    page, st = eq_screen.page, fold["st"]
    before = dict(page.S["site"])
    st.changed("site.profile", "site:https://hbb.squig.link/")
    chosen = dict(page.S["site"])
    st.changed("site.smooth_level", chosen["smooth_level"] + 1)
    check("ui: settings: Which website to copy changes no value itself; a Website value typed is yours and the choice "
          "stays", chosen == dict(before, profile="site:https://hbb.squig.link/")
          and page.S["site"]["profile"] == "site:https://hbb.squig.link/"
          and "site.smooth_level" in page.S["auto"]["manual"], (chosen, page.S["site"]["profile"]))
    st.make_auto("site.smooth_level")
    st.changed("site.profile", before["profile"])


def test_automatic_settings_off(eq_screen, fold, check):
    st, f = fold["st"], fold["f"]
    st.auto_switched(False)
    # was eq_checks.py:1526
    check("ui: settings: with automatic settings off, no tags and nothing in Why these values",
          # (2026-11-28, the debate with Gemini: no "Automatic settings are off." line; the row that opens is hidden)
          not f.tag.isVisible() and st.why.text() == "" and not st.why_fold.isVisibleTo(st.fold), st.why.text())


def test_rows_say_the_condition(eq_screen, check, monkeypatch):
    # (the Settings row says the fit range: until 1.7.14 "automatic" or "manual" came first, the state of the tick
    # box Automatic settings, which went (the user, 2026-12-03); the More settings row lists only what the method in use has there;
    # the column title Value of Adjust… has no tooltip, as the ⓘ after it has those words)
    from PySide6.QtWidgets import QLabel
    page, st = eq_screen.page, eq_screen.page.settings
    said = []
    monkeypatch.setattr(page, "status", lambda text, *a, **k: said.append(text))
    kept = (json.loads(json.dumps(page.S["auto"])), page.S["mode"])
    rows, more = {}, {}
    try:
        for on in (True, False):
            st.auto_switched(on)
            rows[on] = st.fold.summary.text()
        for mode in ("best_fit", "site_sweep", "site_single"):
            page.set_mode(mode)
            more[mode] = st.adv.summary.text()
    finally:
        page.S["auto"], page.S["mode"] = kept
        page.changed()
        st.refresh()
    tips = {h.text(): h.toolTip() for h in st.adjust().dlg.findChildren(QLabel) if h.text() in ("Value", "Hz", "Q")}
    check("ui: settings: the Settings row says the fit range, with no \"automatic\" or \"manual\" before it, and the "
          "code's switch puts no message in the status line",
          all(r.startswith("Fit range ") and " · " not in r for r in rows.values()) and said == [], (rows, said))
    check("ui: settings: the More settings row lists the layout and the limits only with Best fit, and the search "
          "ranges only with Website AutoEQ: find the best settings",
          # (CPU cores only with the two methods that use it, in their tabs: 2026-11-27)
          # (History has no tab there since 2026-11-27: its tick box is at the top of the History window)
          more == {"best_fit": "Layout, limits, CPU, website values and saved files",
                   "site_sweep": "Search ranges, CPU, website values and saved files",
                   "site_single": "Website values and saved files"}, more)
    check("ui: Adjust…: the column title Value has no tooltip (the ⓘ after it has the words); Hz and Q have theirs",
          tips == {"Value": "", "Hz": "Shelf start frequency, or center frequency for half-tilt and ear gain",
                   "Q": "Shelf slope, or ear gain width"}, tips)


def test_one_search(eq_screen, check):
    from eq import settings
    page = eq_screen.page
    kept = json.loads(json.dumps(page.S["auto"]))  # (the steps before turned the automatic settings off and set values)
    page.S["auto"].update(enabled=True, manual=[])
    page.refresh_auto()
    bf = page.S["best_fit"]
    what, est = page.estimate.toolTip(), page.estimate.text()
    old = settings.with_auto({"auto": {"level": 100}, "best_fit": {"fight_penalty": 0.004}})
    page.S["auto"] = kept
    page.refresh_auto()
    # was eq_checks.py:2316
    # (the UI audit, 2026-11-08: one short line, "36 EQs, 1 to 32 filters · ~20 s"; the whole text in its
    # tooltip)
    check("search: one search, every limit with both fighting-filter penalties, said in one short line with its time "
          "(the whole text in its tooltip); no buttons; an older copy's level dropped and its one penalty made a list",
          bf["fight_penalty"] == [0.003, 0.01] and len(bf["q_max"]) >= 4 and "opposite-filter penalties" in what
          and "EQs, 1 to " in est and " · ~" in est and " · Est. time: " in what
          and not hasattr(page, "sa_btns")
          and "level" not in old["auto"] and old["best_fit"]["fight_penalty"] == [0.004],
          (bf["fight_penalty"], bf["q_max"], what, est, old["auto"], old["best_fit"]["fight_penalty"]))


def test_settings_row_open_and_closed(eq_screen, check):
    # (the user, 2026-12-03: Revert to defaults in the Settings row, after the title, while Settings is open; the
    # row's fit range only while it is closed, as the Fit range boxes say it when open; About these settings under
    # the fields)
    from helpers import qt
    st = eq_screen.page.settings
    was = st.fold.btn.isChecked()
    seen = {}
    try:
        for on in (True, False):
            st.fold.btn.setChecked(on)
            qt.pump(5)
            seen[on] = (st.revert_btn.isVisibleTo(st.fold), st.fold.summary.isVisibleTo(st.fold),
                        st.fold.summary.text()[:9])
            if on:
                under = st.fold.body_lay.indexOf(st.why_fold) > st.fold.body_lay.indexOf(st.form) >= 0
                left = st.revert_btn.mapTo(st.fold, st.revert_btn.rect().topLeft()).x() - \
                    st.fold.btn.mapTo(st.fold, st.fold.btn.rect().topRight()).x()
    finally:
        st.fold.btn.setChecked(was)
    check("settings: open, the Settings row has Revert to defaults after its title and no fit range; closed, the "
          "fit range and no button; About these settings is under the fields",
          seen == {True: (True, False, "Fit range"), False: (False, True, "Fit range")} and under and 0 < left < 40,
          (seen, under, left))


def test_more_settings_line_only_while_closed(eq_screen, check):
    # (the user, 2026-12-03: open, the tabs under the row say what More settings has, as the Settings row's fit
    # range; the line is emptied, not hidden, so the title stays at the left)
    from helpers import qt
    st = eq_screen.page.settings
    was = st.adv.btn.isChecked()
    seen = {}
    try:
        for on in (True, False):
            st.adv.btn.setChecked(on)
            st.refresh()  # (a refresh while open does not put the line back)
            qt.pump(5)
            seen[on] = (st.adv.summary.text(), st.adv.btn.mapTo(st.adv, st.adv.btn.rect().topLeft()).x())
    finally:
        st.adv.btn.setChecked(was)
    check("settings: the More settings row has its gray line only while it is closed, and its title stays at the "
          "left when the line goes", seen[True][0] == "" and seen[False][0] == st.adv_words != ""
          and seen[True][1] == seen[False][1], seen)
