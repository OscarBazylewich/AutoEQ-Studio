"""The files the window part writes, through a power cut in the middle of a save and damaged on load: the theme's
pictures (ui\\theme.py's ticks and arrows, kept in the temporary folder), the launcher that Start with Windows runs
(ui\\winsys.py's copy of pythonw.exe). After a cut there is no half file and no temporary file; a damaged picture is drawn again, a damaged launcher copied again.
Everything in the test's own folder. (tests\\helpers\\files.py: the power cut)"""
import os
import tempfile

from helpers.files import saved_under_cut
from ui import theme, theme_tokens, winsys


def test_the_themes_pictures(monkeypatch, tmp_path, check, qapp):
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    t = theme_tokens.LIGHT
    err, changed, left = saved_under_cut(tmp_path, lambda: theme._pictures(t))
    check("theme: a power cut while its pictures are saved leaves no half picture and no temporary file",
          not changed and not left, (err, sorted(changed), left))
    got = theme._pictures(t)
    tick = got["tick"].replace("/", os.sep)
    with open(tick, "wb") as fh:  # (cut off: a picture saved before the pictures were saved whole)
        fh.write(b"\x89PNG\r\n\x1a\n")
    theme._pictures(t)
    from PySide6.QtGui import QPixmap
    check("theme: a damaged picture is drawn again", not QPixmap(tick).isNull(), os.path.getsize(tick))


def test_the_launcher_of_start_with_windows(monkeypatch, tmp_path, check):
    folder = os.path.join(tmp_path, "env")
    os.makedirs(folder)
    with open(os.path.join(folder, "pythonw.exe"), "wb") as fh:
        fh.write(b"MZ the program" * 1000)
    monkeypatch.setattr(winsys, "_pythonw", lambda f=None: os.path.join(folder, "pythonw.exe"))
    err, changed, left = saved_under_cut(tmp_path, lambda: winsys.make_launcher(folder))
    check("launcher: a power cut in the middle of its copy leaves no half launcher and no temporary file",
          not changed and not left, (err, sorted(changed), left))
    dst = winsys.make_launcher(folder)
    with open(dst, "wb") as fh:  # (cut off)
        fh.write(b"MZ the")
    again = winsys.make_launcher(folder)
    with open(again, "rb") as a, open(os.path.join(folder, "pythonw.exe"), "rb") as b:
        same = a.read() == b.read()
    check("launcher: a damaged launcher is copied again whole", same, os.path.getsize(again))
