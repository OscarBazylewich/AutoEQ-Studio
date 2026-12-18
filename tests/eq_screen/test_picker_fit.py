"""Find… (ui\\picker.py) at its smallest width (680 px), at 1000 px and at the width it opens at (900 px): each source
tab's label whole with 0, 12 and 3,456 results (also while This PC is searched: "…" after its number), and each
message of its message line (the footer's) whole, in light and in dark ("This PC  0…" was cut at 1000
px, and the messages were cut at 680 px). The website flow's messages measured are checked to be the app's words."""
import os

import pytest

from helpers import qt, session

WIDTHS = (680, 900, 1000)
COUNTS = ("0", "12", "3,456")


def _picker(page, width):
    """Find… for a measurement, shown at `width` px (its lists waited for), its timers stopped: the labels set by a
    test stay as they are."""
    from ui.picker import Picker
    pk = Picker(page, "measurement")
    pk.show()
    qt.wait_for(lambda: not pk.db.get("loading") and not pk.lib.get("scanning"), 120)
    pk._poll.stop()
    pk._later.stop()
    pk.resize(width, 720)
    qt.pump(200)
    return pk


def _keep(widget, name):
    """A picture of the widget in the test folder's pictures (kept with AUTOEQSTUDIO_KEEP_TEST_FOLDER=1)."""
    folder = os.path.join(session.SESSION.root, "pictures")
    os.makedirs(folder, exist_ok=True)
    qt.picture(widget).save(os.path.join(folder, name + ".png"))


def _cut_tabs(pk):
    """The source tabs whose label is cut: narrower than their words need (Qt clips a button's words)."""
    return [(b.text(), b.width(), b.sizeHint().width()) for b in pk.src_by_key.values()
            if b.width() < b.sizeHint().width()]


def test_tab_labels_whole(eq_screen, check):
    from ui.picker import SOURCES
    seen = {}
    for width in WIDTHS:
        pk = _picker(eq_screen.page, width)
        try:
            for n in COUNTS:
                for scanning in ("", "…"):
                    for key, name in SOURCES:
                        pk.src_by_key[key].setText(f"{name}  {n}{scanning if key == 'pc' else ''}")
                    qt.pump(50)
                    cut = _cut_tabs(pk)
                    if cut:
                        seen[(width, n + scanning)] = cut
            _keep(pk, f"find-tabs-{width}")
        finally:
            qt.close(pk)
    check("Find…: each source tab's label is whole at 680, 900 and 1000 px with 0, 12 and 3,456 results (also with "
          "“…” while This PC is searched)", not seen, seen)


def _messages(name):
    """Each message that Find… can show in its message line (UI-RULES 7): its own and the page's that it gives `say`
    (ui\\eq_page_files.py), with a long file name and a long cause where a message has one."""
    from eq import databases
    site = "Audio Discourse headphones (Headphones, 5128)"  # (a long name of a database: squig.link's list)
    return [("Offline: untick Offline in Settings to open this entry", None),
            ("Couldn't open the website for this entry", None),
            ("No website link found for this entry", None),
            (databases.REFUSED_NOTE.format(site=site), None),
            (databases.BROWSE_NOTE.format(site=site), None),
            ("Timed out after 10 minutes without a screenshot. Select the entry again.", None),
            (f"Moved “{name}” to Measurement", lambda: None),
            (f"Moved “{name}” to Target", lambda: None),
            ("Couldn't apply selection: The file is not in the app. Select the file again in Find….", None)]


def test_messages_are_the_apps_words(check):
    # (test_messages_whole measures fixed copies of the messages that the website flow gives. This keeps the
    # copies the app's words, so a longer message in the app cannot go unmeasured. The app says them inline, not as
    # constants, so its source is read; no window is needed)
    import inspect
    from ui import eq_page_files
    source = inspect.getsource(eq_page_files)
    flow = [text for text, _undo in _messages("x")
            if text.startswith(("Offline:", "Couldn't open the website", "No website link", "Timed out"))]
    check("Find…: the website flow's messages measured here are the words that ui\\eq_page_files.py says",
          len(flow) == 4 and all(f'"{t}"' in source for t in flow), [t for t in flow if f'"{t}"' not in source])


@pytest.mark.parametrize("look", ["light", "dark"])
def test_messages_whole(eq_screen, look, check):
    qapp, seen, bad = eq_screen.qapp, {}, {}
    getattr(qt, look)(qapp)
    qapp.processEvents()
    try:
        for width in WIDTHS:
            pk = _picker(eq_screen.page, width)
            try:
                line = pk.footer.line
                for k, (text, undo) in enumerate(_messages("Truthear Gate (Wide Bore Tips) L1 5128.txt")):
                    pk.footer.say(text, 0, undo)
                    lab = line.text
                    # (the height its words need at its width, as the label lays them out; one line: their length)
                    def needed(lab=lab):
                        return lab.heightForWidth(lab.width()) if lab.wordWrap() else lab.sizeHint().height()
                    # (laid out, as the window shows it: a fixed 50 ms measured it before its layout on a busy PC)
                    qt.wait_for(lambda lab=lab, needed=needed: lab.height() >= needed(), 2)
                    need = needed()
                    whole = lab.height() >= need and (lab.wordWrap() or lab.fontMetrics().horizontalAdvance(text)
                                                      <= lab.width())
                    inside = pk.rect().contains(lab.geometry().translated(line.mapTo(pk, line.rect().topLeft())))
                    seen[(width, k)] = (lab.width(), lab.height(), need, whole, inside)
                    if not (whole and inside):
                        bad[(width, text[:40])] = seen[(width, k)]
                    if k == 3:
                        _keep(pk.footer, f"find-message-{width}-{look}")
                        _keep(pk, f"find-window-message-{width}-{look}")
                pk.footer.say("", 0)
            finally:
                qt.close(pk)
    finally:
        qt.light(qapp)
        qapp.processEvents()
    check(f"Find… ({look}): each message of its message line is whole at 680, 900 and 1000 px (it wraps to more "
          "lines when it is longer than the line), and in the window", not bad, bad)


def test_tabs_say_what_the_mark_means(eq_screen, check):
    # ("This PC  0…" looked like a cut label. The "…" says that This PC is still searched, or, as the
    # number of All and Online databases, that the online lists still load: the tabs' Help entry says so, and F1 on
    # a tab opens that entry. The tabs have no tooltip: a screen reader still reads
    # each tab's name)
    from ui import help_window
    from ui.picker import SOURCES, Picker
    pk = Picker(eq_screen.page, "measurement")
    try:
        tips = {name: (pk.src_by_key[key].toolTip(), pk.src_by_key[key].accessibleName(),
                       qt.description(pk.src_by_key[key])) for key, name in SOURCES}
        entries = {name: help_window.entry_of_widget(pk.src_by_key[key]) for key, name in SOURCES}
    finally:
        qt.close(pk)
    body = " ".join(b for b in help_window._by_id().get("set-pk-src", {}).get("body", []) if isinstance(b, str))
    seen = {"no tooltip, their name": sorted(n for n, t in tips.items() if t == ("", n, "")),
            "F1 entries": sorted(set(entries.values())),
            "Help says it": "“…” after the number of This PC: the app continues to search this PC" in body
            and "“…” as the number of All or Online databases: the app continues to load the online lists." in body}
    check("Find…: the source tabs have no tooltip and keep their name for a screen reader; their Help entry says "
          "what “…” after a number means (This PC is still searched, the online lists still load); F1 on a tab "
          "opens that entry",
          seen == {"no tooltip, their name": sorted(n for _k, n in SOURCES), "F1 entries": ["set-pk-src"],
                   "Help says it": True}, (seen, tips))
