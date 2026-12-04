"""Make an EQ's values of hidden features (Settings › Features, ui\\features.py's keep): with "Hidden features use
their default values" ticked their values are the defaults, and yours are put aside until the feature shows again
(the user, 2026-12-02: values set in Advanced stayed in use on Simple, with no control to change them).

- Adjust…: the target adjustments.
- Settings and More settings: every value of their two forms, the automatic settings' tick box and your own values
  of them. What Your EQ app sets (app_values) is that app's, not the settings' default.
- The Website methods: the method (the one of Your EQ app).
- View, Y range, Channels and Files: the graph's views.

Each take or give only changes the values: the page shows them, saves them and works the curves out again once,
after all of them (kept_changed).
"""
import copy

from PySide6.QtCore import QSignalBlocker

from ui import features

GRAPH_DEFAULTS = {"view": "abs", "y": "auto", "channels": False}
# (the values that Your EQ app sets, EqPage.choose_app: a new app chosen while Settings is hidden takes their place)
APP_PATHS = ("best_fit.layout", "best_fit.bands.gain_min", "best_fit.bands.gain_max", "best_fit.bands.step")


class EqKept:
    def keep_values(self):
        """The page is ready: its values follow the features (now, and at each change of the selection)."""
        self._kept_dirty = False
        features.keep("eq adjust", "adjust", self._take_adjust, self._give_adjust)
        features.keep("eq settings", "settings", self._take_settings, self._give_settings)
        features.keep("eq method", "website", self._take_method, self._give_method)
        features.keep("eq graph", "graph_views", self._take_graph, self._give_graph)
        self.listen.keep_values()
        self.kept_changed()

    def kept_changed(self):
        """Values were put aside or came back: shown, saved, and the curves again."""
        if getattr(self, "_kept_dirty", False):
            self._kept_dirty = False
            self.changed(curves=True)

    def app_chosen(self):
        """Your EQ app chosen while its values of Settings are put aside: the new app's stay when Settings shows."""
        from eq import exports
        features.forget("eq settings", APP_PATHS + tuple("export." + f for f in exports.FORMATS))
        features.forget("eq method")

    def app_values(self):
        """{path: value}: what Your EQ app sets (choose_app); with none chosen yet, nothing (the settings' defaults)."""
        from eq import exports
        key = self.S.get("eq_app")
        if not key:
            return {}
        a = self.eq_app(key)
        out = {"mode": "site_sweep" if a and a["kind"] == "site" else "best_fit",
               "best_fit.layout": a["layout"] if a else "any"}
        if a and a["kind"] == "graphic":
            out.update({"best_fit.bands." + k: v for k, v in self.bands_of(a).items()})
        file = (a["file"] if a else None) or "apo"  # (as choose_app)
        out.update({"export." + f: f == file for f in exports.FORMATS})
        return out

    # ---------------------------------------------------------------- Adjust…
    def _take_adjust(self):
        d = self.meta["defaults"]["target_adjust"]
        if self.S["target_adjust"] == d:
            return None
        mine, self.S["target_adjust"] = self.S["target_adjust"], copy.deepcopy(d)
        self._kept_dirty = True
        return mine

    def _give_adjust(self, mine):
        d = self.meta["defaults"]["target_adjust"]
        if isinstance(mine, dict):
            self.S["target_adjust"] = dict(copy.deepcopy(d), **{k: v for k, v in mine.items() if k in d})
            self._kept_dirty = True

    # ---------------------------------------------------------------- Settings and More settings
    def _settings_paths(self):
        return [p for f in (self.settings.form, self.settings.adv_form) for p in f.fields]

    def _take_settings(self):
        """{"enabled", "manual", "values": {path: yours}}: only what differs from the defaults (an automatic value
        that the automatic settings fill is not yours)."""
        S, D, es = self.S, self.meta["defaults"], self.settings.eq_settings
        app, auto = self.app_values(), S["auto"]
        manual = [p for p in auto.get("manual") or [] if isinstance(p, str)]
        filled = set(self.settings.auto_paths) - set(manual) if auto.get("enabled") else set()
        default = lambda p: copy.deepcopy(app[p] if p in app else es.get_path(D, p))
        mine = {p: copy.deepcopy(es.get_path(S, p)) for p in self._settings_paths()
                if p not in filled and es.get_path(S, p) != default(p)}
        if not mine and not manual and bool(auto.get("enabled")) == bool(D["auto"]["enabled"]):
            return None
        for p in set(mine) | set(manual):
            es.set_path(S, p, default(p))
        was = {"enabled": bool(auto.get("enabled")), "manual": manual, "values": mine}
        S["auto"] = dict(auto, enabled=D["auto"]["enabled"], manual=[])
        self._kept_dirty = True
        return was

    def _give_settings(self, was):
        if not isinstance(was, dict):
            return
        S, es, paths = self.S, self.settings.eq_settings, set(self._settings_paths())
        for p, v in (was.get("values") or {}).items():
            if p in paths:
                es.set_path(S, p, copy.deepcopy(v))
        S["auto"] = dict(S["auto"], enabled=True,  # (values put aside by 1.7.14 or older may have them off)
                         manual=[p for p in was.get("manual") or [] if p in paths])
        self._kept_dirty = True

    # ---------------------------------------------------------------- the Website methods
    def _take_method(self):
        default = self.app_values().get("mode", self.meta["defaults"]["mode"])
        if self.S["mode"] == default:
            return None
        mine, self.S["mode"] = self.S["mode"], default
        self._kept_dirty = True
        return mine

    def _give_method(self, mine):
        if self.mode_combo.findData(mine) >= 0:
            self.S["mode"] = mine
            self._kept_dirty = True

    # ---------------------------------------------------------------- View, Y range, Channels and Files
    def _show_graph_options(self):
        g = dict(GRAPH_DEFAULTS, **(self.sw.s.get("graph") or {}))
        with QSignalBlocker(self.view_combo), QSignalBlocker(self.yrange_combo), QSignalBlocker(self.channels_chk):
            self.view_combo.setCurrentIndex(max(0, self.view_combo.findData(g["view"])))
            self.yrange_combo.setCurrentIndex(max(0, self.yrange_combo.findData(g["y"])))
            self.channels_chk.setChecked(bool(g["channels"]))

    def _take_graph(self):
        g = self.sw.s.get("graph") or {}
        mine = {k: g[k] for k, d in GRAPH_DEFAULTS.items() if k in g and g[k] != d}
        files = bool(getattr(self, "_files_off", None))
        if not mine and not files:
            return None
        self._files_off = set()  # (Files' ticks are for the files shown, not kept: all of them show)
        self.set_graph_option(**GRAPH_DEFAULTS)
        self._show_graph_options()
        return mine or None

    def _give_graph(self, mine):
        if isinstance(mine, dict):
            self.set_graph_option(**{k: v for k, v in mine.items() if k in GRAPH_DEFAULTS})
            self._show_graph_options()
