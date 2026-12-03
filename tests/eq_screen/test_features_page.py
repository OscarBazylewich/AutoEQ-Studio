"""Settings › Features on Make an EQ (ui\\features.py): Simple hides the less-used parts of the page, Advanced shows
them again, and the Guide leaves out the steps of hidden features. One page for the file (the eq_screen fixture)."""
import copy
import inspect

import pytest

from helpers import eqpage, qt
from ui import features, guide, guide_eq, tour


class _Sw:
    def __init__(self, s=None):
        self.s = s if s is not None else {}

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
            "More settings": st.adv, "Adjust…": st.adjust_btn, "Automatic": page.way_btns["auto"],
            "Manual": page.way_btns["hand"], "Method": page.mode_combo, "Table": page.view_btns["table"],
            "Sliders": page.view_btns["sliders"], "the ears": L.ears,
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
          "Play, the sounds)", all(w.isVisible() for w in (page.target_combo, page.measurement_combo, page.run_btn,
                                                            page.name_edit, page.use_btn, page.listen.play_btn,
                                                            page.listen.src)), "")
    check("features: Simple shows no handle on the EQ graph, and the EQ stays", handles > 0 and page._handles == []
          and page.current()[1] is not None, (handles, len(page._handles)))
    page.set_view("sliders")
    page.set_way("hand")
    check("features: a hidden tab is not gone to (the table and Automatic stay)",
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


def test_a_hidden_features_values_are_the_defaults(eq_screen, check):
    page = eq_screen.page
    S, D, L, st = page.S, page.meta["defaults"], page.listen, page.settings
    before, graph = copy.deepcopy(S), copy.deepcopy(page.sw.s.get("graph"))
    sw = _Sw(page.sw.s)  # (the page's own settings: the graph's views are in them)
    kept = lambda: sw.s.get("features_kept") or {}
    try:
        features.choose(sw, "advanced")
        S["target_adjust"]["tilt"] = -1.0
        st.changed("scoring.band_hz.0", S["scoring"]["band_hz"][0] + 15)
        st.changed("best_fit.filter_counts", [3, 4])  # (an automatic setting, made yours)
        st.changed("best_fit.q_min", 0.7)
        page.set_mode("site_sweep")
        page.set_graph_option(view="rel", y="40")
        L.ears.set_data("split")
        L.ears_changed()
        qt.pump(200)
        mine = copy.deepcopy(S)
        features.choose(sw, "simple")
        qt.pump(200)
        check("hidden values: Simple makes the target adjustments 0", S["target_adjust"] == D["target_adjust"]
              and not st.adjusted(), S["target_adjust"])
        check("hidden values: Simple puts the settings back to their defaults, and none is a value of yours",
              S["scoring"]["band_hz"][0] == D["scoring"]["band_hz"][0] and S["best_fit"]["q_min"] == D["best_fit"]["q_min"]
              and S["auto"]["manual"] == [] and S["auto"]["enabled"] is True,
              (S["scoring"]["band_hz"], S["best_fit"]["q_min"], S["auto"]))
        check("hidden values: Simple's method is the one of Your EQ app",
              S["mode"] == page.app_values().get("mode", D["mode"]) != "site_sweep", S["mode"])
        g = page.sw.s.get("graph") or {}
        check("hidden values: Simple shows the graph as at the start, an EQ in both ears",
              (g.get("view"), g.get("y")) == ("abs", "auto") and page.view_combo.currentData() == "abs"
              and L.ears.currentData() == "both", g)
        check("hidden values: your values are put aside in the settings",
              set(kept()) == {"eq adjust", "eq settings", "eq method", "eq graph", "listen ears"}
              and kept()["eq settings"]["manual"] == ["best_fit.filter_counts"], sorted(kept()))
        features.settle()
        check("hidden values: nothing more is put aside while they stay hidden (the automatic values are not yours)",
              set(kept()) == {"eq adjust", "eq settings", "eq method", "eq graph", "listen ears"}
              and kept()["eq settings"]["values"].get("best_fit.q_min") == 0.7, kept().get("eq settings"))
        features.choose(sw, "custom", [], defaults=False)
        qt.pump(200)
        same = {k: S[k] == mine[k] for k in ("target_adjust", "scoring", "mode")}
        check("hidden values: Custom, the box not ticked, brings your values back, with every feature hidden",
              all(same.values())
              and S["best_fit"]["q_min"] == 0.7 and S["best_fit"]["filter_counts"] == [3, 4]
              and "best_fit.filter_counts" in S["auto"]["manual"] and kept() == {}
              and (page.sw.s["graph"].get("view"), page.sw.s["graph"].get("y")) == ("rel", "40")
              and page.yrange_combo.currentData() == "40" and L.ears.currentData() == "split",
              (same, S["best_fit"]["filter_counts"], S["auto"], kept()))
    finally:
        features.load({})
        sw.s.pop("features_kept", None)
        sw.s.pop("features", None)
        for k in list(S):
            S[k] = copy.deepcopy(before[k]) if k in before else S[k]
        page.set_graph_option(**{"view": "abs", "y": "auto", "channels": False, **(graph or {})})
        page._show_graph_options()
        L.ears.set_data("both")
        L.ears_changed()
        page.changed(curves=True)
        qt.pump(300)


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
