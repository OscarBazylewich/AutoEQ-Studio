"""Make rigdata.json's conversions by the measurement's own curve (each pair's "shape") from a folder that holds
every database's curves (download_all.py's downloads folder).

    ".venv\\Scripts\\python.exe" "app\\tools\\build_rig_conversions.py" <downloads folder> [--lists <file>] [--out <file>]

Without --out it prints the figures and writes nothing; --out "app\\eq\\rigdata.json" replaces the shipped data
(everything else in the file is kept as it is). --lists: the databases' saved lists (default: data\\eq\\cache\\
databases.json beside the downloads folder). They say whether an AutoEq file is of an in-ear or an over-ear: its
name, "<model> (<source>).csv", does not, and a source's two kinds are on different rigs.

For each pair of rigs in rigdata.json, the models that databases of the two rigs both hold (rigmap.json's rig,
confidence high or stated), matched by name. One row a model and database of the measurement's rig: the model's
curve there (rigconv.curve_of), and its difference to the model's average curve on the other rig. The difference is
predicted from the curve, third-octave smoothed, by ridge regression (ridge 3 times the curves' mean power), kept
as RANK parts. On top comes the database's own part ("own", by rigmap's unit key): the average of what the fit
leaves on that database's rows, times n / (n + OWN_SHRINK): a database whose setup is not the rig's usual one (a
clone of a coupler, another depth) keeps its difference. "to": the measurement is on the pair's "to" rig; "from": on
its "from" rig. Each side gets its error figures from models left out (ten turns, a model's rows together): "bands"
[the difference as it is, what the conversion leaves] and "uncertainty" (what it leaves, by frequency), as the
pairs' own.
Why this method: .claude\\notes\\rig-2026-12-15\\results.md (methods compared on models left out).
"""
import argparse
import collections
import datetime
import json
import os
import re
import sys

import numpy as np

APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, APP)

RIDGE = 3.0
RANK = 16
MIN_MODELS = 30
OWN_SHRINK = 5
OWN_MIN = 5      # (rows of a database, for it to get its own part)
BANDS = ((20, 200), (200, 1000), (1000, 3000), (3000, 6000), (6000, 10000), (10000, 16000))
_SIDE = re.compile(r" ([LR])\d*$")
_TAG = re.compile(r"\s*\((?:[^()]|\([^()]*\))*\)$")
_AUTOEQ_FILE = re.compile(r"(.+) \(([^()]+)\)\.csv$")
_AUTOEQ_UNIT = re.compile(r"AutoEq: (.+) \((in-ear|over-ear|earbud)\)$")


def autoeq_forms(lists):
    """{(source, model in small letters): "in-ear" | "over-ear" | "earbud"} from the databases' saved lists; a model
    that a source has in two forms is left out (its one file name can't say which)."""
    forms, twice = {}, set()
    for site_url, site in lists.items():
        if "jaakkopasanen/AutoEq" not in site_url:
            continue
        for it in site.get("items", []):
            src, _, form = (it.get("sub") or "").partition(" · ")
            key = (src, it.get("name", "").strip().lower())
            if it.get("kind") == "measurement" and form:
                if forms.setdefault(key, form) != form:
                    twice.add(key)
    return {k: v for k, v in forms.items() if k not in twice}


def models_by_rig(root, units, forms):
    """{(device, rig): {model: {database's unit key: [its files' paths]}}} of a downloads folder, for rigmap.json's
    units. forms: autoeq_forms()."""
    folders = set(os.listdir(root))
    out = collections.defaultdict(lambda: collections.defaultdict(dict))
    autoeq = collections.defaultdict(dict)  # ((source, form): AutoEq's files, "<model> (<source>).csv")
    autoeq_folder = os.path.join(root, "AutoEq (GitHub)")
    for name in sorted(os.listdir(autoeq_folder)) if os.path.isdir(autoeq_folder) else ():
        m = _AUTOEQ_FILE.match(name)
        form = forms.get((m.group(2), m.group(1).strip().lower())) if m else None
        if form and "target" not in name.lower():
            autoeq[m.group(2), form][m.group(1).strip().lower()] = os.path.join(autoeq_folder, name)
    for key, unit in units.items():
        if unit.get("confidence") not in ("high", "stated") or unit.get("rig") in (None, "unknown"):
            continue
        m = _AUTOEQ_UNIT.match(unit["name"])
        if m:
            for model, path in autoeq.get((m.group(1), m.group(2)), {}).items():
                out[unit["device"], unit["rig"]][model].setdefault(key, [path])
            continue
        folder = re.sub(r'[<>:"/\\|?*]', "_", unit["name"]).strip()
        if folder not in folders:
            continue
        entries = collections.defaultdict(list)
        for name in sorted(os.listdir(os.path.join(root, folder))):
            stem = os.path.splitext(name)[0]
            m = _SIDE.search(stem)
            if m and "target" not in stem.lower():
                entries[stem[:m.start()]].append(os.path.join(root, folder, name))
        for model, paths in entries.items():
            out[unit["device"], unit["rig"]][_TAG.sub("", model).strip().lower()].setdefault(key, paths)
    return out


def fit(x, d, ridge=RIDGE, rank=RANK):
    """The conversion by the curve, as rigdata.json keeps it: {"mx", "md", "p", "q"} with the difference of a curve
    c = md + ((smoothed c - mx) @ p) @ q. x: the smoothed curves (a row each), d: their differences."""
    mx, md = x.mean(axis=0), d.mean(axis=0)
    xc = x - mx
    k = xc @ xc.T
    w = xc.T @ np.linalg.solve(k + ridge * np.trace(k) / len(x) * np.eye(len(x)), d - md)
    try:
        u, s, vt = np.linalg.svd(w, full_matrices=False)
    except np.linalg.LinAlgError:  # (numpy's quick routine gave up on one side's matrix: the slower one does it)
        import scipy.linalg
        u, s, vt = scipy.linalg.svd(w, full_matrices=False, lapack_driver="gesvd")
    r = min(rank, len(s))
    return {"mx": mx, "md": md, "p": u[:, :r] * s[:r], "q": vt[:r]}


def predict(model, x):
    return model["md"] + ((x - model["mx"]) @ model["p"]) @ model["q"]


def side_rows(by_rig, device, meas_rig, other_rig, grid, read):
    """(the smoothed curves, each one's (curve - the model's average curve on the other rig), each one's model, each
    one's database) for measurements on meas_rig."""
    from eq import rigconv
    x, diff, model_of, unit_of = [], [], [], []
    here, there = by_rig.get((device, meas_rig), {}), by_rig.get((device, other_rig), {})
    for model in sorted(set(here) & set(there)):
        others = [read(paths) for paths in there[model].values()]
        others = [c for c in others if c is not None]
        if not others:
            continue
        other = np.mean(others, axis=0)
        for unit, paths in sorted(here[model].items()):
            c = read(paths)
            if c is not None:
                x.append(rigconv.smooth(c, grid))
                diff.append(c - other)
                model_of.append(model)
                unit_of.append(unit)
    return np.array(x), np.array(diff), model_of, unit_of


def own_parts(left, unit_of):
    """{database: the average of what the fit leaves on its rows, shrunk} for the databases of OWN_MIN rows or more."""
    out = {}
    for unit in sorted(set(unit_of)):
        rows = unit_of == unit
        n = int(rows.sum())
        if n >= OWN_MIN:
            out[unit] = left[rows].mean(axis=0) * n / (n + OWN_SHRINK)
    return out


def build_side(x, d, model_of, unit_of, grid):
    """A side's data: fit()'s on every row and the databases' own parts, with the figures from models left out."""
    models = sorted(set(model_of))
    unit_of = np.array(unit_of)
    turn = {m: i % 10 for i, m in enumerate(np.random.default_rng(1).permutation(models))}
    turns = np.array([turn[m] for m in model_of])
    left = np.zeros_like(d)
    for t in range(10):
        tr = turns != t
        f = fit(x[tr], d[tr])
        own = own_parts(d[tr] - predict(f, x[tr]), unit_of[tr])
        left[~tr] = d[~tr] - predict(f, x[~tr]) - np.array([own.get(u, 0.0) * np.ones(d.shape[1]) for u in unit_of[~tr]])
    f = fit(x, d)
    out = {k: np.round(v, 4).tolist() for k, v in f.items()}
    out["own"] = {u: np.round(v, 3).tolist() for u, v in own_parts(d - predict(f, x), unit_of).items()}
    align = (grid >= 300) & (grid <= 1000)
    d, left = (e - e[:, align].mean(axis=1, keepdims=True) for e in (d, left))  # (level, as the curves are compared)

    def rms(e, lo, hi):
        return round(float(np.sqrt(np.mean(e[:, (grid >= lo) & (grid < hi)] ** 2))), 2)

    out["models"] = len(models)
    out["curves"] = len(d)
    out["bands"] = {f"{lo}-{hi}": [rms(d, lo, hi), rms(left, lo, hi)] for lo, hi in BANDS}
    out["uncertainty"] = np.round(np.sqrt(np.mean(left ** 2, axis=0)), 3).tolist()
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("downloads")
    ap.add_argument("--lists")
    ap.add_argument("--out")
    args = ap.parse_args()
    from eq import rigconv, rigmap
    import textfile
    with open(rigconv.DATA_PATH, encoding="utf-8") as fh:
        data = json.load(fh)
    grid = np.array(data["grid"])
    root = os.path.abspath(args.downloads)
    lists_path = args.lists or os.path.join(os.path.dirname(root), "data", "eq", "cache", "databases.json")
    with open(lists_path, encoding="utf-8") as fh:  # (no lists: no build, since AutoEq's two kinds would mix)
        forms = autoeq_forms(json.load(fh))
    by_rig = models_by_rig(root, rigmap.data()["units"], forms)
    cache = {}

    def read(paths):
        key = tuple(paths)
        if key not in cache:
            try:
                cache[key] = rigconv.curve_of([textfile.read_fr(p) for p in paths], grid)
            except (OSError, ValueError):
                cache[key] = None
        return cache[key]

    for pair in data["pairs"]:
        shape = {}
        for side, meas_rig, other_rig, sign in (("to", pair["to"], pair["from"], 1), ("from", pair["from"], pair["to"], -1)):
            x, diff, model_of, unit_of = side_rows(by_rig, pair["device"], meas_rig, other_rig, grid, read)
            if len(set(model_of)) < MIN_MODELS:
                print(f"{pair['device']} {pair['from']} -> {pair['to']}, measured on the {meas_rig}: "
                      f"{len(set(model_of))} models, too few")
                continue
            shape[side] = s = build_side(x, sign * diff, model_of, unit_of, grid)  # (the pair's difference: "to" - "from")
            e = [rigconv.error_of(s["bands"], after) for after in (False, True)]
            print(f"{pair['device']} {pair['from']} -> {pair['to']}, measured on the {meas_rig}: {s['models']} models, "
                  f"{s['curves']} curves; 1-10 kHz: {e[0]:.2f} dB as it is, {e[1]:.2f} dB converted "
                  f"(the pair's average: {rigconv.error_of(pair['bands']):.2f} on its own models)")
        pair.pop("shape", None)
        if shape:
            pair["shape"] = shape
    if not args.out:
        print("nothing written (no --out)")
        return 0
    data["shape_built"] = datetime.date.today().isoformat()
    textfile.write_json(os.path.abspath(args.out), data, quiet=False)
    print("written:", os.path.abspath(args.out), os.path.getsize(args.out) // 1024, "KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
