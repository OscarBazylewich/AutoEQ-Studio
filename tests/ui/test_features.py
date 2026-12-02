"""Settings › Features (ui\\features.py): Simple, Advanced or Custom, a gated control shown only while its feature
is, and the Settings row with Select features…'s window (ui\\features_window.py). Make an EQ's own parts:
tests\\eq_screen\\test_features_page.py."""
import pytest
from PySide6.QtWidgets import QCheckBox, QLabel, QVBoxLayout, QWidget

from ui import features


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
    check("features: a new install starts on Simple, and a selection there stays",
          new == {"features": {"mode": "simple", "on": []}} and old["features"]["mode"] == "custom", (new, old))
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
          hidden and sw.s["features"] == {"mode": "simple", "on": []} and sw.saves == 1, sw.s)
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
          and sw.s["features"] == {"mode": "custom", "on": ["trace"]}, sw.s)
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
              and combo.currentData() == "custom" and sw.s["features"] == {"mode": "custom", "on": ["match_loudness"]},
              sw.s.get("features"))
        dlg.close()
        dlg.deleteLater()
    finally:
        if had is None:
            sw.s.pop("features", None)
        else:
            sw.s["features"] = had
        features.load(sw.s)
        win._show_features()
        win.show_page("devices", remember=False)
        qapp.processEvents()
