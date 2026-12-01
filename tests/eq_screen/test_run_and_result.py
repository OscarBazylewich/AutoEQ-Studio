"""Make an EQ's result (ui\\eq_page.py): the Run button's result (its numbers, its filters, the best for each filter
count), Retry from these filters, the result's automatic file name, Runs this session, Max Q and the Sliders view, a
website method's line with Use in single run, and the line on how a result sounds. Moved from eq_checks.py's
ui_checks, review_checks, review_low_checks and pick_note_checks.

One page for the file (the eq_screen fixture) and one chain of results, in the old order: the Run button's result,
then the Retry's (two runs this session), then the first one chosen again. The old checks also had a History EQ and
Run several's runs in Runs this session by then; the checks here need only what they name (two runs or more, a
result on the card)."""
import pytest
from PySide6.QtWidgets import QLineEdit

from helpers import eqpage
from ui.eq_page import file_base_name


@pytest.fixture(scope="module")
def chain(eq_screen):
    """What each check leaves for the next one in this file (as eq_checks.py ran them one after another): the run
    shown and its result."""
    # (your EQ app Equalizer APO, as the old checks had chosen it before their run, eq_checks.py line 1491)
    eq_screen.page.choose_app("apo")
    return {}


def test_run_button_makes_a_result(eq_screen, chain, check):
    page = eq_screen.page
    try:  # (lines 1528-1531: automatic settings off, Best fit with 3 and 5 filters, the Run button clicked)
        eqpage.quick_run(eq_screen)
    except RuntimeError as e:  # (no result: said by the check below)
        print(e)
    done = page.run_result is not None
    run, r = page.current()
    chain.update(run=run, r=r)
    # was eq_checks.py:1533
    check("ui: the Run button makes a result: its numbers, its filters, the best for each count",
          done and r and page.editor.table.rowCount() == len(r["filters"]) and page.count_combo.count() >= 1
          and page.result_box.isVisible() and "dB" in page.chips["error"].text(), page.progress_text.text())


def test_retry_from_these_filters(eq_screen, chain, check):
    page, run = eq_screen.page, chain["run"]
    page.set_view("table")  # (lines 1562-1563: the Table view and the run's own filters, as the old checks left them)
    page.undo_all()
    page.run(retry={"filters": page.enabled_filters(), "add": False})
    retried = eq_screen.wait_for(lambda: page.run_btn.isEnabled() and page.run_result is not run, 180)
    # was eq_checks.py:1566
    check("ui: Retry from these filters: Best fit again from them (fine-tune)",
          retried and page.current()[1] is not None and page.run_result["mode"] == "best_fit", page.progress_text.text())
    chain["run"], chain["r"] = page.current()


def test_file_name_is_autoeq_locals(eq_screen, chain, check):
    page = eq_screen.page
    run, r = chain["run"], chain["r"]  # (the Retry's result, line 1568)
    # was eq_checks.py:1569
    check("ui: the result's file name is AutoEQ Local's (<IEM> to <target> - <method> <n>f)",
          page.name_edit.text() == file_base_name(run["device"], run["target_name"], "", run["mode"], r["n_filters"])
          and file_base_name("A", "B", "Poweramp / Poweramp Equalizer", "best_fit", 5) == "A to B - Poweramp, Poweramp Equalizer 5f",
          page.name_edit.text())


def test_runs_this_session_chosen_again(eq_screen, chain, check):
    page = eq_screen.page
    # (the Run button's run and the Retry's are this session's runs; the Retry's is shown)
    runs = list(page.session_runs)
    other = runs[0] if runs and runs[0] is not page.run_result else None
    if other:
        page.choose_run(id(other))
    # was eq_checks.py:1688
    check("review: the runs of this session are kept and one can be chosen again (Runs this session)",
          len(runs) >= 2 and page.runs_row.isVisibleTo(page) and other is not None and page.run_result is other,
          (len(runs), page.runs_combo.count()))


def test_runs_this_session_newest_first(eq_screen, chain, check):
    # (Gemini's UI review, 2026-11-27: "EQs that you made" was sorted A to Z, so "#1" came first and an EQ opened from
    # History went under every run. UI-RULES 22: the list keeps its order, as made, the newest first)
    page = eq_screen.page
    kept = list(page.session_runs)
    run = page.run_result

    def fake(**more):
        return dict({"mode": "best_fit", "results": [], "device": "X", "target_name": "Y"}, **more)
    try:
        page.session_runs = [fake(n=1), fake(n=2), fake(history=True, when="2026-11-01 10:00"), fake(n=3)]
        page.render_runs()
        rows = [page.runs_combo.itemText(i).split("  ·  ")[0] for i in range(page.runs_combo.count())]
    finally:
        page.session_runs = kept
        page.run_result = run
        page.render_runs()
    check("review: EQs that you made lists the runs newest first, as made (never A to Z: an EQ from History opened "
          "last is on top)", rows == ["#3", "From History (2026-11-01 10:00)", "#2", "#1"], rows)


def test_max_q_and_the_sliders_view(eq_screen, chain, check):
    page = eq_screen.page
    page.show_result(page.run_result["pick"])  # (line 1827: the run's picked result shown again)
    page.set_view("sliders")
    boxes = page.editor.sliders_scroll.widget().findChildren(QLineEdit)
    page.set_view("table")
    # was eq_checks.py:1831
    check("review: the result shows Max Q; the Sliders view edits each filter's frequency and Q",
          page.chips["maxq"].text().startswith("Maximum Q") and len(boxes) >= 2 * len(page.EDIT), (page.chips["maxq"].text(), len(boxes)))


def test_website_method_line_and_use_in_single_run(eq_screen, chain, check):
    page = eq_screen.page
    mode = page.S["mode"]  # (the method before, as line 1834 kept it)
    # (lines 1843-1858: a made-up Website sweep run with one result put on the card, Use in single run, then
    # everything put back by hand, as the old check did)
    run_before = page.run_result
    fake = {"mode": "site_sweep", "pick": 1, "best": 1, "n": 99, "device": "X", "target_name": "Y",
            "results": [{"id": 1, "filters": [{"type": "PK", "freq": 1000, "gain": -3, "q": 1}], "n_filters": 1,
                         "rms": 1.0, "rows": 5, "freq_low": 20, "freq_high": 10000, "gain_min": -12, "gain_max": 6,
                         "q_min": 0.5, "q_max": 3, "preamp": -1.5, "max_boost": 0}]}
    page.run_result = fake
    page.show_result(1)
    shown = (page.site_row.isVisibleTo(page), "Filter rows <b>5</b>" in page.site_text.text(), page.site_use.isVisibleTo(page))
    line, sub = page.site_text.text(), page.res_sub.text()
    page.EDIT[0]["gain"] = -4  # (an edit of the filters: the title says "edited", and the website line stays as it was)
    page.live_update()
    edited = (page.res_title.text(), page.site_text.text())
    page.use_these_settings()
    said = (eq_screen.said or [""])[-1]
    copied = (page.S["mode"], page.S["site_single"]["rows"], "site_single.rows" in page.S["auto"]["manual"])
    page.S["mode"] = mode
    page.S["auto"]["manual"] = [m for m in page.S["auto"]["manual"] if not m.startswith("site_single.")]
    page.session_runs = [r for r in page.session_runs if r is not fake]
    page.run_result = run_before
    page.show_result(run_before["pick"])
    page.changed()
    # was eq_checks.py:1859
    check("review: a website method's result says what to type into squiglink's panel; Use in single run copies it",
          shown == (True, True, True) and copied == ("site_single", 5, True), (shown, copied))
    check("result: a website method's lines have the units and the names of the website's boxes, and the message "
          "after Use these settings tells the new method",
          sub == "#99 · 5 rows · 20–10000 Hz · -12 to 6 dB · Q 0.5–3 · X → Y"
          and line == ("Enter in squig.link AutoEQ: Filter rows <b>5</b> · Frequency Range <b>20</b> to <b>10000</b> · "
                       "Gain Range <b>-12</b> to <b>6</b> · Q Range <b>0.5</b> to <b>3</b> → Pre-amp <b>-1.5 dB</b>")
          and said == "Switched to Website AutoEQ (one set)", (sub, line, said))
    check("result: after an edit of the filters, the website line has no added words (the title says “edited”)",
          edited == ("Website best settings  ·  recommended  ·  edited", line), edited)


def test_tooltips_of_the_filter_tools(eq_screen, check):
    from PySide6.QtWidgets import QPushButton

    from ui.help_texts import HELP
    page = eq_screen.page
    tips = {b.text(): b.toolTip() for b in page.result_box.findChildren(QPushButton)
            if b.text() in ("Add filter", "Sort", "Undo all")}
    check("result: Add filter and Undo all have no tooltip (their names tell what they do); Sort has one",
          tips == {"Add filter": "", "Sort": "Sort filters by frequency", "Undo all": ""}, tips)
    line = HELP["#live-graph"][0]
    check("result: the tooltip of Show the graph while you edit is the line of its Help entry",
          bool(line) and page.live_check.toolTip() == line, (page.live_check.toolTip(), line))


def test_pick_note(eq_screen, check):
    page = eq_screen.page
    # (lines 2288-2295: made-up runs and results; pick_note works on them alone)
    r = {"id": 1, "ear": 0.18, "ear_at": 2500.0}
    best = {"id": 2, "ear": 0.47, "ear_at": 6200.0}
    same = page.pick_note({"pick": 1, "pick_case": "target", "ear_db": 0.25, "results": [r]}, r)
    far = {"id": 1, "ear": 0.52, "ear_at": 2500.0}  # (out of reach: the closest is the lowest ear error, 0.47 dB)
    out = page.pick_note({"pick": 1, "best": 1, "pick_case": "best", "ear_db": 0.25, "results": [far, best]}, far)
    other = page.pick_note({"pick": 1, "pick_case": "target", "ear_db": 0.25, "results": [r, best]}, best)
    none = page.pick_note({"pick": 1, "results": [r]}, r)
    alone = page.pick_note({"pick": 1, "pick_case": "best", "ear_db": 0.25, "results": [far]}, far)
    # was eq_checks.py:2296
    check("result: says it sounds the same as the target, or how far off the closest is and where (none for an old run); "
          "the closest one itself isn't said to have fewer filters (review 2)",
          same == "Audibly matches target: within 0.18 dB (limit: 0.25 dB), using the fewest filters needed"
          and out == "Couldn't match target: closest is 0.47 dB off near 6.2 kHz (fewer filters)"
          and other == "Within 0.47 dB of target · Peak deviation near 6.2 kHz" and none == ""
          and alone == "Couldn't match target: closest is 0.52 dB off near 2.5 kHz", (same, out, other, none, alone))
    # (a result that is not the app's pick, within the limit: no place of the largest difference)
    near = page.pick_note({"pick": 1, "pick_case": "target", "ear_db": 0.25, "results": [best, r]},
                          {"id": 3, "ear": 0.2, "ear_at": 900.0})
    check("result: a result within the limit that the app did not select shows only how near it is",
          near == "Within 0.20 dB of target", near)


def test_number_of_filters_keeps_one_width(eq_screen, chain, check):
    # (a code review, 2026-11-10: Number of filters was as wide as its lines, so its width changed from one result to
    # the next and moved All results… and Compare…; its line for 1 filter said "1 filters")
    from PySide6.QtWidgets import QComboBox
    from ui.eq_page_cards import COUNT_LONGEST
    from ui.eq_page_parts import combo_width
    page = eq_screen.page
    combo = page.count_combo
    sel = page.sel
    widths, xs = set(), set()
    for i in range(combo.count()):
        page.show_result(combo.itemData(i))
        widths.add(combo.width())
        xs.add(page.all_btn.x())
    combo.addItem("99 filters  ·  99.99 dB  ✓ recommended", "check")  # (a longer line than any of this run)
    longer = combo.width()
    combo.removeItem(combo.count() - 1)
    page.show_result(sel)
    lines = [combo.itemText(i) for i in range(combo.count())]
    found = {"widths": widths, "with a longer line": longer, "buttons' x": xs,
             "policy": combo.sizeAdjustPolicy() == QComboBox.AdjustToContents, "lines": lines,
             "room": combo_width(combo, COUNT_LONGEST)}
    one = "1 filter  ·" in page.count_combo.itemText(0) if any(t.startswith("1 ") for t in lines) else True
    check("result: Number of filters keeps one width, its longest line whole (All results… does not move); 1 filter "
          "without “s”", len(widths) == 1 and longer in widths and len(xs) == 1 and not found["policy"]
          and min(widths) >= min(found["room"], 360) and one and not any(t.startswith("1 filters") for t in lines),
          found)


def test_one_word_for_the_apps_pick(eq_screen, chain, check, dialogs):
    # (the owner, 2026-11-24: the result card's title said "recommended" for the app's pick, and Number of filters,
    # All results…, Compare… and the report said "selected for you": one word for it everywhere)
    from PySide6.QtCore import Qt
    from ui.all_results import AllResults
    from ui.compare_results import options
    page = eq_screen.page
    first = page.sel
    run, _r = page.current()
    page.show_result(run["pick"])
    run, r = page.current()
    found = {"the title": page.res_title.text(),
             "Number of filters": page.count_combo.itemText(page.count_combo.findData(run["pick"]))}
    ar = AllResults(page)
    cells = [ar.table.item(i, 0) for i in range(ar.table.rowCount())]
    found["All results"] = next((c.text() for c in cells if c.data(Qt.UserRole) == run["pick"]), "")
    ar.close()
    # (Compare… lists the pick of another run of this session: the result shown has the line "Shown: …")
    extra = dict(run, n=99, pick="pick-99", best="pick-99", device=(page.curves or {}).get("name"),
                 results=[dict(r, id="pick-99")])
    page.session_runs.append(extra)
    found["Compare"] = next((o["label"] for o in options(page) if o["rid"] == "pick-99"), "")
    page.session_runs.remove(extra)
    path = page.report(open_it=False)
    with open(path, encoding="utf-8") as f:
        html = f.read()
    found["the report"] = '<span class="pill">recommended</span>' in html and "selected for you" not in html
    page.show_result(first)
    check("result: the app's pick has one word, “recommended”, in the title, Number of filters, All results…, "
          "Compare… and the report",
          "·  recommended" in found["the title"] and found["the report"] is True
          and all(found[k].endswith("  ✓ recommended") for k in ("Number of filters", "All results", "Compare")), found)


def test_file_name_shows_its_start(eq_screen, chain, check):
    # (a code review, 2026-11-10: a long file name showed its end, and its start was out of sight)
    page = eq_screen.page
    page.name_edit.setProperty("auto", True)
    page.show_result(page.sel)
    found = (page.name_edit.cursorPosition(), len(page.name_edit.text()), page.name_edit.text()[:30])
    check("result: File name shows the start of its name (the box showed the end of a long one)",
          found[0] == 0 and found[1] > 0, found)
