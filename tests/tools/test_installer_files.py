"""What the installer takes (app\\tools\\make_installer.py's file lists), laid out in the test folder: the program's
files hold none of the user's files and every module of the app, and the program loads from that copy (its data
beside it, your files in Documents\\AutoEQ Studio, a stand-in here); its own Python holds what the app needs (Python,
its launcher named AutoEQ Studio, Qt's widgets, numpy, SciPy, the sound card's library) and not pip, Qt's QML or the
tools for working on the app (pytest, Ruff). Moved from selftest.py's zip_checks; until 2026-11-30 these lists also
made zips of the program (make_share_zip.py)."""
import os
import shutil

from helpers import paths as project
from helpers import subproc

# (for app\tools\relevant_tests.py: the tools these tests import through helpers.paths.import_tool, what the copy
# loads (run as text), and the files the lists are made from)
COVERS = ("make_installer", "brand_exe", "ui.app", "eq.service", "eq.paths")
COVERS_FILES = ("app/**", "samples/**", "app/tools/sample_sources.json")

# (the tools for working on the app, never shipped: app\requirements-dev.txt's packages and what they need, and pip,
# by their names at the top of site-packages: a package's folder, a one-file module or its .dist-info folder)
DEVELOPMENT = ("pytest", "_pytest", "pluggy", "iniconfig", "packaging", "pygments", "pytest_timeout", "py", "ruff",
               "pip")


def _norm(p):
    return os.path.normcase(os.path.realpath(p))


def _development(top):
    """Whether a file or folder at the top of site-packages is one of DEVELOPMENT's."""
    name = top[:-3] if top.endswith(".py") else top.split("-")[0] if top.endswith(".dist-info") else top
    return name.lower() in DEVELOPMENT


def test_program_files(qapp, tmp_path, check):
    # (the database lists taken for the first start come from paths.CACHE: here the session's small lists.
    # make_installer imports brand_exe, which draws the app's icon when asked: the tests' QApplication first)
    mi = project.import_tool("make_installer")
    top = str(tmp_path)
    app_dir, root = project.PROJECT_APP, project.PROJECT
    entries = mi.program_files()
    names = [a for a, _ in entries]
    user = [a for a in names if os.path.basename(a) in mi.NEVER or a.split("/")[0] in ("output", "downloads", "presets")
            or "/.venv/" in a or "/tools/" in a]
    code_files = {os.path.relpath(os.path.join(d, n), root).replace(os.sep, "/") for d, subs, ns in os.walk(app_dir)
                  for n in ns if n.endswith(".py") and "__pycache__" not in d and os.path.join(app_dir, "tools") not in d}
    missing = sorted(f for f in code_files if f not in names)
    parts = sorted({a.split("/")[0] for a in names})
    copy = os.path.join(top, "copy")
    for rel, src in entries:
        dest = os.path.join(copy, *rel.split("/"))
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        if isinstance(src, bytes):
            with open(dest, "wb") as fh:
                fh.write(src)
        else:
            shutil.copy2(src, dest)
    app = os.path.join(copy, "app")
    # (the copy as unpacked on another PC, without installed.txt: no test folders of its own; Documents a stand-in,
    # never the real one)
    env = {"AUTOEQSTUDIO_DATA": None, "AUTOEQSTUDIO_ROOT": None, "AUTOEQSTUDIO_DOCUMENTS": os.path.join(top, "docs")}
    run = subproc.run_python("import sys; sys.path.insert(0, sys.argv[1]); import ui.app, eq.service, "
                             "eq.paths as p; print(p.ROOT); print(p.STUDIO_DATA)", app, env=env, timeout=120)
    where = [_norm(line) for line in run.stdout.strip().splitlines()[-2:]]
    # was selftest.py:1008
    check("installer's program files: app, first-start and samples only, none of the user's files, every module of "
          "the app; it loads from a copy of them, its data beside it and your files in Documents\\AutoEQ Studio",
          parts == ["app", "first-start", "samples"] and not user and not missing and run.returncode == 0
          and where == [_norm(os.path.join(top, "docs", "AutoEQ Studio")), _norm(os.path.join(copy, "data"))],
          (parts, user[:3], missing[:3], where, run.stderr[-300:]))


def test_the_installers_own_python(qapp, check):
    # (what it holds, not made here (120 MB; --check-runtime tests one installed). Listing it makes the named
    # launcher, which draws the app's icon: the tests' QApplication (qapp) is made first, or the drawing would make a
    # plain one and no window could be made in this process afterwards)
    mi = project.import_tool("make_installer")
    rt = [a for a, _ in mi.runtime_entries()]
    has = lambda end: any(a.endswith(end) for a in rt)
    # was selftest.py:1017
    check("installer's Python: all of it under runtime (python, pythonw, the named launcher, Qt's widgets, numpy, "
          "SciPy, the sound card's library) without pip or Qt's QML",
          all(a.startswith("runtime/") for a in rt)
          and all(has(e) for e in ("runtime/python.exe", "runtime/pythonw.exe", "runtime/AutoEQ Studio.exe",
                                   "/PySide6/QtWidgets.pyd", "/numpy/__init__.py", "/scipy/__init__.py",
                                   "libportaudio64bit.dll"))
          and not any("/site-packages/pip/" in a or "/PySide6/qml/" in a for a in rt), len(rt))
    # (the consolidation, 2026-10-22: pytest is installed in .venv for the tests now; the runtime leaves it out,
    # with everything else only working on the app needs: make_installer.development_files)
    dev = sorted({top for top in (a.split("/site-packages/", 1)[1].split("/", 1)[0] for a in rt
                                  if "/site-packages/" in a) if _development(top)})
    check("installer's Python: none of the tools for working on the app in it (pytest and what it needs, "
          "pytest-timeout, Ruff, pip)", not dev, dev[:10])


def test_the_installer_adds_its_mark_and_refuses_a_settings_file(qapp, check, monkeypatch):
    mi = project.import_tool("make_installer")
    monkeypatch.setattr(mi, "runtime_entries", lambda: [("runtime/python.exe", b"")])
    monkeypatch.setattr(mi.sys, "argv", ["make_installer.py"])
    real = [a for a, _ in mi.staged()]
    monkeypatch.setattr(mi.sys, "argv", ["make_installer.py", "--test-build"])
    test = [a for a, _ in mi.staged()]
    check("installer: its files have app/installed.txt (the app then keeps its data in AppData), and "
          "app/test-build.txt only as a test build",
          "app/installed.txt" in real and "app/test-build.txt" not in real and "app/test-build.txt" in test
          and "runtime/python.exe" in real, [a for a in test if a.endswith(".txt") and a.startswith("app/")][:6])
    # (a file of the user's that got into the program's folder stops the build: settings.json among the samples)
    monkeypatch.setattr(mi, "files_under", lambda folder: [os.path.join(folder, "settings.json")])
    said = ""
    try:
        mi.program_files()
    except SystemExit as e:
        said = str(e)
    check("installer: a settings file among the program's files stops the build with a message",
          "settings.json" in said and "made no installer" in said, said)
