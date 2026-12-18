"""Pictures and words from outside, broken or hostile: a picture file whose header claims 30,000 × 30,000 pixels (a
decompression bomb), a drop whose picture data is no picture (ui\\trace_window.py's dropEvent), a picture file on
another computer in the clipboard during the wait (ui\\picture_wait.py), the text reader's "numbers" of 300 digits
(ui\\trace_core.py), and names that look like rich text (a device's, a database's). None raises, reads a network
path by itself, or shows rich text."""
import struct
import zlib

import shiboken6

from PySide6.QtCore import QMimeData, QPointF, Qt, QUrl
from PySide6.QtGui import QDropEvent, QImage

from helpers import qt
from ui import picture_wait, trace_core


def _png(width, height, data=b""):
    """A PNG file's bytes: its header says this size; its pixels are data (none: the file is cut off)."""
    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(data)) + chunk(b"IEND", b""))


def test_a_picture_too_large_to_read(eq_screen, tmp_path, check):
    # (a picture's header can say any size: Qt's limit refuses one over 256 MB before its pixels are read)
    from helpers.dialogs import DIALOGS
    page = eq_screen.page
    page.open_trace()
    tw = page.tracer
    path = tmp_path / "bomb.png"
    path.write_bytes(_png(30000, 30000, b"\x00" * 1000))
    asked = len(DIALOGS.asked)
    tw.open_file(str(path))
    qt.pump(200)
    said = DIALOGS.asked[asked:]
    tw.close()
    check("pictures: a picture whose header claims 30,000 × 30,000 pixels is said as not readable, the app goes on",
          QImage(str(path)).isNull() and len(said) == 1 and "Can't read this image file" in said[0][1], said)


def test_a_drop_whose_picture_data_is_no_picture(eq_screen, check):
    # (hasImage() is True for data of Qt's picture type that isn't one: QImage() of it raised TypeError in the drop's
    # handler, the clipboard's and the wait's)
    from helpers.dialogs import DIALOGS
    page = eq_screen.page
    page.open_trace()
    tw = page.tracer
    md = QMimeData()
    md.setData("application/x-qt-image", b"\x00junk, not a picture")
    asked = len(DIALOGS.asked)
    errors = []
    says_image = md.hasImage()
    try:
        img = picture_wait.mime_image(md)
        ev = QDropEvent(QPointF(5, 5), Qt.CopyAction, md, Qt.LeftButton, Qt.NoModifier)
        tw.dropEvent(ev)
        qt.pump(100)
    except Exception as e:  # noqa: BLE001 - the check says it
        errors.append(repr(e))
    tw.close()
    if shiboken6.isValid(md):
        shiboken6.delete(md)
    check("pictures: drop data that says it is a picture but isn't gives an empty picture, no error",
          not errors and img.isNull() and says_image, (errors, DIALOGS.asked[asked:]))


def test_a_picture_on_another_computer_is_not_read_during_the_wait(monkeypatch, check, qapp):
    # (the clipboard is read by itself during the wait: a \\server\share file made Windows connect to that server
    # with the user's login, the window waiting)
    from PySide6.QtWidgets import QApplication
    md = QMimeData()
    md.setUrls([QUrl.fromLocalFile("//attacker.example/share/graph.png")])
    opened = []
    monkeypatch.setattr(picture_wait, "QImage", lambda *a: opened.append(a) or QImage())

    class Clip:
        def mimeData(self):
            return md
    monkeypatch.setattr(QApplication, "clipboard", staticmethod(lambda: Clip()))
    got = picture_wait.clipboard_picture()
    shiboken6.delete(md)
    check("wait: a picture file on another computer in the clipboard is not opened",
          got == (None, False) and not any("attacker" in str(a) for a in opened), (got, opened))


def test_text_readers_numbers_of_many_digits(check):
    # (a "label" of 300 nines set the dB axis to 1e300; one of 400 was infinity)
    said = [trace_core.db_num("9" * 300), trace_core.db_num("9" * 400), trace_core.hz_num("9" * 300 + "k"),
            trace_core.db_num("+85dB"), trace_core.db_num("−12"), trace_core.hz_num("20k"), trace_core.hz_num("1.5kHz")]
    check("labels: a number of more than 6 digits is no label; real labels are read",
          said == [None, None, None, 85.0, -12.0, 20000.0, 1500.0], said)


def test_a_databases_name_with_tags_goes_into_a_tooltip_as_its_characters(check):
    from ui.picture_wait import plain_tip
    check("lists: a database's name with tags goes into a tooltip as its characters",
          plain_tip("<b>x</b>") == "<qt>&lt;b&gt;x&lt;/b&gt;</qt>" and plain_tip("plain") == "plain", "")


def test_make_an_eqs_paste_and_drop_of_pictures_that_cant_be_read(eq_screen, tmp_path, check):
    # (Make an EQ's Ctrl+V and its drop (eq_page_files._picture_to_tracer): picture data that is no picture, a picture
    # file too large to read, a picture file that is words: the tracer opens and says so, its picture before kept,
    # no error)
    from helpers.dialogs import DIALOGS
    page = eq_screen.page
    bomb = tmp_path / "bomb.png"
    bomb.write_bytes(_png(30000, 30000, b"\x00" * 1000))
    words = tmp_path / "words.png"
    words.write_text("not a picture", encoding="utf-8")
    seen, errors = {}, []
    for name, fill in (("data", lambda md: md.setData("application/x-qt-image", b"\x00junk")),
                       ("too large", lambda md: md.setUrls([QUrl.fromLocalFile(str(bomb))])),
                       ("words", lambda md: md.setUrls([QUrl.fromLocalFile(str(words))]))):
        md = QMimeData()
        fill(md)
        asked = len(DIALOGS.asked)
        try:
            had = page.tracer.picture_mark if getattr(page, "tracer", None) is not None else None
            took = page._picture_to_tracer(md)
            qt.pump(100)
            seen[name] = (took, page.tracer.picture_mark == had, len(DIALOGS.asked) - asked)
        except Exception as e:  # noqa: BLE001 - the check says it
            errors.append((name, repr(e)))
        if shiboken6.isValid(md):
            shiboken6.delete(md)
    page.tracer.close()
    check("Make an EQ: a pasted or dropped picture that can't be read opens the tracer, keeps its picture, no error",
          not errors and all(v[0] is True and v[1] is True for v in seen.values())
          and seen["too large"][2] == 1 and seen["words"][2] == 1, (seen, errors))


def _files_under(top):
    import os
    return {os.path.join(d, n) for d, _s, names in os.walk(top) for n in names}


def test_a_hard_link_in_the_watched_folder_is_only_read(tmp_path, check, qapp):
    # (a hard link with a picture's name in Downloads is a file of the folder: the wait reads it, and writes nothing)
    import os
    outside = tmp_path / "elsewhere" / "graph.png"
    outside.parent.mkdir()
    img = QImage(400, 300, QImage.Format_RGB32)  # (big enough for a graph: picture_wait.big_enough)
    img.fill(0xFFFFFF)
    img.save(str(outside))
    watched = tmp_path / "Downloads"
    watched.mkdir()
    old = picture_wait.folder_pictures(str(watched))
    os.link(outside, watched / "linked.png")
    before = _files_under(tmp_path)
    got, pending, tries = None, {}, {}
    for _ in range(3):  # (a new file is taken when it has settled: the same size at two looks, kept in pending)
        got, _jpeg = picture_wait.new_picture(str(watched), old, pending, tries)
        if got is not None:
            break
    check("wait: a hard link in the folder is read as a picture of the folder, and nothing is written",
          got is not None and not got.isNull() and _files_under(tmp_path) == before, (got, _files_under(tmp_path) - before))


def test_a_picture_opened_from_another_computer_writes_and_opens_nothing(eq_screen, tmp_path, check):
    # (Open image… of a \\server\share path the user chose: read only. \\localhost\ keeps the test on this PC)
    from helpers.dialogs import DIALOGS
    page = eq_screen.page
    page.open_trace()
    tw = page.tracer
    opened = len(qt.OPENED_URLS)
    asked = len(DIALOGS.asked)
    before = _files_under(tmp_path)
    tw.open_file("\\\\localhost\\no such share\\graph.png")
    qt.pump(200)
    said = DIALOGS.asked[asked:]
    tw.close()
    check("tracer: a picture path on another computer that can't be read is said, nothing written or opened",
          len(said) == 1 and "Can't read this image file" in said[0][1] and len(qt.OPENED_URLS) == opened
          and _files_under(tmp_path) == before, (said, qt.OPENED_URLS[opened:]))


def test_the_tracers_curves_saved_as_txt(eq_screen, monkeypatch, tmp_path, check):
    # (a power cut in the middle of save_txt: no half file; tests\\helpers\\files.py)
    import os
    from helpers.files import saved_under_cut
    from helpers import eqpage
    from helpers.dialogs import DIALOGS
    tw, _truth, _msgs = eqpage.open_traced_sample(eq_screen)
    path = os.path.join(tmp_path, "curve.txt")
    monkeypatch.setattr(tw, "outputs", lambda alone: [{"file": "curve.txt", "label": "L", "text": "20 80\n1000 82\n", "gaps": []}])
    DIALOGS.answer("getSaveFileName", (path, ""))
    try:
        err, changed, left = saved_under_cut(tmp_path, tw.save_txt)
        cut = (sorted(changed), left)
        tw.save_txt()
        whole = open(path, encoding="utf-8").read()
    finally:
        DIALOGS.reset()
        tw.close()
    check("tracer: a power cut while a traced curve is saved leaves no half file; the next save is whole",
          cut == ([], []) and whole == "20 80\n1000 82\n", (cut, whole))


def test_a_region_too_large_for_the_text_reader_is_made_smaller(check):
    # (Windows' text reader refuses a picture over 10,000 px: a page's copy 12,000 px high gave its own error words)
    import numpy as np
    t = trace_core.Tracer()
    t.load(np.full((12000, 300, 3), 255, np.uint8), "tall")
    given = []
    t.read_region(lambda img: given.append(img.shape[:2]) or [], 0, 0, 300, 12000, 2.0)
    check("labels: a region taller than the reader takes is made smaller to fit", given
          and max(given[0]) <= trace_core.OCR_SIDE, given)


def test_direction_marks_are_taken_out_of_a_pictures_name(check):
    # (a right-to-left override in a file's name showed it reversed: "graph\u202egnp.exe" read as "graphexe.png")
    import numpy as np
    import textfile
    t = trace_core.Tracer()
    t.load(np.full((50, 50, 3), 255, np.uint8), "graph\u202egnp.exe\u200f")
    check("pictures: a picture's name has no direction mark, in the tracer and in a file name made of it",
          t.src_name == "graphgnp.exe" and "\u202e" not in textfile.safe_name("graph\u202egnp.exe.png"),
          (t.src_name, textfile.safe_name("graph\u202egnp.exe.png")))
