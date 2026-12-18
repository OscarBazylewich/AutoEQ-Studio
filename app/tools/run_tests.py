r"""AutoEQ Studio's tests (the tests folder), each part in a process of its own, and a short summary in plain words.

    ".venv\Scripts\python.exe" app\tools\run_tests.py [PATHS ...] [--quick] [--jobs N] [--out DIR] [--all]
                                                      [--timeout MINUTES] [-- PYTEST-ARGS]

PATHS      test folders or files (default: the whole tests folder; one test, file.py::test_name, works too). They are
           grouped by part, the first folder under tests\ (switcher, eq, eq_screen, ui...; tests\helpers and
           tests\fixtures hold no tests), and each part runs in a pytest process of its own: one part's windows,
           worker processes and loaded modules never meet another's.
--quick    leaves out the slow tests (Make an EQ's screen, long fitting runs). A part left with nothing to run says
           so: that's no failure.
--jobs N   how many processes run at once (AUTOEQSTUDIO_TEST_JOBS when it's set; else 15/32 of the logical
           processors, 1 to 15: on this PC's 32 (16 cores), 2026-12-17, 13 at a time took 3 min 37 s, 14 took 3 min
           23 to 26 s, 15 took 3 min 15 to 17 s and 16 took 4 min 0 s). A part that takes
           long runs as several processes side by side, each with a piece of its tests (tests\helpers\shards.py):
           as many as make the whole run end soonest (plan), from the times in tests\timings.json.
--timings  after a run of every test that passed, writes tests\timings.json: each test's time in this run.
--out DIR  keeps each part's check log (<part>.jsonl) and pytest's output (<part>.txt) in DIR. Without it they go in
           a temporary folder, deleted when everything passed and kept (its place printed) when not.
--all      also prints every check's own line, ok or FAIL.
--timeout  a part still running after this many minutes (default 30; fractions too: 0.5 is half a minute) is ended,
           with everything it started.
-- ...     anything after -- goes to pytest as it is (e.g. -- -k theme -x).

The summary, from the check logs: "ok" with a count for each part that passed; a FAIL line for each check or test
that failed (naming its test), and for a part whose process ended before its tests did (naming the last test it
started); a skip, xfail or note line for each test skipped, failing as expected (a known bug), or with an error inside
a Qt call-back (which also fails that test, in its clean-up: a FAIL line of its own); the totals; and last "All checks
passed." or "<n> check(s) failed.". Exit code 0 when
everything passed, 1 when not, 2 for a wrong command line. Without pytest it says so in one FAIL line (exit code 1):
the release tools show the self-test's FAIL lines. For relevant_tests.py's --run --quick (say_left_out): when --quick
left out tests it chose (slow ones), a note line before the last says how many, and the last line, when everything
that ran passed, is "All the checks that ran passed." (the self-test's own lines never change).

Each part's process goes in a Windows job object of its own, which ends everything in it when it's closed: the runner
closes it when the part ends (or runs past --timeout), so no copy of the app, fitting worker or anything else a test
started is left running, even when pytest's own time limit ended the process at once.

For other tools: main(argv) and run(), each giving the exit code (run's own docstring lists its arguments).
"""
import argparse
import ctypes
import dataclasses
import importlib.util
import heapq
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from ctypes import wintypes

PROJECT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
NOT_PARTS = ("helpers", "fixtures")
INSTALL = r'".venv\Scripts\python.exe" -m pip install -r app\requirements-dev.txt'
NO_PYTEST = f"FAIL pytest isn't installed here (the tests need it): {INSTALL}"
NO_TIMEOUT_PLUGIN = f"FAIL pytest-timeout isn't installed here (the tests need it): {INSTALL}"
DEFAULT_TIMEOUT = 30.0  # minutes


# ---------------------------------------------------------------- the job object (Windows' own, through ctypes)
class _BasicLimits(ctypes.Structure):
    _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD), ("SchedulingClass", wintypes.DWORD)]


class _ExtendedLimits(ctypes.Structure):
    _fields_ = [("BasicLimitInformation", _BasicLimits), ("IoInfo", ctypes.c_uint64 * 6),
                ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]


class _Accounting(ctypes.Structure):
    _fields_ = [("TotalUserTime", ctypes.c_int64), ("TotalKernelTime", ctypes.c_int64),
                ("ThisPeriodTotalUserTime", ctypes.c_int64), ("ThisPeriodTotalKernelTime", ctypes.c_int64),
                ("TotalPageFaultCount", wintypes.DWORD), ("TotalProcesses", wintypes.DWORD),
                ("ActiveProcesses", wintypes.DWORD), ("TotalTerminatedProcesses", wintypes.DWORD)]


_KILL_ON_JOB_CLOSE = 0x2000          # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
_EXTENDED_LIMITS = 9                 # JobObjectExtendedLimitInformation
_ACCOUNTING = 1                      # JobObjectBasicAccountingInformation
_SET_QUOTA_AND_TERMINATE = 0x0100 | 0x0001

if sys.platform == "win32":
    _k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _k32.CreateJobObjectW.restype = wintypes.HANDLE
    _k32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    _k32.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    _k32.QueryInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD,
                                               ctypes.c_void_p]
    _k32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    _k32.OpenProcess.restype = wintypes.HANDLE
    _k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    _k32.CloseHandle.argtypes = [wintypes.HANDLE]
else:  # (the app is Windows only: no job objects elsewhere)
    _k32 = None


class Job:
    """One part's Windows job object: every process put in it, and everything those start, is ended when it's
    closed (JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE). error: why it couldn't be made, or None."""

    def __init__(self):
        self.handle = None
        self.error = None
        if _k32 is None:
            self.error = "no job objects here (not Windows)"
            return
        handle = _k32.CreateJobObjectW(None, None)
        if not handle:
            self.error = f"Windows error {ctypes.get_last_error()} making a job object"
            return
        info = _ExtendedLimits()
        info.BasicLimitInformation.LimitFlags = _KILL_ON_JOB_CLOSE
        if not _k32.SetInformationJobObject(handle, _EXTENDED_LIMITS, ctypes.byref(info), ctypes.sizeof(info)):
            self.error = f"Windows error {ctypes.get_last_error()} setting up a job object"
            _k32.CloseHandle(handle)
            return
        self.handle = handle

    def add(self, pid) -> bool:
        """Put a process in the job (right after it started: before it can start anything of its own)."""
        if not self.handle:
            return False
        process = _k32.OpenProcess(_SET_QUOTA_AND_TERMINATE, False, int(pid))
        if not process:
            self.error = f"Windows error {ctypes.get_last_error()} opening the process"
            return False
        try:
            if _k32.AssignProcessToJobObject(self.handle, process):
                return True
            self.error = f"Windows error {ctypes.get_last_error()} putting the process in a job object"
            return False
        finally:
            _k32.CloseHandle(process)

    def active(self) -> int:
        if not self.handle:
            return 0
        info = _Accounting()
        if not _k32.QueryInformationJobObject(self.handle, _ACCOUNTING, ctypes.byref(info), ctypes.sizeof(info),
                                              None):
            return 0
        return info.ActiveProcesses

    def close(self):
        if self.handle:
            _k32.CloseHandle(self.handle)
            self.handle = None


def _kill_tree(pid):
    """A part ended without a job object: taskkill ends it and what it started (while its parent is still there)."""
    subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL)


# ---------------------------------------------------------------- the parts
def _has_tests(folder):
    for _here, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if d != "__pycache__" and not d.startswith(".")]
        if any(f.startswith("test_") and f.endswith(".py") for f in files):
            return True
    return False


def _inside(path, folder):
    path, folder = os.path.normcase(os.path.abspath(path)), os.path.normcase(os.path.abspath(folder))
    return path == folder or path.startswith(folder.rstrip(os.sep) + os.sep)


def find_parts(paths=(), root=None, cwd=None) -> dict:
    """{part: [the paths pytest gets, from the project's folder]}: every path given put in its part, the first folder
    under tests\\ (the whole tests folder: every part in it; a test file straight in tests\\: the part "tests").
    A relative path is taken from the current folder when that's in the project (and the path is there), else from
    the project's folder. Raises ValueError, in plain words, for a path that isn't a test folder or file of this
    project."""
    root = os.path.abspath(root or PROJECT)
    tests = os.path.join(root, "tests")
    cwd = os.path.abspath(cwd or os.getcwd())
    parts = {}
    for given in list(paths) or [tests]:
        given = str(given)
        file_part, sep, rest = given.partition("::")
        full = os.path.normpath(os.path.join(cwd, file_part))
        if not os.path.isabs(file_part) and not (_inside(cwd, root) and os.path.exists(full)):
            full = os.path.normpath(os.path.join(root, file_part))
        if not os.path.exists(full):
            raise ValueError(f"no such test folder or file: {given}")
        try:
            rel = os.path.relpath(full, tests)
        except ValueError:  # (another drive)
            rel = os.pardir
        if rel == os.curdir:
            if sep:
                raise ValueError(f"not a test: {given}")
            for name in sorted(os.listdir(tests)):
                sub = os.path.join(tests, name)
                if os.path.isdir(sub) and name not in NOT_PARTS and not name.startswith((".", "__")) \
                        and _has_tests(sub):
                    parts.setdefault(name, []).append(f"tests/{name}")
                elif name.startswith("test_") and name.endswith(".py") and os.path.isfile(sub):
                    parts.setdefault("tests", []).append(f"tests/{name}")
            continue
        if rel == os.pardir or rel.startswith(os.pardir + os.sep):
            raise ValueError(f"{given} isn't in the tests folder ({tests})")
        first = rel.split(os.sep)[0]
        if first in NOT_PARTS:
            raise ValueError(f"{given}: tests\\{first} holds no tests (the tests' {first}), so it isn't a part")
        part = first if os.path.isdir(os.path.join(tests, first)) else "tests"
        parts.setdefault(part, []).append(os.path.relpath(full, root).replace(os.sep, "/") + sep + rest)
    for part, got in parts.items():  # (a part's own folder given: that alone, nothing inside it twice)
        whole = f"tests/{part}"
        parts[part] = [whole] if whole in got else list(dict.fromkeys(got))
    return parts


def _size(root, paths):
    """About how much a part has to do (its test files' size): the biggest parts start first."""
    total = 0
    for p in paths:
        full = os.path.join(root, p.partition("::")[0])
        if os.path.isfile(full):
            total += os.path.getsize(full)
            continue
        for here, dirs, files in os.walk(full):
            dirs[:] = [d for d in dirs if d != "__pycache__"]
            total += sum(os.path.getsize(os.path.join(here, f)) for f in files
                         if f.startswith("test_") and f.endswith(".py"))
    return total


TIMINGS = "tests/timings.json"
SHORTEST_PIECE = 20.0  # seconds: a part is cut into no more pieces than this leaves each
CLOSE = 3.0  # seconds: plans whose runs end this close count as one: the one with fewer processes
# seconds: a process's own start (Python, Qt, the test session's page; measured 2026-12-17: up to 30 s in
# tests\eq_screen, under 10 s elsewhere). With 20 the self-test took 3 min 23 s, with 10 s 3 min 33 to 39 s
PIECE_START = 20.0


def read_timings(root) -> tuple:
    """({test id: seconds}, the ids of the slow tests) from the project's timings file (--timings writes it); empty
    without the file."""
    try:
        with open(os.path.join(root, *TIMINGS.split("/")), encoding="utf-8") as fh:
            got = json.load(fh)
        seconds = {str(k): float(v) for k, v in got.get("seconds", {}).items()}
        slow = {str(k): float(v) for k, v in got.get("slow_seconds", {}).items()}
    except (OSError, ValueError, AttributeError, TypeError):
        return {}, set()
    return {**seconds, **slow}, set(slow)


def estimate(paths, seconds, left_out=()) -> float:
    """About how long a part's paths take: the timings of the tests in them, without the ones left out."""
    total = 0.0
    for test, took in seconds.items():
        if test not in left_out and any(test == p or test.startswith((p + "/", p + "::", p + "[")) for p in paths):
            total += took
    return total


def run_time(times, pieces, jobs) -> float:
    """About how long a run takes: its processes, the longest first, each in the first of the `jobs` places that is
    free (as run_all starts them), each PIECE_START longer than its tests."""
    free = [0.0] * max(1, jobs)
    for took in sorted((times[p] / pieces[p] + PIECE_START for p in times for _k in range(pieces[p])), reverse=True):
        heapq.heapreplace(free, free[0] + took)
    return max(free)


def plan(times, jobs) -> dict:
    """{part: its number of pieces} from {part: its seconds}: of the plans that cut each part to fit one length of a
    process, the one whose run ends soonest (run_time; of the ones that end within CLOSE of it, the one with the fewest processes). Never more than
    `jobs` pieces for a part, each SHORTEST_PIECE or longer; one each without times. (A part's share of the time
    alone made more processes than places: a short part waited for a place behind the long ones' pieces, a run of
    3 min 55 s whose longest process took 3 min 11 s.)"""
    def most(took):
        return max(1, min(jobs, int(took // SHORTEST_PIECE)))
    lengths = {took / k for took in times.values() for k in range(1, most(took) + 1) if took > 0}
    plans = [{part: 1 for part in times}]
    for length in sorted(lengths):
        plans.append({part: min(most(took), max(1, math.ceil(took / length - 1e-9))) for part, took in times.items()})
    timed = [(run_time(times, pieces, jobs), sum(pieces.values()), pieces) for pieces in plans]
    soonest = min(t for t, _n, _p in timed)
    return dict(min((n, t, sorted(p.items())) for t, n, p in timed if t <= soonest + CLOSE)[2])


def write_timings(root, logs) -> int:
    """Write the project's timings file from a whole run's check logs; returns how many tests it names (the ones of
    0.2 s or more: the others count helpers.shards.UNKNOWN)."""
    took, slow = {}, set()
    for log in logs:
        for rec in read_log(log):
            test = str(rec.get("test") or "")
            if rec.get("event") == "report":
                took[test] = took.get(test, 0.0) + float(rec.get("duration") or 0)
            elif rec.get("event") == "start" and rec.get("slow"):
                slow.add(test)
    kept = {test: round(s, 1) for test, s in took.items() if s >= 0.2}
    data = {"seconds": {t: s for t, s in sorted(kept.items()) if t not in slow},
            "slow_seconds": {t: s for t, s in sorted(kept.items()) if t in slow}}
    with open(os.path.join(root, *TIMINGS.split("/")), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(data, fh, indent=0, ensure_ascii=False)
        fh.write("\n")
    return len(kept)


def default_jobs():
    try:
        jobs = int(os.environ.get("AUTOEQSTUDIO_TEST_JOBS", ""))
    except ValueError:
        jobs = 0
    return jobs if jobs >= 1 else max(1, min(15, (os.cpu_count() or 1) * 15 // 32))


def part_env(part, out, side_by_side, base=None, piece=None) -> dict:
    """A part's environment: its own check log and the runner's output folder; the worker cap and the time factor
    (kept when they're set already: a busy PC, or several runs at once, sets its own); no bytecode files, UTF-8
    output, and Python's own report of a crash. piece (k, n): the process runs piece k of the part's n
    (tests\\helpers\\shards.py), with a check log of its own."""
    env = dict(os.environ if base is None else base)
    env["AUTOEQSTUDIO_CHECK_LOG"] = os.path.join(out, f"{piece_name(part, piece)}.jsonl")
    env.pop("AUTOEQSTUDIO_SHARD", None)
    if piece:
        env["AUTOEQSTUDIO_SHARD"] = f"{piece[0]}/{piece[1]}"
    env["AUTOEQSTUDIO_TEST_OUT"] = out
    if not env.get("AUTOEQSTUDIO_MAX_WORKERS"):
        env["AUTOEQSTUDIO_MAX_WORKERS"] = str(max(1, min(4, (os.cpu_count() or 1) // (2 * max(1, side_by_side)))))
    if side_by_side > 1 and not env.get("AUTOEQSTUDIO_TIME_FACTOR"):
        env["AUTOEQSTUDIO_TIME_FACTOR"] = "2"  # (parts side by side: every check that times itself gets twice as long)
    env.update(PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8", PYTHONFAULTHANDLER="1")
    return env


# ---------------------------------------------------------------- reading a part's check log
def piece_name(part, piece=None) -> str:
    """The name of a process's logs: the part's, or "eq.2of3" for piece 2 of its 3."""
    return f"{part}.{piece[0]}of{piece[1]}" if piece else part


def read_log(path) -> list:
    """The check log's lines (one JSON object each); a line that can't be read (cut short as a process was ended)
    is left out."""
    records = []
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                try:
                    record = json.loads(line)
                except ValueError:
                    continue
                if isinstance(record, dict):
                    records.append(record)
    except OSError:
        pass
    return records


def _plural(n, word):
    return f"{n} {word}" if n == 1 else f"{n} {word}es" if word.endswith("s") else f"{n} {word}s"


def _left_running_note(part, n, how):
    """The note for processes a part's tests left running (ended now `how`)."""
    were = "was" if n == 1 else "were"
    return f"note {part}: {_plural(n, 'process')} its tests started {were} still running when they ended ({how})"


def duration(seconds) -> str:
    """2.3 s, or 2 min 51 s."""
    if seconds < 60:
        return f"{seconds:.1f} s"
    minutes, rest = divmod(int(round(seconds)), 60)
    return f"{minutes} min {rest} s"


def _exit_code_text(code) -> str:
    """An exit code, with Windows' own form for a crash's (3221225477 is 0xC0000005, an access violation)."""
    if code is None:
        return "none"
    return f"{code} (0x{code & 0xFFFFFFFF:08X})" if code > 255 or code < 0 else str(code)


_TIMEOUT_LINE = re.compile(r"^\++ Timeout \++\s*$", re.M)  # (pytest-timeout's, before it ends the process)
_CRASH_LINE = re.compile(r"^(Windows fatal exception: .*|Fatal Python error: .*)$", re.M)  # (faulthandler's)
_COLLECT_TITLE = re.compile(r"^_+ ERROR collecting (.+?) _+\s*$")


def collection_errors(output) -> list:
    """pytest's errors in reading test files ("<file>: <the error>"), from its output."""
    found, current = {}, None
    for line in (output or "").splitlines():
        m = _COLLECT_TITLE.match(line)
        if m:
            current = m.group(1)
            found.setdefault(current, "")
        elif current and line.startswith("E   "):
            found[current] = line[4:].strip()  # (the last E line of the section: the error itself)
        elif line.startswith("ERROR ") and " - " not in line and line[6:].strip() not in found:
            found.setdefault(line[6:].strip(), "")
    return [f"{name}: {error}" if error else name for name, error in found.items()]


def _why_stopped(output):
    """Why pytest stopped before any test, from its output: an error reading a test file, a wrong argument, a crash,
    or its last line."""
    errors = collection_errors(output)
    if errors:
        return errors[0] + (f" (and {len(errors) - 1} more)" if len(errors) > 1 else "")
    lines = [line.strip() for line in (output or "").splitlines() if line.strip() and not line.startswith("# ")]
    for line in lines:
        if line.startswith("ERROR: "):
            return line[7:]
    crash = _CRASH_LINE.search(output or "")
    if crash:
        return crash.group(1)
    return lines[-1].strip(" !=") if lines else ""


def _strays_text(found):
    """allowed_strays' list of [what showed, how many times], in words."""
    words = []
    for item in found or []:
        if isinstance(item, (list, tuple)) and len(item) == 2:
            words.append(f"{item[0]} ({_plural(item[1], 'time')})")
        else:
            words.append(str(item))
    return ", ".join(words)


@dataclasses.dataclass
class PartResult:
    """One part's summary: its lines, ready to print."""
    part: str
    returncode: object
    seconds: float
    checks: int = 0
    tests: int = 0
    nothing_to_run: bool = False
    nothing_why: str = "pytest found no test to run here"
    fails: list = dataclasses.field(default_factory=list)        # "FAIL ..." lines
    skips: list = dataclasses.field(default_factory=list)        # "skip ..." and "xfail ..." lines
    notes: list = dataclasses.field(default_factory=list)        # "note ..." lines
    check_lines: list = dataclasses.field(default_factory=list)  # every check's own line (--all)
    left_out: list = dataclasses.field(default_factory=list)     # the slow tests --quick left out
    last_started: str = ""
    split: object = None  # (a piece: the tests it split, tests\\helpers\\shards.py's "split" line)

    def lines(self, show_all=False) -> list:
        """What's printed as the part ends: (--all: every check's line, then) its ok line or its FAIL lines."""
        out = list(self.check_lines) if show_all else []
        if self.fails:
            return out + self.fails
        if self.nothing_to_run:
            return out + [f"ok   {self.part}: nothing to run ({self.nothing_why})"]
        return out + [f"ok   {self.part}: {_plural(self.checks, 'check')} in {_plural(self.tests, 'test')} "
                      f"({duration(self.seconds)})"]


def combine(part, pieces, seconds) -> PartResult:
    """One summary for a part that ran as several processes: the counts added, every line kept once."""
    if len(pieces) == 1:
        return pieces[0]
    codes = [p.returncode for p in pieces]
    worst = next((c for c in codes if c not in (0, 5)), 5 if all(c == 5 for c in codes) else 0)
    res = PartResult(part, worst, seconds, checks=sum(p.checks for p in pieces), tests=sum(p.tests for p in pieces),
                     nothing_to_run=all(p.nothing_to_run for p in pieces), nothing_why=pieces[0].nothing_why,
                     last_started=pieces[-1].last_started)
    if len({p.split for p in pieces}) > 1 or pieces[0].split is None:
        # (a test left out of every piece would be missed with no line: each piece still ends as passed)
        res.returncode = worst if worst not in (0, 5) else 1
        res.nothing_to_run = False
        res.fails.append(f"FAIL {part}: its {len(pieces)} processes did not split the same tests ("
                         + ", ".join("no split line" if p.split is None else f"{p.split[0]} tests" for p in pieces)
                         + "), so a test may have run in none of them. A test file or tests/timings.json changed "
                         "during the run: run it again.")
    for p in pieces:
        res.fails += [line for line in p.fails if line not in res.fails]
        res.notes += p.notes
        res.check_lines += p.check_lines
        res.skips += [line for line in p.skips if line not in res.skips]
        res.left_out += [test for test in p.left_out if test not in res.left_out]
    return res


_PHASES = {"setup": "an error before the test ran (in setting it up)", "call": "the test failed",
           "teardown": "an error after the test (in its clean-up)"}


def summarize(part, records, returncode, *, seconds=0.0, txt="", output="", timed_out=False, timeout=None,
              quick=False) -> PartResult:
    """A part's summary from its check log's lines (records), its process's exit code and its pytest output text:
    see the module's docstring. txt: where its output is kept (named in a FAIL line about the process); timeout: the
    --timeout in minutes (named when timed_out)."""
    res = PartResult(part, returncode, seconds)
    started = {}             # test -> the phases reported (setup, call, teardown)
    failed_checks = set()    # tests with a failed check
    qt_errors = {}           # (test, text) -> how many times
    see = f"see {txt}" if txt else "see its pytest output"
    # (a test marked xfail, a known bug, fails as expected: its failed checks are no failure. Its report comes after
    # its checks, so these are found first)
    xfailed = {str(r.get("test") or "") for r in records if r.get("event") == "report"
               and r.get("outcome") == "xfailed"}
    for rec in records:
        event, test = rec.get("event"), str(rec.get("test") or "")
        if event == "start":
            started.setdefault(test, set())
            res.last_started = test
        elif event == "split":
            res.split = (rec.get("tests"), rec.get("mark"))
        elif event == "check":
            name, ok, detail = str(rec.get("name", "?")), rec.get("ok"), str(rec.get("detail") or "")
            if rec.get("skipped") or ok is None:
                res.check_lines.append(f"skip {name}  ({detail})")
                continue
            res.checks += 1
            if ok:
                res.check_lines.append(f"ok   {name}")
                continue
            if test in xfailed:
                res.check_lines.append(f"xfail {name}" + (f"  ({detail})" if detail else ""))
                continue
            failed_checks.add(test)
            res.check_lines.append(f"FAIL {name}" + (f"  ({detail})" if detail else ""))
            res.fails.append(f"FAIL {part}: {name}" + (f"  ({detail})" if detail else "") + f"  [{test}]")
        elif event == "report":
            when, outcome, message = rec.get("when"), rec.get("outcome"), str(rec.get("message") or "")
            started.setdefault(test, set()).add(when)
            if outcome == "failed":
                if test in failed_checks and message.startswith("FAIL "):
                    continue  # (failed because of its failed checks: they have their lines already)
                what = _PHASES.get(when, f"an error ({when})")
                res.fails.append(f"FAIL {part}: {what}" + (f": {message}" if message else "") + f"  [{test}]")
            elif outcome == "skipped":
                line = f"skip {test}: {message}"
                if line not in res.skips:
                    res.skips.append(line)
            elif outcome == "xfailed":
                res.skips.append(f"xfail {test}: {message}")
            elif outcome == "xpassed":
                res.notes.append(f"note {test}: marked as a known failure (xfail), but it passed: {message}")
        elif event == "qt_error":
            key = (test, str(rec.get("text") or ""))
            qt_errors[key] = qt_errors.get(key, 0) + 1
        elif event == "allowed_strays":
            res.notes.append(f"note {test}: shown as windows of their own, allowed by its allow_strays mark "
                             f"({rec.get('reason', '')}): {_strays_text(rec.get('found'))}")
        elif event == "guard":
            blocked = [str(b) for b in rec.get("blocked") or []] or ["(nothing said)"]
            more = f" (and {len(blocked) - 1} more)" if len(blocked) > 1 else ""
            res.fails.append(f"FAIL {part}: the test guard blocked, after the last test: {blocked[0]}{more}  [{test}]")
        elif event == "left_out":
            res.left_out += [str(t) for t in rec.get("tests") or [] if str(t) not in res.left_out]
        elif event == "left_running":  # (the test process's own job, at its very end: helpers.subproc)
            res.notes.append(_left_running_note(part, len(rec.get("pids") or []), "ended with the test process"))
    for (test, text), count in qt_errors.items():
        times = f" ({count} times)" if count > 1 else ""
        res.notes.append(f"note {test}: an error inside a Qt call-back: {text}{times}")
    res.tests = len(started)

    # How the process ended.
    unfinished = bool(res.last_started) and "teardown" not in started.get(res.last_started, set())
    last = f"last test started: {res.last_started}" if res.last_started else "no test had started"
    crash = _CRASH_LINE.search(output or "")
    if timed_out:
        limit = duration(timeout * 60) if timeout else "its time limit"
        res.fails.append(f"FAIL {part}: still running after {limit} (--timeout), so it was ended with everything it "
                         f"started ({last}; {see})")
    elif returncode == 5 and not started:
        res.nothing_to_run = True
        if quick:
            res.nothing_why = "every test here is slow, and --quick leaves those out"
    elif unfinished:
        why = ("a test ran past its time limit; " if _TIMEOUT_LINE.search(output or "")
               else f"a crash: {crash.group(1)}; " if crash else "")
        res.fails.append(f"FAIL {part}: the test process ended without finishing ({why}exit code "
                         f"{_exit_code_text(returncode)}; {last}; {see})")
    elif returncode not in (0, 1, 5):
        if not started:
            reason = _why_stopped(output)
            res.fails.append(f"FAIL {part}: pytest stopped before running any test (exit code "
                             f"{_exit_code_text(returncode)}{': ' + reason if reason else ''}; {see})")
        else:
            res.fails.append(f"FAIL {part}: the test process ended badly after its last test (exit code "
                             f"{_exit_code_text(returncode)}{'; ' + crash.group(1) if crash else ''}; {see})")
    elif returncode != 0 and not res.fails:
        errors = collection_errors(output)
        found = f": {errors[0]}" if errors else ", but its check log shows no failure"
        res.fails.append(f"FAIL {part}: pytest says something failed (exit code {_exit_code_text(returncode)}){found}; {see}")
    return res


# ---------------------------------------------------------------- running
def _say(line=""):
    try:
        print(line, flush=True)
    except UnicodeEncodeError:  # (a console that lacks a character of a check's name: shown as ?)
        enc = getattr(sys.stdout, "encoding", None) or "ascii"
        print(line.encode(enc, "replace").decode(enc), flush=True)


def missing_packages() -> list:
    """What the tests need that this Python lacks: "pytest", "pytest_timeout" (looked for, not loaded)."""
    missing = []
    for name in ("pytest", "pytest_timeout"):
        try:
            found = importlib.util.find_spec(name) is not None
        except (ImportError, ValueError):
            found = False
        if not found:
            missing.append(name)
    return missing


class _Running:
    """One part's pytest process, started in its own job object."""

    def __init__(self, part, paths, out, env, quick, extra, root, piece=None):
        self.part = part
        self.log = os.path.join(out, f"{piece_name(part, piece)}.jsonl")
        self.txt = os.path.join(out, f"{piece_name(part, piece)}.txt")
        for path in (self.log, self.txt):  # (a log is added to, line by line: an old one in --out would mix in)
            if os.path.exists(path):
                os.remove(path)
        cmd = [sys.executable, "-m", "pytest", *paths, "-q", *(["-m", "not slow"] if quick else []), *extra]
        self.fh = open(self.txt, "wb")
        self.fh.write(f"# {subprocess.list2cmdline(cmd)}\n".encode("utf-8"))
        self.fh.flush()
        self.job = Job()
        self.started = time.monotonic()
        try:
            self.proc = subprocess.Popen(cmd, cwd=root, env=env, stdin=subprocess.DEVNULL, stdout=self.fh,
                                         stderr=subprocess.STDOUT)
        except OSError:
            self.job.close()
            self.fh.close()
            raise
        self.in_job = self.job.add(self.proc.pid)  # (at once: before pytest can start anything of its own)
        self.timed_out = False
        self.left_running = 0

    def end(self):
        """End the part now, with everything it started."""
        if self.in_job:
            self.job.close()
        else:
            _kill_tree(self.proc.pid)
        try:
            self.proc.wait(60)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait(60)

    def finish(self):
        """After the part's process ended: anything it left running is ended (the job closed), the output closed."""
        if self.in_job:
            end = time.monotonic() + 2  # (a process that's just ending still counts for a moment)
            while self.job.active() and time.monotonic() < end:
                time.sleep(0.1)
            self.left_running = self.job.active()
        self.job.close()
        self.fh.close()


def left_out_note(n) -> str:
    """The note relevant_tests.py's quick run ends with when --quick left out n of the tests it chose."""
    are, were = ("is", "was") if n == 1 else ("are", "were")
    return (f"note: {n} of the chosen tests {are} slow (Make an EQ's screen, or long fits) and {were} left out by "
            "--quick: run without --quick before you say you're done")


def run(paths=(), quick=False, jobs=None, out=None, show_all=False, extra=(), *, timeout=DEFAULT_TIMEOUT,
        root=None, say_left_out=False, timings=False) -> int:
    """Run the tests in `paths` (default: all of them), each part in its own pytest process, up to `jobs` at once,
    and print the summary. out: a folder that keeps the logs (else a temporary one, deleted when all passed); extra:
    more arguments for pytest; timeout: minutes a part may run; root: the project's folder (default: this one's);
    say_left_out (relevant_tests.py's run, whose paths are the tests a change needs): with quick, a note before the
    last line when --quick left some of them out as slow, and then "All the checks that ran passed." instead of
    "All checks passed."; timings: after a run of every test that passed, write the timings file (the times that
    cut the long parts into pieces). Returns the exit code: 0 when everything passed, 1 when not, 2 for paths that aren't
    tests."""
    missing = missing_packages()
    if missing:
        _say(NO_PYTEST if "pytest" in missing else NO_TIMEOUT_PLUGIN)
        return 1
    root = os.path.abspath(root or PROJECT)
    try:
        parts = find_parts(paths, root)
    except ValueError as e:
        _say(f"run_tests.py: {e}")
        return 2
    jobs = max(1, int(jobs)) if jobs else default_jobs()
    seconds, slow = read_timings(root)
    times = {p: estimate(parts[p], seconds, slow if quick else ()) for p in parts}
    pieces = plan(times, jobs)
    order = sorted(parts, key=lambda p: (-times[p] / pieces[p], -_size(root, parts[p]), p))  # (the longest first)
    units = [(p, (k, pieces[p]) if pieces[p] > 1 else None) for p in order for k in range(1, pieces[p] + 1)]
    side_by_side = min(jobs, len(units)) if units else 1
    temporary = not out
    out = os.path.realpath(tempfile.mkdtemp(prefix="aeqs-run-")) if temporary else os.path.abspath(out)
    os.makedirs(out, exist_ok=True)
    base = dict(os.environ)
    limit = float(timeout or DEFAULT_TIMEOUT) * 60
    began = time.monotonic()
    results = []
    in_processes = f" in {len(units)} processes" if len(units) != len(order) else ""
    _say(f"Running the tests: {_plural(len(order), 'part')}{in_processes}, {side_by_side} at a time "
         f"(each part's log: {out})")
    pending, running, logs = list(units), [], []
    first_start, done = {}, {p: [] for p in order}

    def ended(part, res):
        """A process of the part ended: with its last one, the part's lines are printed."""
        done[part].append(res)
        if len(done[part]) == pieces[part]:
            whole = combine(part, done[part], time.monotonic() - first_start.get(part, time.monotonic()))
            for line in whole.lines(show_all):
                _say(line)
            results.append(whole)

    try:
        while pending or running:
            while pending and len(running) < jobs:
                part, piece = pending.pop(0)
                first_start.setdefault(part, time.monotonic())
                try:
                    running.append(_Running(part, parts[part], out,
                                            part_env(part, out, side_by_side, base, piece), quick, list(extra),
                                            root, piece))
                    logs.append(running[-1].log)
                except OSError as e:
                    ended(part, PartResult(part, None, 0.0, fails=[f"FAIL {part}: pytest couldn't be started ({e})"]))
            time.sleep(0.1)
            for r in list(running):
                code = r.proc.poll()
                if code is None and time.monotonic() - r.started > limit:
                    r.timed_out = True
                    r.end()
                    code = r.proc.returncode
                if code is None:
                    continue
                running.remove(r)
                r.finish()
                ended(r.part, _report(r, code, quick, timeout))
    except KeyboardInterrupt:
        for r in running:
            r.end()
            r.finish()
        _say(f"Stopped (Ctrl+C): the parts still running were ended. The logs: {out}")
        return 1
    failed = [line for res in results for line in res.fails]
    for res in results:
        for line in res.skips:
            _say(line)
    for res in results:
        for line in res.notes:
            _say(line)
    if failed and temporary:
        _say(f"The logs are kept: {out} (each part's pytest output, <part>.txt, and check log, <part>.jsonl)")
    checks = sum(r.checks for r in results)
    tests = sum(r.tests for r in results)
    left_out = sum(len(r.left_out) for r in results) if quick and say_left_out else 0
    _say(f"{_plural(checks, 'check')}, {_plural(tests, 'test')}, {_plural(len(results), 'part')}, "
         f"{duration(time.monotonic() - began)}")
    if left_out:  # (else "All checks passed." would read as a clean bill for tests that never ran)
        _say(left_out_note(left_out))
    if failed:
        _say(f"{len(failed)} check(s) failed.")
        return 1
    if timings:
        if quick or extra or parts != find_parts((), root):
            _say("note: the timings file is not written: it needs a run of every test (no --quick, no paths)")
        else:
            _say(f"note: {TIMINGS} written ({_plural(write_timings(root, logs), 'test')} of 0.2 s or more)")
    if temporary:
        shutil.rmtree(out, ignore_errors=True)
    if not tests:
        _say("Nothing ran: no test was left to run.")
    else:
        _say("All the checks that ran passed." if left_out else "All checks passed.")
    return 0


def _report(r, code, quick, timeout):
    """The summary of a process that ended."""
    try:
        with open(r.txt, encoding="utf-8", errors="replace") as fh:
            output = fh.read()
    except OSError:
        output = ""
    res = summarize(r.part, read_log(r.log), code, seconds=time.monotonic() - r.started, txt=r.txt, output=output,
                    timed_out=r.timed_out, timeout=timeout, quick=quick)
    if not r.in_job and r.job.error:
        res.notes.append(f"note {r.part}: its process couldn't be put in a job object of its own ({r.job.error}): "
                         "anything it started could have been left running")
    if r.left_running:
        res.notes.append(_left_running_note(r.part, r.left_running, "ended now, with the part's job object"))
    return res


# ---------------------------------------------------------------- the command line
def _positive_int(text):
    try:
        value = int(text)
    except ValueError:
        value = 0
    if value < 1:
        raise argparse.ArgumentTypeError(f"not a number of parts at once (1 or more): {text}")
    return value


def _minutes(text):
    try:
        value = float(text)
    except ValueError:
        value = 0.0
    if not value > 0:
        raise argparse.ArgumentTypeError(f"not a number of minutes above 0 (e.g. 30, or 0.5): {text}")
    return value


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    extra = []
    if "--" in argv:
        at = argv.index("--")
        argv, extra = argv[:at], argv[at + 1:]
    parser = argparse.ArgumentParser(prog="run_tests.py", description="AutoEQ Studio's tests, each part in its own "
                                     "process, with a short summary.", epilog="Anything after -- goes to pytest.")
    parser.add_argument("paths", nargs="*", help="test folders or files (default: the whole tests folder)")
    parser.add_argument("--quick", action="store_true", help="leave out the slow tests")
    parser.add_argument("--jobs", type=_positive_int, help="how many processes run at once")
    parser.add_argument("--out", help="keep the logs in this folder")
    parser.add_argument("--all", action="store_true", dest="show_all", help="also every check's own line")
    parser.add_argument("--timeout", type=_minutes, default=DEFAULT_TIMEOUT,
                        help="minutes a part may run (default 30)")
    parser.add_argument("--timings", action="store_true", help="write the timings file after a run of every test")
    try:
        args = parser.parse_args(argv)
    except SystemExit as e:  # (a wrong command line: argparse said why)
        return e.code if isinstance(e.code, int) else 2
    return run(args.paths, quick=args.quick, jobs=args.jobs, out=args.out, show_all=args.show_all, extra=extra,
               timeout=args.timeout, timings=args.timings)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):  # (UTF-8 whatever the console: check names have characters like → and ⓘ)
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
