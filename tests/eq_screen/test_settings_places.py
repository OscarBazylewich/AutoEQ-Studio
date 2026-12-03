"""Where Make an EQ's settings are (the control audit of 2026-11-27): AutoEQ TrebleStartFrom only with the Website
methods, and "Custom values" naming only the settings whose boxes show; the sweep's Filter rows to try in Settings; a
"from" box and its list of "to" values in one cell; CPU cores in the tab of the method; History keeps in the History
window; Rig change in the Target and Measurement card; Saved files' file types as a group. A page of its own,
offline, opened with Best fit."""
import pytest

from helpers import eqpage, qt


@pytest.fixture(scope="module")
def places(tmp_path_factory):
    s = eqpage.open_screen(str(tmp_path_factory.mktemp("settings_places")), settings={"mode": "best_fit"})
    yield s
    eqpage.close_screen(s)


def _mode(s, mode):
    s.page.set_mode(mode)
    qt.settle(0.5, 60)
    s.page.settings.refresh()


def _applies(st, path):
    return any(f.applies(path) for f in st.forms())


def test_treble_start_from_only_with_the_website_methods(places, check):
    page, st = places.page, places.page.settings
    seen = {}
    try:
        for mode in ("best_fit", "site_single", "site_sweep"):
            _mode(places, mode)
            seen[mode] = (_applies(st, "site.treble_start_from"), _applies(st, "site.profile"))
    finally:
        _mode(places, "best_fit")
    check("settings: AutoEQ TrebleStartFrom shows only with the two Website methods; Which website to copy shows with "
          "every method", seen == {"best_fit": (False, True), "site_single": (True, True), "site_sweep": (True, True)},
          seen)
    page.S["auto"]["enabled"] = True
    st.changed("site.treble_start_from", 9000)
    try:
        with_bf = (not st.revert_btn.isHidden(), st.revert_btn.isEnabled())
        _mode(places, "site_single")
        with_site = (not st.revert_btn.isHidden(), st.revert_btn.isEnabled())
    finally:
        st.make_auto("site.treble_start_from")
        _mode(places, "best_fit")
    # (Custom values named AutoEQ TrebleStartFrom with Best fit, with no box in sight to reset it)
    check("settings: Revert to defaults can be used for a custom AutoEQ TrebleStartFrom only while its box shows (a "
          "Website method); with Best fit the button is gray",
          not with_bf[1] and with_site[1], (with_bf, with_site))


def test_custom_value_with_no_box_named(places, check):
    # (a review of 2026-11-27: a custom value whose setting has a box in no form (High shelf, kept from older settings)
    # was no longer named, so Custom values stayed hidden and Make all automatic, now Revert to defaults, could not
    # reset it)
    from eq import settings
    page, st = places.page, places.page.settings
    path = "best_fit.high_shelf"
    has_box = any(path in f.fields for f in st.forms())
    page.S["auto"]["enabled"] = True
    st.your_values().append(path)
    try:
        st.refresh()
        shown = (st.revert_btn.text(), st.revert_btn.isEnabled())
        st.revert_btn.click()
        after = (path in st.your_values(), st.revert_btn.isEnabled())
    finally:
        st.make_auto(None)
    check("settings: Revert to defaults can be used for a custom value whose setting has a box in no form, and "
          "resets it: gray again", not has_box and path in settings.AUTO_NAMES
          and shown == ("Revert to defaults", True) and after == (False, False), (has_box, shown, after))


def test_filter_rows_to_try_in_settings(places, check):
    st = places.page.settings
    try:
        _mode(places, "site_sweep")
        got = (st.form.applies("site_sweep.filter_rows"), "site_sweep.filter_rows" in st.adv_form.fields,
               st.sweep_note.text())
    finally:
        _mode(places, "best_fit")
    # (it was in More settings › Website best settings, with a gray line in Settings that repeated it)
    check("settings: with Website AutoEQ: find the best settings, Filter rows to try is in Settings (as Best fit's "
          "Filter counts to try), not in More settings, and the gray line no longer repeats it",
          got[0] and not got[1] and got[2].startswith("Testing: frequency to ") and "filter rows" not in got[2], got)


PAIRS = {"best_fit.gain_min": ("best_fit.gain_max", "Gain from (dB)"), "best_fit.q_min": ("best_fit.q_max", "Q from"),
         "site_sweep.freq_low": ("site_sweep.freq_high", "Frequency from"),
         "site_sweep.q_min": ("site_sweep.q_max", "Q from")}


def test_a_from_and_its_to_values_in_one_cell(places, check):
    from PySide6.QtWidgets import QLabel
    from ui import forms
    f = places.page.settings.adv_form.fields
    seen = {}
    for lo, (hi, label) in PAIRS.items():
        a, b = f[lo], f[hi]
        cell = a.parentWidget().parentWidget()  # (the boxes' row, then the cell: its label above it)
        words = [w.text() for w in cell.findChildren(QLabel) if w.parentWidget() is cell]
        seen[lo] = {"one cell": b.parentWidget().parentWidget() is cell, "label": words[:1] == [label],
                    "widths": a.box.width() + b.box.width() + forms.PAIR_TO + 2 * forms.PAIR_GAP == forms.LONG,
                    "own tooltips": bool(b.box.toolTip()) and b.box.toolTip() != a.box.toolTip(),
                    "own Help": (a.box.property("help_key"), b.box.property("help_key")) == (lo, hi)}
    bad = {p: [k for k, v in s.items() if not v] for p, s in seen.items() if not all(s.values())}
    # (each "from" was a cell, and its list of "to" values another one in the next row of the other column)
    check("settings: Best fit's gain and Q, and the sweep's frequency and Q: the “from” number and its list of “to” "
          "values in one cell (one label, the pair as wide as one long box), each box with its own tooltip and Help",
          not bad, bad)
    from eq import settings
    names = {p: settings.AUTO_NAMES[p] for p in ("best_fit.gain_min", "best_fit.gain_max", "best_fit.q_max")}
    check("settings: the names that Custom values and the automatic notes use follow the cell's words",
          names == {"best_fit.gain_min": "Gain from", "best_fit.gain_max": "Gain “to” values",
                    "best_fit.q_max": "Q “to” values"}, names)


def test_cpu_cores_in_the_tab_of_the_method(places, check):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    page, st = places.page, places.page.settings
    form = st.adv_form
    pages = {b.text(): form.pages.widget(i) for i, b in form.tab_btns.items()}
    f = form.fields["performance.cores"]
    seen, tab_to = {}, None
    try:
        for mode in ("best_fit", "site_sweep", "site_single"):
            _mode(places, mode)
            seen[mode] = (next((t for t, p in pages.items() if p.isAncestorOf(f)), None), form.applies(f.path))
        _mode(places, "site_sweep")
        st.adv.btn.setChecked(True)
        form.show_tab(next(i for i, b in form.tab_btns.items() if b.text() == "Website best settings"))
        qt.pump(100)
        last = form.fields["site_sweep.q_max"].box
        page.page_area.ensureWidgetVisible(last, 0, 120)
        last.setFocus(Qt.TabFocusReason)
        qt.pump(50)
        QTest.keyClick(QApplication.focusWidget(), Qt.Key_Tab)
        qt.pump(50)
        tab_to = QApplication.focusWidget()
    finally:
        st.adv.btn.setChecked(False)
        _mode(places, "best_fit")
    # (CPU cores had a tab of its own, This PC, for one box; only Best fit and the sweep use more than one core)
    check("settings: CPU cores is one box, last in the tab of the method shown (Best fit, or Website best settings for "
          "the sweep), not shown with Website AutoEQ: one set, and no tab This PC",
          seen["best_fit"] == ("Best fit", True) and seen["site_sweep"] == ("Website best settings", True)
          and not seen["site_single"][1] and "This PC" not in pages, seen)
    check("settings: in Website best settings, Tab goes from Q “to” values to CPU cores (its place in the Tab sequence "
          "follows the box)", tab_to is f.box, type(tab_to).__name__ if tab_to is not None else None)


def test_history_keeps_in_the_history_window(places, check):
    from PySide6.QtWidgets import QLabel
    from eq import settings
    from ui.history_window import HistoryWindow
    page, st = places.page, places.page.settings
    w = HistoryWindow(page)
    try:
        box = w.keep_box
        before = (box.currentData(), box.accessibleName(), box.property("help_key"), bool(box.toolTip()))
        words = [lab.text() for lab in w.findChildren(QLabel)]
        box.setCurrentIndex(box.findData("all"))
        box.activated.emit(box.currentIndex())
        places.wait_for(lambda: settings.load()["history"]["keep"] == "all", 5)  # (saved soon after: page.changed)
        after = (page.S["history"]["keep"], settings.load()["history"]["keep"])
    finally:
        page.S["history"]["keep"] = "saved"
        st.changed("history.keep", "saved")
        qt.close(w)
    # (it was in More settings › History, and History's gray line said "Change in More settings › History.")
    # (2026-11-27: its tooltip removed, both AIs' text audits; its Help entry stays)
    check("history: History keeps is a list in the History window (its label above it, its Help, no tooltip), and a "
          "choice there is the setting, saved",
          before == ("saved", "History keeps", "history.keep", False) and after == ("all", "all")
          and "History keeps" in words and not [t for t in words if "More settings" in t], (before, after, words))
    tabs = [b.text() for b in st.adv_form.tab_btns.values()]
    # (Gemini's finding 7, 2026-11-27: More settings › History was a tab for this one tick box)
    check("history: More settings has no tab History and none of History's settings",
          "History" not in tabs and not [p for p in st.adv_form.fields if p.startswith("history.")],
          (tabs, sorted(p for p in st.adv_form.fields if p.startswith("history."))))


def test_history_message_box_in_the_history_window(places, check):
    from eq import settings
    from ui.history_window import HistoryWindow
    page = places.page
    w = HistoryWindow(page)
    try:
        box = w.eqd_box
        kept = page.S["history"]["eqd_before"]
        before = (box.isChecked(), box.text(), box.property("help_key"), box.isVisibleTo(w))
        lay = w.layout()
        # (in the form of History keeps, which comes before the list in the window)
        place = (w.keep_form.isAncestorOf(box), lay.indexOf(w.keep_form) < lay.indexOf(w.scroll))
        box.click()
        places.wait_for(lambda: settings.load()["history"]["eqd_before"] is (not kept), 5)
        after = (page.S["history"]["eqd_before"], settings.load()["history"]["eqd_before"])
        box.click()
        places.wait_for(lambda: settings.load()["history"]["eqd_before"] is kept, 5)
    finally:
        page.S["history"]["eqd_before"] = kept
        qt.close(w)
    check("history: the tick box “Show a message below Measurement if History has an EQ for it” is at the top of the "
          "History window, with History keeps, above the list; a click there is the setting, saved",
          before == (kept, "Show “Previously EQ'd” below Measurement", "history.eqd_before", True)
          and place == (True, True) and after == (not kept, not kept), (before, place, after))


def test_manually_shows_only_a_manual_eqs_settings(places, check):
    page, st = places.page, places.page.settings
    rows = ("best_fit.filter_counts", "best_fit.layout", "best_fit.gain_max", "site_single.rows", "scoring.pick",
            "performance.cores", "scoring.band_hz.0", "site.sample_rate", "export.q_decimals")
    seen, shown = {}, {}

    def look(name):
        qt.settle(0.5, 60)
        notes = {n.get("path") for n in (page.auto or {}).get("notes") or []}
        tabs = [t.text() for t in st.adv_form.tab_btns.values() if not t.isHidden()]
        seen[name] = ("".join("y" if _applies(st, p) else "-" for p in rows), tabs,
                      "best_fit.filter_counts" in notes, "site_single.rows" in notes, page.S["mode"])
        shown[name] = (st.why.text().count("<li>"), st.why_head.text(), st.adv.summary.text(),
                       st.fold.summary.text()[:9])
    try:
        _mode(places, "site_single")
        look("Automatic")
        page.set_way("hand", remember=False)
        look("Manual")
        page.set_way("auto", remember=False)
        look("Automatic again")
        _mode(places, "best_fit")
        look("Best fit")
        page.set_way("hand", remember=False)
        look("Manual, from Best fit")
    finally:
        page.set_way("auto", remember=False)
        _mode(places, "best_fit")
    hand = ("------y-y", ["Saved files"], True, False)
    site = ("---y--yyy", ["Website", "Saved files"], False, True, "site_single")
    best = ("yyy-yyyyy", ["Best fit", "Website", "Saved files"], True, False, "best_fit")
    # (the user, 2026-12-02: Best fit's rows on Manual, the control audit's item E, were settings of a calculation
    # beside an EQ that you edit yourself. Calculate from these filters still runs Best fit with its automatic values)
    # (the user, 2026-12-02: no Website tab there either)
    check("settings: on Manual, Settings shows only the fit range and More settings only Saved files, whatever the "
          "method chosen on Automatic, which stays; the automatic values are Best fit's there",
          seen == {"Automatic": site, "Manual": hand + ("site_single",), "Automatic again": site,
                   "Best fit": best, "Manual, from Best fit": hand + ("best_fit",)}, seen)
    m, b = shown["Manual"], shown["Best fit"]
    check("settings: on Manual, About these settings lists only the settings in sight (the fit range's line), "
          "and More settings' summary names only the saved files",
          1 <= m[0] < b[0] and m[1] == f"About these settings ({m[0]})" and m[2] == "Saved files"
          and b[2].startswith("Layout, limits, CPU") and m[3] == "Fit range" and shown["Manual"] ==
          shown["Manual, from Best fit"], shown)


def test_rig_change_in_the_target_card(places, check):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    page, st = places.page, places.page.settings
    box = st.rig_box
    where = {"in the card": page.select_box.isAncestorOf(box), "not in Settings": not st.fold.isAncestorOf(box),
             "its label": page.rig_label.text() == "Rig change" and page.select_box.isAncestorOf(page.rig_label)
             and bool(page.rig_label.toolTip()),
             "its words": box.text() == "Change the target for the measurement's rig",
             "under the Target row": box.mapTo(page.select_box, box.rect().topLeft()).y()
             > page.target_box.mapTo(page.select_box, page.target_box.rect().topLeft()).y()
             and box.mapTo(page.select_box, box.rect().topLeft()).y()
             < page.measurement_box.mapTo(page.select_box, page.measurement_box.rect().topLeft()).y(),
             "shows the setting": box.isChecked() == bool(page.S["rig_convert"]["enabled"])}
    was = page.S["rig_convert"]["enabled"]
    try:
        box.click()
        qt.settle(0.5, 60)
        where["a click is the setting"] = page.S["rig_convert"]["enabled"] is (not was)
    finally:
        if page.S["rig_convert"]["enabled"] is not was:
            box.click()
            qt.settle(0.5, 60)
    page.page_area.ensureWidgetVisible(st.adjust_btn, 0, 120)
    st.adjust_btn.setFocus(Qt.TabFocusReason)
    qt.pump(50)
    QTest.keyClick(QApplication.focusWidget(), Qt.Key_Tab)
    qt.pump(50)
    where["Tab from Adjust…"] = QApplication.focusWidget() is box
    # (it was the only setting of Settings › Target, far from the target it changes on the graph)
    check("settings: Rig change is a row of the Target and Measurement card, under the Target row (its label in the "
          "label column, with its Help line), its tick box the setting; Tab goes to it from Adjust…",
          all(where.values()), [k for k, v in where.items() if not v])


def test_saved_files_file_types_as_a_group(places, check):
    from PySide6.QtCore import QPoint
    from PySide6.QtWidgets import QLabel
    st = places.page.settings
    form = st.adv_form
    i = next(k for k, b in form.tab_btns.items() if b.text() == "Saved files")
    was = form.pages.currentIndex()
    st.adv.btn.setChecked(True)
    form.show_tab(i)
    qt.pump(100)
    try:
        tab = form.pages.currentWidget()
        heads = [w.text() for w in tab.findChildren(QLabel) if w.property("role") == "section" and w.isVisible()]
        y = lambda p: form.fields[p].mapTo(tab, QPoint(0, 0)).y()
        last = max(y("export." + k) for k in ("apo", "report", "convolution"))
        after = y("export.preamp_rounding")
    finally:
        form.show_tab(was)
        st.adv.btn.setChecked(False)
    # (Pre-amp rounding sat beside “An HTML report”, in the flow of the file types)
    check("settings: More settings › Saved files has the heading “File types” over the tick boxes, and its other "
          "settings start on a row under them", heads == ["File types"] and after > last, (heads, last, after))


def test_every_number_box_steps_with_the_keys(places, check):
    # (the debate's T44, 2026-11-28: every number box of Settings and More settings steps with ↑ ↓ and the wheel, with
    # no − and +; the steps are eq_settings.KEY_STEPS)
    st = places.page.settings
    boxes = {p: f for form in (st.form, st.adv_form) for p, f in form.fields.items() if f.kind == "num"}
    without = sorted(p for p, f in boxes.items() if not f.step)
    buttons = sorted(p for p, f in boxes.items() if hasattr(f, "minus") or hasattr(f, "plus"))
    check("settings: every number box of Settings and More settings has a step for ↑ ↓ and the wheel, and none has "
          "− and +", len(boxes) > 20 and without == [] and buttons == [], (len(boxes), without, buttons))
