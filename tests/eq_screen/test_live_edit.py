"""An EQ that a device has on follows its edits (ui\\eq_page_handles.py's sync_applied, 1.7.16): each change of the
filters is written into the profile's file, so Equalizer APO plays it with no time limit, and Undo changes puts the
file (byte for byte) and the filters back. The EQ is in a profile after Use on device, or as an EQ by hand begun from
the profile. A profile that no device has on, and the Guide's demo, write nothing. One page for the file (the
eq_screen fixture: a stand-in APO folder and one stand-in device)."""
import os

from helpers import eqpage

EQ = "Preamp: -3 dB\nFilter 1: ON PK Fc 1000 Hz Gain 3 dB Q 1\n"


def _profile(s, tmp_path, name, on=True):
    path = os.path.join(str(tmp_path), name + ".txt")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(EQ)
    pid = s.sw.import_profile(path, name)
    if on:
        s.sw.add_to_device(eqpage.DEVICE, pid, switch_on=True)
    return pid


def _raw(s, pid):
    with open(os.path.join(s.sw.apo.profiles, s.sw.profiles()[pid]["file"]), "rb") as fh:
        return fh.read()


def _gain(s, gain):
    """One edit, as a box of the filters makes it."""
    s.page.EDIT[0]["gain"] = gain
    s.page.live_update()


def _quiet(s, ms=500):
    """Longer than the wait before a change is written: what was due is written."""
    s.qapp.processEvents()
    from PySide6.QtTest import QTest
    QTest.qWait(ms)


def test_a_profile_that_a_device_has_on_follows_the_edits(eq_screen, tmp_path, check):
    from ui import help_texts
    page, sw = eq_screen.page, eq_screen.sw
    pid = _profile(eq_screen, tmp_path, "Live")
    was = _raw(eq_screen, pid)
    page.manual_from_profile(pid)
    btn = page.live_undo_btn
    _quiet(eq_screen)
    opened = (_raw(eq_screen, pid) == was, btn.isVisible())
    _gain(eq_screen, 4.5)
    eq_screen.wait_for(lambda: b"Gain 4.5 dB" in _raw(eq_screen, pid), 5)
    first = (b"Gain 4.5 dB" in _raw(eq_screen, pid), btn.isVisible(), btn.text(), btn.property("help_key"),
             sw.record(eqpage.DEVICE)["active"] == pid, sw.profiles()[pid]["name"])
    words = [t for t in eq_screen.said if t.startswith("“Live” updates live as you edit.")]
    _gain(eq_screen, -2.0)
    eq_screen.wait_for(lambda: b"Gain -2.0 dB" in _raw(eq_screen, pid), 5)
    second = (b"Gain -2.0 dB" in _raw(eq_screen, pid),
              len([t for t in eq_screen.said if "updates live as you edit" in t]))
    btn.click()
    _quiet(eq_screen)
    undone = (_raw(eq_screen, pid) == was, page.EDIT[0]["gain"], btn.isVisible(), eq_screen.said[-1])
    check("live edit: a profile opened in Make an EQ changes nothing until an edit, and shows no Undo changes",
          opened == (True, False), opened)
    check("live edit: an edit of an EQ by hand begun from a profile that a device has on goes into the profile's "
          "file (its name and device kept); Undo changes shows, with its entry in Help, and one message says it",
          first == (True, True, "Undo changes", "#live-apply", True, "Live") and len(words) == 1
          and "Headset (EarPods) uses the new EQ immediately." in words[0]
          and words[0].endswith("Click Undo changes to restore the previous EQ.")
          and "#live-apply" in help_texts.HELP, (first, words))
    check("live edit: the next edit goes into the file too, with no second message", second == (True, 1), second)
    check("live edit: Undo changes puts the profile's file back byte for byte and the filters as they were, says "
          "so, and goes", undone == (True, 3.0, False, "Restored previous EQ for “Live”"), undone)


def test_a_gain_typed_in_its_box_follows(eq_screen, tmp_path, check):
    # (2026-12-04: the gain box of each slider, the table's gain box before)
    page = eq_screen.page
    pid = _profile(eq_screen, tmp_path, "Typed")
    was = _raw(eq_screen, pid)
    page.manual_from_profile(pid)
    _quiet(eq_screen)
    box = page.editor.control("Filter 1 gain (dB)")
    box.setText("-4.5")
    box.textEdited.emit("-4.5")
    box.editingFinished.emit()
    eq_screen.wait_for(lambda: b"Gain -4.5 dB" in _raw(eq_screen, pid), 5)
    typed = (b"Gain -4.5 dB" in _raw(eq_screen, pid), page.live_undo_btn.isVisible())
    page.live_undo_btn.click()
    _quiet(eq_screen)
    check("live edit: a gain typed in a filter's gain box goes into the file of the profile that a device has on, "
          "and Undo changes puts the file back", typed == (True, True) and _raw(eq_screen, pid) == was, typed)


def test_a_profile_that_no_device_has_on_stays(eq_screen, tmp_path, check):
    page = eq_screen.page
    pid = _profile(eq_screen, tmp_path, "Spare", on=False)
    was = _raw(eq_screen, pid)
    page.manual_from_profile(pid)
    _gain(eq_screen, 6.0)
    _quiet(eq_screen)
    check("live edit: an edit of a profile that no device has on writes nothing (Use on device › Update saves it), "
          "and no Undo changes shows",
          _raw(eq_screen, pid) == was and not page.live_undo_btn.isVisible(), page.live_undo_btn.isVisible())


def test_the_guides_demo_writes_nothing(eq_screen, tmp_path, check):
    page = eq_screen.page
    pid = _profile(eq_screen, tmp_path, "Demo")
    was = _raw(eq_screen, pid)
    page.manual_from_profile(pid)
    page.no_trial = True
    try:
        _gain(eq_screen, 6.0)
        _quiet(eq_screen)
        quiet = _raw(eq_screen, pid) == was
    finally:
        page.no_trial = False
        page.undo_all()
        _quiet(eq_screen)
    check("live edit: the Guide's demo (no_trial) edits a profile that a device has on and its file stays",
          quiet and _raw(eq_screen, pid) == was, quiet)


def test_after_use_on_device_and_after_update(eq_screen, check):
    page, sw = eq_screen.page, eq_screen.sw
    page.start_manual([{"type": "PK", "freq": 500, "gain": 2.0, "q": 1.0}], "from scratch")
    rec = eqpage.use_on_device(eq_screen, "Applied")
    pid = rec["active"]
    applied = _raw(eq_screen, pid)
    _gain(eq_screen, 5.5)
    eq_screen.wait_for(lambda: b"Gain 5.5 dB" in _raw(eq_screen, pid), 5)
    follows = b"Gain 5.5 dB" in _raw(eq_screen, pid) and page.live_undo_btn.isVisible()
    page.update_profile(pid)  # (Use on device › Update “Applied”: the file as the edit left it, written again)
    _gain(eq_screen, 7.0)
    eq_screen.wait_for(lambda: b"Gain 7.0 dB" in _raw(eq_screen, pid), 5)
    after_update = b"Gain 7.0 dB" in _raw(eq_screen, pid)
    page.live_undo_btn.click()
    _quiet(eq_screen)
    undone = (_raw(eq_screen, pid) == applied, page.EDIT[0]["gain"], sw.record(eqpage.DEVICE)["active"] == pid)
    check("live edit: after Use on device, an edit of the EQ shown goes into the device's new profile",
          follows, _raw(eq_screen, pid)[:120])
    check("live edit: an Update row between two edits keeps one Undo changes for all of them: the file as Use on "
          "device wrote it, the filters as they were then, the profile still on",
          after_update and undone == (True, 2.0, True), (after_update, undone))


def test_a_result_shown_again_writes_nothing(eq_screen, check):
    page = eq_screen.page
    run = eqpage.quick_run(eq_screen)
    first = page.sel
    other = next(x["id"] for x in run["results"] if x["id"] != first)
    _gain(eq_screen, round(page.EDIT[0]["gain"] + 1.5, 1))
    pid = eqpage.use_on_device(eq_screen, "Browsed")["active"]
    applied = _raw(eq_screen, pid)
    page.show_result(other)  # (another filter count chosen, then the first one again: its edit is not kept)
    _quiet(eq_screen)
    page.show_result(first)
    _quiet(eq_screen)
    browsed = (_raw(eq_screen, pid) == applied, page.live_undo_btn.isVisible())
    _gain(eq_screen, round(page.EDIT[0]["gain"] - 0.7, 1))
    eq_screen.wait_for(lambda: _raw(eq_screen, pid) != applied, 5)
    edited = (_raw(eq_screen, pid) != applied, page.live_undo_btn.isVisible())
    page.live_undo_btn.click()
    _quiet(eq_screen)
    check("live edit: another filter count shown and the first one again (its edit gone from the filters) writes "
          "nothing into the profile that Use on device made, and shows no Undo changes", browsed == (True, False),
          browsed)
    check("live edit: the next edit of that result goes into the profile, and Undo changes puts back the file as "
          "Use on device wrote it", edited == (True, True) and _raw(eq_screen, pid) == applied, edited)


def test_the_update_message_undo_after_an_edit(eq_screen, tmp_path, check):
    page = eq_screen.page
    pid = _profile(eq_screen, tmp_path, "Told")
    was = _raw(eq_screen, pid)
    page.start_manual([{"type": "PK", "freq": 500, "gain": 2.0, "q": 1.0}], "from scratch")
    page.update_profile(pid)  # (Use on device › Update a profile › Told)
    undo = eq_screen.undos[-1]
    _gain(eq_screen, 5.5)
    eq_screen.wait_for(lambda: b"Gain 5.5 dB" in _raw(eq_screen, pid), 5)
    written = b"Gain 5.5 dB" in _raw(eq_screen, pid)
    undo()  # (the Update message's Undo, after the edit went into the profile)
    check("live edit: the Undo of an Update row's message, after an edit went into the profile, still puts back the "
          "EQ from before the update (not “modified externally”)",
          written and _raw(eq_screen, pid) == was and eq_screen.said[-1] == "Restored previous EQ for “Told”",
          (written, eq_screen.said[-1]))


def test_a_profile_that_gets_another_eq(eq_screen, tmp_path, check):
    page = eq_screen.page
    pid = _profile(eq_screen, tmp_path, "Shared")
    page.manual_from_profile(pid)
    mine = page.run_result
    _gain(eq_screen, 4.5)
    eq_screen.wait_for(lambda: b"Gain 4.5 dB" in _raw(eq_screen, pid), 5)
    page.start_manual([{"type": "PK", "freq": 500, "gain": 2.0, "q": 1.0}], "from scratch")
    page.update_profile(pid)  # (another EQ put into the same profile)
    other = _raw(eq_screen, pid)
    page.choose_run(id(mine))
    _quiet(eq_screen)
    check("live edit: after another EQ went into the profile with an Update row, the first EQ shows no Undo changes "
          "(none that would say “modified externally”), and showing it writes nothing",
          not page.live_undo_btn.isVisible() and _raw(eq_screen, pid) == other, page.live_undo_btn.isVisible())


def test_the_same_profile_opened_twice(eq_screen, tmp_path, check):
    page = eq_screen.page
    pid = _profile(eq_screen, tmp_path, "Twice")
    was = _raw(eq_screen, pid)
    page.manual_from_profile(pid)
    one = page.run_result
    page.manual_from_profile(pid)
    page.choose_run(id(one))
    _gain(eq_screen, 4.5)
    eq_screen.wait_for(lambda: b"Gain 4.5 dB" in _raw(eq_screen, pid), 5)
    page.choose_run(next(id(x) for x in reversed(page.session_runs) if x is not one))
    _gain(eq_screen, 1.5)
    eq_screen.wait_for(lambda: b"Gain 1.5 dB" in _raw(eq_screen, pid), 5)
    second = b"Gain 1.5 dB" in _raw(eq_screen, pid)
    page.live_undo_btn.click()
    _quiet(eq_screen)
    check("live edit: a profile opened twice and edited in each: Undo changes in the second puts back the file that "
          "both began from, as its filters say", second and _raw(eq_screen, pid) == was and page.EDIT[0]["gain"] == 3.0,
          (second, page.EDIT))


def test_a_new_eq_after_the_applied_one_was_removed(eq_screen, check):
    page = eq_screen.page
    page.start_manual([{"type": "PK", "freq": 500, "gain": 2.0, "q": 1.0}], "from scratch")
    pid = eqpage.use_on_device(eq_screen, "Removed")["active"]
    applied = _raw(eq_screen, pid)
    page.remove_run()
    page.start_manual([{"type": "PK", "freq": 800, "gain": 1.0, "q": 1.0}], "from scratch")
    _gain(eq_screen, 6.0)
    _quiet(eq_screen)
    check("live edit: after the EQ that a device got was removed from the runs, an edit of a new EQ writes nothing "
          "into that device's profile", _raw(eq_screen, pid) == applied and not page.live_undo_btn.isVisible(),
          page.live_undo_btn.isVisible())


def test_the_guides_demo_stopped_while_it_types_leaves_the_live_edit_on(eq_screen, check):
    # (the separate check, 2026-12-05: the demo set no_trial before its first wait and gave its undo after it; the
    # Guide stopped in between ran no undo, and no later edit reached a device)
    from ui import guide_eq
    page = eq_screen.page
    if not page.EDIT:
        eqpage.quick_run(eq_screen)
    runs = []
    for s in guide_eq.eq_steps(page):
        demo = s.get("demo")
        runs += [demo] if callable(demo) else [d.get("run") for d in demo or [] if isinstance(d, dict)]
    run = next(r for r in runs if getattr(r, "__name__", "") == "edit_demo")
    undos = []

    class Api:
        def say(self, *a, **k):
            pass

        def undo(self, fn):
            undos.append(fn)

        def type(self, *a, **k):
            yield 100

    gen = run(Api())
    next(gen)  # (the demo waits while it types)
    during = page.no_trial
    gen.close()  # (the Guide stopped here: Next, Esc)
    for fn in reversed(undos):
        fn()
    check("live edit: the Guide's demo of an edit, stopped while it types, puts the live edit back on",
          during is True and len(undos) == 1 and page.no_trial is False, (during, len(undos), page.no_trial))
