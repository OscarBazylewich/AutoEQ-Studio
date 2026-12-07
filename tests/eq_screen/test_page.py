"""Make an EQ's page as a whole (ui\\eq_page.py): the online database lists loaded as it opens, the dark theme and
back (the graph follows), and its keys: "/" opens Find…, a picture pasted opens the tracer with it. Moved from
eq_checks.py's review_checks and review_low_checks, on a page opened as the old checks opened it (the eq_screen
fixture), offline: the lists are the saved ones (tests\\fixtures\\db).

And its Windows 11 look (the restyle's stage 2, 2026-10-23): the page as wide as the window and no wider (at the
window's own size and its narrowest: a long title, long names, two runs this session, the values under the pointer),
Windows 11's symbols beside the main actions' words, what was just done in the window's message line with Undo (the
notice card that moved the page went, 2026-10-27), "yours" and the graph's legend in colours that read 4.5:1, a long
name ending in "…" and an empty note taking no room, the graph card's title in line with the cards' titles under it,
and a theme change while the page is still opening."""
import json
import os

from helpers import qt

# a name too long for any drop-down's room (squig.link's are often long)
LONG = ("Moondrop Blessing 3 (Dusk edition) (Sample 2) (Final E tips, shallow fit, left and right averaged) "
        "(IEC 711 coupler, GRAS RA0045)")
# (px: the main window's smallest width with Make an EQ shown, measured 2026-11-17 at 100 % scale in the window
# itself, where the page is as wide as the window; 965, the window's smallest width when this test was written,
# 2026-10-23: its top bar's width then; and the window's own size)
WIDTHS = (841, 965, 1040)


def _scroll_area(page):
    from PySide6.QtWidgets import QScrollArea
    return next(a for a in page.findChildren(QScrollArea) if a.widget() and a.widget().isAncestorOf(page.run_btn))


def _near(a, b, by=10):
    """Two colours (#rrggbb) the same but for a little rounding."""
    if not a or not b:
        return False
    return all(abs(int(a[i:i + 2], 16) - int(b[i:i + 2], 16)) <= by for i in (1, 3, 5))


def test_database_lists_loaded_on_opening(eq_screen, check):
    from eq import databases
    lists = os.path.exists(os.path.join(os.environ["AUTOEQSTUDIO_DATA"], "eq", "cache", "databases.json"))
    # (a refresh an earlier step started, e.g. by opening Find…, may still be going: it was the flaky part)
    eq_screen.wait_for(lambda: not databases.status()["loading"], 60)
    st = databases.status()
    # was eq_checks.py:1661
    check("review: the online database lists are loaded when Make an EQ opens (offline: the saved ones)",
          not st["loading"] and (st["count"] > 0 or not lists), (st["loading"], st["count"], lists))


def test_dark_theme_and_back(eq_screen, check):
    from ui import theme
    page, qapp = eq_screen.page, eq_screen.qapp
    try:
        theme.apply(qapp, dark=True)
        qapp.processEvents()
        dark = (page.plot.backgroundBrush().color().name(), theme.graph_colours()["bg"].lower())
        theme.apply(qapp, dark=False)
        qapp.processEvents()
        light = (page.plot.backgroundBrush().color().name(), theme.graph_colours()["bg"].lower())
    finally:
        qt.light(qapp)  # (the light theme back, whatever happened: every later test runs light)
        qapp.processEvents()
    # was eq_checks.py:1811
    check("review: the EQ screen switches to the dark theme and back (the graph follows)",
          dark[0] == dark[1] and light[0] == light[1] and dark[0] != light[0], (dark, light))


def test_slash_and_pasted_picture(eq_screen, check):
    from PySide6.QtGui import QColor, QImage, QShortcut
    from PySide6.QtWidgets import QApplication
    page = eq_screen.page
    keys = [sc.key().toString() for sc in page.findChildren(QShortcut)]
    # (the off-screen clipboard is this process's own: Windows' clipboard isn't touched)
    img = QImage(400, 300, QImage.Format_RGB888)
    img.fill(QColor("white"))
    QApplication.clipboard().setImage(img)
    page.paste_picture()
    pasted = page.tracer.isVisible() and page.tracer.t.has_image
    page.tracer.close()
    # was eq_checks.py:1899
    check("review: “/” opens Find…; a picture pasted on Make an EQ opens the tracer with it", "/" in keys and pasted,
          (keys, pasted))


def test_as_wide_as_the_window(eq_screen, check):
    # (at Windows 11's sizes the page was wider than the window at its own size, 1040, so every card was cut on the
    # right and the window scrolled sideways: the graph's title on one line and Runs this session as wide as its
    # longest run made it so, 2026-10-23. Here both made as long as they get, with the values under the pointer)
    page = eq_screen.page
    area = _scroll_area(page)
    size, kept = page.size(), (list(page.session_runs), page.run_result, page.sel)
    runs = [{"mode": "best_fit", "pick": 1, "best": 1, "n": n, "device": LONG, "target_name": LONG,
             "results": [{"id": 1, "filters": [{"type": "PK", "freq": 1000, "gain": -3, "q": 1}], "n_filters": 1,
                          "rms": 1.0, "max_boost": 0}]} for n in (1, 2)]
    found = {}
    try:
        page.session_runs, page.run_result = list(runs), runs[1]
        page.show_result(1)
        page.graph_title.set_pair(LONG, LONG)
        page.hover_lab.setText("1.28 kHz  ·  Target 61.2 dB  ·  Measurement 62.8 dB  ·  With the EQ 61.1 dB  ·  " * 3)
        for width in WIDTHS:
            page.resize(width, 900)
            qt.pump(300)
            found[width] = (area.widget().minimumSizeHint().width(), area.viewport().width(),
                            area.horizontalScrollBar().maximum(), page.runs_row.isVisibleTo(page))
    finally:
        page.session_runs, page.run_result, page.sel = kept
        if page.run_result is None:
            page.result_box.hide()
        else:
            page.show_result(page.sel if page.sel is not None else page.run_result["pick"])
        page.hover_lab.setText("")
        if page.curves:
            page.graph_title.set_pair(page.curves["name"], page.curves["target_name"])
        page.draw()
        page.resize(size)
    check("look: Make an EQ is as wide as the window, at its own size and its narrowest: no card wider, no sideways "
          "scrolling (a long title and names, two runs this session, the values under the pointer)",
          len(found) == len(WIDTHS) and all(m <= room and bar == 0 and runs_shown for m, room, bar, runs_shown
                                            in found.values()), found)


def test_symbols_beside_the_main_actions(eq_screen, check):
    from PySide6.QtWidgets import QPushButton
    page = eq_screen.page

    def named(root, text):
        return next((b for b in root.findChildren(QPushButton) if b.text() == text), None)
    want = {"Run": page.run_btn, "Find… by Target": named(page.target_box, "Find…"),
            "Add… by Target": named(page.target_box, "Add…"), "Find… by Measurement": named(page.measurement_box, "Find…"),
            "Add… by Measurement": named(page.measurement_box, "Add…"),
            "Hide previews": page.clear_prev_btn, "History…": page.hist_btn,
            "Save filters": named(page.result_box, "Save filters"),
            "Use on device": page.use_btn, "Copy": named(page.result_box, "Copy"),
            "Keep to compare": named(page.result_box, "Keep to compare"), "Add filter": named(page.result_box, "Add filter"),
            # (2026-10-23, the restyle's checkers: the only button opening a folder without Windows' folder symbol)
            "Open the Saved EQs folder": named(page.result_box, "Open the Saved EQs folder")}
    missing = sorted(k for k, b in want.items() if b is None or b.icon().isNull())
    old = sorted(b.text() for b in page.findChildren(QPushButton) if b.text().startswith(("✎", "📌", "+ Add filter")))
    check("look: Windows 11's symbols beside the main actions' words (Run, Find…, Add…, History, Save "
          "filters, Use on device…), the words kept; no text symbol left in their words (✎, 📌, “+ Add filter”)",
          not missing and not old, (missing, old))


def test_done_with_undo_in_the_message_line(eq_screen, check):
    # (2026-10-27, UI-RULES 24: the notice card between Measurement and EQ method moved the page as it came and went;
    # what was done goes to the window's message line now, with Undo beside it)
    page = eq_screen.page
    put_back = []
    page.notify("Moved it.", lambda: put_back.append(True))
    offered = (eq_screen.said[-1], eq_screen.undo_offered())
    pressed = eq_screen.undo()
    page.notify("Saved it.")
    plain = (eq_screen.said[-1], eq_screen.undo_offered())
    check("eq page: what was just done goes to the window's message line, with Undo beside it when it can be undone "
          "(Undo puts it back), none when it can't; no notice card on the page any more (it made the page jump)",
          offered == ("Moved it.", True) and pressed and put_back == [True] and plain == ("Saved it.", False)
          and not hasattr(page, "notice"), (offered, pressed, put_back, plain))


def test_yours_and_the_legend_read_well(eq_screen, check):
    from ui import theme, theme_tokens
    page, qapp = eq_screen.page, eq_screen.qapp
    st = page.settings
    kept = (json.loads(json.dumps(page.S["auto"])), list(page.S["best_fit"]["filter_counts"]))
    found = {}
    try:
        st.auto_switched(True)
        page.refresh_auto()
        st.changed("best_fit.filter_counts", [1, 2, 3, 4, 5, 6])  # (a value of yours: its tag says “custom ↺”)
        for mode in ("dark", "light"):
            theme.apply(qapp, dark=mode == "dark")
            qapp.processEvents()
            t, g = theme.tokens(), theme.graph_colours()
            # (none set: pyqtgraph's own grey, #969696)
            grey = lambda c: c.name() if c is not None else "#969696"
            legend = grey(page.legend.opts.get("labelTextColor"))
            drawn = {grey(label.opts.get("color")) for _sample, label in page.legend.items}
            tag = st.form.fields["best_fit.filter_counts"].tag
            found[mode] = {"yours": (tag.text() == "custom ↺", tag.isEnabled(),
                                     round(theme_tokens.contrast(t["accent_text"], t["card"]), 2)),
                           "legend": (legend, drawn == {legend}, round(theme_tokens.contrast(legend, g["bg"]), 2))}
    finally:
        qt.light(qapp)
        qapp.processEvents()
        page.S["auto"], page.S["best_fit"]["filter_counts"] = kept
        page.changed()
    check("look: the accent's text colour, which the “custom ↺” tags have, and the graph's legend, the axes' "
          "grey: each 4.5:1 on its card, light and dark",
          len(found) == 2 and all(f["yours"][0] and f["yours"][1] and f["yours"][2] >= 4.5 and f["legend"][1]
                                  and f["legend"][2] >= 4.5 for f in found.values()), found)


def test_default_says_how_it_was_set(eq_screen, check):
    # (the user, 2026-12-06: the list About these settings went. How a default value was set is the tooltip of its
    # “default”; a value of yours keeps “Click to revert to default”, and a value with no note the general line)
    page = eq_screen.page
    st = page.settings
    kept = (json.loads(json.dumps(page.S["auto"])), list(page.S["best_fit"]["filter_counts"]), page.auto)
    low = st.form.fields["best_fit.low_shelf"]
    hz, counts, ear = (st.form.fields[p] for p in ("scoring.band_hz.1", "best_fit.filter_counts", "scoring.ear_db"))
    try:
        st.auto_switched(True)
        page.refresh_auto()
        st.changed("best_fit.filter_counts", [1, 2, 3, 4, 5, 6])  # (a value of yours)
        page.auto = dict(page.auto or {}, notes=[
            {"path": "best_fit.filter_counts", "text": "Maximum 16 filters: made up for the test"},
            {"path": "scoring.band_hz.1", "text": "Fit up to 10 kHz (default): made up for the test"},
            {"path": "best_fit.low_shelf", "text": "Low shelf on: made up for the test"}])
        st.refresh()
        got = [(f.tag.text(), f.tag.toolTip()) for f in (hz, low, counts, ear)]
        st.auto_switched(False)
        off = [f.tag.isVisibleTo(st.fold) for f in (hz, low, counts)]
    finally:
        page.S["auto"], page.S["best_fit"]["filter_counts"] = kept[0], kept[1]
        page.auto = kept[2]
        page.changed()
    check("settings: the tooltip of a value's “default” says how the app set it; a value of yours says “Click to "
          "revert to default”, a default value with no note “Edit to make it custom”; no list About these settings, "
          "and no tag while the automatic settings are off",
          got == [("default", "Fit up to 10 kHz (default): made up for the test"),
                  ("default", "Low shelf on: made up for the test"), ("custom ↺", "Click to revert to default"),
                  ("default", "Edit to make it custom")]
          and off == [False, False, False] and not hasattr(st, "why_fold") and not hasattr(st, "why"), (got, off))


def test_long_names_and_empty_notes(eq_screen, check):
    page = eq_screen.page
    combo = page.measurement_combo
    i, size = combo.currentIndex(), page.size()
    was = combo.itemText(i)
    long = f"{LONG}  (12 files)"
    try:
        combo.setItemText(i, long)
        page.resize(WIDTHS[0], 900)
        qt.pump(200)
        shown = combo.shown_text()
    finally:
        combo.setItemText(i, was)
        page.resize(size)
    notes = {"graph": (page.graph_note.isVisibleTo(page), bool(page.graph_note.text())),
             "measurement": (page.measurement_note.isVisibleTo(page), bool(page.measurement_note.text()))}
    check("look: a name too long for its drop-down (Measurement's here) ends in “…”, never cut off part-way; a note "
          "shows when it has words and takes no room when it has none",
          shown.endswith("…") and long.startswith(shown[:-1].rstrip()) and len(shown) < len(long)
          and all(on == has for on, has in notes.values()) and notes["measurement"] == (True, True), (shown, notes))


def test_empty_target_and_measurement_say_it_in_their_boxes(eq_screen, check):
    # (the owner, 2026-11-29: the empty Target and Measurement boxes show a gray placeholder, and the gray lines under
    # them went. Qt widens a drop-down for its placeholder: at the smallest width the page then scrolled sideways)
    page = eq_screen.page
    kept, size = page.inputs, page.size()
    area = _scroll_area(page)
    boxes = (page.target_combo, page.measurement_combo)
    try:
        page.resize(WIDTHS[0], 900)
        qt.pump(200)
        before = [(b.width(), b.minimumSizeHint().width()) for b in boxes]
        page.show_inputs({**kept, "targets": [], "measurements": [], "active_target": None})
        qt.pump(200)
        got = ([(b.shows_placeholder(), b.shown_text()) for b in boxes],
               [(b.width(), b.minimumSizeHint().width()) for b in boxes],
               area.horizontalScrollBar().maximum(), page.measurement_note.isVisibleTo(page))
    finally:
        page.show_inputs(kept)
        page.resize(size)
        qt.pump(50)
    after = (page.measurement_note.isVisibleTo(page), page.measurement_note.text())
    check("look: empty, Target and Measurement show their gray placeholders whole at the smallest width, keep their "
          "width (their placeholder makes them no wider), the page has no sideways scroll, and no gray line is under them",
          got == ([(True, "No targets: click Find… or Add…"), (True, "No measurements: click Find… or Add…")], before,
                  0, False), (got, before))
    check("look: with a measurement again, the line under Measurement shows its files",
          after[0] and "selected" in after[1], after)
    from PySide6.QtWidgets import QComboBox
    from ui.eq_page_parts import NameCombo
    widths = []
    for words in ("", "No measurements: click Find… or Add… to add a measurement, words longer than its room"):
        c = NameCombo(page)  # (as the page's: a minimum contents length of 20)
        c.setMinimumContentsLength(20)
        c.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        c.setPlaceholderText(words)
        widths.append((c.sizeHint().width(), c.minimumSizeHint().width()))
        c.deleteLater()
    check("look: a placeholder longer than a list of names' room makes the list no wider (it ends in “…”)",
          widths[0] == widths[1], widths)


def test_long_choice_of_any_drop_down_ends_in_dots(eq_screen, check):
    # (2026-11-10, the user's picture: Your EQ app showed "HiBy Music (and HiBy devices)  ·  Android, iOS, D", cut
    # off: only the lists of names ended in "…")
    combo = eq_screen.page.app_combo
    was = combo.currentIndex()
    longest = max(range(combo.count()), key=lambda k: combo.fontMetrics().horizontalAdvance(combo.itemText(k)))
    short = min(range(1, combo.count()), key=lambda k: len(combo.itemText(k)))  # (after its one row on top)
    try:
        combo.setCurrentIndex(longest)
        long_shown = combo.shown_text()
        combo.setCurrentIndex(short)
        short_shown = combo.shown_text()
    finally:
        combo.setCurrentIndex(was)
    whole = combo.itemText(longest)
    check("look: a choice too long for its drop-down (Your EQ app's longest) ends in “…”, never cut off part-way; one "
          "that fits shows whole",
          long_shown.endswith("…") and whole.startswith(long_shown[:-1].rstrip()) and len(long_shown) < len(whole)
          and short_shown == combo.itemText(short), (long_shown, short_shown))


def test_your_eq_app_placeholder(eq_screen, check):
    # (the control audit, 2026-11-27, 2-3: "Select your EQ app" was the list's first row, a choice that did what "Not
    # in the list, or not sure" does; now the box's gray placeholder while no app is chosen. That row is "Other
    # parametric EQ, or not sure" since 2026-12-05, the first of the entries for an EQ that isn't listed)
    page = eq_screen.page
    combo, was = page.app_combo, page.S.get("eq_app") or ""
    rows = [combo.itemText(k) for k in range(combo.count())]
    try:
        page.S["eq_app"] = ""
        page.show_settings()
        none = (combo.currentIndex(), combo.shows_placeholder(), combo.shown_text())
        marks = [page.app_note.isHidden()]
        i = combo.findData("other")
        combo.setCurrentIndex(i)
        combo.activated.emit(i)
        other = (page.S["eq_app"], combo.shows_placeholder(), page.S["mode"])
        marks.append(page.app_note.isHidden())
        page.S["eq_app"] = ""  # (as new settings have it: nothing chosen)
        page.show_settings()
        back = (combo.currentIndex(), combo.shows_placeholder())
        marks.append(page.app_note.isHidden())
    finally:
        page.choose_app(was) if was else None
        page.S["eq_app"] = was
        page.show_settings()
    check("Your EQ app: with no app chosen the box shows the gray placeholder “Select your EQ app”, which is no row of "
          "the list (“Other parametric EQ, or not sure” is its first row); choosing that row works as before; with no "
          "app again the placeholder shows again",
          "Select your EQ app" not in rows and rows[0] == "Other parametric EQ, or not sure  ·  no limits"
          and none == (-1, True, "Select your EQ app") and other == ("other", False, "best_fit")
          and back == (-1, True), (rows[:2], none, other, back))
    # (2026-11-28, the debate with Gemini: the ⓘ's sentence for no app chosen removed, so the ⓘ hides until a row is
    # chosen)
    check("Your EQ app: the ⓘ after its label is hidden while no app is chosen, and shows for “Other parametric EQ, "
          "or not sure”", marks == [True, False, True], marks)


def test_a_changed_from_box_says_custom(eq_screen, check):
    # (the user, 2026-12-06: Fit range's "from" changed to 60 Hz and the range still said "default": only its "to"
    # is an automatic setting. The same for Filters from and Q from under Limits)
    page = eq_screen.page
    st = page.settings
    kept = (json.loads(json.dumps(page.S)), page.auto)
    rows = {"scoring.band_hz.0": (st.form, 60), "best_fit.freq_range.0": (st.adv_form, 40),
            "best_fit.q_min": (st.adv_form, 0.7)}
    seen = {}
    try:
        # (the tests' page has 2 CPU cores and every file type: not the defaults, so Revert to defaults usable)
        for p, v in st.plain_defaults().items():
            st.eq_settings.set_path(page.S, p, v)
        st.auto_switched(True)
        page.refresh_auto()
        st.make_auto(None)
        froms = sorted(st.plain_froms())
        for path, (form, value) in rows.items():
            f = form.fields[path]
            was = st.get(path)
            before = (f.tag.text(), f.tag.isHidden(), st.revert_btn.isEnabled())
            st.changed(path, value)
            after = (f.tag.text(), f.tag.isHidden(), f.tag.isEnabled(), f.tag.toolTip(), st.revert_btn.isEnabled())
            f.tag.click()
            back = (st.get(path) == was, f.tag.text(), f.tag.isHidden())
            st.changed(path, value)
            st.make_auto(None)  # (Revert to defaults)
            seen[path] = (before, after, back, st.get(path) == was, st.revert_btn.isEnabled())
    finally:
        page.S.clear()
        page.S.update(kept[0])
        page.auto = kept[1]
        page.changed(curves=True)
        st.refresh()
    good = (("default", True, False), ("custom ↺", False, True, "Click to revert to default", True),
            (True, "default", True), True, False)
    check("settings: the “from” box of Fit range, Filters from and Q from says “custom ↺” once it is not its default "
          "value (the range has one “default” while both are); ↺ and Revert to defaults give it its default value "
          "again", froms == sorted(rows) and all(v == good for v in seen.values()), (froms, seen))


def test_a_value_set_back_to_its_default_is_default_again(eq_screen, check):
    # (the user, 2026-12-06: Best result changed to Lowest error and back to Fewest filters for the same sound still
    # said "custom ↺"; the same for the other values that the automatic settings fill in)
    page = eq_screen.page
    st = page.settings
    kept = (json.loads(json.dumps(page.S)), page.auto)
    other = {"scoring.pick": "lowest", "scoring.ear_db": 0.5, "best_fit.low_shelf": None, "scoring.band_hz.1": 9000,
             "best_fit.filter_counts": [1, 2, 3]}
    seen = {}
    try:
        st.auto_switched(True)
        page.refresh_auto()
        st.make_auto(None)
        for path, value in other.items():
            form = next(f for f in st.forms() if path in f.fields)
            tag, was = form.fields[path].tag, st.get(path)
            st.changed(path, (not was) if value is None else value)
            changed = (tag.text(), path in page.S["auto"]["manual"])
            st.changed(path, was)
            seen[path] = (changed, tag.text(), path in page.S["auto"]["manual"], st.get(path) == was)
    finally:
        page.S.clear()
        page.S.update(kept[0])
        page.auto = kept[1]
        page.changed(curves=True)
        st.refresh()
    check("settings: a value that the automatic settings fill in says “custom ↺” when it is changed, and “default” "
          "again when it is set back to the default value (Best result, Same sound below, Low shelf, Fit range's "
          "“to”, Filter counts to try)",
          all(v == (("custom ↺", True), "default", False, True) for v in seen.values()), seen)


def test_no_automatic_settings_tick_box(eq_screen, check):
    st = eq_screen.page.settings
    from PySide6.QtWidgets import QCheckBox
    boxes = [c.text() for c in st.fold.findChildren(QCheckBox) if c.text() == "Automatic settings"]
    check("settings: no tick box Automatic settings, and no line of the custom values (the user, 2026-12-03)",
          boxes == [] and not hasattr(st, "auto_on") and not hasattr(st, "mine_text"), boxes)


def test_graph_card_title_lined_up_with_the_cards(eq_screen, check):
    # (2026-10-23, the restyle's recheck: the graph card, a card frame, kept Qt's own 9 px layout margin on top of its
    # padding, so its title started 5 px further in than the cards' titles under it: x 36 on the page against 32)
    from PySide6.QtCore import QPoint, QRect
    from ui import theme_sheet
    page = eq_screen.page
    card, title, box = page.graph_title.parentWidget(), page.graph_title, page.eq_box  # (EQ method: a group box)
    at = QRect(title.mapTo(card, QPoint(0, 0)), title.size())
    head = QRect(3, 3, box.width() // 2, 34)  # (EQ method's title, inside its round corners)
    graph, target = qt.words_start(qt.picture(card), at), qt.words_start(qt.picture(box), head)
    found = {"graph card's title": graph is not None and graph + at.left(),
             "EQ method's title": target is not None and target + head.left(), "inset": theme_sheet.CARD + 1,
             "cards' left edges": (card.mapTo(page, QPoint(0, 0)).x(), box.mapTo(page, QPoint(0, 0)).x())}
    check("look: the graph card's title starts where the cards' titles under it start (a card's inset inside its "
          "border), not 5 px further in",
          graph is not None and target is not None and abs(found["graph card's title"] - found["EQ method's title"]) <= 1
          and abs(found["graph card's title"] - found["inset"]) <= 2 and found["cards' left edges"][0] == found[
              "cards' left edges"][1], found)


def test_theme_changed_while_opening(eq_screen, check):
    # (Windows switched light or dark while the EQ part was still loading: the page's colours, drawn again, reached
    # for the graph before it was there, "no attribute 'plot'", and the theme stopped there: the other screens' own
    # colours, the symbols, weren't drawn again. Found and fixed with the restyle, 2026-10-23)
    from ui.eq_page import EqPage
    qapp = eq_screen.qapp
    opening = EqPage(eq_screen.sw, lambda *a, **k: None)  # (made, not started: still "Opening Make an EQ…")
    error = None
    try:
        qt.dark(qapp)
        qt.light(qapp)
    except Exception as e:  # (any: said by the check)
        error = repr(e)
    finally:
        qt.light(qapp)
        qt.close(opening)
    check("look: the theme changing while Make an EQ is still opening does nothing wrong (the other screens follow "
          "it too)", error is None, error)


def test_target_and_measurement_end_at_one_x(eq_screen, check):
    # (a code review, 2026-11-10: the Target's drop-down ended 105 px before the Measurement's, as the Target's row
    # has Adjust… after Add…; now the Measurement's row keeps that room, and their buttons line up too)
    from PySide6.QtCore import QPoint
    page = eq_screen.page
    size = page.size()
    found = {}
    try:
        for w in (900, 1100, 1300, 1600):
            page.resize(w, 900)
            qt.pump(100)
            right = lambda x: x.mapTo(page, QPoint(x.width(), 0)).x()
            found[w] = (right(page.target_combo), right(page.measurement_combo))
    finally:
        page.resize(size)
        qt.pump(50)
    check("look: the Target and Measurement drop-downs end at one x at every width (900 to 1600 px; the Target's "
          "ended 105 px before)", all(t == m for t, m in found.values()), found)


def test_settings_to_try_with_no_curves(eq_screen, check):
    # (a code review, 2026-11-10: with no measurement (no curves) Settings to try had no value: the line was filled
    # only after the curves' analysis. Now it says what a run with the settings as they are tries)
    page = eq_screen.page
    kept = (page.estimate.text(), page.estimate.toolTip())
    page.estimate.setText("")  # (as a page that has never had curves)
    page.curves_loaded({"error": "No measurement is selected."})
    qt.pump(100)
    found = {"text": page.estimate.text(), "tooltip": page.estimate.toolTip(), "note": page.graph_note.text()}
    page.load_curves()
    eq_screen.wait_for(lambda: page.curves is not None, 60)
    eq_screen.wait_for(lambda: page.estimate.text() == kept[0], 30)
    found["back"] = (page.estimate.text(), page.estimate.toolTip()) == kept
    check("make an EQ: with no curves (no measurement), Settings to try still says what a run tries and how long it "
          "takes (it had no value)", bool(found["text"]) and "EQ" in found["text"] and bool(found["tooltip"])
          and found["back"], found)


def test_empty_graph_has_its_axes_and_one_gray_line(eq_screen, check):
    # (Gemini's finding 10, 2026-11-27: with no target and no measurement the graph was pyqtgraph's bare 0 to 1 axis,
    # with no words)
    from ui.eq_page_graph import EMPTY_DB, EMPTY_GRAPH
    page = eq_screen.page
    found = {}
    try:
        for cause in ("No target selected", "No measurement selected", "Made up: the curves failed"):
            page.curves_loaded({"error": cause})
            qt.pump(200)
            (x0, x1), (y0, y1) = page.plot.getPlotItem().vb.viewRange()
            lab = page.graph_empty
            area = page.plot.mapFromScene(page.plot.getPlotItem().vb.sceneBoundingRect()).boundingRect()
            found[cause] = {"x": (round(10 ** x0), round(10 ** x1)), "y": (round(y0), round(y1)),
                            "words": lab.text() if lab.isVisibleTo(page.plot) else None,
                            "in the middle": abs(lab.geometry().center().x() - area.center().x()) <= 2
                            and abs(lab.geometry().center().y() - area.center().y()) <= 2,
                            "under the graph": page.graph_note.text()}
    finally:
        page.load_curves()
        eq_screen.wait_for(lambda: page.curves is not None, 60)
        qt.pump(100)
    found["with curves"] = page.graph_empty.isVisibleTo(page.plot)
    usual = {"x": (20, 20000), "y": tuple(EMPTY_DB)}
    check("make an EQ: with no target or no measurement the graph shows its usual axes (20 Hz to 20 kHz, a dB scale) "
          "and one gray line in their middle, its cause still under the graph; another failure has the axes, not the "
          "line; with curves the line goes",
          all({k: v for k, v in found[c].items() if k in usual} == usual for c in found if c != "with curves")
          and all(found[c]["words"] == EMPTY_GRAPH and found[c]["in the middle"] and found[c]["under the graph"] == c
                  for c in ("No target selected", "No measurement selected"))
          and found["Made up: the curves failed"]["words"] is None and found["with curves"] is False, found)


def test_history_line_says_once_or_n_times(eq_screen, check):
    # (the text survey, 2026-11-23: the line below Measurement counts the EQs as "once" or "n times")
    import time

    from ui.history_window import day_of
    page = eq_screen.page
    kept, on = page.history, page.S["history"].get("eqd_before")
    when = time.time() - 30 * 86400
    said = {}
    try:
        page.S["history"]["eqd_before"] = True
        for n in (1, 2, 5):
            page.history = [{"key": str(i), "device": page.curves["name"], "when": when - i} for i in range(n)]
            page.history_note()
            said[n] = page.eqd_before.text()
    finally:
        page.history, page.S["history"]["eqd_before"] = kept, on
        page.history_note()
    day = day_of(when)
    check("make an EQ: the line below Measurement says “Previously EQ'd once” for 1 EQ in History and “n times” for "
          "more, then the day of the last one",
          said == {1: f"Previously EQ'd once · Last: {day}", 2: f"Previously EQ'd 2 times · Last: {day}",
                   5: f"Previously EQ'd 5 times · Last: {day}"}, said)


def test_calculate_with_no_curves_says_the_cause(eq_screen, dialogs, check):
    # (the text survey, 2026-11-23: with files in the app whose curves failed, Calculate told to add a target and a
    # measurement. Now it names the line below the EQ graph, which has the cause)
    import paths
    page = eq_screen.page
    kept, groups = page.estimate.text(), page.groups
    found = {}
    try:
        page.curves_loaded({"error": "No measurement is selected."})
        n = len(dialogs.asked)
        page.run()
        found["files, a cause"] = dialogs.asked[n:]
        page.groups = {}
        n = len(dialogs.asked)
        page.run()
        found["no files"] = dialogs.asked[n:]
        page.groups = groups
        page.curves_loaded(None)  # (no curves and no cause from the EQ part)
        found["no cause"] = page.graph_note.text()
    finally:
        page.groups = groups
        page.load_curves()
        eq_screen.wait_for(lambda: page.curves is not None, 60)
        eq_screen.wait_for(lambda: page.estimate.text() == kept, 30)
    check("make an EQ: Calculate with no curves says to add a target and a measurement only when the app has none; "
          "with files whose curves failed, it names the line below the EQ graph; and that line names the log with "
          "its full path when the EQ part gave no cause",
          found == {"files, a cause": [("bubble", "Couldn't calculate curves for these files. See the line below the "
                                        "EQ graph.")],
                    "no files": [("bubble", "Add a target and at least one measurement first")],
                    "no cause": f"Couldn't calculate curves. Check {paths.LOG} for details."}
          and os.path.isabs(paths.LOG), found)


def test_a_failed_calculation_names_the_log(eq_screen, dialogs, monkeypatch, check):
    # (the text survey, 2026-11-23: a calculation that failed with no message of its own names the app's log)
    import paths
    page = eq_screen.page
    real = page.svc.call
    monkeypatch.setattr(page.svc, "call", lambda path, body=None: {"status": "error"} if path == "/api/job"
                        else real(path, body))
    n = len(dialogs.asked)
    try:
        page._poll_job()
    finally:
        monkeypatch.setattr(page.svc, "call", real)
    said = dialogs.asked[n:]
    check("make an EQ: a calculation that failed without a message says so in a box, with the full path of the log",
          said == [("warning", f"Couldn't generate an EQ. Check {paths.LOG} for details.")]
          and os.path.isabs(paths.LOG), said)


def test_start_from_with_no_profile(eq_screen, dialogs, check):
    # (the text survey, 2026-11-23: each note of Start from is whole, no sentence is added to it; with no profile,
    # the bubble at Start has the first 2 sentences of the note)
    page = eq_screen.page
    box = page.hand_source
    was = box.currentIndex()
    added = box.findData("profile:") < 0
    found = {}
    try:
        if added:  # (the test copy has a profile: the item for none, as the list has it with no profile)
            box.addItem("A device's profile (none)", "profile:")
        box.setCurrentIndex(box.findData("empty"))
        found["empty"] = page.hand_src_note.text()
        box.setCurrentIndex(box.findData("profile:"))
        found["none"] = page.hand_src_note.text()
        n = len(dialogs.asked)
        page.start_from_source()
        found["start"] = dialogs.asked[n:]
        # (2026-11-24: the words for a profile said "then use Use on device": the same word 2 times)
        box.addItem("Made up for the test", "profile:made up for the test")
        box.setCurrentIndex(box.findData("profile:made up for the test"))
        found["a profile"] = page.hand_src_note.text()
    finally:
        box.setCurrentIndex(was)
        if added:
            box.removeItem(box.findData("profile:"))
        if box.findData("profile:made up for the test") >= 0:
            box.removeItem(box.findData("profile:made up for the test"))
        page.manual_source_changed()
    none = "No device profiles yet. Add one in Devices first, then select it here."
    check("make the EQ: the ⓘ of Start from has the words of the selected item only, and with no profile the bubble "
          "at Start says the same words without the sentence about the filters",
          found == {"empty": "Double-click the graph or click Add filter to add bands",
                    "none": none, "start": [("bubble", none)],
                    "a profile": "Edit a device profile's filters, then click Use on device › Update to save back to "
                                 "it"}, found)


def test_your_eq_app_shows_one_line_of_limits(eq_screen, check):
    # (the text survey, 2026-11-23: the ⓘ of Your EQ app shows the app's one line of limits, with no steps to load
    # the EQ. For an app with "approx" the sentence about band shapes that are not published follows the line. The
    # line and the sentence have no period of their own: each gets one only when more words follow it)
    import html
    from types import SimpleNamespace
    from eq import eq_apps
    words = type(eq_screen.page).app_note_text
    shapes = "Band shapes for this app aren't published, so the actual EQ may differ slightly from the preview"

    def note(app, layout):
        page = SimpleNamespace(eq_app=lambda key: dict(app, layout="its own"),
                               S={"eq_app": "k", "best_fit": {"layout": layout}})
        return html.unescape(words(page, "k"))
    # (no words about a layout of your own since 2026-12-05: Your EQ app is the one control of the layout, and a
    # stale layout loads as the app's own, eq.settings.app_sets_layout)
    found = {"alone": note({"note": "10 fixed bands"}, "its own"),
             "shapes": note({"note": "10 fixed bands", "approx": True}, "its own"),
             "no steps": note({"note": "10 fixed bands", "approx": True, "how": "Set its sliders."}, "its own"),
             "another layout": note({"note": "10 fixed bands", "approx": True}, "yours"),
             "no app": words(eq_screen.page, ""),
             "not in the list": html.unescape(words(eq_screen.page, "other"))}
    check("make the EQ: the ⓘ of Your EQ app shows the one line of limits of the app and no steps to load the EQ; "
          "the sentence about band shapes that are not published follows it for an app with “approx” only; no words "
          "about another layout",
          found == {"alone": "10 fixed bands", "shapes": f"10 fixed bands. {shapes}",
                    "no steps": f"10 fixed bands. {shapes}", "another layout": f"10 fixed bands. {shapes}",
                    "no app": "",
                    "not in the list": "No limits · Equalizer APO file (most EQ apps read it)"}, found)
    # each app of the list, as the page shows it: its line, the sentence about band shapes for the apps whose maker
    # does not publish them, then the link to the source, and nothing else
    page = eq_screen.page
    shown = {a["key"]: words(page, a["key"]) for a in page.meta["eq_apps"]
             if a["key"] != (page.S.get("eq_app") or "") and not a.get("generic")}
    wrong = {k: t for k, t in shown.items()
             if t != html.escape(eq_apps.APPS[k]["note"] + (f". {shapes}" if eq_apps.APPS[k].get("approx") else ""))
             + f' <a href="{html.escape(eq_apps.APPS[k]["source"])}">Source</a>'}
    line = {k: html.unescape(shown[k].split(" <a ")[0]) for k in ("fxsound", "poweramp", "apo", "rockbox")}
    with_shapes = sorted(k for k, t in shown.items() if html.escape(shapes) in t)
    check("make the EQ: the ⓘ of Your EQ app, each app of the list: its one line of limits and the link Source; the "
          "sentence about band shapes only for the 6 apps whose maker does not publish them",
          len(shown) >= len(eq_apps.APPS) - 1 and not wrong
          and set(with_shapes) | {page.S.get("eq_app")} >= {"apple_music", "boom3d", "foobar2000", "fxsound",
                                                             "soundcore", "spotify"}
          and len(with_shapes) <= 6
          # (2026-11-24: FxSound has only these five band counts, and the app now tries them: eq_apps.py)
          and line == {"fxsound": "5, 10, 15, 20, or 31 fixed bands · ±12 dB (1 dB steps) · shared Q. " + shapes,
                       "poweramp": "5–32 bands · ±15 dB · Q 0.1–12", "apo": "No limits",
                       "rockbox": "Up to 8 peaking + low/high shelf · 20 Hz–22.04 kHz · ±24 dB · Q 0.1–6.4"},
          (wrong, line))


def test_other_measurements_has_no_tooltip(eq_screen, check):
    # (the text survey, 2026-11-23: the tooltip of this button went; the name of the button tells its function)
    from PySide6.QtWidgets import QPushButton
    page = eq_screen.page
    tips = [b.toolTip() for b in page.findChildren(QPushButton) if b.text() == "Other measurements of this model…"]
    check("make an EQ: “Other measurements of this model…” has no tooltip of its own", tips == [""], tips)


def test_add_names_a_file_with_too_few_points_once(eq_screen, dialogs, tmp_path, check):
    # (2026-11-24: "Couldn't add My curve.txt: My curve.txt: only 3 …": the name of the file was there twice)
    from eq import inputs
    page = eq_screen.page
    short = "\n".join(f"{hz} 0.0" for hz in (100, 1000, 10000))
    enough = "\n".join(f"{20 * 1.2 ** i:.2f} 0.0" for i in range(36))
    files = {"My curve.txt": short, "Pair L.txt": enough, "Pair R.txt": short}
    for name, text in files.items():
        (tmp_path / name).write_text(text, encoding="utf-8")
    before = sorted(os.listdir(inputs.folder("measurement")))

    def add(kind, *names):
        dialogs.reset()
        dialogs.answer("getOpenFileNames", ([str(tmp_path / n) for n in names], ""))
        page.add_files(kind)
        return [text for k, text in dialogs.asked if k == "warning"]
    one = add("target", "My curve.txt")
    check("make an EQ: Add of one file with too few points names the file one time",
          one == ["Couldn't add My curve.txt: only 3 frequency/dB points found (at least 32 required)"], one)
    two = add("measurement", "Pair L.txt", "Pair R.txt")
    after = sorted(os.listdir(inputs.folder("measurement")))
    # (the files of a measurement are added as one set, or none of them: the message names the set, then the file
    # with the problem)
    check("make an EQ: Add of two measurement files, one with too few points: the message names the two files that "
          "were not added, then the file with the problem",
          two == ["Couldn't add Pair L.txt, Pair R.txt: Pair R.txt: only 3 frequency/dB points found (at least 32 "
                  "required)"] and after == before, (two, sorted(set(after) ^ set(before))))
