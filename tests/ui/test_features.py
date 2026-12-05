"""Settings › Features (ui\\features.py): Simple, Advanced or Custom, a gated control shown only while its feature
is, and the Settings row with Select features…'s window (ui\\features_window.py). Make an EQ's own parts:
tests\\eq_screen\\test_features_page.py."""
import pytest
from PySide6.QtWidgets import QCheckBox, QLabel, QVBoxLayout, QWidget

from ui import features


START = True  # (the tick of "Hidden features use their default values" at the start)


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
    # (Sliders was a feature until 2026-12-04, when the sliders became the filters' one view)
    check("features: a selection kept with Sliders still loads, without it",
          features.read({"features": {"mode": "custom", "on": ["sliders", "trace"]}})
          == ("custom", frozenset({"trace"})) and "sliders" not in features.KEYS, "")
    new, old = {}, {"features": {"mode": "custom", "on": ["trace"]}}
    features.first_start(new)
    features.first_start(old)
    check("features: a new install starts on Simple with the defaults for hidden features, and a selection there "
          "stays", new == {"features": {"mode": "simple", "on": [], "defaults": True}}
          and old["features"]["mode"] == "custom", (new, old))
    read = features.read_defaults
    check("features: the tick for the values of hidden features is read as kept, and is ticked with none kept",
          read({}) is True and read({"features": {"defaults": False}}) is False
          and read({"features": {"defaults": "yes"}}) is True, "")
    pair = {"simple": False, "custom": False}
    check("features: the pair of ticks that 1.7.11 to 1.7.13 kept reads as Custom's when Custom is the selection, "
          "else as ticked", read({"features": {"mode": "custom", "defaults": pair}}) is False
          and read({"features": {"mode": "custom", "defaults": {"custom": True}}}) is True
          and read({"features": {"mode": "simple", "defaults": pair}}) is True
          and read({"features": {"mode": "custom", "defaults": {"custom": "yes"}}}) is True, "")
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
    check("kept values: Custom, ticked as Simple was, keeps the value of a feature that it hides aside",
          a.v == 0 and sw.s["features_kept"] == {"test a": 7} and features.defaults(), sw.s)
    features.set_defaults(sw, False)
    check("kept values: the box cleared brings your value back, with the feature still hidden",
          a.v == 7 and sw.s["features_kept"] == {} and sw.s["features"]["defaults"] is False, sw.s)
    a.v = 3
    features.choose(sw, "simple")
    check("kept values: Simple, the box still cleared, keeps your value in use",
          a.v == 3 and sw.s["features_kept"] == {} and not features.defaults(), sw.s)
    features.set_defaults(sw, True)
    check("kept values: the box ticked while Simple is in use puts your value aside at once",
          a.v == 0 and sw.s["features_kept"] == {"test a": 3} and sw.s["features"]["defaults"] is True, sw.s)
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
        words = [x.text() for x in dlg.findChildren(QLabel) if "Custom" in x.text()]
        dlg.boxes["match_loudness"].setChecked(True)  # (as code: a click does nothing on a box that is off)
        qapp.processEvents()
        check("select features: on Simple no feature's box can be used, a tick changes nothing, and the first line "
              "says to select Custom; \"Hidden features use their default values\" can be used, ticked at the start",
              not any(c.isEnabled() for c in dlg.boxes.values()) and dlg.chk_defaults.isEnabled()
              and dlg.chk_defaults.isChecked() and features.mode() == "simple"
              and words == ["Simple shows these features. To select your own, select Custom."]
              and dlg.combo.currentData() == "simple", words)
        dlg.combo.setCurrentIndex(dlg.combo.findData("custom"))
        dlg.combo.activated.emit(dlg.combo.currentIndex())
        qapp.processEvents()
        check("select features: Custom selected in the window's own Features list: every box can be used at once, "
              "Settings' list follows; a first Custom starts from what Simple showed, \"Hidden features use their "
              "default values\" ticked as it was",
              all(c.isEnabled() and not c.isChecked() for c in dlg.boxes.values()) and dlg.chk_defaults.isEnabled()
              and dlg.chk_defaults.isChecked() and combo.currentData() == "custom" and features.mode() == "custom"
              and dlg.words.text() == "Tick the features to show", (sw.s.get("features"), dlg.words.text()))
        dlg.boxes["match_loudness"].setChecked(True)
        qapp.processEvents()
        check("select features: with Custom a tick shows its feature at once",
              not win.chk_matched.parentWidget().isHidden() and not win.chk_profiles.parentWidget().isHidden()
              and combo.currentData() == "custom"
              and sw.s["features"] == {"mode": "custom", "on": ["match_loudness"], "defaults": START},
              sw.s.get("features"))
        dlg.combo.setCurrentIndex(dlg.combo.findData("advanced"))
        dlg.combo.activated.emit(dlg.combo.currentIndex())
        qapp.processEvents()
        seen = (all(c.isChecked() and not c.isEnabled() for c in dlg.boxes.values()), dlg.words.text(),
                features.mode(), sw.s["features"]["on"])
        dlg.combo.setCurrentIndex(dlg.combo.findData("custom"))
        dlg.combo.activated.emit(dlg.combo.currentIndex())
        qapp.processEvents()
        back = [k for k, c in dlg.boxes.items() if c.isChecked()]
        check("select features: Advanced selected in the window shows every feature ticked, none to use; Custom "
              "again has its own ticks",
              seen == (True, "Advanced shows these features. To select your own, select Custom.", "advanced",
                       ["match_loudness"]) and back == ["match_loudness"] and features.mode() == "custom", (seen, back))
        dlg.close()
        dlg.deleteLater()
        features.choose(sw, "advanced")
        was = sw.s.get("onoff_matched", True), bool(sw.s.get("profiles_matched"))
        sw.set("onoff_matched", False)
        sw.set_profiles_matched(True)
        check("settings: the tick box for hidden features is not in Settings (Select features…'s window has it)",
              not hasattr(win, "chk_defaults"), "")
        features.choose(sw, "simple")
        qapp.processEvents()
        check("settings: on Simple a hidden setting is its default", sw.s["onoff_matched"] is True, sw.s["onoff_matched"])
        dlg = FeaturesWindow(win, sw)
        box = dlg.chk_defaults
        box.setChecked(False)
        qapp.processEvents()
        check("select features: \"Hidden features use their default values\" cleared on Simple is kept, Simple stays, "
              "and your hidden setting comes back", box.text() == "Hidden features use their default values"
              and features.mode() == "simple" and sw.s["features"]["defaults"] is False
              and sw.s["onoff_matched"] is False, sw.s["features"])
        features.choose(sw, "custom", [])
        qapp.processEvents()
        check("select features: Custom has the same tick: not ticked, your setting in use",
              box.isEnabled() and not box.isChecked() and sw.s["onoff_matched"] is False, sw.s["features"])
        box.setChecked(True)
        qapp.processEvents()
        check("select features: the box ticked on Custom is kept, and a hidden setting is its default",
              features.mode() == "custom" and sw.s["features"]["defaults"] is True and sw.s["features"]["on"] == []
              and sw.s["onoff_matched"] is True, sw.s["features"])
        dlg.deleteLater()
        features.choose(sw, "advanced")
        dlg = FeaturesWindow(win, sw)
        check("select features: on Advanced every feature shows ticked and no box can be used: the last row's box "
              "shows its tick, gray (Advanced hides nothing)",
              all(c.isChecked() and not c.isEnabled() for c in dlg.boxes.values())
              and not dlg.chk_defaults.isEnabled() and dlg.chk_defaults.isChecked(), "")
        dlg.combo.setCurrentIndex(dlg.combo.findData("simple"))
        dlg.combo.activated.emit(dlg.combo.currentIndex())
        qapp.processEvents()
        check("select features: Simple selected again in the window: the last row's box can be used at once",
              dlg.chk_defaults.isEnabled() and dlg.chk_defaults.isChecked(), "")
        features.choose(sw, "advanced")
        dlg.deleteLater()
        features.choose(sw, "simple")
        qapp.processEvents()
        check("settings: Simple again: Match loudness's two settings are as at the start (the hotkey's on, the profiles' "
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

