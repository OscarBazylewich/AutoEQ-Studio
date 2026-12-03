"""Select features… (Settings › Features): a tick box for each feature (ui\\features.py's FEATURES), in the parts of
the app. A tick shows or hides its feature at once, and Features then reads Custom. Close closes the window."""
from PySide6.QtWidgets import QCheckBox, QDialog, QGroupBox, QHBoxLayout, QPushButton, QVBoxLayout

from ui import features, help_window, placed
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
        # (what a hidden feature's values do: as Settings' tick box "Hidden features use their default values" says)
        words = muted("Tick the features to show. " + ("Hidden features use their default values."
                                                        if features.defaults() else "Hidden features keep their values."))
        words.setWordWrap(True)
        v.addWidget(words)
        cols = placed(v, QHBoxLayout())
        cols.setSpacing(12)
        columns = [placed(cols, QVBoxLayout()) for _ in COLUMNS]
        self.boxes = {}
        on = features.keys_on()
        for part in dict.fromkeys(g for _k, _n, g in features.FEATURES):
            box = QGroupBox(part)
            bl = QVBoxLayout(box)
            for key, name, group in features.FEATURES:
                if group == part:
                    c = QCheckBox(name)
                    c.setChecked(key in on)
                    c.toggled.connect(self.ticked)
                    help_window.tag(c, "#features")
                    bl.addWidget(c)
                    self.boxes[key] = c
            columns[next(i for i, parts in enumerate(COLUMNS) if part in parts)].addWidget(box)
        for col in columns:
            col.addStretch(1)
        foot = placed(v, QHBoxLayout())
        foot.addStretch(1)
        close = QPushButton("Close")
        close.clicked.connect(self.accept)
        foot.addWidget(close)

    def ticked(self):
        features.choose(self.sw, "custom", [k for k, c in self.boxes.items() if c.isChecked()])
