"""Your EQ app as the one control of Best fit's layout (the user decided: no Layout setting):
the entries for an EQ that isn't listed (eq\\eq_apps.py GENERIC), each layout reachable through the list, no two
entries that do the same, and settings saved with a layout of Layout loading as the entry that sets it
(eq\\settings.py app_sets_layout), with the same EQ from a run."""
from eq import eq_apps, layouts, pipeline, settings

GENERIC_ROWS = {"other": ("Other parametric EQ, or not sure", "no limits", "any"),
                "other_graphic_10": ("Other graphic EQ", "10 bands", "graphic_10"),
                "other_graphic_15": ("Other graphic EQ", "15 bands", "graphic_15"),
                "other_graphic_31": ("Other graphic EQ", "31 bands", "graphic_31"),
                "other_bands": ("Other graphic EQ", "your own bands", "bands")}


def test_generic_entries_set_their_layouts(check):
    rows = {a["key"]: (a["name"], a["spec"], a["layout"]) for a in eq_apps.listing() if a.get("generic")}
    first = [a["key"] for a in eq_apps.listing()][:len(GENERIC_ROWS)]
    check("EQ app entries: the five entries for an EQ that isn't listed come first, each with its words and the "
          "layout it sets; each is a choice of the setting",
          rows == GENERIC_ROWS and first == list(GENERIC_ROWS)
          and all(eq_apps.layout_key(k) == lay for k, (_n, _s, lay) in GENERIC_ROWS.items())
          and set(GENERIC_ROWS) <= set(settings.CHOICES["eq_app"]), (rows, first))


def test_every_layout_has_an_entry(check):
    # (a layout that only Layout gave must stay reachable: graphic_10, graphic_15, graphic_31 and "bands" through
    # the generic entries; spotify through the app Spotify; each app:<key> through its app)
    missing = [k for k in layouts.KEYS if eq_apps.for_layout(k) is None]
    found = {k: eq_apps.for_layout(k) for k in ("any", "graphic_10", "graphic_31", "bands", "spotify", "app:fxsound")}
    check("EQ app entries: each layout of Best fit is set by an entry of Your EQ app (a generic one first)",
          not missing and found == {"any": "other", "graphic_10": "other_graphic_10", "graphic_31": "other_graphic_31",
                                    "bands": "other_bands", "spotify": "spotify", "app:fxsound": "fxsound"},
          (missing, found))


def test_no_two_entries_do_the_same(check):
    # (the layout and the limits an entry gives the fit: the layout, a graphic EQ's sliders and the file it saves.
    # Boom 3D's layout is the shared 31-band one: a named app, kept beside “Other graphic EQ · 31 bands” for any
    # other 31-band EQ, the one pair allowed. The layout "any", no limits, is every unlimited app's and the curve
    # apps': named apps, left out here)
    def effect(a):
        return (a["layout"], tuple(a["bands_gain"] or ()), a["bands_step"], a["file"] or "apo")
    seen, same = {}, []
    for a in eq_apps.listing():
        e = effect(a)
        if a["layout"] == "any" and not a.get("generic"):
            continue
        if e in seen:
            same.append((seen[e], a["key"]))
        seen.setdefault(e, a["key"])
    generic = [eq_apps.layout_key(k) for k in eq_apps.GENERIC]
    check("EQ app entries: no two entries set the same layout and limits (but Boom 3D and Other graphic EQ · 31 "
          "bands; the unlimited apps share “no limits”), and no two generic entries share a layout",
          same == [("other_graphic_31", "boom3d")] and len(set(generic)) == len(generic), same)


def test_generic_entries_notes(check):
    notes = {k: g["note"] for k, g in eq_apps.GENERIC.items()}
    check("EQ app entries: the ⓘ line of each generic entry, in the apps' form (parts with “ · ”, no end period)",
          notes == {"other": "No limits · Equalizer APO file (most EQ apps read it)",
                    "other_graphic_10": "10 fixed bands (1-octave) · 31.25 Hz–16 kHz · Q 1.41",
                    "other_graphic_15": "15 fixed bands (2/3-octave) · 25 Hz–16 kHz · Q 2.15",
                    "other_graphic_31": "31 fixed bands (1/3-octave) · 20 Hz–20 kHz · Q 4.32",
                    "other_bands": "Your band frequencies and Q (Settings › Limits)"}
          and all(layouts.FIXED[g["layout"]][2] == float(g["note"].rsplit("Q ", 1)[1])
                  for g in eq_apps.GENERIC.values() if g["layout"] in layouts.FIXED), notes)


def test_old_layouts_load_as_their_entry(check):
    # (settings saved by an older version: Your EQ app "other" or none, and a layout chosen in Layout)
    bands = {"freqs": [100, 1000, 5000], "q": 1, "step": 0.5, "gain_min": -6, "gain_max": 6}
    old = {(app, lay): settings.with_auto({"mode": "best_fit", "eq_app": app,
                                           "best_fit": {"layout": lay, "bands": bands}})
           for app in ("other", "") for lay in ("graphic_10", "graphic_15", "graphic_31", "bands", "spotify")}
    got = {k: (c["eq_app"], c["best_fit"]["layout"]) for k, c in old.items()}
    want = {(app, lay): (eq_apps.for_layout(lay), lay) for app, lay in old}
    new = {k: settings.with_auto({"mode": "best_fit", "eq_app": eq_apps.for_layout(k[1]),
                                  "best_fit": {"layout": "any", "bands": bands}}) for k in old}
    check("EQ app entries: “other” or no app with a layout of Layout loads as the entry that sets it, and the settings "
          "that a run gets are the same as with that entry chosen",
          got == want and want[("other", "graphic_10")] == ("other_graphic_10", "graphic_10")
          and want[("", "spotify")] == ("spotify", "spotify") and all(old[k] == new[k] for k in old),
          {k: v for k, v in got.items() if v != want[k]})
    plain = {app: settings.with_auto({"eq_app": app, "best_fit": {"layout": "any"}}) for app in ("", "other")}
    check("EQ app entries: no app or “other” with the parametric layout stay as they are",
          [(c["eq_app"], c["best_fit"]["layout"]) for c in plain.values()] == [("", "any"), ("other", "any")],
          plain)


def test_old_layout_gives_the_same_eq(sample_curves, check):
    # (a run: your own bands chosen in Layout with "other", and the same with the entry “Other graphic EQ · your own
    # bands”: the same filters)
    curves = sample_curves[0]
    bands = {"freqs": [100, 1000, 5000], "q": 1, "step": 0.5, "gain_min": -6, "gain_max": 6}
    runs = [pipeline.run_mode("best_fit", settings.with_auto({"mode": "best_fit", "eq_app": app,
                                                               "best_fit": {"layout": lay, "bands": bands}}),
                              curves)["pick"]["filters"]
            for app, lay in (("other", "bands"), ("other_bands", "any"))]
    check("EQ app entries: a run with your own bands of Layout and “other” makes the same filters as with “Other "
          "graphic EQ · your own bands”",
          runs[0] == runs[1] and [f["freq"] for f in runs[0]] == [100, 1000, 5000], runs)


def test_listed_app_ignores_a_stale_layout(check):
    found = {app: settings.with_auto({"eq_app": app, "best_fit": {"layout": lay}})["best_fit"]["layout"]
             for app, lay in (("peace", "graphic_31"), ("fxsound", "any"), ("apo", "bands"),
                              ("other_graphic_15", "graphic_10"))}
    check("EQ app entries: a listed app (or a generic entry) with another layout saved loads with its own layout",
          found == {"peace": "app:peace", "fxsound": "app:fxsound", "apo": "any", "other_graphic_15": "graphic_15"},
          found)


def test_gain_limits_have_no_plus_sign(check):
    # (the app's texts write a positive dB value with no sign: the limits said "-36 to +18 dB")
    import re
    signed = re.compile(r"\+\d[\d.]* ?dB")
    summaries = {k: eq_apps.summary(k) for k, a in eq_apps.APPS.items() if "gain" in a}
    notes = {k: a["note"] for k, a in eq_apps.APPS.items() if a.get("note")}
    bad = sorted(k for k, text in list(summaries.items()) + list(notes.items()) if signed.search(text))
    one = eq_apps.summary("moondrop_free_dsp")
    check("EQ app entries: the gain limits in an app's summary and note have no plus sign (-12 to 3 dB)",
          len(summaries) > 5 and not bad and "-12 to 3 dB" in one, (bad, one))
