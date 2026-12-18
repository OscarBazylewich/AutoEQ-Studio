"""Every test runs on temporary folders and a temporary copy of the app: never your files, the real Equalizer APO
folder, AppData, the registry or the internet.

Before any test file is read (pytest reads this file first), helpers.session makes this run's own folder in TEMP: a
stand-in home, a stand-in Equalizer APO folder and a copy of the app with its samples, and points every variable the
app reads for its folders there; this process goes into a Windows job object of its own (helpers.subproc), so
everything it starts, the app's fitting workers too, ends when it ends, however it ends; the app's `paths` is then
loaded from that copy, and the guard (helpers.guard) blocks and reports anything a test must never do. The folder is
deleted when the run ends.

What else happens here, for every test:
- tests that open Make an EQ (every file in tests\\eq_screen, any test using the eq_screen fixture, any file that
  imports helpers.eqpage) are marked slow: selftest.py --quick leaves them out; the check log names the
  slow tests --quick left out (relevant_tests.py's quick run says how many);
- a test that used the check fixture fails, after it ran, listing every check that failed;
- after each test, once its fixtures (and after a file's last test, the file's) are taken down: every Qt object that
  was asked to go (deleteLater) is deleted, as the app's event loop does (helpers.qt.delete_what_was_asked); the Qt
  objects it left
  for Python's garbage collector are deleted then, and fail it (helpers.qt.free_leftovers: left, one could be deleted
  in the middle of a later test's events, which crashes the process); then the Python objects that PySide6 made for
  layout items fail it too, and are forgotten (helpers.qt.made_item_objects: Qt can delete such an item without
  telling PySide6, and a new Qt object at its address would crash the process);
- with AUTOEQSTUDIO_SHARD "k/n" this process runs piece k of n of the tests (helpers.shards: run_tests.py runs a
  long part as several processes side by side);
- the check log (AUTOEQSTUDIO_CHECK_LOG) gets a line as each test starts and one per phase of it (setup, call,
  teardown: its outcome, how long it took, and the last line of a failure, a skip's reason or an xfail's reason);
- at the end, the stray watch's one "ok" line (no control was ever shown as a window of its own), when Qt was used.
"""
import ast
import os
import sys

import pytest

sys.dont_write_bytecode = True  # (no __pycache__ for the app's copy, the helpers or the tools)
from helpers import session  # noqa: E402  (tests\ is on the path: pytest.ini)

SESSION = session.prepare()  # the folders, the variables, the app's copy, the studio
from helpers import subproc  # noqa: E402

subproc.contain_this_process()  # (this process in its job object: all it starts ends with it, however it ends)
import paths  # noqa: E402,F401  (the copy's: loaded before any tool can put the project's app\ first on the path)
from helpers import guard  # noqa: E402

guard.install(SESSION)  # the audit hook
pytest_plugins = ["helpers.fixtures_core", "helpers.fixtures_eq", "helpers.fixtures_screen"]

from helpers import checks, qt, shards  # noqa: E402
from helpers import paths as project  # noqa: E402

_SCREEN = os.path.join(project.TESTS, "eq_screen")
_eqpage_files = {}
_slow = set()  # the ids of the tests marked slow


def _under(path, folder):
    p, f = os.path.normcase(os.path.realpath(str(path))), os.path.normcase(os.path.realpath(folder))
    return p.startswith(f.rstrip(os.sep) + os.sep)


def _imports_eqpage(path):
    """Does this test file import helpers.eqpage, in any form and anywhere in it (inside functions too)? Read with
    ast, once per file: nothing of it is run."""
    key = os.path.normcase(str(path))
    if key not in _eqpage_files:
        try:
            with open(path, encoding="utf-8") as fh:
                tree = ast.parse(fh.read())
        except (OSError, SyntaxError, ValueError):
            tree = None
        found = False
        for node in ast.walk(tree) if tree is not None else ():
            if isinstance(node, ast.Import):
                found |= any(a.name == "helpers.eqpage" or a.name.startswith("helpers.eqpage.") for a in node.names)
            elif isinstance(node, ast.ImportFrom) and not node.level:
                mod = node.module or ""
                found |= (mod == "helpers.eqpage" or mod.startswith("helpers.eqpage.")
                          or (mod == "helpers" and any(a.name == "eqpage" for a in node.names)))
        _eqpage_files[key] = found
    return _eqpage_files[key]


@pytest.hookimpl(tryfirst=True)
def pytest_configure(config):
    # (tmp_path inside the session folder, spelled the long way as pytest spells it: before pytest's own
    # pytest_configure reads it)
    config.option.basetemp = os.path.join(SESSION.root, "pytest")
    try:  # (taken out of the environment: a pytest run that a test starts runs all of its own tests)
        piece = shards.wanted(os.environ.pop("AUTOEQSTUDIO_SHARD", ""))
    except ValueError as e:
        raise pytest.UsageError(str(e)) from None
    if piece:
        config.pluginmanager.register(shards.Plugin(*piece), "autoeqstudio-shard")


@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(config, items):
    for item in items:
        if (_under(item.path, _SCREEN) or "eq_screen" in getattr(item, "fixturenames", ())
                or _imports_eqpage(item.path)):
            item.add_marker(pytest.mark.slow)
        if item.get_closest_marker("slow"):
            _slow.add(item.nodeid)


def pytest_deselected(items):
    # (the slow tests --quick, -m "not slow", left out: named in the check log, so relevant_tests.py's quick run can
    # say how many of the tests a change needs it didn't run)
    slow = [item.nodeid for item in items if item.get_closest_marker("slow")]
    if slow:
        checks.log({"event": "left_out", "why": "slow", "tests": slow})


@pytest.hookimpl(wrapper=True)
def pytest_pyfunc_call(pyfuncitem):
    result = yield
    check = pyfuncitem.funcargs.get("check")
    if isinstance(check, checks.Checks):
        check.raise_if_failed()
    return result


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_setup(item):
    guard.current = item.nodeid


@pytest.hookimpl(wrapper=True)
def pytest_runtest_teardown(item, nextitem):
    first = None
    try:
        result = yield
    except BaseException as e:  # (a fixture's own check failed first: these checks still run, are logged, and then
        first, result = e, None  # that failure goes on as it was)
    # (after every fixture's clean-up, a moment when Qt is handling no event)
    qt.delete_what_was_asked()
    left = qt.free_leftovers()
    made = qt.made_item_objects()  # (after the collector: what it freed is not counted)
    stale = len(qt.in_no_layout(made))
    made = qt.forget_items(made)
    faults = []
    if left:
        checks.log({"event": "check", "test": item.nodeid, "name": qt.LEFTOVER_CHECK, "ok": False,
                    "detail": checks.short(f"left: {left}")})
        faults.append(f"FAIL {qt.LEFTOVER_CHECK}  (left: {left}; delete it before the test ends, helpers.qt.close, or "
                      f"give it a parent)")
    if made:
        said = f"left: {len(made)} {sorted(set(made))}, {stale} of them in no layout"
        checks.log({"event": "check", "test": item.nodeid, "name": qt.ITEM_OBJECT_CHECK, "ok": False,
                    "detail": checks.short(said)})
        faults.append(f"FAIL {qt.ITEM_OBJECT_CHECK}  ({said}; forgotten now. A layout with items given to a layout in "
                      f"a window (addLayout, insertLayout, addItem, insertItem) or a Python call of QLayout.itemAt "
                      f"makes them: app\\ui\\__init__.py says why)")
    if first is not None:
        raise first
    if faults:
        pytest.fail("\n".join(faults), pytrace=False)
    return result


def pytest_runtest_logstart(nodeid, location):
    # ("slow": for the runner's timings file, which a --quick run reads to leave the slow tests out of its plan)
    checks.log({"event": "start", "test": nodeid, **({"slow": True} if nodeid in _slow else {})})


def _message(report):
    """The last line of a failure (without pytest.fail's "Failed: ", so a check's "FAIL …" from a clean-up reads as
    the check's line and isn't said twice in the run's summary), a skip's reason, or an xfail's reason."""
    if hasattr(report, "wasxfail"):
        return report.wasxfail
    if report.skipped and isinstance(report.longrepr, tuple):
        return str(report.longrepr[2]).removeprefix("Skipped: ")
    if report.failed:
        crash = getattr(report.longrepr, "reprcrash", None)
        lines = [line for line in str(crash.message if crash is not None else report.longreprtext).splitlines()
                 if line.strip()]
        return lines[-1].removeprefix("Failed: ") if lines else ""
    return ""


def pytest_runtest_logreport(report):
    outcome = report.outcome
    if hasattr(report, "wasxfail"):  # (marked xfail: failed as expected, or passed; a strict pass is a failure)
        outcome = "xfailed" if report.skipped else "xpassed"
    checks.log({"event": "report", "test": report.nodeid, "when": report.when, "outcome": outcome,
                "duration": round(report.duration, 3), "message": checks.short(_message(report))})


def pytest_sessionfinish(session, exitstatus):
    watch = qt.stray_watch()
    if watch is not None and watch.found:  # (shown after the last test: while a module's page was closed)
        checks.log({"event": "check", "test": guard.current, "name": qt.STRAY_CHECK, "ok": False,
                    "detail": checks.short(f"shown after the last test: {watch.found[:5]}")})
        print(f"\nFAIL {qt.STRAY_CHECK}  (shown after the last test: {watch.found[:5]})")
        session.exitstatus = pytest.ExitCode.TESTS_FAILED
    elif watch is not None and not watch.seen_any:
        checks.log({"event": "check", "test": "tests/conftest.py::stray_watch", "name": qt.STRAY_CHECK, "ok": True,
                    "detail": ""})
    breaks = qt.take_layout_breaks()
    if breaks:  # (after the last test: while a module's or the session's fixtures were taken down)
        lines = sorted({where for _test, where in breaks})
        checks.log({"event": "check", "test": guard.current, "name": qt.LAYOUT_RULE_CHECK, "ok": False,
                    "detail": checks.short(f"after the last test: {lines}")})
        print(f"\nFAIL {qt.LAYOUT_RULE_CHECK}  (after the last test: {lines})")
        session.exitstatus = pytest.ExitCode.TESTS_FAILED
    left = guard.violations()
    if left:  # (blocked after the last test: while a module's or the session's fixtures were taken down)
        checks.log({"event": "guard", "test": guard.current, "blocked": left})
        print("\nThe test guard blocked, after the last test:\n" + "\n".join(left))
        session.exitstatus = pytest.ExitCode.TESTS_FAILED


def pytest_unconfigure(config):
    session.cleanup()
