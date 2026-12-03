"""Settings › Features (ui\\features.py): Simple, Advanced or Custom, a gated control shown only while its feature
is, and the Settings row with Select features…'s window (ui\\features_window.py). Make an EQ's own parts:
tests\\eq_screen\\test_features_page.py."""
import pytest
from PySide6.QtWidgets import QCheckBox, QLabel, QVBoxLayout, QWidget

from ui import features


START = {"simple": True, "custom": False}  # (the tick of "Hidden features use their default values" at the start)


class _Sw:
    """A stand-in for the switcher: the settings and a count of the saves."""

    def __init__(self, s=None):
        self.s, self.saves = dict(s or {}), 0

    def save(self):
        self.saves += 1


@pytest.fixture(autouse=True)
def all_features_after():
    yield
    features.load({})  # (every part in sight again: the other tests' state)


def test_the_settings_selection(check):
    check("features: no setting, or one that isn't a selection, reads as Advanced",
          features.read({}) == ("advanced", frozenset()) and features.read({"features": "x"})[0] == "advanced"
          and features.read({"features": {"mode": "expert"}})[0] == "advanced", features.read({}))
    check("features: Custom's keys that aren't features are left out",
          features.read({"features": {"mode": "custom", "on": ["history", "nothing"]}})
          == ("custom", frozenset({"history"})), "")
    new, old = {}, {"features": {"mode": "custom", "on": ["trace"]}}
    features.first_start(new)
    features.first_start(old)
    check("features: a new install starts on Simple with the defaults for hidden features, and a selection there "
          "stays", new == {"features": {"mode": "simple", "on": [], "defaults": {"simple": True, "custom": False}}}
          and old["features"]["mode"] == "custom", (new, old))
    start = {"simple": True, "custom": False}
    check("features: with no choice kept for the values of hidden features, Simple uses the defaults and Custom "
          "keeps them (1.7.10's settings); a kept choice is read as it is, each selection its own",
          features.read_defaults({}) == start and features.read_defaults({"features": {"defaults": True}}) == start
          and features.read_defaults({"features": {"defaults": {"simple": False, "custom": True, "x": 1}}})
          == {"simple": False, "custom": True}
          and features.read_defaults({"features": {"defaults": {"custom": "yes"}}}) == start, "")
    names = [n for _k, n, _g in features.FEATURES]
    check("features: each feature has a key and a name of its own",
          len(set(features.KEYS)) == len(features.KEYS) == len(set(names)), "")


def test_a_gated_control_follows_its_feature(qapp, check):
    top = QWidget()
    lay = QVBoxLayout(top)
    a, b = QLabel("History", top), QCheckBox("Trace", top)
    lay.addWidget(a)
    lay.addWidget(b)
    features.gate(a, "history")
    features.gate(b, "trace")
    sw = _Sw()
    features.choose(sw, "simple")
    hidden = a.isHidden() and b.isHidden()
    check("features: Simple hides a gated control and keeps the selection in the settings",
          hidden and sw.s["features"] == {"mode": "simple", "on": [], "defaults": START} and sw.saves == 1, sw.s)
    b.hide()  # (the page's own: it wants it hidden)
    a.show()
    check("features: the page's own show changes nothing in sight while the feature is hidden",
          a.isHidden() and features.wanted(a) and not features.wanted(b) and features.gated_off(a), "")
    features.choose(sw, "advanced")
    check("features: Advanced shows the control again, and one that its page hid stays hidden",
          not a.isHidden() and b.isHidden() and not features.gated_off(a), (a.isHidden(), b.isHidden()))
    b.setVisible(True)
    features.choose(sw, "custom", ["trace", "nothing"])
    check("features: Custom shows only the ticked features", a.isHidden() and not b.isHidden()
          and sw.s["features"] == {"mode": "custom", "on": ["trace"], "defaults": START}, sw.s)
    features.choose(sw, "simple")
    features.choose(sw, "custom")
    check("features: Custom selected again has the ticks that it had", features.keys_on() == {"trace"},
          features.keys_on())
    calls = []
    features.watch(lambda: calls.append(features.mode()))
    features.choose(sw, "advanced")
    check("features: a watcher is called after a change", calls == ["advanced"], calls)
    try:
        features.gate(QLabel("no parent"), "history")
        refused = False
    except ValueError:
        refused = True
    check("features: a control with no parent yet is refused (it reads as hidden)", refused, "")
    top.deleteLater()


class _Value:
    """A value of a feature, as a page keeps one: 0 is its default."""

    def __init__(self, v=0):
        self.v = v

    def take(self):
        if self.v == 0:
            return None
        mine, self.v = self.v, 0
        return mine

    def give(self, mine):
        self.v = mine


def test_a_hidden_features_value_is_its_default(check):
    sw, a, b = _Sw(), _Value(7), _Value(0)
    features.choose(sw, "advanced")
    features.keep("test a", "history", a.take, a.give)
    features.keep("test b", "trace", b.take, b.give)
    check("kept values: a value of a feature in sight stays as it is", a.v == 7 and "features_kept" not in sw.s
          or sw.s.get("features_kept") == {}, sw.s)
    features.choose(sw, "simple")
    check("kept values: Simple, ticked at the start, puts the default in use and your value aside, in the settings; "
          "a default one is not put aside", (a.v, b.v) == (0, 0) and sw.s["features_kept"] == {"test a": 7}
          and sw.s["features"] == {"mode": "simple", "on": [], "defaults": START}, sw.s)
    a.v = 3  # (changed out of sight, as a History entry shown would)
    features.settle()
    check("kept values: a hidden value changed again is the default again, and the first one put aside stays",
          a.v == 0 and sw.s["features_kept"] == {"test a": 7}, sw.s)
    features.choose(sw, "custom", ["trace"])
    check("kept values: Custom, not ticked at the start, brings your value back, also for a feature that it hides",
          a.v == 7 and sw.s["features_kept"] == {} and not features.defaults(), sw.s)
    features.set_defaults(sw, True)
    check("kept values: Custom ticked puts the value of a feature that it hides aside; Simple's tick is its own",
          a.v == 0 and sw.s["features_kept"] == {"test a": 7}
          and sw.s["features"]["defaults"] == {"simple": True, "custom": True}, sw.s)
    features.set_defaults(sw, False)
    check("kept values: the box cleared brings your value back, with the feature still hidden",
          a.v == 7 and sw.s["features_kept"] == {}, sw.s)
    a.v = 3
    features.choose(sw, "simple")
    check("kept values: Simple still uses the defaults, with Custom's box cleared",
          a.v == 0 and sw.s["features_kept"] == {"test a": 3} and features.defaults(), sw.s)
    features.set_defaults(sw, False)
    features.choose(sw, "custom")
    features.choose(sw, "simple")
    check("kept values: Simple's cleared box is kept through another selection, and a hidden feature keeps the value "
          "it has", a.v == 3 and sw.s["features_kept"] == {} and not features.defaults()
          and sw.s["features"]["defaults"] == {"simple": False, "custom": False}, sw.s)
    features.set_defaults(sw, True)
    late = _Value(0)
    features.keep("test a", "history", late.take, late.give)  # (the page made again, at the next start)
    features.choose(sw, "advanced")
    check("kept values: a value put aside comes back at a later start too", late.v == 3, late.v)
    features.choose(sw, "simple")
    features.forget("test a")
    features.choose(sw, "advanced")
    check("kept values: a forgotten value does not come back", late.v == 0 and sw.s["features_kept"] == {}, sw.s)
    gone = _Value(5)
    features.keep("test gone", "history", gone.take, gone.give)
    del gone
    features.choose(sw, "simple")
    check("kept values: a value whose page has gone is passed over", "test gone" not in sw.s["features_kept"], sw.s)


def test_the_settings_row_and_the_window(devices_window, qapp, check):
    from ui.features_window import FeaturesWindow
    w = devices_window
    win, sw = w.win, w.sw
    had = sw.s.get("features")
    win.show_page("settings", remember=False)
    qapp.processEvents()
    try:
        combo = win.features_combo
        check("settings: Features shows Advanced with no selection kept, its choices A to Z",
              combo.currentData() == "advanced"
              and [combo.itemText(i) for i in range(combo.count())] == ["Advanced", "Custom", "Simple"],
              combo.currentText())
        combo.setCurrentIndex(combo.findData("simple"))
        combo.activated.emit(combo.currentIndex())
        qapp.processEvents()
        check("settings: Simple hides the two Match loudness settings, and the on/off hotkey stays (it is active)",
              not win.onoff_edit.isHidden() and win.chk_matched.parentWidget().isHidden()
              and win.chk_profiles.parentWidget().isHidden() and features.mode() == "simple", features.mode())
        dlg = FeaturesWindow(win, sw)
        dlg.show()
        qapp.processEvents()
        check("select features: a tick box for each feature, none ticked on Simple, all in sight",
              set(dlg.boxes) == set(features.KEYS) and not any(c.isChecked() for c in dlg.boxes.values())
              and all(c.isVisible() and c.height() >= c.sizeHint().height() for c in dlg.boxes.values()),
              [k for k, c in dlg.boxes.items() if c.height() < c.sizeHint().height()])
        dlg.boxes["match_loudness"].setChecked(True)
        qapp.processEvents()
        check("select features: a tick shows its feature at once, and Features reads Custom",
              not win.chk_matched.parentWidget().isHidden() and not win.chk_profiles.parentWidget().isHidden()
              and combo.currentData() == "custom"
              and sw.s["features"] == {"mode": "custom", "on": ["match_loudness"], "defaults": START},
              sw.s.get("features"))
        dlg.close()
        dlg.deleteLater()
        features.choose(sw, "advanced")
        was = sw.s.get("onoff_matched", True), bool(sw.s.get("profiles_matched"))
        sw.set("onoff_matched", False)
        sw.set_profiles_matched(True)
        box = win.chk_defaults
        check("settings: on Advanced the tick box for hidden features can't be used (nothing is hidden)",
              not box.isEnabled() and not box.isChecked(), (box.isEnabled(), box.isChecked()))
        features.choose(sw, "simple")
        qapp.processEvents()
        check("settings: on Simple the tick box can be used, ticked at the start, and a hidden setting is its default",
              box.isEnabled() and box.isChecked() and sw.s["onoff_matched"] is True, (box.isEnabled(), box.isChecked()))

        def said():
            dlg = FeaturesWindow(win, sw)
            words = [x.text() for x in dlg.findChildren(QLabel) if "Hidden features" in x.text()]
            dlg.deleteLater()
            return words[0] if words else ""
        box.setChecked(False)
        qapp.processEvents()
        check("settings: the box cleared is kept for Simple, your setting is back, and Select features…'s window says "
              "what hidden features do", sw.s["features"]["defaults"] == {"simple": False, "custom": False}
              and sw.s["onoff_matched"] is False and said().endswith("Hidden features keep their values."), said())
        box.setChecked(True)
        features.choose(sw, "custom", [])
        qapp.processEvents()
        check("settings: Custom has a tick of its own: not ticked while Simple's is, and a hidden setting keeps its "
              "value", box.isEnabled() and not box.isChecked() and sw.s["onoff_matched"] is False
              and sw.s["features"]["defaults"] == START, sw.s["features"])
        features.choose(sw, "simple")
        qapp.processEvents()
        check("settings: Simple again shows its tick, and the window says so",
              box.isChecked() and said().endswith("Hidden features use their default values."), said())
        check("settings: ticked, Match loudness's two settings are as at the start (the hotkey's on, the profiles' "
              "off), and yours aside", sw.s["onoff_matched"] is True and sw.s["profiles_matched"] is False
              and sw.s["features_kept"].get("match loudness") == {"onoff_matched": False, "profiles_matched": True},
              sw.s.get("features_kept"))
        features.choose(sw, "advanced")
        qapp.processEvents()
        check("settings: Advanced brings your two Match loudness settings back, in their tick boxes too",
              sw.s["onoff_matched"] is False and sw.s["profiles_matched"] is True and not win.chk_matched.isChecked()
              and win.chk_profiles.isChecked() and "match loudness" not in sw.s["features_kept"],
              (sw.s["onoff_matched"], sw.s["profiles_matched"]))
        sw.set("onoff_matched", was[0])
        sw.set_profiles_matched(was[1])
    finally:
        sw.s.pop("features_kept", None)
        if had is None:
            sw.s.pop("features", None)
        else:
            sw.s["features"] = had
        features.load(sw.s)
        win._show_features()
        win.show_page("devices", remember=False)
        qapp.processEvents()
