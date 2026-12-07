"""Make an EQ's "Revert to defaults" (ui\\eq_settings.py's button in the Settings row, revert_all): every setting of
the row back to its default, with or without a "default" tag, with Undo. Your EQ app, the target's adjustments and
your files stay. It is the row's one button since 2026-12-06 (the user): "Reset all settings…", below More settings'
tabs, went with that row; it asked first and also emptied Your EQ app and the adjustments."""
import json


def test_revert_to_defaults(eq_screen, monkeypatch, check):
    from PySide6.QtWidgets import QMessageBox, QPushButton
    from ui import help_texts
    page = eq_screen.page
    st = page.settings
    was_all = json.loads(json.dumps(page.S))
    asked = []
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: asked.append(a[1])))
    was_open = st.fold.btn.isChecked()
    try:
        page.choose_app("apo")
        st.auto_switched(True)
        st.make_auto(None)
        page.S["target_adjust"]["bass_gain"] = 3.0
        page.S["performance"]["cores"] = 0  # (the tests' page has 2)
        page.changed(curves=True)
        st.refresh()
        st.fold.btn.setChecked(True)
        eq_screen.wait_for(lambda: st.revert_btn.isVisible(), 5)
        buttons = [b.text() for b in st.fold.findChildren(QPushButton) if "settings" in b.text().lower()
                   or "defaults" in b.text().lower()]
        gray = st.revert_btn.isEnabled()
        st.changed("site.sample_rate", 44100)  # (no tag)
        plain_only = st.revert_btn.isEnabled()
        st.changed("performance.cores", 3)  # (no tag)
        st.changed("export.rockbox", True)  # (no tag)
        st.changed("best_fit.filter_counts", [4, 5, 6])  # ("custom ↺")
        st.changed("scoring.band_hz.0", 60)  # (a "from" box)
        files = json.dumps(page.S["files"])
        keeps = (page.S["eq_app"], page.S["target_adjust"]["bass_gain"])
        st.revert_btn.click()
        S = page.S
        back = {"sample rate": S["site"]["sample_rate"], "cores": S["performance"]["cores"],
                "rockbox": S["export"]["rockbox"], "apo": S["export"]["apo"],
                "counts yours": "best_fit.filter_counts" in S["auto"]["manual"], "from": S["scoring"]["band_hz"][0]}
        kept = (S["eq_app"], S["target_adjust"]["bass_gain"]) == keeps and json.dumps(S["files"]) == files
        after = (st.revert_btn.isEnabled(), eq_screen.said[-1])
        eq_screen.undo()  # (the message line's Undo)
        S = page.S
        undone = (S["site"]["sample_rate"], S["performance"]["cores"], S["export"]["rockbox"],
                  S["best_fit"]["filter_counts"], S["scoring"]["band_hz"][0], st.revert_btn.isEnabled())
    finally:
        st.fold.btn.setChecked(was_open)
        page.put_settings(was_all)  # (the settings as they were)
        eq_screen.wait_for(lambda: page.curves is not None, 30)
    check("revert: Settings has one button for defaults, Revert to defaults (no “Reset all settings…”, no entry of "
          "it in Help); gray with nothing changed, usable after a setting with no tag changes",
          buttons == ["Revert to defaults"] and "#reset-settings" not in help_texts.HELP
          and (gray, plain_only) == (False, True), (buttons, gray, plain_only))
    check("revert: a click asks nothing and sets every setting of the row back: Sample rate, CPU cores and the file "
          "types (no tag), a custom value and a changed “from” box; then the button is gray and the line says it",
          asked == [] and back == {"sample rate": 48000, "cores": 0, "rockbox": False, "apo": True,
                                   "counts yours": False, "from": 20}
          and after == (False, "Settings reverted to defaults"), (asked, back, after))
    check("revert: Your EQ app, the target's adjustments and your files stay; Undo puts every value back",
          kept and undone == (44100, 3, True, [4, 5, 6], 60, True), (kept, keeps, undone))


def test_revert_without_automatic_values_and_on_manual(eq_screen, check):
    # (the review of 2026-12-06: with no automatic values (no files selected, or the automatic settings off) a
    # custom value stayed and only lost its tag; on Manual a changed Sample rate, whose row does not show there,
    # made the button usable and was set back unseen)
    page = eq_screen.page
    st = page.settings
    was_all = json.loads(json.dumps(page.S))
    was_way = page.way
    try:
        page.choose_app("apo")
        st.auto_switched(True)
        st.make_auto(None)
        for p, v in st.plain_defaults().items():
            st.eq_settings.set_path(page.S, p, v)
        st.auto_switched(False)
        st.changed("scoring.ear_db", 0.5)
        usable = st.revert_btn.isEnabled()
        st.revert_btn.click()
        off = (page.S["scoring"]["ear_db"], st.revert_btn.isEnabled())
        st.auto_switched(True)
        page.set_way("hand", remember=False)
        st.changed("site.sample_rate", 44100)
        hand = (st.revert_btn.isEnabled(), page.S["site"]["sample_rate"])
        page.set_way("auto", remember=False)
        st.refresh()
        auto = st.revert_btn.isEnabled()
    finally:
        page.set_way(was_way, remember=False)
        page.put_settings(was_all)
        eq_screen.wait_for(lambda: page.curves is not None, 30)
    check("revert: with the automatic settings off, a changed value makes the button usable, and a click gives the "
          "setting its own default", usable and off == (0.25, False), (usable, off))
    check("revert: on Manual a changed Sample rate, whose row does not show there, does not make the button usable; "
          "on Automatic it does", hand == (False, 44100) and auto, (hand, auto))
