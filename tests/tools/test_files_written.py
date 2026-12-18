"""Every file the app writes goes through textfile's savers (write_atomic, write_json, copy_atomic, move_file): whole
or not at all, on the disk before its rename (tests\\*\\test_files_survive.py test each file type through a power cut
and damaged). This reads the app's code: a call that writes a file straight (open() for writing, shutil's copies and
moves, a picture's save() to a path, Path.write_text/write_bytes) is allowed only in the places listed, each with
its reason."""
import ast
import glob
import os
import re

from helpers import paths as project

COVERS_FILES = ("app/**/*.py",)

# (file, function, kind of write): why it may write straight. The kind as _straight_writes names it: another kind
# of write in the same function is not allowed by this
ALLOWED = {
    ("textfile.py", "write_atomic", "open"): "the saver itself: a temporary file, fsync, then a rename",
    ("textfile.py", "copy_atomic", "open"): "the copier: streamed into a temporary file, fsync, then a rename",
    ("textfile.py", "copy_atomic", "shutil.copyfileobj"): "the copier's stream into its own temporary file",
    ("start.py", "open_log", "open"): "the log is only added to; a crash cuts its last line, and nothing reads it back",
    ("switcher/apo.py", "writable", "open"): "an empty probe file: can this folder be written (removed at once)",
    ("userfiles.py", "problem_with", "open"): "an empty probe file: can this folder be written (removed at once)",
    ("backup.py", "make", "zipfile"): "the zip is written to a temporary file, fsynced, then renamed",
    ("backup.py", "make", "open"): "the temporary zip opened again to fsync it",
    ("paths.py", "first_start", "shutil.copytree"): "into a .part folder (each file by copy_atomic), then renamed",
    ("ui/ocr.py", "_read", "write_bytes"): "bytes into Windows' DataWriter in memory, not a file",
}
COPIES = {"copy", "copy2", "copyfile", "move", "copytree", "copyfileobj"}
WRITE_MODE = set("wax+")
IMAGE_FORMATS = {"PNG", "JPG", "JPEG", "BMP", "WEBP", "GIF", "TIFF", "ICO"}


def _writes(mode):
    """A mode argument that writes: "?" (not a literal: counted as writing), or a mode's letters with w, a, x or +."""
    return mode == "?" or bool(mode) and re.fullmatch(r"[rwxabt+]{1,4}", mode) is not None and bool(set(mode) & WRITE_MODE)


def _mode(call, at):
    """The mode argument of an open() call (positional at `at`, or mode=): a string, "?" when not a literal (counted as
    writing), or None when there is none (reading)."""
    arg = call.args[at] if len(call.args) > at else next((k.value for k in call.keywords if k.arg == "mode"), None)
    if arg is None:
        return None
    return arg.value if isinstance(arg, ast.Constant) and isinstance(arg.value, str) else "?"


def _straight_writes(tree):
    """[(function name, line, kind)] of the calls that write a file straight."""
    out = []

    def visit(node, func):
        for child in ast.iter_child_nodes(node):
            name = child.name if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) else func
            if isinstance(child, ast.Call):
                f = child.func
                attr = f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else ""
                base = f.value.id if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) else ""
                kind = None
                if attr == "open" and base in ("os",):
                    kind = "os.open"
                elif attr == "open" and base == "codecs":
                    kind = "codecs.open" if _writes(_mode(child, 1)) else None
                elif attr == "open" and (isinstance(f, ast.Name) or base in ("io", "builtins")):
                    kind = "open" if _writes(_mode(child, 1)) else None  # (open(path, mode): the mode second)
                elif attr == "open":
                    # (a Path's .open(mode): the mode first, a literal that looks like one (a zip's .open(name) reads,
                    # an opener's .open(request) fetches, a buffer's .open(flag) is in memory)
                    mode = _mode(child, 0)
                    kind = "open" if mode not in (None, "?") and _writes(mode) else None
                elif base == "shutil" and attr in COPIES:
                    kind = f"shutil.{attr}"
                elif attr in ("write_text", "write_bytes") and child.args:
                    kind = attr
                elif attr in ("ZipFile", "TarFile") or (base == "tarfile" and attr == "open"):
                    mode = _mode(child, 1)
                    kind = "zipfile" if _writes(mode) else None
                elif attr in ("QFile", "QSaveFile") or (base == "sqlite3" and attr == "connect"):
                    kind = attr
                elif attr == "save" and child.args and (
                        isinstance(child.args[0], ast.JoinedStr) or isinstance(child.args[0], ast.Constant)
                        and isinstance(child.args[0].value, str) and re.search(r"[./\\]", child.args[0].value)
                        or len(child.args) >= 2 and isinstance(child.args[1], ast.Constant)
                        and str(child.args[1].value).upper() in IMAGE_FORMATS
                        and not (isinstance(child.args[0], ast.Name) and child.args[0].id in ("buf", "buffer"))):
                    kind = "save(path)"  # (a picture saved to a file; to a buffer in memory is fine)
                if kind:
                    out.append((name, child.lineno, kind))
            visit(child, name)
    visit(tree, "")
    return out


def test_every_file_is_written_whole(check):
    app = os.path.join(project.PROJECT, "app")
    found = []
    for path in glob.glob(os.path.join(app, "**", "*.py"), recursive=True):
        rel = os.path.relpath(path, app).replace(os.sep, "/")
        if rel.startswith(("tools/", "eq/vendor/")):
            continue
        with open(path, encoding="utf-8") as fh:
            tree = ast.parse(fh.read())
        for func, line, kind in _straight_writes(tree):
            if (rel, func, kind) not in ALLOWED:
                found.append(f"{rel}:{line} {func}: {kind}")
    check("files: every file the app writes goes through textfile's savers (whole, on the disk before its rename), "
          "but the places listed with their reason", not found, found)


SAMPLE = """
def f(p, m, z, buf, opener, img):
    open(p, "w")
    open(p, m)
    open(p)
    io.open(p, "ab")
    p.open("w")
    z.open("backup.json")
    opener.open(p)
    buf.open(1)
    os.open(p, 1)
    codecs.open(p, "w", "utf-8")
    shutil.copy2(p, p)
    shutil.copyfileobj(p, p)
    p.write_text("x")
    zipfile.ZipFile(p, "w")
    zipfile.ZipFile(p)
    QSaveFile(p)
    sqlite3.connect(p)
    img.save("pic.png")
    img.save(p, "PNG")
    img.save(buf, "PNG")
    self.save("target", 1)
"""


def test_the_check_finds_each_kind_of_write(check):
    # (the check above is only as good as what it finds: one of each kind of write, and the reads it must leave)
    found = [kind for _f, _line, kind in _straight_writes(ast.parse(SAMPLE))]
    check("files: the check finds each kind of write and none of the reads",
          found == ["open", "open", "open", "open", "os.open", "codecs.open", "shutil.copy2", "shutil.copyfileobj",
                    "write_text", "zipfile", "QSaveFile", "connect", "save(path)",
                    "save(path)"], found)
