"""Save filters on Make an EQ (ui\\eq_page.py, eq\\exports.py): Save writes the file under the File name; Save with
no file ticked says so and keeps nothing in History. Moved from eq_checks.py's ui_checks and review_checks: one page
for the file (the eq_screen fixture) with a quick run of its own (the result the old checks saved)."""
import os

import pytest

from helpers import eqpage


@pytest.fixture(scope="module")
def chain(eq_screen):
    """A result on the card (eq_checks.py lines 1528-1532)."""
    page = eq_screen.page
    page.choose_app("apo")  # (line 1491: your EQ app Equalizer APO, so Save writes only its file)
    eqpage.quick_run(eq_screen)  # (raises when the run makes no result)
    return {}


def test_save_writes_the_file(eq_screen, chain, check):
    page, said = eq_screen.page, eq_screen.said
    top = os.environ["AUTOEQSTUDIO_ROOT"]  # (the app's "your files" folder: the old checks' copy, here the session's)
    page.name_edit.setText("UI check")  # (lines 1573-1574)
    page.save_filters()
    # was eq_checks.py:1575
    check("ui: Save filters writes the file under the File name", os.path.isfile(os.path.join(top, "Saved EQs", "UI check - filters.txt"))
          and any("Saved" in s for s in said), said[-1:])


def test_save_with_no_file_ticked(eq_screen, chain, check, dialogs):
    page = eq_screen.page
    exp = dict(page.S["export"])
    n_hist = len(page.history)
    page.S["export"].update({k: False for k in exp if isinstance(exp[k], bool)})
    dialogs.asked.clear()  # (the message boxes said so far: the old BOXES)
    try:
        page.save_filters()
        nothing = (any("No file type selected." in text for _kind, text in dialogs.asked), len(page.history) == n_hist)
    finally:
        page.S["export"].update(exp)
    # was eq_checks.py:1681
    check("review: Save with no file ticked says so (no “Saved”, nothing in History)", nothing == (True, True), nothing)


def test_an_app_without_a_file_saves_the_filter_list(eq_screen, chain, check):
    # (the user, 2026-12-04: 19 of the 33 EQ apps have no file to import. Save filters wrote only the HTML report
    # for them; with the report gone it would have written nothing)
    from eq import eq_apps, exports
    page = eq_screen.page
    top = os.environ["AUTOEQSTUDIO_ROOT"]
    none = [k for k, a in eq_apps.APPS.items() if not a["file"]]
    try:
        page.choose_app("qudelix_5k")
        ticked = [f for f in exports.FORMATS if page.S["export"].get(f)]
        line = page.formats_line.text()
        page.name_edit.setText("No file check")
        page.save_filters()
        there = os.path.isfile(os.path.join(top, "Saved EQs", "No file check - filters.txt"))
    finally:
        page.choose_app("apo")
    check("ui: for an EQ app without a file of its own (Qudelix 5K), Save filters writes the list of filters as "
          "Equalizer APO text, and the line under File name says so",
          "qudelix_5k" in none and ticked == ["apo"] and line == "Will save: Equalizer APO / squig.link (.txt)" and there,
          (len(none), ticked, line, there))


def test_saved_line_keeps_sentences_apart(check):
    # (the text survey, 2026-11-24: some notes of the files have no period at their end. Joined with a space only,
    # such a note ran into the next sentence)
    from ui.eq_page_result import saved_line
    skipped = "Skipped convolution file: couldn't generate one from these filters"
    note = "Note: this EQ has 25 filters (some apps limit imports to 20)."
    start = "Saved A - filters.txt to Saved EQs."
    got = {"none": saved_line(["A - filters.txt"]), "last": saved_line(["A - filters.txt"], [note, skipped]),
           "first": saved_line(["A - filters.txt"], [skipped, note])}
    check("ui: the message line after Save filters gives a note with no period one when a sentence follows it (never "
          "two periods), and leaves the last note as it is",
          got == {"none": start, "last": f"{start} {note} {skipped}", "first": f"{start} {skipped}. {note}"}, got)
