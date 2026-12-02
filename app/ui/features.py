"""Features (Settings): which of the app's less-used parts show. Simple shows the straight way (select files,
calculate, save or use, listen); Advanced shows every part; Custom is your own selection, a tick for each feature
(the user, 2026-12-02: "2 versions of the app", and a way to show any part you want). The split is in FEATURES.

Kept in the settings as "features": {"mode": "simple" | "advanced" | "custom", "on": [keys]} ("on" is read for
Custom only). With no such setting the app shows every part (Advanced): the settings of an earlier version, and the
tests. The first start of a new install writes Simple (first_start).

A hidden feature is only out of sight: what it did before stays (a target keeps its adjustments, a custom setting
its value).

- gate(widget, key): the widget shows only while its feature does. Its own showing and hiding go on as before (the
  page shows and hides many of its controls itself): the gate remembers what the page last asked for.
- watch(fn): fn() after each change, for the parts that are not one widget (a tab, a list's items, a menu's rows).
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
    ("manual", "Manually (make the EQ yourself)", "Make the EQ"),
    ("website", "The Website methods", "Make the EQ"),
    ("settings", "Settings and More settings", "Make the EQ"),
    ("queue", "Queue…", "Make the EQ"),
    ("presets", "Presets", "Make the EQ"),
    ("sliders", "Sliders", "Your result"),
    ("handles", "The handles on the EQ graph", "Your result"),
    ("retry", "Calculate from these filters", "Your result"),
    ("all_results", "All results…", "Your result"),
    ("compare", "Compare… and Keep to compare", "Your result"),
    ("report", "Report", "Your result"),
    ("use_5_min", "Use for 5 minutes on", "Your result"),
    ("update_profile", "Update a profile", "Your result"),
    ("sounds", "The other sounds and your audio file", "Listen"),
    ("two_ears", "Different in each ear", "Listen"),
    ("hide_names", "Hide the names", "Listen"),
    ("abx", "ABX test", "Listen"),
    ("edit_profile", "Edit in Make an EQ", "Profiles"),
    ("match_loudness", "The two Match loudness settings", "Settings"),
)
KEYS = tuple(k for k, _n, _g in FEATURES)
MODES = (("simple", "Simple"), ("advanced", "Advanced"), ("custom", "Custom"))

_state = {"mode": "advanced", "on": frozenset()}
_gates = []    # [_Gate]
_watchers = []  # [fn or weak method]


def read(settings):
    """The settings' "features" as (mode, the keys in sight for Custom). Anything else in there reads as Advanced."""
    f = settings.get("features") if isinstance(settings, dict) else None
    f = f if isinstance(f, dict) else {}
    mode = f.get("mode") if f.get("mode") in ("simple", "advanced", "custom") else "advanced"
    on = f.get("on") if isinstance(f.get("on"), (list, tuple)) else ()
    return mode, frozenset(k for k in on if k in KEYS)


def load(settings):
    """The settings' selection becomes the one in use (the window, as it starts)."""
    mode, on = read(settings)
    _use(mode, on)


def first_start(settings):
    """A new install: Simple, unless the settings have a selection."""
    if isinstance(settings, dict) and "features" not in settings:
        settings["features"] = {"mode": "simple", "on": []}


def mode():
    return _state["mode"]


def keys_on():
    """The features in sight now."""
    if _state["mode"] == "advanced":
        return frozenset(KEYS)
    return _state["on"] if _state["mode"] == "custom" else frozenset()


def shown(key):
    return key in keys_on()


def choose(sw, new_mode, on=None):
    """You selected Simple, Advanced or Custom (on: Custom's ticks; None keeps the ones it had, and a first Custom
    starts from what was in sight). Kept, and every gated part follows at once."""
    if on is not None:
        on = frozenset(on) & frozenset(KEYS)
    else:
        on = read(sw.s)[1]
        if new_mode == "custom" and not on:
            on = keys_on()
    sw.s["features"] = {"mode": new_mode, "on": sorted(on)}
    sw.save()
    _use(new_mode, on)


def _use(new_mode, on):
    _state["mode"], _state["on"] = new_mode, frozenset(on)
    for g in list(_gates):
        g.follow()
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


def watch(fn):
    """fn() after each change of the selection. A bound method is held weakly (its object may go)."""
    _watchers.append(weakref.WeakMethod(fn) if hasattr(fn, "__self__") else (lambda fn=fn: fn))
