"""Your EQ app's list on Make an EQ with the entries for an EQ that isn't listed (the user, 2026-12-05: they took the
place of More settings › Best fit › Layout): the rows pinned on top, the layout and the rows of More settings that
each entry gives, its ⓘ, and a layout put aside by Settings › Features before that loading as its entry. One page
for the file (the eq_screen fixture)."""
import copy
import html

from helpers import qt
from ui import features

ROWS = ["Other parametric EQ, or not sure  ·  no limits", "Other graphic EQ  ·  10 bands",
        "Other graphic EQ  ·  15 bands", "Other graphic EQ  ·  31 bands", "Other graphic EQ  ·  your own bands"]
BAND_ROWS = ("best_fit.bands.freqs", "best_fit.bands.q", "best_fit.bands.gain_min", "best_fit.bands.step",
             "best_fit.freq_range.0", "best_fit.gain_min", "best_fit.q_min")


class _Sw:
    def __init__(self, s):
        self.s = s

    def save(self):
        pass


def test_generic_rows_pinned_on_top(eq_screen, check):
    combo = eq_screen.page.app_combo
    rows = [combo.itemText(k) for k in range(combo.count())]
    apps = rows[len(ROWS):]
    check("Your EQ app: the five entries for an EQ that isn't listed are its first rows, in their order, pinned; "
          "the apps follow A to Z, each with its platforms",
          rows[:len(ROWS)] == ROWS and combo.pinned == len(ROWS) and len(apps) > 20
          and apps == sorted(apps, key=str.lower) and all("  ·  " in r for r in apps)
          and not [r for r in apps if r.startswith("Other ")], rows[:7])


def test_each_entry_sets_its_layout_and_rows(eq_screen, check):
    page, st = eq_screen.page, eq_screen.page.settings
    was = copy.deepcopy(page.S)
    seen, notes, fixed = {}, {}, {}
    try:
        for key in ("other", "other_graphic_10", "other_graphic_15", "other_graphic_31", "other_bands", "fxsound"):
            page.choose_app(key)
            qt.pump(30)
            seen[key] = (page.S["best_fit"]["layout"], "".join("y" if any(f.applies(p) for f in st.forms()) else "-"
                                                                for p in BAND_ROWS),
                         [f for f, on in page.S["export"].items() if on is True])
            notes[key] = html.unescape(page.app_note.text())
            fixed[key] = st.fixed_note.text()
    finally:
        for k in list(page.S):
            page.S[k] = copy.deepcopy(was[k]) if k in was else page.S[k]
        page.changed()
        qt.pump(60)
    # (the rows: band frequencies, Q of each band, sliders from, slider step; filters from, gain from, Q from)
    check("Your EQ app: each entry sets its layout; the band rows show only with your own bands, the sliders' rows "
          "with a graphic EQ, the filters' ranges with a parametric one; each generic entry saves the Equalizer APO "
          "file",
          seen == {"other": ("any", "----yyy", ["apo"]), "other_graphic_10": ("graphic_10", "--yy---", ["apo"]),
                   "other_graphic_15": ("graphic_15", "--yy---", ["apo"]),
                   "other_graphic_31": ("graphic_31", "--yy---", ["apo"]),
                   "other_bands": ("bands", "yyyy---", ["apo"]), "fxsound": ("app:fxsound", "--yy---", ["apo"])},
          seen)
    check("Your EQ app: the ⓘ of each generic entry gives its line of limits",
          {k: notes[k] for k in notes if k != "fxsound"}
          == {"other": "No limits · Equalizer APO file (most EQ apps read it)",
              "other_graphic_10": "10 fixed bands (1-octave) · 31.25 Hz–16 kHz · Q 1.41",
              "other_graphic_15": "15 fixed bands (2/3-octave) · 25 Hz–16 kHz · Q 2.15",
              "other_graphic_31": "31 fixed bands (1/3-octave) · 20 Hz–20 kHz · Q 4.32",
              "other_bands": "Your band frequencies and Q (More settings › Best fit)"}, notes)
    check("Your EQ app: with your own bands, the line in Settings says where to enter them",
          fixed["other_bands"] == "Your bands: Best fit adjusts band gains only. Edit bands, range and step in More "
                                  "settings › Best fit."
          and fixed["other_graphic_10"] == "10-band graphic EQ: Best fit adjusts band gains only. Edit range and "
                                           "step in More settings › Best fit." and fixed["other"] == "", fixed)


def test_no_layout_row_in_more_settings(eq_screen, check):
    st = eq_screen.page.settings
    labels = [w.text() for w in st.adv_form.findChildren(type(st.fixed_note))]
    check("More settings: no Layout row and no box for the layout (Your EQ app sets it)",
          not any("best_fit.layout" in f.fields for f in st.forms()) and "Layout" not in labels, labels)


def test_a_kept_layout_comes_back_as_its_entry(eq_screen, check):
    # (Settings › Features put aside a layout chosen in Layout, with Your EQ app "other", before 2026-12-05: shown
    # again, it is the entry that sets that layout, so the EQ is the same)
    page = eq_screen.page
    before = copy.deepcopy(page.S)
    sw = _Sw(page.sw.s)
    try:
        page.choose_app("other")
        features.choose(sw, "simple")
        qt.pump(60)
        sw.s.setdefault("features_kept", {})["eq settings"] = {"enabled": True, "manual": [],
                                                                "values": {"best_fit.layout": "graphic_15"}}
        features.choose(sw, "advanced")
        qt.pump(60)
        back = (page.S["eq_app"], page.S["best_fit"]["layout"], page.app_combo.currentData())
        page.choose_app("peace")
        features.choose(sw, "simple")
        qt.pump(60)
        sw.s.setdefault("features_kept", {})["eq settings"] = {"enabled": True, "manual": [],
                                                                "values": {"best_fit.layout": "graphic_15"}}
        features.choose(sw, "advanced")
        qt.pump(60)
        app = (page.S["eq_app"], page.S["best_fit"]["layout"])
    finally:
        features.load({})
        sw.s.pop("features_kept", None)
        sw.s.pop("features", None)
        for k in list(page.S):
            page.S[k] = copy.deepcopy(before[k]) if k in before else page.S[k]
        page.features_changed()
        page.changed()
        qt.pump(120)
    check("Your EQ app: a layout of Layout put aside by Features comes back as the entry that sets it (“other” and "
          "15 bands: Other graphic EQ · 15 bands); a listed app keeps its own layout",
          back == ("other_graphic_15", "graphic_15", "other_graphic_15") and app == ("peace", "app:peace"),
          (back, app))


def test_a_long_list_shows_its_start(eq_screen, check):
    # (seen in a picture, 2026-12-05: the box of Band frequencies showed "5, 62.5, …", its text scrolled to its end)
    st = eq_screen.page.settings
    form = next(f for f in st.forms() if "best_fit.bands.freqs" in f.fields)
    field = form.fields["best_fit.bands.freqs"]
    field.show_value([31.25 * 2 ** i for i in range(10)], force=True)
    check("settings boxes: a list longer than its box shows its start", field.box.cursorPosition() == 0
          and field.box.text().startswith("31.25"), (field.box.cursorPosition(), field.box.text()))
