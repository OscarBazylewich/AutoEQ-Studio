"""Settings › Features on Make an EQ (ui\\features.py): Simple hides the less-used parts of the page, Advanced shows
them again, and the Guide leaves out the steps of hidden features. One page for the file (the eq_screen fixture)."""
import inspect

import pytest

from helpers import eqpage, qt
from ui import features, guide, guide_eq, tour


class _Sw:
    def __init__(self):
        self.s = {}

    def save(self):
        pass


@pytest.fixture(autouse=True)
def all_features_after(eq_screen):
    yield
    features.load({})
    eq_screen.page.features_changed()
    qt.pump(60)


def _gated(page):
    st, L = page.settings, page.listen
    return {"Trace a graph image…": page.trace_btn, "History…": page.hist_btn, "View": page.view_combo,
            "Y range": page.yrange_combo, "Queue…": page.queue_btn, "All results…": page.all_btn,
            "Compare…": page.cmp_btn, "Calculate from these filters": page.retry_btn, "Settings": st.fold,
            "More settings": st.adv, "Adjust…": st.adjust_btn, "Automatically": page.way_btns["auto"],
            "Manually": page.way_btns["hand"], "Method": page.mode_combo, "Table": page.view_btns["table"],
            "Sliders": page.view_btns["sliders"], "the sounds": L.src, "the ears": L.ears,
            "Hide the names": L.blind, "ABX test": L.abx_row}


def test_simple_hides_the_less_used_parts_and_advanced_shows_them(eq_screen, check):
    page = eq_screen.page
    if not page.current()[1]:
        eqpage.quick_run(eq_screen)
    qt.pump(120)
    parts = _gated(page)
    before = [n for n, w in parts.items() if not w.isVisible()]
    check("features: with every feature in sight the page shows each of these parts", before == [], before)
    handles = len(page._handles)
    sw = _Sw()
    features.choose(sw, "simple")
    qt.pump(120)
    left = [n for n, w in parts.items() if w.isVisible()]
    check("features: Simple hides each of them", left == [], left)
    check("features: Simple leaves the straight way (the files, Calculate, the name, Save filters, Use on device, "
          "Play)", all(w.isVisible() for w in (page.target_combo, page.measurement_combo, page.run_btn,
                                                page.name_edit, page.use_btn, page.listen.play_btn)), "")
    check("features: Simple shows no handle on the EQ graph, and the EQ stays", handles > 0 and page._handles == []
          and page.current()[1] is not None, (handles, len(page._handles)))
    page.set_view("sliders")
    page.set_way("hand")
    check("features: a hidden tab is not gone to (the table and Automatically stay)",
          page.view_btns["table"].isChecked() and page.way == "auto", page.way)
    page._fill_use_menu()
    rows = [a.text() for a in page.use_menu.actions()] + [a.menu().title() for a in page.use_menu.actions()
                                                          if a.menu()]
    check("features: Simple's Use on device has no Update a profile and no Use for 5 minutes on",
          not any("Update" in r or "5 minutes" in r for r in rows), rows)
    features.choose(sw, "custom", ["handles", "history"])
    qt.pump(120)
    check("features: Custom shows the ticked features only (the handles and History…)",
          len(page._handles) == handles and page.hist_btn.isVisible() and not page.trace_btn.isVisible(),
          len(page._handles))
    features.choose(sw, "advanced")
    qt.pump(120)
    after = [n for n, w in parts.items() if not w.isVisible()]
    check("features: Advanced shows every part again", after == [] and len(page._handles) == handles, after)


def test_the_guide_leaves_out_the_steps_of_hidden_features(eq_screen, check):
    page = eq_screen.page
    if not page.current()[1]:
        eqpage.quick_run(eq_screen)
    every = guide.eq_steps(page)
    titles = [s["title"] for s in every]
    # (the page alone has no top bar's steps (Presets): the titles as the source has them)
    source = inspect.getsource(guide_eq.eq_steps)
    check("guide: each title of STEP_FEATURES is a step, and each of its features is one",
          all(f'"title": "{t}"' in source for t in guide_eq.STEP_FEATURES)
          and all(k in features.KEYS for ks in guide_eq.STEP_FEATURES.values() for k in ks),
          [t for t in guide_eq.STEP_FEATURES if f'"title": "{t}"' not in source])
    features.choose(_Sw(), "simple")
    qt.pump(120)
    steps = guide.eq_steps(page)
    got = [s["title"] for s in steps]
    check("guide: on Simple the steps of hidden features are left out, the others stay in their sequence",
          got == [t for t in titles if t not in guide_eq.STEP_FEATURES] and 0 < len(got) < len(titles),
          (len(got), len(titles)))
    probs = tour.problems(page, steps)
    check("guide: on Simple every step that stays points at a control in sight", probs == [], probs[:4])
    gone = []
    for s in steps:
        for a in tour.demo_actions(s):
            w = next((a[k] for k in ("at", "click", "type") if k in a), None)
            try:
                w = w() if callable(w) else w
            except Exception:
                continue
            if w is not None and not isinstance(w, (list, tuple)) and features.gated_off(w):
                gone.append((s["title"], a.get("say")))
    check("guide: on Simple no demo action goes to a hidden feature's control", gone == [], gone[:4])
