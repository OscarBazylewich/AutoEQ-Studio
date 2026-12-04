"""Make an EQ's "Reset all settings…" (ui\\eq_settings.py's button below More settings' tabs, ui\\eq_page_history.py's
use_initial_settings): every setting back to its default, your files as they are, with Undo. It was the last row of the
top bar's Presets menu, which went in 1.7.16. The box that asks first is answered Yes by the tests' dialogs
(helpers.dialogs)."""
import json


def test_reset_all_settings(eq_screen, monkeypatch, check):
    from ui import eq_page_history, help_texts
    page = eq_screen.page
    st = page.settings
    was_all = json.loads(json.dumps(page.S))
    was_files = json.dumps(page.S["files"])
    btn, form = st.reset_btn, st.adv_form
    st.adv.btn.click()  # (More settings open)
    eq_screen.wait_for(lambda: btn.isVisible(), 5)
    below = btn.mapTo(st.adv, btn.rect().topLeft()).y() >= form.mapTo(st.adv, form.rect().bottomLeft()).y()
    placed = (btn.text(), btn.isVisible(), below, btn.window() is page.window(), btn.property("help_key"))
    page.S["best_fit"]["q_min"] = 0.7
    page.S["eq_app"] = "peace" if page.S["eq_app"] != "peace" else "other"
    page.changed()
    titles = []
    real_question = eq_page_history.QMessageBox.question

    def question(parent, title, *a, **k):  # (the title of the box that asks, then the tests' own answer)
        titles.append(title)
        return real_question(parent, title, *a, **k)
    with monkeypatch.context() as m:
        m.setattr(eq_page_history.QMessageBox, "question", staticmethod(question))
        btn.click()
    reset = (page.S["best_fit"]["q_min"] != 0.7, page.S["eq_app"] == "", json.dumps(page.S["files"]) == was_files)
    eq_screen.undo()  # (the message line's Undo)
    undone = page.S["best_fit"]["q_min"] == 0.7 and page.S["eq_app"] != ""
    st.adv.btn.click()
    try:
        check("reset: “Reset all settings…” is a button of More settings, below its tabs, with its entry in Help",
              placed == ("Reset all settings…", True, True, True, "#reset-settings")
              and "#reset-settings" in help_texts.HELP, placed)
        # (the owner, 2026-11-25: the command was "Use the initial settings…", and its box had that title)
        check("reset: a click asks first in a box with the title “Reset all settings”, then every setting has its "
              "default and your files are as they were; Undo puts the settings before back",
              titles == ["Reset all settings"] and reset == (True, True, True) and undone, (titles, reset, undone))
    finally:
        page.S = was_all  # (the settings as they were)
        page.changed(curves=True)
        eq_screen.wait_for(lambda: page.curves is not None, 30)
