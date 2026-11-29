"""The app's stylesheet (Qt's style rules for every kind of control) in small named parts, in the order they
apply (when two rules style the same thing, the later one wins: the order matters). sheet(t, img) joins them into
the one text theme.apply() gives the whole app: t is the colours in use (theme.tokens()), img the paths of the
pictures a stylesheet needs as files (theme.py draws them in t's colours: "tick", Windows 11's chevrons "chevron"
(down), "chevron_up" and "chevron_right", and the accent's small bars that mark what's chosen, "pill_h" under a
screen's name, "pill_v" beside a row). Each part styles one kind of control, so a new look for one kind changes one
part. Nothing is imported here.

The look is Windows 11's (Fluent, 2026-10-23, the user's choice from pictures): its type sizes (10.5 pt text),
4 px corners on controls and 8 px on cards, thin borders with a slightly darker bottom edge, fills that change when
pointed at, the accent (Windows' own colour) on the main action, ticks and what's chosen.
"""

FONT = 10.5   # (pt: Fluent's body text, 14 px)
PAD = (5, 11)  # (a control's padding, up and down / sideways: 32 px tall with the text)
CARD = 16     # (a card's inset: its title and its content start this far inside its border, as Windows 11's cards)
LAYOUT = 9    # (the margin Qt's own layouts keep inside a widget when the code doesn't set one: a card's padding is
#               CARD less this, so its content starts at CARD too)


def veil(colour, alpha):
    """A colour (#rrggbb) made see-through, as #aarrggbb: alpha "0f" is about 6 %, "0a" 4 %. Windows 11 fills a quiet
    button with the text's colour laid over whatever is under it, so it shows on a card, on a row pointed at and on a
    chosen row alike (an opaque fill was a pointed-at row's own colour, and nearly a chosen row's)."""
    return f"#{alpha}{colour.lstrip('#')}"


def base_and_tooltips(t, img):
    """The windows' background (the main window's left clear while it shows Windows 11's Mica: mica=true, set by
    ui\\window.py), the text, tooltips."""
    return f"""
    QMainWindow, QDialog {{ background: {t['bg']}; }}
    QMainWindow[mica="true"] {{ background: transparent; }}
    QWidget {{ color: {t['ink']}; font-size: {FONT}pt; }}
    QToolTip {{ background: {t['menu']}; color: {t['ink']}; border: 1px solid {t['stroke']}; border-radius: 4px;
        padding: 5px 8px; }}
"""


def cards_and_group_boxes(t, img):
    """Cards: a QGroupBox (its title the card's heading) or a frame with card=true; a warning card (card="warn");
    the labels on them. A QGroupBox's title and content start CARD inside its border (its padding is CARD less the
    margin Qt's layout adds; Qt centres the title in a place a space wider than its words: half a space less); its
    title is drawn in the box's own font (Qt doesn't size ::title), 12 pt (16 px) as a fold's title and the graph's,
    while what's on it keeps 10.5 pt (the QWidget rule): one height for each type of title (the UI audit, 2026-11-08:
    a card's title, then the titles in a card, 14 px bold). A card frame's padding leaves 4 px for its code's own layout margin (the trial bar's, a
    fold's)."""
    return f"""
    QGroupBox, QFrame[card="true"] {{ background: {t['card']}; border: 1px solid {t['line']}; border-radius: 8px; }}
    QGroupBox {{ margin-top: 0px; padding: {CARD + 26}px {CARD - LAYOUT}px {CARD}px {CARD - LAYOUT}px;
        font-size: {FONT + 1.5}pt; font-weight: 600; }}
    QGroupBox::title {{ subcontrol-origin: padding; subcontrol-position: top left; left: {CARD - 2}px;
        top: {CARD - 3}px; color: {t['ink']}; }}
    QFrame[card="true"] {{ padding: {CARD - 4}px; }}
    QFrame[card="warn"] {{ background: {t['warn_bg']}; border: 1px solid {t['line']}; border-radius: 8px;
        padding: 8px; }}
    QGroupBox QLabel, QFrame[card] QLabel {{ background: transparent; font-weight: 400; }}
    QFrame[card] QLabel[role="heading"] {{ font-weight: 600; }}
"""


def text_roles(t, img):
    """Text roles (QLabel's role): a screen's title, a card's title in a card frame (heading: 16 px bold, as a group
    box's), muted, warn, good, a chip, the brand; small=true: 12 px (a row's second line, as the device list's). A label with padding gets
    no indent of Qt's own (half an "x" more at its left: a chip's words sat off its middle)."""
    return f"""
    QLabel[role="title"] {{ font-family: "Segoe UI Variable Display"; font-size: 20pt; font-weight: 600; }}
    QLabel[role="muted"] {{ color: {t['muted']}; }}
    QLabel[role="warn"] {{ color: {t['warn']}; }}
    QLabel[role="good"] {{ color: {t['good']}; }}
    QLabel[role="chip"] {{ background: {t['subtle']}; border: 1px solid {t['stroke']}; border-radius: 4px;
        padding: 2px 8px; qproperty-indent: 0; }}
    QLabel[role="brand"] {{ font-family: "Segoe UI Variable Display"; font-size: 12pt; font-weight: 600; }}
    QLabel[role="heading"] {{ font-size: {FONT + 1.5}pt; font-weight: 600; }}
    QLabel[small="true"] {{ font-size: {FONT * 12 / 14:.2f}pt; }}
    QFrame#bubble QLabel {{ background: transparent; }}
    QToolButton#infoMark {{ padding: 2px; border-radius: 4px; }}
"""


def buttons(t, img):
    """Buttons: plain, pointed at, pressed, unavailable, checked (the accent), the one main action of a card
    (primary=true: the accent), a quiet one (quiet=true: no fill until pointed at, as a row's ✕; then the text's
    colour at 6 %, 4 % pressed, laid over what's under it, veil(): it shows on a pointed-at or chosen row too), and a
    button with a menu (Use on device, Add a profile …: Windows 11's chevron at its right, with room before it; Qt
    gives the button that much more width)."""
    return f"""
    QPushButton, QToolButton {{ background: {t['field']}; border: 1px solid {t['stroke']};
        border-bottom-color: {t['stroke_bottom']}; border-radius: 4px; padding: {PAD[0]}px {PAD[1]}px; }}
    QPushButton:hover, QToolButton:hover {{ background: {t['field_hover']}; }}
    QPushButton:pressed, QToolButton:pressed {{ background: {t['field_press']}; color: {t['ink2']};
        border-bottom-color: {t['stroke']}; }}
    QPushButton:disabled, QToolButton:disabled {{ background: {t['field_disabled']}; color: {t['disabled']};
        border-color: {t['stroke']}; }}
    QPushButton:checked {{ background: {t['accent']}; color: {t['on_accent']}; border-color: {t['accent']};
        border-bottom-color: {t['accent_bottom']}; }}
    QPushButton:checked:hover {{ background: {t['accent_hover']}; }}
    QPushButton[primary="true"] {{ background: {t['accent']}; color: {t['on_accent']}; border: 1px solid {t['accent']};
        border-bottom-color: {t['accent_bottom']}; }}
    QPushButton[primary="true"]:hover {{ background: {t['accent_hover']}; }}
    QPushButton[primary="true"]:pressed {{ background: {t['accent_press']}; }}
    QPushButton[primary="true"]:disabled {{ background: {t['accent_disabled']}; border-color: {t['accent_disabled']};
        color: {t['on_accent_disabled']}; }}
    QPushButton[quiet="true"], QToolButton[quiet="true"] {{ background: transparent; border: 1px solid transparent;
        color: {t['ink2']}; }}
    QPushButton[quiet="true"]:hover, QToolButton[quiet="true"]:hover {{ background: {veil(t['ink'], '0f')};
        color: {t['ink']}; }}
    QPushButton[quiet="true"]:pressed, QToolButton[quiet="true"]:pressed {{ background: {veil(t['ink'], '0a')};
        color: {t['ink2']}; }}
    QPushButton[quiet="true"]:disabled, QToolButton[quiet="true"]:disabled {{ background: transparent;
        color: {t['disabled']}; }}
    QPushButton::menu-indicator {{ image: url({img['chevron']}); subcontrol-origin: padding;
        subcontrol-position: center right; width: 16px; height: 12px; right: 6px; }}
    QPushButton[nochevron="true"]::menu-indicator {{ image: none; width: 0px; }}
    QPushButton[nochevron="true"] {{ padding-left: 6px; padding-right: 6px; }}
"""


def top_bar(t, img):
    """The top bar: its screens' buttons (nav=true: the one shown has the accent's bar under it; the same look for the
    tabs in a card, flush=true: their words start at the left edge of the labels under them, the UI audit), Online
    (online=true: filled while on), the bar itself (clear, on the window's background or its Mica, as Windows 11's
    own), the lines between its groups (vline=true), and Minimize, Maximize and Close at its right end (it is the title bar:
    ui\\titlebar.py; Close red when the pointer is on it, as Windows 11's; Maximize's look set by the native part
    while the pointer is on it, nc="hover" / "down", as Windows then sends the window no mouse events)."""
    return f"""
    QPushButton[nav="true"] {{ background-color: transparent; border: none; border-radius: 4px;
        padding: 6px 12px 8px 12px; color: {t['ink2']}; }}
    QPushButton[nav="true"]:hover {{ background-color: {t['subtle_hover']}; color: {t['ink']}; }}
    QPushButton[nav="true"]:pressed {{ background-color: {t['subtle_press']}; }}
    QPushButton[nav="true"]:checked {{ color: {t['ink']}; background-color: transparent;
        background-image: url({img['pill_h']}); background-position: bottom center; background-repeat: no-repeat; }}
    QPushButton[nav="true"]:checked:hover {{ background-color: {t['subtle_hover']}; }}
    QPushButton[nav="true"][flush="true"] {{ padding-left: 0px; padding-right: 0px; }}
    QPushButton[online="true"] {{ border-radius: 14px; padding: 4px 12px; }}
    QPushButton[online="true"]:checked {{ background: {t['pill']}; color: {t['good']}; border-color: {t['good']}; }}
    QFrame[topbar="true"] {{ background: transparent; border: none; }}
    QFrame[vline="true"] {{ background: {t['stroke']}; border: none; }}
    QToolButton#caption_min, QToolButton#caption_max, QToolButton#caption_close {{ background: transparent;
        border: none; border-radius: 0px; padding: 0px; color: {t['ink']}; }}
    QToolButton#caption_min:hover, QToolButton#caption_max:hover, QToolButton#caption_max[nc="hover"] {{
        background: {t['subtle_hover']}; }}
    QToolButton#caption_min:pressed, QToolButton#caption_max:pressed, QToolButton#caption_max[nc="down"] {{
        background: {t['subtle_press']}; }}
    QToolButton#caption_close:hover {{ background: #c42b1c; color: #ffffff; }}
    QToolButton#caption_close:pressed {{ background: #c83c31; color: #ffffff; }}
"""


def inputs(t, img):
    """Drop-downs, text and number boxes, the hotkey box, and a drop-down's open list. A text box has a darker line
    under it, the accent's when typing in it. A drop-down's list has one look, short or long (one with its search box,
    #searchPopup: ui\\search_combo.py): on the menus' colour in a thin border with 8 px corners (the short list draws
    it itself; the long one's list inside its frame is without one), its rows as the lists' (filled when pointed at;
    the chosen one filled, the accent's bar beside it), and both open under the drop-down (combobox-popup: 0, Qt's
    list rather than Fusion's menu-like one, which drew a frame of its own around the list)."""
    return f"""
    QComboBox, QLineEdit, QSpinBox, QDoubleSpinBox, QKeySequenceEdit {{ background: {t['field']};
        border: 1px solid {t['stroke']}; border-radius: 4px; padding: {PAD[0]}px {PAD[1] - 3}px; }}
    QLineEdit, QSpinBox, QDoubleSpinBox, QKeySequenceEdit {{ border-bottom: 1px solid {t['strong']}; }}
    QComboBox {{ border-bottom-color: {t['stroke_bottom']}; padding-right: 26px; combobox-popup: 0; }}
    QComboBox:hover, QLineEdit:hover, QSpinBox:hover, QDoubleSpinBox:hover {{ background: {t['field_hover']}; }}
    QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QKeySequenceEdit:focus {{ background: {t['field_focus']};
        border-bottom: 2px solid {t['accent']}; padding-bottom: {PAD[0] - 1}px; }}
    QComboBox::drop-down {{ subcontrol-origin: padding; subcontrol-position: center right; width: 26px; border: none; }}
    QComboBox::down-arrow {{ image: url({img['chevron']}); width: 12px; height: 12px; }}
    QSpinBox::up-button, QDoubleSpinBox::up-button {{ subcontrol-origin: border; subcontrol-position: top right;
        width: 22px; border: none; background: transparent; }}
    QSpinBox::down-button, QDoubleSpinBox::down-button {{ subcontrol-origin: border; subcontrol-position: bottom right;
        width: 22px; border: none; background: transparent; }}
    QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{ image: url({img['chevron_up']}); width: 9px; height: 9px; }}
    QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{ image: url({img['chevron']}); width: 9px; height: 9px; }}
    QComboBox:disabled, QLineEdit:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled {{
        background: {t['field_disabled']}; color: {t['disabled']}; border-color: {t['stroke']}; }}
    QComboBox QAbstractItemView, QWidget#searchPopup {{ background: {t['menu']}; border: 1px solid {t['stroke']};
        border-radius: 8px; }}
    QComboBox QAbstractItemView {{ padding: 4px; selection-background-color: {t['sel']};
        selection-color: {t['sel_ink']}; outline: none; }}
    QComboBox QAbstractItemView::item {{ padding: 7px 8px; border-radius: 4px; }}
    QComboBox QAbstractItemView::item:hover {{ background: {t['subtle_hover']}; }}
    QComboBox QAbstractItemView::item:selected {{ background: {t['sel']}; color: {t['sel_ink']};
        background-image: url({img['pill_v']}); background-position: center left; background-repeat: no-repeat; }}
    QWidget#searchPopup QListWidget {{ background: transparent; border: none; padding: 0px; }}
"""


def lists_and_tables(t, img):
    """Lists and tables, their rows (pointed at, chosen: in lists a quiet fill and the accent's bar beside the chosen
    row, as Windows 11's; in tables, which have no bar, File Explorer's accent-tinted fill: the quiet one was hard to
    see in dark, 2026-10-27), and a table's column headings. A list whose rows hold controls of their own (setItemWidget:
    Find…'s) sets its rows' padding itself: Qt puts those controls inside this 7 px padding, which cuts them."""
    return f"""
    QListWidget, QTableWidget {{ background: {t['card']}; border: 1px solid {t['line']}; border-radius: 8px;
        alternate-background-color: {t['alt_row']}; gridline-color: {t['line']}; outline: none; }}
    QListWidget::item {{ padding: 7px 8px; border-radius: 4px; }}
    QListWidget::item:hover {{ background: {t['subtle_hover']}; }}
    QListWidget::item:selected {{ background: {t['sel']}; color: {t['sel_ink']}; }}
    QTableWidget::item:selected {{ background: {t['accent_soft']}; color: {t['ink']}; }}
    QListWidget::item:selected {{ background-image: url({img['pill_v']}); background-position: center left;
        background-repeat: no-repeat; }}
    QHeaderView::section {{ background: {t['card']}; color: {t['ink2']}; border: none;
        border-bottom: 1px solid {t['line']}; padding: 6px 8px; font-weight: 600; }}
"""


def progress_and_sliders(t, img):
    """Progress bars (Windows 11's thin line) and sliders (across and up: a round thumb with the accent inside)."""
    groove = f"background: {t['strong']}; border-radius: 2px;"
    thumb = (f"border: 1px solid {t['stroke']}; border-radius: 10px; background: qradialgradient(cx:0.5, cy:0.5, "
             f"radius:0.5, fx:0.5, fy:0.5, stop:0 {t['accent']}, stop:0.48 {t['accent']}, stop:0.56 {t['thumb']}, "
             f"stop:1 {t['thumb']});")
    return f"""
    QProgressBar {{ background: {t['track']}; border: none; border-radius: 2px; max-height: 4px; min-height: 4px; }}
    QProgressBar::chunk {{ background: {t['accent']}; border-radius: 2px; }}
    QSlider::groove:horizontal {{ height: 4px; {groove} }}
    QSlider::sub-page:horizontal {{ background: {t['accent']}; border-radius: 2px; }}
    QSlider::handle:horizontal {{ width: 18px; height: 18px; margin: -8px 0; {thumb} }}
    QSlider::groove:vertical {{ width: 4px; {groove} }}
    QSlider::sub-page:vertical, QSlider::add-page:vertical {{ {groove} }}
    QSlider::handle:vertical {{ width: 18px; height: 18px; margin: 0 -8px; {thumb} }}
    QSlider::handle:horizontal:disabled, QSlider::handle:vertical:disabled {{ background: {t['field_disabled']}; }}
"""


def scroll_areas_and_menus(t, img):
    """Scroll areas and their thin scroll bars, splitters, the status bar and menus. A menu's item that can't be chosen
    is a note in this app ("No presets yet: …", "Calculate first", the tray's device playing): in the muted colour,
    readable (4.5:1), not the unavailable grey. A submenu's arrow is Windows 11's chevron. A menu's default item (the
    tray's Open AutoEQ Studio: the icon's own click) in semibold, as Windows marks it (a stylesheet's menu item drops
    Qt's own bold). The chosen one of a group (an exclusive QActionGroup: the tray's EQs) has a dot, as Windows 11's
    menus; any other ticked item keeps Qt's check mark (UI-RULES 33). The square where two scroll bars meet is
    transparent (it had Qt's default colour)."""
    dot = lambda c: (f"qradialgradient(cx:0.5, cy:0.5, radius:0.5, fx:0.5, fy:0.5, stop:0 {c}, stop:0.42 {c}, "
                     "stop:0.5 transparent, stop:1 transparent)")
    return f"""
    QScrollArea {{ background: transparent; border: none; }}
    QScrollArea > QWidget > QWidget {{ background: transparent; }}
    QSplitter::handle {{ background: transparent; }}
    QStatusBar {{ color: {t['ink2']}; }}
    QMenu {{ background: {t['menu']}; border: 1px solid {t['stroke']}; padding: 4px; }}
    QMenu::item {{ padding: 6px 28px 6px 12px; border-radius: 4px; }}
    QMenu::item:selected {{ background: {t['sel']}; color: {t['sel_ink']}; }}
    QMenu::item:disabled {{ color: {t['muted']}; }}
    QMenu::item:default {{ font-weight: 600; }}
    QMenu::right-arrow {{ image: url({img['chevron_right']}); width: 12px; height: 12px; right: 8px; }}
    QMenu::separator {{ height: 1px; background: {t['stroke']}; margin: 4px 0; }}
    QMenu::indicator:exclusive:checked {{ width: 14px; height: 14px; background: {dot(t['ink'])}; }}
    QMenu::indicator:exclusive:checked:selected {{ background: {dot(t['sel_ink'])}; }}
    QScrollBar:vertical {{ background: transparent; width: 12px; margin: 0; }}
    QScrollBar::handle:vertical {{ background: {t['scroll']}; border-radius: 3px; min-height: 32px; margin: 2px 3px; }}
    QScrollBar:horizontal {{ background: transparent; height: 12px; margin: 0; }}
    QScrollBar::handle:horizontal {{ background: {t['scroll']}; border-radius: 3px; min-width: 32px; margin: 3px 2px; }}
    QScrollBar::handle:hover {{ background: {t['scroll_hover']}; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ width: 0px; height: 0px; border: none; background: none; }}
    QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}
    QAbstractScrollArea::corner {{ background: transparent; }}
"""


def settings_boxes(t, img):
    """Settings boxes: a value that isn't one (bad=true), the many-line text box, a setting's “automatic” / “custom ↺”
    tag (tag=true: “automatic” is gray words with no edge, as it can't be clicked; “custom ↺” a button), section
    headings (in line with the labels under them: no indent of Qt's own), folds (fold=true: ui\\forms.py's Fold,
    e.g. Make the EQ's Settings; sub=true: a fold inside a card; Windows 11's chevron, right when closed and down when
    open, its place starting where the button does, so in line with the card's content, and a fill when pointed at,
    as Windows 11's expanders)."""
    return f"""
    QLineEdit[bad="true"], QPlainTextEdit[bad="true"] {{ border: 1px solid {t['err']}; border-bottom: 2px solid {t['err']};
        background: {t['field']}; }}
    QPlainTextEdit {{ background: {t['field']}; border: 1px solid {t['stroke']}; border-bottom: 1px solid {t['strong']};
        border-radius: 4px; padding: 4px; }}
    QToolButton[tag="true"] {{ background: transparent; color: {t['muted']}; border: 1px solid transparent;
        border-radius: 10px; padding: 1px 8px; font-size: {FONT - 1.5}pt; }}
    QToolButton[tag="true"]:enabled {{ background: {t['accent_soft']}; color: {t['accent_text']};
        border-color: {t['accent_soft_line']}; }}
    QLabel[role="section"] {{ color: {t['ink']}; font-size: {FONT}pt; font-weight: 600; padding-top: 6px;
        qproperty-indent: 0; }}
    QGroupBox QLabel[role="section"], QFrame[card] QLabel[role="section"] {{ font-weight: 600; }}
    QToolButton[fold="true"] {{ background: transparent; border: none; border-radius: 4px; font-size: {FONT + 1.5}pt;
        font-weight: 600; padding: 6px 8px 6px 0px; }}
    QToolButton[fold="true"][sub="true"] {{ font-size: {FONT}pt; font-weight: 600; }}
    QToolButton[fold="true"]:hover {{ background: {t['subtle_hover']}; }}
    QToolButton[fold="true"]:pressed {{ background: {t['subtle_press']}; }}
    QToolButton[fold="true"]::right-arrow {{ image: url({img['chevron_right']}); padding-right: 6px; }}
    QToolButton[fold="true"]::down-arrow {{ image: url({img['chevron']}); padding-right: 6px; }}
"""


def check_boxes(t, img):
    """Check boxes and round choice buttons (the accent when ticked; gray when they are off, ticked or not, as Windows
    11's: an off tick box in the accent looked as one you can use), and the tick boxes in lists and trees."""
    return f"""
    QCheckBox, QRadioButton {{ background: transparent; spacing: 8px; }}
    QCheckBox::indicator, QRadioButton::indicator {{ width: 18px; height: 18px; background: {t['check_fill']};
        border: 1px solid {t['strong']}; }}
    QCheckBox::indicator {{ border-radius: 4px; }}
    QRadioButton::indicator {{ border-radius: 10px; }}
    QCheckBox::indicator:hover, QRadioButton::indicator:hover {{ background: {t['check_hover']}; }}
    QCheckBox::indicator:checked {{ background: {t['accent']}; border-color: {t['accent']}; image: url({img['tick']}); }}
    QCheckBox::indicator:checked:hover {{ background: {t['accent_hover']}; border-color: {t['accent_hover']}; }}
    QRadioButton::indicator:checked {{ border: 1px solid {t['accent']}; background: qradialgradient(cx:0.5, cy:0.5,
        radius:0.5, fx:0.5, fy:0.5, stop:0 {t['on_accent']}, stop:0.36 {t['on_accent']}, stop:0.46 {t['accent']},
        stop:1 {t['accent']}); }}
    QTreeView::indicator, QListView::indicator {{ width: 16px; height: 16px; background: {t['check_fill']};
        border: 1px solid {t['strong']}; border-radius: 4px; }}
    QTreeView::indicator:checked, QListView::indicator:checked {{ background: {t['accent']}; border-color: {t['accent']};
        image: url({img['tick']}); }}
    QTreeView::indicator:indeterminate {{ background: {t['accent']}; border-color: {t['accent']}; }}
    QRadioButton:disabled, QCheckBox:disabled {{ color: {t['disabled']}; }}
    QCheckBox::indicator:disabled, QRadioButton::indicator:disabled {{ background: {t['field_disabled']};
        border-color: {t['disabled']}; }}
    QCheckBox::indicator:checked:disabled {{ background: {t['disabled']}; border-color: {t['disabled']};
        image: url({img['tick']}); }}
    QRadioButton::indicator:checked:disabled {{ border: 1px solid {t['disabled']}; background: qradialgradient(cx:0.5,
        cy:0.5, radius:0.5, fx:0.5, fy:0.5, stop:0 {t['field_disabled']}, stop:0.36 {t['field_disabled']},
        stop:0.46 {t['disabled']}, stop:1 {t['disabled']}); }}
"""


def focus_frame(t, img):
    """Push buttons, tick boxes and round buttons without Fusion's own focus box (a faint box in the control, drawn
    only after a key moved the focus; tool buttons, drop-down lists and sliders had none: measured, 2026-11-16). The
    app's focus frame shows round the control instead (ui\\focus_frame.py): one look. Without the focus a control is
    drawn as before."""
    return """
    QPushButton, QCheckBox, QRadioButton { outline: none; }
"""


# ---------------------------------------------------------------- each screen's own rules (after the shared ones,
# so a screen's rule wins over them): by objectName (#name) or a property of its own; each part is owned by that
# screen's area (AGENTS.md)
def window_screens(t, img):
    """The window around the screens and the device screens: the banner, the trial bar, Devices, Profiles,
    Settings, Set up, the tray menu, and the app's message boxes and input boxes (Windows 11's dialogs: the answer
    Enter gives in the accent).
    - a symbol in front of words (glyph=true: the warning sign on the banner, the trial's clock), in its role's colour
    - Devices: a profile's ✕ is every row's (quiet=true, buttons()); Add a profile's chevron is every menu button's
      (buttons()), the tray menu's headings every menu's notes (scroll_areas_and_menus())
    - Profiles: the table's words under their headings (#profileTable)
    - Set up (#setUp) and every dialog asking for a decision (dialog=true: Paste filters): the words on the card
      colour, the buttons on a band in the window's colour (#dialogFooter, window_parts.dialog_band)
    - message boxes' buttons made wider by their padding (a min-width is a fixed minimum in Qt: a message box then
      squeezed its long buttons below their words)"""
    default = (f"background: {t['accent']}; color: {t['on_accent']}; border: 1px solid {t['accent']}; "
               f"border-bottom-color: {t['accent_bottom']};")
    return f"""
    QLabel[glyph="true"] {{ font-size: 12pt; }}
    QLabel#trialGlyph {{ color: {t['accent_text']}; }}
    QLabel#trialTime {{ font-family: "Segoe UI Variable Display"; font-size: {FONT + 4.5}pt; font-weight: 600; }}
    QTableWidget#profileTable::item {{ padding: 0px 5px; }}
    QDialog#setUp, QDialog[dialog="true"] {{ background: {t['card']}; }}
    QDialog#setUp QListWidget::item {{ padding: 3px 8px; }}
    QFrame#dialogFooter {{ background: {t['bg']}; border: none; border-top: 1px solid {t['line']}; }}
    QMessageBox QPushButton, QInputDialog QPushButton {{ padding-left: 24px; padding-right: 24px; }}
    QMessageBox QPushButton:default, QInputDialog QPushButton:default {{ {default} }}
    QMessageBox QPushButton:default:hover, QInputDialog QPushButton:default:hover {{ background: {t['accent_hover']}; }}
    QMessageBox QPushButton:default:pressed, QInputDialog QPushButton:default:pressed {{
        background: {t['accent_press']}; }}
"""


def eq_screen(t, img):
    """Make an EQ: its cards, settings folds, result card, notices. Its own properties: eqtitle (the graph's title: a
    card's title, 16 px, in Windows 11's display type), eqname (the result's name: a title in a card, 14 px bold),
    errbig (the result's error, in display type); a fold inside a card is fold=true with sub=true (settings_boxes);
    the graph floating over the page as you edit (#liveGraph: a card with
    Windows 11's flyout border, eq_page_live).
    (The menus its Guide draws, a submenu's chevron too, are the Guide's own: guide_and_help's #tourMock.)"""
    return f"""
    QLabel[eqtitle="true"] {{ font-family: "Segoe UI Variable Display"; font-size: {FONT + 1.5}pt; font-weight: 600; }}
    QLabel[eqname="true"] {{ font-size: {FONT}pt; font-weight: 600; }}
    QLabel[errbig="true"] {{ font-family: "Segoe UI Variable Display"; font-size: {FONT + 4.5}pt; font-weight: 600; }}
    QFrame#liveGraph {{ background: {t['card']}; border: 1px solid {t['stroke']}; border-radius: 8px; }}
    QFrame#liveGraph QLabel {{ background: transparent; }}
    QLabel#liveTitle {{ font-weight: 600; }}
"""


def eq_windows(t, img):
    """Make an EQ's own windows: the filter editor, All results, Compare, Queue, History. Their controls by object names
    of their own (eqw…): the filter table's boxes a little apart (the table has no grid lines) and its headings 3 px
    further in, so Type's (at the left) starts where its drop-downs' words do, inside their border and padding (the
    centred ones stay centred over their values); the Sliders view's gains in semibold (its sliders, scale and pre-amp
    draw themselves in the theme's colours: filter_editor.py); the error grid's corner as its headings; room at the left
    of the tables' cells, so their words start under their headings (Queue's, All results' grid and table, Compare's
    numbers and filters: Windows 11's table look, no grid lines)."""
    return f"""
    QTableWidget#eqwFilters QLineEdit, QTableWidget#eqwFilters QComboBox {{ margin: 1px 2px; }}
    QTableWidget#eqwFilters QHeaderView::section {{ padding-left: 11px; padding-right: 11px; }}
    QLabel#eqwGainValue {{ font-weight: 600; }}
    QTableWidget#eqwGrid QTableCornerButton::section {{ background: {t['card']}; border: none;
        border-bottom: 1px solid {t['line']}; }}
    QTableWidget#eqwQueue::item, QTableWidget#eqwNumbers::item, QTableWidget#eqwGrid::item,
    QTableWidget#eqwResults::item, QTableWidget#eqwCmpFilters::item {{ padding: 0px 5px; }}
"""


def find_windows(t, img):
    """Find…, Sources and Other measurements of this model (ui\\picker.py, sources_window.py, compare_window.py). Find…:
    its list's rows without padding (Qt puts a row's widgets inside it: the lists' 7 px cut its buttons and names;
    headings and notes keep a little at the sides), a result's name (semibold) and its download mark (Windows 11's
    symbol, from its icon font; Segoe MDL2 Assets on Windows 10); a row's ✕ is every quiet button (buttons(): its fill
    laid over the row's, so it shows on a pointed-at row).
    Sources: its tree of databases as the lists (a card with rounded corners, whole rows filled when pointed at or
    chosen; their ticks say which are on; a group's Windows 11 chevron, as Help's contents). Other measurements of this model: the rank, a measurement's name, its reasons
    (+ good, − not), its chart's card, and a box filled while the mouse is over it (its curve is the one on top); a note
    to heed is every window's warning bar (window_parts.warning_card)."""
    return f"""
    QListWidget#findList::item {{ padding: 0px; }}
    QListWidget#findList::item:disabled {{ padding: 0px 8px; }}
    QListWidget#findList::item:disabled:hover {{ background: transparent; }}
    QLabel#findRowName {{ font-weight: 600; }}
    QLabel#findMark {{ font-family: "Segoe Fluent Icons", "Segoe MDL2 Assets"; font-size: 12pt;
        color: {t['muted']}; padding: 0px 2px; }}
    QTreeWidget#sourcesTree {{ background: {t['card']}; border: 1px solid {t['line']}; border-radius: 8px;
        outline: none; padding: 2px; show-decoration-selected: 1; }}
    QTreeWidget#sourcesTree QHeaderView, QTreeWidget#sourcesTree QHeaderView::section {{ background: transparent; }}
    QTreeWidget#sourcesTree::item {{ padding: 4px 2px; }}
    QTreeWidget#sourcesTree::item:hover {{ background: {t['subtle_hover']}; }}
    QTreeWidget#sourcesTree::item:selected {{ background: {t['sel']}; color: {t['sel_ink']}; }}
    QTreeWidget#sourcesTree::branch:has-children:closed {{ image: url({img['chevron_right']}); }}
    QTreeWidget#sourcesTree::branch:has-children:open {{ image: url({img['chevron']}); }}
    QLabel#whichRank {{ font-family: "Segoe UI Variable Display"; font-size: 15pt; font-weight: 600; }}
    QLabel#whichName {{ font-weight: 600; }}
    QLabel[reason="plus"] {{ color: {t['good']}; }}
    QLabel[reason="minus"] {{ color: {t['err']}; }}
    QFrame#whichRow:hover, QFrame#whichAverage:hover {{ background: {t['subtle']}; }}
    QFrame#whichChart {{ padding: 0px; }}
"""


def listen(t, img):
    """Listen's card (ui\\listen.py): each version's button marked on its left in its curve's colour on the graph
    (EQ off: the measurement's; the selected EQ: "with the EQ"'s; your EQs to compare: their own), and the same
    colour on the ■ beside each EQ to compare. listen_mark=<the colour's name> on the button or the ■."""
    return "".join(f"""
    QPushButton[listen_mark="{k}"] {{ border-left: 4px solid {t[k]}; }}
    QLabel[listen_mark="{k}"] {{ color: {t[k]}; }}""" for k in ("meas", "with_eq", "c3", "c5", "c4", "c2")) + "\n"


def tracer(t, img):
    """The tracer's window (ui\\trace_window.py, by its objectNames and its own tr* properties): the empty picture's
    heading (Fluent's subtitle size), the Automatic settings switch (the card's heading) and its About these settings
    fold (flat inside that card), the tools as one group (trTool: only the group's two ends rounded), the zoom bar's
    buttons and a curve's dot and ✕ a little smaller than other buttons (trCompact: they're the shared quiet buttons,
    quiet=true; trIcon: a symbol without words, centred), the chosen curve's row (trRow="chosen": as a chosen list row,
    the accent's bar beside it, its words in a chosen row's text colour, which a contrast theme needs, its dot and ✕ too
    when pointed at or pressed: their fill is every quiet button's, laid over the row's), the traced colour's frame, the
    zoom bar floating on the picture (as Windows 11's flyouts; its words in the text colour, as its symbols: a quiet
    button's are greyer). The picture's card itself is drawn by the window in the same colours (trace_window.Stage)."""
    return f"""
    QLabel#trDropHead {{ font-family: "Segoe UI Variable Display"; font-size: 13.5pt; font-weight: 600; }}
    QCheckBox#trAutoOn {{ font-weight: 600; }}
    QFrame#trWhy {{ background: transparent; border: none; padding: 0px; }}
    QFrame#trWhy QToolButton[fold="true"] {{ font-size: {FONT}pt; padding: 4px 0px; }}
    QPushButton[trTool="first"] {{ border-top-right-radius: 0px; border-bottom-right-radius: 0px; }}
    QPushButton[trTool="mid"] {{ border-radius: 0px; border-left-width: 0px; }}
    QPushButton[trTool="last"] {{ border-top-left-radius: 0px; border-bottom-left-radius: 0px;
        border-left-width: 0px; }}
    QPushButton[trCompact="true"] {{ padding: 4px 8px; }}
    QPushButton[trIcon="true"] {{ padding-left: 10px; padding-right: 4px; }}
    QFrame#trZoom QPushButton:enabled {{ color: {t['ink']}; }}
    QFrame[trRow="chosen"] {{ background-color: {t['subtle_sel']}; border-radius: 4px;
        background-image: url({img['pill_v']}); background-position: center left; background-repeat: no-repeat; }}
    QFrame[trRow="chosen"] QLabel, QFrame[trRow="chosen"] QPushButton {{ color: {t['sel_ink']}; }}
    QFrame[trRow="chosen"] QPushButton[quiet="true"]:hover, QFrame[trRow="chosen"] QPushButton[quiet="true"]:pressed {{
        color: {t['sel_ink']}; }}
    QLabel#trSwatch {{ border: 1px solid {t['stroke']}; border-radius: 4px; }}
    QFrame#trZoom {{ background: {t['menu']}; border: 1px solid {t['stroke']}; border-radius: 8px; }}
"""


def guide_and_help(t, img):
    """The Guide's layer and card, and the Help window. The Guide (ui\\tour.py): its card (#tourCard: the step list's
    button with Windows 11's chevron after its words, the theme's own picture given as its icon, which the tour draws in
    the room kept at its right; the gray “Demo · your work does not change” line (#tourBadge), the step's title), and
    what a demo shows inside it: a drop-down's list or a menu (#tourMock: as the
    real ones, kind="list" or "menu": a list's rows and its chosen row, filled with the accent's bar beside it, the long
    list's search box (#tourMockSearch) as the real one's as it opens, ready for typing: the accent's line under it, its
    grey words as Qt draws a box's (the text colour at half), or words typed in it (typed=true) in the text's colour; a
    menu's rows, square corners and separators, a submenu's chevron (#tourMockArrow)), a message (#tourNote), a key
    (#tourKey), a window or a question with its title bar (#tourWin), the step list (#tourSteps, as a menu), the graph
    kept in sight (#tourPin). Help (ui\\help_window.py): its contents (#helpContents) and its page (#helpPage) as
    cards."""
    return f"""
    QFrame#tourCard {{ padding: 0px; }}
    QFrame#tourCard QToolButton#tourCount {{ background: transparent; border: none; border-radius: 4px;
        padding: 3px 26px 3px 6px; color: {t['ink2']}; qproperty-icon: url({img['chevron']}); }}
    QFrame#tourCard QToolButton#tourCount:hover {{ background: {t['subtle_hover']}; color: {t['ink']}; }}
    QFrame#tourCard QToolButton#tourCount:pressed {{ background: {t['subtle_press']}; }}
    QFrame#tourCard QLabel#tourBadge {{ color: {t['muted']}; }}
    QFrame#tourCard QLabel#tourTitle {{ font-size: {FONT + 1.5}pt; font-weight: 600; }}
    QFrame#tourMock {{ background: {t['menu']}; border: 1px solid {t['stroke']}; border-radius: 8px; }}
    QFrame#tourMock[kind="menu"] {{ border-radius: 0px; }}
    QFrame#tourMock QLabel {{ padding: 7px 8px 7px 11px; border-radius: 4px; background: transparent; color: {t['ink']};
        qproperty-indent: 0; }}
    QFrame#tourMock[kind="menu"] QLabel {{ padding: 6px 28px 6px 12px; }}
    QFrame#tourMock QLabel[hover="true"] {{ background-color: {t['sel']}; color: {t['sel_ink']}; }}
    QFrame#tourMock[kind="list"] QLabel[hover="true"] {{ background-image: url({img['pill_v']});
        background-position: center left; background-repeat: no-repeat; }}
    QFrame#tourMock QLabel[off="true"] {{ color: {t['muted']}; }}
    QFrame#tourMock QLabel#tourMockSearch {{ background: {t['field_focus']}; color: #80{t['ink'][1:]};
        border: 1px solid {t['stroke']}; border-bottom: 2px solid {t['accent']};
        padding: {PAD[0] + 1}px {PAD[1] - 3}px {PAD[0]}px {PAD[1] - 1}px; }}
    QFrame#tourMock QLabel#tourMockSearch[typed="true"] {{ color: {t['ink']}; }}
    QFrame#tourMock QLabel#tourMockArrow {{ padding: 0px; qproperty-pixmap: url({img['chevron_right']});
        qproperty-scaledContents: true; }}
    QFrame#tourMock QFrame#tourSep {{ background: {t['stroke']}; border: none; max-height: 1px; min-height: 1px;
        margin: 4px 0px; }}
    QLabel#tourNote {{ background: {t['card']}; color: {t['ink']}; border: 1px solid {t['accent']}; border-radius: 8px;
        padding: 7px 10px; }}
    QLabel#tourKey {{ background: {t['field']}; color: {t['ink']}; border: 1px solid {t['strong']};
        border-bottom-width: 3px; border-radius: 4px; padding: 3px 10px; font-weight: 600; }}
    QFrame#tourWin {{ background: {t['bg']}; border: 1px solid {t['stroke']}; border-radius: 8px; }}
    QFrame#tourWin QFrame#tourWinBar {{ background: transparent; border: none; }}
    QFrame#tourWin QLabel#tourWinTitle {{ background: transparent; font-size: {FONT - 1.5}pt; }}
    QFrame#tourWin QLabel#tourWinClose {{ background: transparent; }}
    QFrame#tourSteps {{ background: {t['menu']}; border: 1px solid {t['stroke']}; border-radius: 8px; }}
    QFrame#tourSteps QListWidget {{ background: transparent; border: none; }}
    QFrame#tourSteps QListWidget::item {{ padding: 5px 8px; }}
    QLabel#tourPin {{ background: {t['card']}; border: 1px solid {t['line']}; border-radius: 8px; }}
    QTreeWidget#helpContents {{ background: {t['card']}; border: 1px solid {t['line']}; border-radius: 8px;
        padding: 4px; }}
    QTreeWidget#helpContents::item {{ padding: 5px 4px; }}
    QTreeWidget#helpContents::branch:has-children:closed {{ image: url({img['chevron_right']}); }}
    QTreeWidget#helpContents::branch:has-children:open {{ image: url({img['chevron']}); }}
    QTextBrowser#helpPage {{ background: {t['card']}; border: 1px solid {t['line']}; border-radius: 8px; }}
"""


PARTS = [base_and_tooltips, cards_and_group_boxes, text_roles, buttons, top_bar, inputs, lists_and_tables,
         progress_and_sliders, scroll_areas_and_menus, settings_boxes, check_boxes, focus_frame,
         window_screens, eq_screen, eq_windows, find_windows, listen, tracer, guide_and_help]


def sheet(t, img):
    return "".join(part(t, img) for part in PARTS)
