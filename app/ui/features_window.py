"""Select features… (Settings › Features): Features' own list at its top (Simple, Advanced, Custom: the user,
2026-12-02, to change the selection or see what each shows without leaving the window), a tick box for each feature
(ui\\features.py's FEATURES) in the parts of the app, and in its last row "Hidden features use their default values"
(ui\\features.py's "defaults"), then Close. With Custom, a tick shows or hides its feature at once. With Simple or
Advanced the window shows what that selection does, and no box can be used (the user, 2026-12-02: a tick there
made the selection Custom, which was not clear): the line after the list says to select Custom. The last row's
box can be used with Simple and with Custom (the user, 2026-12-03: one tick for the two; some want Simple with
their own values kept). With Advanced it is gray: Advanced hides no feature."""
from PySide6.QtWidgets import QCheckBox, QDialog, QGroupBox, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from ui import features, help_window, placed
from ui.search_combo import SearchCombo
from ui.theme_sheet import CARD
from ui.window_parts import muted

# (the parts in three columns of about the same height: in two, the window was higher than a laptop's screen)
COLUMNS = (("Target and Measurement", "Graph", "Profiles"), ("EQ method", "Listen", "Settings"), ("Your result",))


class FeaturesWindow(QDialog):
    def __init__(self, parent, sw):
        super().__init__(parent)
        self.sw = sw
        self.setWindowTitle("Features")
        v = QVBoxLayout(self)
        v.setContentsMargins(CARD, CARD, CARD, CARD)
        v.setSpacing(12)
        top = placed(v, QHBoxLayout())
        top.addWidget(QLabel("Features"))
        self.combo = SearchCombo()  # (as Settings' own: the two show the same selection)
        for key, name in features.MODES:
            self.combo.addItem(name, key)
        self.combo.sort_items()
        self.combo.setAccessibleName("Features")
        self.combo.activated.connect(lambda _i: features.choose(self.sw, self.combo.currentData()))
        help_window.tag(self.combo, "#features")
        top.addWidget(self.combo)
        top.addSpacing(8)
        self.words = muted("")
        top.addWidget(self.words, 1)
        cols = placed(v, QHBoxLayout())
        cols.setSpacing(12)
        columns = [placed(cols, QVBoxLayout()) for _ in COLUMNS]
        self.boxes = {}
        for part in dict.fromkeys(g for _k, _n, g in features.FEATURES):
            box = QGroupBox(part)
            bl = QVBoxLayout(box)
            for key, name, group in features.FEATURES:
                if group == part:
                    c = QCheckBox(name)
                    c.toggled.connect(self.ticked)
                    help_window.tag(c, "#features")
                    bl.addWidget(c)
                    self.boxes[key] = c
            columns[next(i for i, parts in enumerate(COLUMNS) if part in parts)].addWidget(box)
        for col in columns:
            col.addStretch(1)
        foot = placed(v, QHBoxLayout())
        self.chk_defaults = QCheckBox("Hidden features use their default values")
        self.chk_defaults.toggled.connect(self.defaults_ticked)
        help_window.tag(self.chk_defaults, "#features-defaults")
        foot.addWidget(self.chk_defaults)
        foot.addStretch(1)
        close = QPushButton("Close")
        close.clicked.connect(self.accept)
        foot.addWidget(close)
        self._showing = False
        features.watch(self.show_selection)
        self.show_selection()

    def show_selection(self):
        """The window as the selection in use is: its list, each box's tick, and whether the boxes can be used."""
        mode, on = features.mode(), features.keys_on()
        custom = mode == "custom"
        self._showing = True  # (the ticks set here are not yours: ticked() leaves them)
        try:
            self.combo.setCurrentIndex(max(0, self.combo.findData(mode)))
            for key, c in self.boxes.items():
                c.setChecked(key in on)
                c.setEnabled(custom)
            self.chk_defaults.setChecked(features.defaults())
            self.chk_defaults.setEnabled(mode != "advanced")
        finally:
            self._showing = False
        self.words.setText("Tick the features to show" if custom else
                           f"{dict(features.MODES)[mode]} shows these features. To select your own, select Custom.")

    def ticked(self):
        if self._showing or features.mode() != "custom":  # (with Simple or Advanced its boxes can't be used)
            return
        features.choose(self.sw, "custom", [k for k, c in self.boxes.items() if c.isChecked()])

    def defaults_ticked(self, on):
        if not self._showing:
            features.set_defaults(self.sw, on)
