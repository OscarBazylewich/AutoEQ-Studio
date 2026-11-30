"""Makes AutoEQ Studio's installer (the user's ask, 2026-10-11): releases\\AutoEQ Studio Setup <version>.exe, run by
"Make installer.bat" in the main folder. Needs Inno Setup 6 (free: jrsoftware.org, or
"winget install JRSoftware.InnoSetup --scope user").

What's in it (staged in a temporary folder, then packed by Inno Setup with installer.iss beside this file):
  app\\           the program (without this tools folder and Python's caches), with installed.txt: it then keeps its
                 own data in AppData (paths.py; your files are in Documents\\AutoEQ Studio for every copy)
  runtime\\       its own Python and packages (this PC's, copied: Python and the packages from .venv, without pip, the
                 tools for working on the app (app\\requirements-dev.txt's: Ruff, pytest and what they need) and the
                 parts of Qt the app never loads), started as runtime\\AutoEQ Studio.exe
  samples\\       the sample curves
  first-start\\   what the first start puts in place (paths.first_start): one sample IEM and target in your Targets
                 and Measurements folders (Documents\\AutoEQ Studio), so a first Calculate works straight away, where
                 each came from (sources.json), and the lists of online databases (cache\\), so searching works at
                 once (not your library or timings)
  AutoEQ Studio.ico   the app's icon (ui\\icons.app_icon), for the shortcuts, Setup and Windows' list of apps
  runtime\\AutoEQ Studio.exe   the launcher: named AutoEQ Studio, with its version and icon (brand_exe.py)
Never in it: your settings, History, EQs to compare, measurements, downloads, output, logs or profiles.
--test-build: the same installer as "AutoEQ Studio (test)" with another app id, to install and uninstall when trying
it: it never touches the user's own installation (installer.iss TestBuild). --out FOLDER: where it goes.
--check-runtime FOLDER checks the Python of a folder that has runtime\\ (an installed test build), to be sure nothing
the app needs was left out: alone, it imports every module of the app; then the whole self-test (every test) runs
with it, pytest lent from .venv for that one run (check_runtime()).
Python's compiled files are made in advance (the first start is quicker). The version is paths.VERSION. It stops
before building when the quick self-test fails (--no-test skips it).
(Until 2026-11-30 make_share_zip.py had the file lists, and made zips of the program for testers; the installer
replaced those zips.)
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

TOOLS = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(TOOLS)
ROOT = os.path.dirname(APP)
sys.path.insert(0, APP)
sys.path.insert(0, TOOLS)

import brand_exe  # noqa: E402
import paths  # noqa: E402

ISCC = [os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Inno Setup 6", "ISCC.exe"),
        os.path.join(os.environ.get("ProgramFiles(x86)", ""), "Inno Setup 6", "ISCC.exe"),
        os.path.join(os.environ.get("ProgramFiles", ""), "Inno Setup 6", "ISCC.exe")]
# ready to go on first start: an IEM measured on a B&K 5128 and a target for that rig
PRELOAD = {"target": [r"samples\targets\Diffuse field 5128 -1dB per octave (AutoEq).csv"],
           "measurement": [r"samples\measurements\Truthear GATe - B&K 5128, 10 seatings"]}
DB_LISTS = ["databases.json", "squigsites.json"]  # (not library.json: a list of your own files; not timing.json)
NEVER = {"settings.json", "history.json", "listen.json", "library.json", "timing.json", "switcher.json", "app.log",
         "app.log.old", "setup.log", "requirements.installed"}


def find_iscc():
    found = next((p for p in ISCC if os.path.isfile(p)), None)
    if not found:
        raise SystemExit("Inno Setup 6 is not installed. To install it, type: winget install JRSoftware.InnoSetup "
                         "--scope user")
    return found


def files_under(folder):
    for d, subs, names in os.walk(folder):
        subs[:] = [s for s in subs if s not in ("__pycache__", ".venv", "data")]  # (never a Python environment or logs)
        for n in names:
            if not n.endswith((".pyc", ".pyo")):
                yield os.path.join(d, n)


def selftest():
    """The quick self-test must pass before anything goes out."""
    out = subprocess.run([sys.executable, os.path.join(TOOLS, "selftest.py"), "--quick"], capture_output=True,
                         text=True, encoding="utf-8", errors="replace")
    if out.returncode:
        fails = [l for l in out.stdout.splitlines() if l.startswith("FAIL")]
        raise SystemExit("\n".join(fails or [out.stderr[-800:]])
                         + "\n\nThe tool made no installer, because the self-test found errors.")


def program_files():
    """The program without its Python: [(path in the program's folder, with "/", source file or bytes)] for app\\,
    samples\\ and first-start\\."""
    entries = []

    def add(rel, src):
        if os.path.basename(rel) in NEVER:
            raise SystemExit(f"The installer must not contain {rel}. The tool made no installer.")
        entries.append((rel.replace("\\", "/"), src))

    for p in files_under(APP):
        if os.path.commonpath([p, TOOLS]) != TOOLS:
            add(os.path.relpath(p, ROOT), p)
    for p in files_under(os.path.join(ROOT, "samples")):
        add(os.path.relpath(p, ROOT), p)
    for kind, items in PRELOAD.items():
        folder = {"target": paths.TARGETS_NAME, "measurement": paths.MEASUREMENTS_NAME}[kind]
        for item in items:
            src = os.path.join(ROOT, item)
            for p in ([src] if os.path.isfile(src) else sorted(files_under(src))):
                add(rf"first-start\{folder}\{os.path.basename(p)}", p)
    # (where the sample files came from, so their rigs show: a copy of AutoEQ Local's tools\sample_sources.json)
    sources = os.path.join(TOOLS, "sample_sources.json")
    if os.path.isfile(sources):
        with open(sources, "rb") as fh:
            add(r"first-start\sources.json", fh.read())
    for n in DB_LISTS:
        p = os.path.join(paths.CACHE, n)
        if os.path.isfile(p):
            add(rf"first-start\cache\{n}", p)
    return entries


# ---------------------------------------------------------------- its own Python
RUNTIME_FILES = ["python.exe", "pythonw.exe", "python3.dll", f"python{sys.version_info[0]}{sys.version_info[1]}.dll",
                 "vcruntime140.dll", "vcruntime140_1.dll", "LICENSE.txt"]
SKIP_LIB = {"test", "tests", "idlelib", "tkinter", "turtledemo", "ensurepip", "venv", "lib2to3", "__pycache__",
            "pip", "pip-" , "site-packages"}
# (Qt parts the app never loads: QML and Quick, Designer, its tools' programs, its translations, build files)
SKIP_QT = ("qml", "translations", "metatypes", "include", "typesystems", "glue", "scripts", "examples", "doc")
SKIP_QT_FILES = ("Qt6Quick", "Qt6Qml", "Qt6Designer", "Qt6Pdf", "Qt6Labs", "QtQuick", "QtQml", "QtDesigner",
                 "QtPdf", "Qt6ShaderTools", "QtShaderTools")


def _site_packages():
    import site
    return next(p for p in site.getsitepackages() if p.lower().endswith("site-packages"))


def _norm(name):
    """A package's name as pip compares them ("Pytest_Timeout" and "pytest-timeout" are one)."""
    return re.sub(r"[-_.]+", "-", name).lower()


def _listed(path):
    """The package names a requirements file lists (its comments and version numbers left out)."""
    try:
        with open(path, encoding="utf-8") as fh:
            lines = [line.strip() for line in fh]
    except OSError:
        return set()
    return {_norm(re.match(r"[A-Za-z0-9._-]*", line).group()) for line in lines if line and not line.startswith("#")}


def _with_needs(names, installed):
    """These packages and every installed package they need, in turn (their optional extras left out)."""
    todo, found = list(names), set()
    while todo:
        name = todo.pop()
        if name in found or name not in installed:
            continue
        found.add(name)
        for req in installed[name].requires or []:
            need, _, condition = req.partition(";")
            if "extra" not in condition:
                todo.append(_norm(re.match(r"[A-Za-z0-9._-]*", need.strip()).group()))
    return found


def development_files(sp=None):
    """Every file of the packages only working on the app needs, as full paths (os.path.normcase): those
    app\\requirements-dev.txt names (Ruff, pytest, pytest-timeout) and what they need, minus anything
    app\\requirements.txt's packages need (colorama stays: pyqtgraph needs it). runtime_entries() leaves them out, so
    no installer carries them. Read from each package's own list of its files (importlib.metadata)."""
    from importlib import metadata
    sp = sp or _site_packages()
    installed = {}
    for dist in metadata.distributions(path=[sp]):
        installed.setdefault(_norm(dist.name or ""), dist)
    dev = (_with_needs(_listed(os.path.join(APP, "requirements-dev.txt")), installed)
           - _with_needs(_listed(os.path.join(APP, "requirements.txt")), installed))
    files = set()
    for name in sorted(dev):
        listed = installed[name].files
        if listed is None:  # (its RECORD is gone: its files can't be told apart, so nothing is made)
            raise SystemExit(f"The package {name} has no list of its files, thus the tool cannot find them. The tool "
                             f"made no runtime. Install the package again: pip install --force-reinstall {name}")
        files |= {os.path.normcase(os.path.abspath(installed[name].locate_file(f))) for f in listed}
    return files


def launcher():
    """runtime\\AutoEQ Studio.exe: pythonw.exe with AutoEQ Studio's name, version and icon (brand_exe.py says why)."""
    with tempfile.TemporaryDirectory(prefix="aeqs-ico-") as tmp:
        ico = os.path.join(tmp, "AutoEQ Studio.ico")
        brand_exe.write_icon_file(ico)
        return brand_exe.launcher_bytes(os.path.join(sys.base_prefix, "pythonw.exe"), ico, paths.VERSION)


def runtime_entries():
    """[(path in the program's folder, source)] for runtime\\: Python itself and the app's packages."""
    base, out = sys.base_prefix, []
    for n in RUNTIME_FILES:
        if os.path.isfile(os.path.join(base, n)):
            out.append((f"runtime/{n}", os.path.join(base, n)))
    out.append(("runtime/AutoEQ Studio.exe", launcher()))
    for top in ("DLLs", "Lib"):
        for d, subs, names in os.walk(os.path.join(base, top)):
            subs[:] = [s for s in subs if s not in SKIP_LIB and not s.startswith("pip-")]
            for n in names:
                if not n.endswith((".pyc", ".pyo")):
                    p = os.path.join(d, n)
                    out.append(("runtime/" + os.path.relpath(p, base).replace(os.sep, "/"), p))
    sp = _site_packages()
    dev = development_files(sp)
    for d, subs, names in os.walk(sp):
        rel = os.path.relpath(d, sp).replace(os.sep, "/")
        # (not the packages' own test suites, 23 MB and 1,180 files the app never loads, whose deepest compiled file
        # went past the installer's folder-length limit; nor ruff, the linter: review 2)
        subs[:] = [s for s in subs if s != "__pycache__" and not (rel == "." and (s == "pip" or s.startswith("pip-")))
                   and not (rel == "PySide6" and s in SKIP_QT) and s != "tests"
                   and not (rel == "." and (s == "ruff" or s.startswith("ruff-")))]
        for n in names:
            if n.endswith((".pyc", ".pyo")) or rel == "PySide6" and (n.endswith(".exe") or n.startswith(SKIP_QT_FILES)):
                continue
            p = os.path.join(d, n)
            if os.path.normcase(os.path.abspath(p)) in dev:
                continue
            out.append(("runtime/Lib/site-packages/" + os.path.relpath(p, sp).replace(os.sep, "/"), p))
    return out


# (the app's modules the runtime's Python must import by itself: the window, Make an EQ, the EQ part's maths, the
# tracer and its text reader, Listen and its sound)
RUNTIME_MODULES = ("ui.app", "ui.window", "ui.eq_page", "eq.service", "eq.engines", "eq.pipeline", "ui.trace_window",
                   "ui.listen", "ui.audio", "ui.ocr")


def check_runtime(folder):
    """The Python of a folder that has runtime\\ (runtime\\python.exe in FOLDER), with the program's code and tests
    from here, in two steps:
    1. that Python alone (-I: nothing borrowed from this PC's Python or .venv) imports every module of the app
       (RUNTIME_MODULES), its folders in a temporary one (never your files, Equalizer APO or EQ Switcher's settings):
       a package left out of the runtime shows here;
    2. the whole self-test (app\\tools\\selftest.py: every test) with that Python. The tests need pytest, which is
       never shipped: its files (development_files(): pytest, pytest-timeout, Ruff and what they need) are copied
       from .venv into the same temporary folder and lent to that one run through PYTHONPATH, so every process the
       tests start (copies of the app, fitting workers) runs on the runtime's Python too.
    Prints the lines that aren't "ok" and gives the self-test's exit code (1 when step 1 fails); the temporary
    folder is deleted."""
    import time
    py = os.path.join(folder, "runtime", "python.exe")
    if not os.path.isfile(py):
        raise SystemExit(f"There is no runtime\\python.exe in {folder}.")
    work = tempfile.mkdtemp(prefix="aeqs-runtime-check-")
    try:
        env = dict(os.environ, PYTHONIOENCODING="utf-8", QT_QPA_PLATFORM="offscreen",
                   AUTOEQSTUDIO_ROOT=os.path.join(work, "studio"),
                   AUTOEQSTUDIO_DATA=os.path.join(work, "studio", "data"),
                   AUTOEQSTUDIO_DOCUMENTS=os.path.join(work, "documents"),
                   AUTOEQSTUDIO_APO_CONFIG=os.path.join(work, "apo", "config"),
                   AUTOEQSTUDIO_OLD_SETTINGS=os.path.join(work, "old", "settings.json"))
        code = f"import sys; sys.path.insert(0, sys.argv[1]); import {', '.join(RUNTIME_MODULES)}; print('imported')"
        out = subprocess.run([py, "-I", "-c", code, APP], capture_output=True, text=True, encoding="utf-8",
                             errors="replace", env=env, timeout=600)
        if out.returncode or "imported" not in out.stdout:
            print("FAIL runtime: its Python alone can't import every module of the app:\n"
                  + (out.stderr or out.stdout)[-1500:])
            return 1
        print(f"ok   runtime: its Python alone imports every module of the app ({', '.join(RUNTIME_MODULES)})")
        lent = os.path.join(work, "development-packages")
        sp = _site_packages()
        dev = development_files(sp)
        for d, subs, names in os.walk(sp):  # (each file with its own name's case: Python's imports go by it)
            subs[:] = [s for s in subs if s != "__pycache__"]
            for n in names:
                p = os.path.join(d, n)
                if os.path.normcase(os.path.abspath(p)) in dev:
                    dest = os.path.join(lent, os.path.relpath(p, sp))
                    os.makedirs(os.path.dirname(dest), exist_ok=True)
                    shutil.copy2(p, dest)
        out = subprocess.run([py, os.path.join(TOOLS, "selftest.py")], capture_output=True, text=True,
                             encoding="utf-8", errors="replace",
                             env=dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONPATH=lent))
        print("\n".join(line for line in out.stdout.splitlines() if not line.startswith("ok")))
        if out.returncode and out.stderr.strip():
            print(out.stderr[-1500:])
        return out.returncode
    finally:
        for _ in range(20):  # (a process that's just ended may still hold a file for a moment)
            shutil.rmtree(work, ignore_errors=True)
            if not os.path.exists(work):
                break
            time.sleep(0.3)


# ---------------------------------------------------------------- the installer
def staged():
    """All of the installer's files as it lays them out: [(path in the program's folder, source)]."""
    out = program_files() + runtime_entries()
    out.append(("app/installed.txt", b"AutoEQ Studio's installer installed this program. Your files are not in this "
                                     b"folder (app\\paths.py).\r\n"))
    if "--test-build" in sys.argv:  # (paths.TEST_BUILD: its own folders, channel and mutex; no real APO)
        out.append(("app/test-build.txt", b"A test version of the installer (make_installer.py --test-build).\r\n"))
    return out


def build(stage, out_dir):
    entries = staged()
    for rel, src in entries:
        dest = os.path.join(stage, *rel.split("/"))
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        if isinstance(src, bytes):
            with open(dest, "wb") as fh:
                fh.write(src)
        else:
            shutil.copy2(src, dest)
    brand_exe.write_icon_file(os.path.join(stage, "AutoEQ Studio.ico"))
    print(f"{len(entries)} files are in the temporary folder. Python makes the .pyc files …", flush=True)
    subprocess.run([sys.executable, "-m", "compileall", "-q", "-j", "0", os.path.join(stage, "app"),
                    os.path.join(stage, "runtime", "Lib")], check=False, capture_output=True)
    print("Inno Setup makes the installer (some minutes) …", flush=True)
    test = ["/DTestBuild"] if "--test-build" in sys.argv else []
    run = subprocess.run([find_iscc(), "/Qp", *test, f"/DAppVersion={paths.VERSION}", f"/DStage={stage}", f"/DOutDir={out_dir}",
                          os.path.join(TOOLS, "installer.iss")], capture_output=True, text=True)
    if run.returncode:
        raise SystemExit("Inno Setup did not make the installer:\n" + (run.stdout + run.stderr)[-2000:])
    name = "AutoEQ Studio (test)" if test else "AutoEQ Studio"
    return os.path.join(out_dir, f"{name} Setup {paths.VERSION}.exe")


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if "--check-runtime" in sys.argv:
        return check_runtime(sys.argv[sys.argv.index("--check-runtime") + 1])
    out_dir = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else os.path.join(ROOT, "releases")
    find_iscc()  # (said before the self-test's minute, not after)
    if "--no-test" not in sys.argv:
        selftest()
    os.makedirs(out_dir, exist_ok=True)
    stage = tempfile.mkdtemp(prefix="aeqs-setup-")  # (short: the deepest file is 122 characters below it)
    try:
        exe = build(stage, out_dir)
    finally:
        shutil.rmtree(stage, ignore_errors=True)
    print(f"Result: {exe} ({os.path.getsize(exe) / 2**20:.0f} MB, version {paths.VERSION}).")
    print("Send the installer to a person, or start it. It installs AutoEQ Studio for the person who starts it. An "
          "administrator is not necessary. If Windows shows \"Windows protected your PC\" (the installer has no "
          "signature), click \"More info\". Then click \"Run anyway\".")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit as e:
        if e.code is None or isinstance(e.code, int):  # (an exit code: --check-runtime gives the self-test's)
            raise
        print(e)  # (a message: why nothing was made)
        sys.exit(1)
