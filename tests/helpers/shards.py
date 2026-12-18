"""One part's tests in several pytest processes side by side (app\\tools\\run_tests.py starts them): each process gets
AUTOEQSTUDIO_SHARD "k/n" and runs piece k of n. Every process collects the same tests and makes the same split, so
each test runs in exactly one of them. Each process writes what it split into its check log (the "split" line:
how many tests, and a mark of their names and times), and run_tests.py fails a part whose pieces did not split the
same tests: a test file or the timings file changed while the pieces started, so a test may have run in no piece.

The split keeps a test file's tests together, in their order (a file's fixtures are made once, and a test may follow
on the one before it). Only a file that alone would take more than half a piece's time is cut, into runs of tests
that follow each other. The files and runs go to the pieces by their times in tests\\timings.json (selftest.py
--timings writes it), the longest first, each to the piece with the least so far. A test the file does not name
counts UNKNOWN seconds.
"""
import hashlib
import json
import math
import os

import pytest

from helpers import checks

UNKNOWN = 0.1


def timings(path) -> dict:
    """{test id: seconds} from a timings file; {} when there is none or it can't be read."""
    try:
        with open(path, encoding="utf-8") as fh:
            got = json.load(fh)
        return {str(k): float(v) for name in ("seconds", "slow_seconds") for k, v in got.get(name, {}).items()}
    except (OSError, ValueError, AttributeError, TypeError):
        return {}


def wanted(text):
    """(k, n) from "k/n" (1 <= k <= n); None for no text; ValueError for anything else."""
    if not text:
        return None
    k, sep, n = text.partition("/")
    if not (sep and k.isdigit() and n.isdigit() and 1 <= int(k) <= int(n)):
        raise ValueError(f"AUTOEQSTUDIO_SHARD is not a piece of a number of pieces (such as 2/5): {text}")
    return int(k), int(n)


def split(ids, n, seconds) -> list:
    """The test ids (in the order collected) in n pieces: a list of n lists, each in the order collected."""
    time_of = {i: max(0.0, seconds.get(i, UNKNOWN)) for i in ids}
    files = {}
    for i in ids:
        files.setdefault(i.partition("::")[0], []).append(i)
    limit = sum(time_of.values()) / n / 2
    units = []
    for tests in files.values():
        whole = sum(time_of[t] for t in tests)
        runs = min(len(tests), math.ceil(whole / limit)) if n > 1 and whole > limit > 0 else 1
        run, spent, left = [], 0.0, whole
        for t in tests:
            run.append(t)
            spent += time_of[t]
            if runs > 1 and spent >= left / runs:
                units.append(run)
                run, left, spent, runs = [], left - spent, 0.0, runs - 1
        if run:
            units.append(run)
    place = {i: at for at, i in enumerate(ids)}
    load, pieces = [0.0] * n, [[] for _ in range(n)]
    for unit in sorted(units, key=lambda u: (-sum(time_of[t] for t in u), place[u[0]])):
        k = min(range(n), key=lambda at: (load[at], at))
        load[k] += sum(time_of[t] for t in unit)
        pieces[k] += unit
    return [sorted(piece, key=place.get) for piece in pieces]


def mark(ids, seconds) -> str:
    """The same text for the same tests, in the same order, with the same times: what split() works from."""
    said = json.dumps([[i, seconds.get(i)] for i in ids], ensure_ascii=False)
    return hashlib.sha256(said.encode("utf-8")).hexdigest()[:16]


class Plugin:
    """Leaves this process the tests of its piece (after pytest's own choices: -m, -k, the paths)."""

    def __init__(self, k, n):
        self.k, self.n = k, n

    @pytest.hookimpl(trylast=True)
    def pytest_collection_modifyitems(self, config, items):
        seconds = timings(os.path.join(str(config.rootpath), "tests", "timings.json"))
        ids = [item.nodeid for item in items]
        checks.log({"event": "split", "tests": len(ids), "mark": mark(ids, seconds)})
        mine = set(split(ids, self.n, seconds)[self.k - 1])
        items[:] = [item for item in items if item.nodeid in mine]
