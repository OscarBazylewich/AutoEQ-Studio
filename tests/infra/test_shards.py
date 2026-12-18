"""A part's tests in pieces (helpers.shards, tests\\conftest.py, app\\tools\\run_tests.py): the split (every test in
one piece, a file's tests together and in order, only a long file cut, the pieces even), the runner's plan from the
timings file, and the summary of a part that ran as several processes. test_runner.py has a whole run in pieces."""
import json
import os

from helpers import paths, shards

run_tests = paths.import_tool("run_tests")
COVERS_FILES = ("tests/timings.json",)


def test_the_projects_timings_file(check):
    with open(os.path.join(paths.TESTS, "timings.json"), encoding="utf-8") as fh:
        data = json.load(fh)
    seconds, slow = run_tests.read_timings(paths.PROJECT)
    check("tests in pieces: the project's timings file names tests of the tests folder with their seconds, the slow "
          "ones apart, and the runner and the split read the same times",
          set(data) == {"seconds", "slow_seconds"} and len(seconds) > 100
          and all(t.startswith("tests/") and "::" in t and s > 0 for t, s in seconds.items())
          and slow == set(data["slow_seconds"])
          and shards.timings(os.path.join(paths.TESTS, "timings.json")) == seconds, len(seconds))


def _ids(sizes):
    return [f"tests/p/test_{name}.py::test_{k}" for name, n in sizes for k in range(n)]


def test_split(check):
    ids = _ids([("a", 4), ("b", 3), ("long", 12), ("c", 2), ("d", 5)])
    seconds = {i: 10.0 for i in ids if "test_long" in i}
    seconds.update({i: 1.0 for i in ids if "test_long" not in i})
    seconds.pop(ids[0])  # (a test the timings file doesn't name)
    pieces = shards.split(ids, 4, seconds)
    place = {i: at for at, i in enumerate(ids)}
    check("tests in pieces: every test is in exactly one piece, and each piece keeps the order collected",
          sorted(sum(pieces, []), key=place.get) == ids and all(p == sorted(p, key=place.get) for p in pieces),
          pieces)
    where = {i: k for k, p in enumerate(pieces) for i in p}
    short = [{where[i] for i in ids if f"test_{name}.py" in i} for name in "abcd"]
    check("tests in pieces: a file's tests stay together in one piece", all(len(s) == 1 for s in short), short)
    long_in = [sum(1 for i in p if "test_long" in i) for p in pieces]
    check("tests in pieces: only a file longer than half a piece is cut, and the pieces take about the same time",
          min(long_in) >= 2 and max(sum(seconds.get(i, shards.UNKNOWN) for i in p) for p in pieces)
          <= 1.25 * sum(seconds.values()) / 4, (long_in, pieces))
    check("tests in pieces: the same split every time, one piece holds everything, and pieces can be empty",
          shards.split(ids, 4, seconds) == pieces and shards.split(ids, 1, seconds) == [ids]
          and sorted(sum(shards.split(ids[:2], 5, {}), [])) == sorted(ids[:2])
          and shards.split([], 3, {}) == [[], [], []], shards.split(ids[:2], 5, {}))


def test_piece_asked_for(check):
    refused = []
    for bad in ("0/3", "4/3", "x", "2", "1/0", "-1/2", "1/2/3"):
        try:
            shards.wanted(bad)
        except ValueError as e:
            refused.append(str(e))
    check("tests in pieces: \"k/n\" is piece k of n, no text is every test, and anything else is refused by name",
          shards.wanted("2/5") == (2, 5) and shards.wanted("") is None and len(refused) == 7
          and all("AUTOEQSTUDIO_SHARD" in r for r in refused), refused)


def test_plan_from_the_timings(tmp_path, check, monkeypatch):
    root = str(tmp_path)
    os.makedirs(os.path.join(root, "tests"))
    none = run_tests.read_timings(root)
    with open(os.path.join(root, "tests", "timings.json"), "w", encoding="utf-8") as fh:
        json.dump({"seconds": {"tests/a/test_x.py::test_1": 30, "tests/a/sub/test_y.py::test_2[p]": 50,
                               "tests/ab/test_z.py::test_3": 5},
                   "slow_seconds": {"tests/a/test_x.py::test_4": 400}}, fh)
    seconds, slow = run_tests.read_timings(root)
    check("test runner: the timings file gives each test's seconds and which tests are slow; none without the file",
          none == ({}, set()) and len(seconds) == 4 and slow == {"tests/a/test_x.py::test_4"}, (seconds, slow))
    est = [run_tests.estimate(p, seconds, left) for p, left in (
        (["tests/a"], ()), (["tests/a"], slow), (["tests/a/test_x.py"], ()), (["tests/a/sub/test_y.py::test_2"], ()),
        (["tests/ab"], ()), (["tests/a/test_x.py::test_1", "tests/ab"], ()))]
    check("test runner: a part's time is the time of the tests in its paths (a folder, a file, one test with its "
          "parameters), without the slow ones in a quick run", est == [480, 80, 430, 50, 5, 35], est)
    plan = run_tests.plan({"big": 1200, "mid": 600, "small": 90, "tiny": 3}, 8)
    check("test runner: the parts are cut into pieces so that the run ends soonest, never more than run at once for "
          "a part, and no piece shorter than 20 s; one each without times",
          plan == {"big": 8, "mid": 6, "small": 1, "tiny": 1}
          and run_tests.plan({"only": 1000}, 4) == {"only": 4} and run_tests.plan({"only": 50}, 8) == {"only": 2}
          and run_tests.plan({"a": 0, "b": 0}, 8) == {"a": 1, "b": 1} and run_tests.plan({"a": 500}, 1) == {"a": 1},
          plan)
    # (this project's parts on 2026-12-17: cut by their share of the time they made 17 processes for 14 places, and
    # Listen, a part of 79 s, waited behind the long parts' pieces: 3 min 55 s for a run whose longest process took
    # 3 min 11 s. run_time with a start of 10 s per process says 243 s of that cut)
    parts = {"eq": 180.2, "ui": 172.9, "eq_screen": 961.2, "tracer": 791.2, "infra": 143.4, "listen": 79.4,
             "tools": 16.0, "app": 12.0, "switcher": 0.2}
    by_share = {"eq": 1, "ui": 1, "eq_screen": 6, "tracer": 5, "infra": 1, "listen": 1, "tools": 1, "app": 1,
                "switcher": 1}
    seen = {}
    for start in (10.0, run_tests.PIECE_START, 30.0):
        monkeypatch.setattr(run_tests, "PIECE_START", start)
        cut = run_tests.plan(parts, 14)
        seen[start] = (round(run_tests.run_time(parts, by_share, 14)), round(run_tests.run_time(parts, cut, 14)))
    monkeypatch.undo()
    check("test runner: run_time says 243 s for the run cut by the share of the time (a start of 10 s per process)",
          seen[10.0][0] == 243, seen)
    check("test runner: no short part waits behind the long parts' pieces: whatever a process's start, the run of "
          "this project's parts ends 40 s or more sooner than with each part cut by its share of the time",
          all(new <= old - 40 for old, new in seen.values()), seen)
    env = run_tests.part_env("eq", root, 4, base={"AUTOEQSTUDIO_SHARD": "9/9"}, piece=(2, 3))
    whole = run_tests.part_env("eq", root, 4, base={"AUTOEQSTUDIO_SHARD": "9/9"})
    check("test runner: a piece's process is told its piece and gets a check log of its own; a whole part's is told "
          "none, whatever the runner's own process was told",
          env["AUTOEQSTUDIO_SHARD"] == "2/3" and env["AUTOEQSTUDIO_CHECK_LOG"] == os.path.join(root, "eq.2of3.jsonl")
          and "AUTOEQSTUDIO_SHARD" not in whole
          and whole["AUTOEQSTUDIO_CHECK_LOG"] == os.path.join(root, "eq.jsonl"), (env, whole))


def test_summary_of_a_part_in_pieces(check):
    R = run_tests.PartResult
    same = (9, "m")
    one = R("eq", 0, 3.0, checks=4, tests=2, skips=["skip a: no link"], left_out=["t1"], last_started="a", split=same)
    two = R("eq", 1, 5.0, checks=3, tests=3, fails=["FAIL eq: x  [b]"], skips=["skip a: no link", "skip c: why"],
            notes=["note eq: n"], left_out=["t1", "t2"], last_started="b", split=same)
    empty = R("eq", 5, 1.0, nothing_to_run=True, split=same)
    res = run_tests.combine("eq", [one, two, empty], 6.0)
    check("test runner: a part that ran as several processes has one summary: the checks and tests added, each "
          "FAIL, skip and note once, and a failure in one piece fails the part",
          (res.checks, res.tests, res.returncode, res.seconds) == (7, 5, 1, 6.0) and res.fails == two.fails
          and res.skips == ["skip a: no link", "skip c: why"] and res.notes == two.notes
          and res.left_out == ["t1", "t2"] and not res.nothing_to_run, res)
    fine = run_tests.combine("eq", [one, empty], 4.0)
    nothing = run_tests.combine("eq", [empty, R("eq", 5, 1.0, nothing_to_run=True, split=same)], 2.0)
    check("test runner: a piece with nothing to run doesn't change a part that passed; a part whose every piece had "
          "nothing says nothing to run; one process is its own summary",
          fine.lines() == ["ok   eq: 4 checks in 2 tests (4.0 s)"] and nothing.nothing_to_run
          and nothing.returncode == 5 and run_tests.combine("eq", [one], 9.0) is one, (fine.lines(), nothing))


def test_pieces_that_split_different_tests(check):
    # (each piece collects its tests and reads the timings file as it starts, the later ones minutes after the first:
    # with a test file or the timings changed in between, a test ran in no piece and the run said "All checks passed.")
    R = run_tests.PartResult
    ids = ["tests/eq/test_a.py::test_1", "tests/eq/test_b.py::test_1", "tests/eq/test_c.py::test_1"]
    times = {ids[0]: 30.0, ids[1]: 20.0, ids[2]: 15.0}
    first = shards.split(ids, 2, times)[0]
    later = shards.split(ids, 2, dict(times, **{ids[0]: 10.0}))[1]
    check("split: with the timings changed between two pieces' starts, a test is in neither piece (the case the "
          "split line is for)", sorted(set(ids) - set(first) - set(later)) == [ids[1]], (first, later))
    marks = [shards.mark(ids, times), shards.mark(ids, dict(times)), shards.mark(ids, dict(times, **{ids[0]: 10.0})),
             shards.mark(ids + ["tests/eq/test_d.py::test_1"], times), shards.mark(ids[::-1], times)]
    check("split: the mark is the same for the same tests and times, and another one with a time changed, a test "
          "more or another order", marks[0] == marks[1] and len(set(marks)) == 4, marks)
    a, b = (3, marks[0]), (3, marks[2])
    mixed = run_tests.combine("eq", [R("eq", 0, 1.0, checks=1, tests=1, split=a),
                                     R("eq", 0, 1.0, checks=1, tests=1, split=b)], 2.0)
    none = run_tests.combine("eq", [R("eq", 0, 1.0, checks=1, tests=1), R("eq", 0, 1.0, checks=1, tests=1)], 2.0)
    half = run_tests.combine("eq", [R("eq", 0, 1.0, checks=1, tests=1, split=a), R("eq", 5, 1.0)], 2.0)
    crash = run_tests.combine("eq", [R("eq", 3, 1.0, fails=["FAIL eq: x", "FAIL eq: same"], split=a),
                                     R("eq", 0, 1.0, fails=["FAIL eq: same"], split=a)], 2.0)
    check("test runner: a part whose pieces split different tests, or wrote no split line, fails with a line that "
          "says to run it again; the same FAIL line of two pieces is there once",
          all(r.returncode == 1 and len(r.fails) == 1 and "did not split the same tests" in r.fails[0]
              and "run it again" in r.fails[0] for r in (mixed, none, half))
          and (crash.returncode, crash.fails) == (3, ["FAIL eq: x", "FAIL eq: same"]),
          (mixed, none, half, crash))
