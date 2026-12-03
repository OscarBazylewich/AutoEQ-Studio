"""Features (Settings): which of the app's less-used parts show. Simple shows the straight way (select files,
calculate, save or use, listen); Advanced shows every part; Custom is your own selection, a tick for each feature
(the user, 2026-12-02: "2 versions of the app", and a way to show any part you want). The split is in FEATURES.

Kept in the settings as "features": {"mode": "simple" | "advanced" | "custom", "on": [keys], "defaults": {"simple":
bool, "custom": bool}} ("on" is read for Custom only). With no such setting the app shows every part (Advanced):
the settings of an earlier version, and the tests. The first start of a new install writes Simple (first_start).

"defaults" is the tick box "Hidden features use their default values" of Select features…'s window (the user,
2026-12-02: a value set in Advanced stayed in use on Simple, with no control to change it). Simple always uses the
defaults of the features that it hides. The box is Custom's: in Settings, a box for each selection was not clear,
and the window is where Custom is made. Ticked: a hidden feature's own values are put aside in the settings'
"features_kept" and come back when the feature shows again, or the box is cleared. Not ticked: a hidden feature
keeps the values it has. At the start it is not ticked ("simple" in the settings is always true: 1.7.11 and 1.7.12
kept a tick for Simple too, which is no longer read).

- gate(widget, key): the widget shows only while its feature does. Its own showing and hiding go on as before (the
  page shows and hides many of its controls itself): the gate remembers what the page last asked for.
- watch(fn): fn() after each change, for the parts that are not one widget (a tab, a list's items, a menu's rows).
- keep(name, key, take, give): a value of the feature. take() puts the default in use and returns yours (None: it
  was the default); give(yours) puts yours back.
- shown(key): is the feature in sight now.
"""
import weakref

# (key, the name in Custom's window, its part of the app). All of these show in Advanced, none in Simple.
FEATURES = (
    ("adjust", "Adjust… (the target adjustments)", "Target and Measurement"),
    ("other_meas", "Other measurements of this model…", "Target and Measurement"),
    ("sources", "Sources… (in Find…)", "Target and Measurement"),
    ("graph_views", "View, Y range, Channels and Files", "Graph"),
    ("history", "History…", "Graph"),
    ("trace", "Trace a graph image…", "Graph"),
    ("manual", "Manual (make the EQ yourself)", "EQ method"),
    ("website", "Website AutoEQ (the two Website methods)", "EQ method"),
    ("settings", "Settings and More settings", "EQ method"),
    ("queue", "Queue…", "EQ method"),
    ("presets", "Presets", "EQ method"),
    ("sliders", "Sliders", "Your result"),
    ("handles", "The handles on the EQ graph", "Your result"),
    ("retry", "Calculate from these filters", "Your result"),
    ("all_results", "All results…", "Your result"),
    ("compare", "Compare… and Keep to compare", "Your result"),
    ("report", "Report", "Your result"),
    ("use_5_min", "Use for 5 minutes on", "Your result"),
    ("update_profile", "Update a profile", "Your result"),
    ("two_ears", "Different in each ear", "Listen"),
    ("hide_names", "Hide the names", "Listen"),
    ("abx", "ABX test", "Listen"),
    ("edit_profile", "Edit in Make an EQ", "Profiles"),
    ("match_loudness", "The two Match loudness settings", "Settings"),
)
KEYS = tuple(k for k, _n, _g in FEATURES)
MODES = (("simple", "Simple"), ("advanced", "Advanced"), ("custom", "Custom"))

DEFAULTS_AT_START = {"simple": True, "custom": False}

_state = {"mode": "advanced", "on": frozenset(), "defaults": dict(DEFAULTS_AT_START), "sw": None}
_gates = []    # [_Gate]
_watchers = []  # [fn or weak method]
_holders = {}  # {name: (key, weak take, weak give)}: the values of keep()
_no_sw_kept = {}  # (the values put aside with no settings to keep them in: the tests)


def read(settings):
    """The settings' "features" as (mode, the keys in sight for Custom). Anything else in there reads as Advanced."""
    f = settings.get("features") if isinstance(settings, dict) else None
    f = f if isinstance(f, dict) else {}
    mode = f.get("mode") if f.get("mode") in ("simple", "advanced", "custom") else "advanced"
    on = f.get("on") if isinstance(f.get("on"), (list, tuple)) else ()
    return mode, frozenset(k for k in on if k in KEYS)


def read_defaults(settings):
    """{"simple": True, "custom": bool}: do hidden features use their default values, for each selection (Simple
    always; Custom as its tick box says)."""
    f = settings.get("features") if isinstance(settings, dict) else None
    d = f.get("defaults") if isinstance(f, dict) else None
    d = d if isinstance(d, dict) else {}
    custom = d["custom"] if isinstance(d.get("custom"), bool) else DEFAULTS_AT_START["custom"]
    return {"simple": True, "custom": custom}


def load(settings, sw=None):
    """The settings' selection becomes the one in use (the window, as it starts; sw: the switcher that keeps the
    values put aside)."""
    if sw is not None:
        _state["sw"] = sw
    mode, on = read(settings)
    _state["defaults"] = read_defaults(settings)
    _use(mode, on)


def first_start(settings):
    """A new install: Simple, unless the settings have a selection."""
    if isinstance(settings, dict) and "features" not in settings:
        settings["features"] = {"mode": "simple", "on": [], "defaults": dict(DEFAULTS_AT_START)}


def mode():
    return _state["mode"]


def keys_on():
    """The features in sight now."""
    if _state["mode"] == "advanced":
        return frozenset(KEYS)
    return _state["on"] if _state["mode"] == "custom" else frozenset()


def shown(key):
    return key in keys_on()


def defaults():
    """Do hidden features use their default values now (Advanced hides none)."""
    return _state["defaults"].get(_state["mode"], False)


def set_defaults(sw, on):
    """Custom's "Hidden features use their default values" ticked or cleared: kept, and every kept value follows
    (at once when Custom is in use)."""
    mode_now, keys = read(sw.s)
    d = read_defaults(sw.s)
    d["custom"] = bool(on)
    sw.s["features"] = {"mode": mode_now, "on": sorted(keys), "defaults": d}
    _state["sw"], _state["defaults"] = sw, d
    _use(_state["mode"], _state["on"])
    sw.save()


def choose(sw, new_mode, on=None, defaults=None):
    """You selected Simple, Advanced or Custom (on: Custom's ticks; None keeps the ones it had, and a first Custom
    starts from what was in sight; defaults: Custom's "Hidden features use their default values", None keeps it).
    Kept, and every gated part follows at once."""
    if on is not None:
        on = frozenset(on) & frozenset(KEYS)
    else:
        on = read(sw.s)[1]
        if new_mode == "custom" and not on:
            on = keys_on()
    d = read_defaults(sw.s)
    if defaults is not None:
        d["custom"] = bool(defaults)
    sw.s["features"] = {"mode": new_mode, "on": sorted(on), "defaults": d}
    _state["sw"], _state["defaults"] = sw, sw.s["features"]["defaults"]
    _use(new_mode, on)
    sw.save()


def _use(new_mode, on):
    _state["mode"], _state["on"] = new_mode, frozenset(on)
    for g in list(_gates):
        g.follow()
    settle(save=False)
    for ref in list(_watchers):
        fn = ref()
        if fn is None:
            _watchers.remove(ref)
            continue
        try:
            fn()
        except RuntimeError:  # (its window has gone)
            _watchers.remove(ref)


class _Gate:
    """One gated widget: wanted is what its page last asked for (shown or hidden); it's in sight only if its
    feature is too. The widget's own setVisible, show, hide and setHidden go through the gate (set on the widget
    itself: the page's code calls them; Qt's own showing of a window's children does not)."""

    def __init__(self, w, key):
        self.w, self.key = w, key
        self.wanted = not w.isHidden()
        self.real = w.setVisible
        w.setVisible = self.ask
        w.show = lambda: self.ask(True)
        w.hide = lambda: self.ask(False)
        w.setHidden = lambda hidden: self.ask(not hidden)
        w.destroyed.connect(lambda *_: _gates.remove(self) if self in _gates else None)
        _gates.append(self)
        self.follow()

    def ask(self, on):
        self.wanted = bool(on)
        self.real(self.wanted and shown(self.key))

    def follow(self):
        try:
            self.real(self.wanted and shown(self.key))
        except RuntimeError:  # (the widget has gone)
            if self in _gates:
                _gates.remove(self)


def gate(widget, key):
    """The widget shows only while the feature `key` does (and while its page wants it shown)."""
    if key not in KEYS:
        raise KeyError(key)
    if widget.parentWidget() is None:  # (a widget with no parent yet reads as hidden: gate it once it is placed)
        raise ValueError("gate a widget after it is placed")
    _Gate(widget, key)
    return widget


def wanted(widget):
    """Does the widget's page want it shown (whether or not its feature hides it): for a page's own layout sums."""
    g = next((g for g in _gates if g.w is widget), None)
    return g.wanted if g is not None else not widget.isHidden()


def gated_off(widget):
    """Is the widget out of sight because its feature is (the Guide leaves out a demo's action on such a control)."""
    g = next((g for g in _gates if g.w is widget), None)
    return g is not None and not shown(g.key)


def _kept():
    sw = _state["sw"]
    if sw is None:
        return _no_sw_kept
    if not isinstance(sw.s.get("features_kept"), dict):
        sw.s["features_kept"] = {}
    return sw.s["features_kept"]


def keep(name, key, take, give):
    """A value of the feature `key` (name: its own, and the value's key in the settings). take and give are bound
    methods, held weakly. It follows the feature now, and at each change of the selection."""
    if key not in KEYS:
        raise KeyError(key)
    _holders[name] = (key, weakref.WeakMethod(take), weakref.WeakMethod(give))
    settle([name])


def settle(names=None, save=True):
    """Each kept value follows the selection: hidden, with "Hidden features use their default values" ticked, the
    default in use and yours put aside (the first ones put aside stay, if a hidden value changed again out of
    sight); shown again, or the box cleared, yours back. The names that changed."""
    kept, changed = _kept(), []
    for name in list(names or _holders):
        key, take, give = _holders.get(name) or (None, None, None)
        take, give = take and take(), give and give()
        if take is None or give is None:
            _holders.pop(name, None)
            continue
        try:
            if defaults() and not shown(key):
                mine = take()
                if mine is not None:
                    kept.setdefault(name, mine)
                    changed.append(name)
            elif name in kept:
                give(kept.pop(name))
                changed.append(name)
        except RuntimeError:  # (its window has gone)
            _holders.pop(name, None)
    if changed and save and _state["sw"] is not None:
        _state["sw"].save()
    return changed


def forget(name, paths=None):
    """A value put aside is no longer yours to bring back: all of it, or these paths of its "values"."""
    kept = _kept()
    if name not in kept:
        return
    if paths is None:
        del kept[name]
    elif isinstance(kept[name], dict) and isinstance(kept[name].get("values"), dict):
        for p in paths:
            kept[name]["values"].pop(p, None)
    if _state["sw"] is not None:
        _state["sw"].save()


def watch(fn):
    """fn() after each change of the selection. A bound method is held weakly (its object may go)."""
    _watchers.append(weakref.WeakMethod(fn) if hasattr(fn, "__self__") else (lambda fn=fn: fn))
