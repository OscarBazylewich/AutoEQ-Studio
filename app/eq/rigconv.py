"""Converting a target to the measurement's rig.

A target is made for one kind of ear simulator (B&K 5128, 711-type coupler, GRAS 43AG, HMS); a measurement from
another rig differs from it in a systematic way, mostly above ~2 kHz, so EQing it to that target would also "correct"
the difference between the rigs. rigdata.json (its pairs made by tools\\build_rig_conversions.py from models measured
on both rigs in the online databases) holds, per pair of rigs and kind of device, the average difference, a
conversion by the measurement's own curve ("shape": the difference that models with such a curve had, which is
closer than the average) and how well each predicts a device it wasn't made from (the uncertainty). When the
measurement and the target come from different rigs and there's data for that pair, the target is converted to the
measurement's rig: the target's text gets the difference added, so every EQ method, the graph and the scores use
the converted target.
"""
import json
import os
import re

import numpy as np

import textfile

from . import rigs

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_PATH = os.path.join(HERE, "rigdata.json")
_data = {}


def data():
    if "d" not in _data:
        try:
            with open(DATA_PATH, encoding="utf-8") as fh:
                d = json.load(fh)
            d["grid"] = np.array(d["grid"])
            # (a conversion without its error figures can't be judged or ranked: it isn't used)
            for k in ("pairs", "units"):
                d[k] = [c for c in d.get(k, []) if error_of(c.get("bands")) is not None]
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            d = {"grid": np.array([20.0, 20000.0]), "pairs": []}
        _data["d"] = d
    return _data["d"]


def find(device, frm, to):
    """The conversion from rig `frm` to rig `to` (what to add to a curve measured/made for `frm`) for a kind of
    device, with its uncertainty: {"conversion", "uncertainty", "mismatch", "models", "bands", "device"} or None."""
    for p in data()["pairs"]:
        if p["device"] != device:
            continue
        if (p["from"], p["to"]) == (frm, to):
            sign = 1
        elif (p["from"], p["to"]) == (to, frm):
            sign = -1
        else:
            continue
        return {"device": device, "from": frm, "to": to, "models": p["models"], "bands": p["bands"],
                "conversion": (sign * np.array(p["conversion"])).tolist(), "uncertainty": p["uncertainty"],
                "mismatch": p["mismatch"], "via": p.get("via")}  # (via: through a middle rig, too few models for its own)
    return None


# ---------------------------------------------------------------- the conversion by the measurement's own curve
ALIGN_HZ = (300.0, 1000.0)  # (where two curves are set level, as rigdata.json's align_hz)
_NUMBERS = re.compile(r"^\s*([0-9.]+(?:e[+-]?\d+)?)[\s,;]+(-?[0-9.]+(?:e[+-]?\d+)?)", re.I)


def smooth(curve, grid=None):
    """A curve on the data's grid, averaged over a third of an octave around each frequency."""
    grid = data()["grid"] if grid is None else grid
    lo = np.searchsorted(grid, grid * 2 ** (-1 / 6))
    hi = np.searchsorted(grid, grid * 2 ** (1 / 6), side="right")
    total = np.concatenate([[0.0], np.cumsum(curve)])
    return (total[hi] - total[lo]) / np.maximum(1, hi - lo)


def curve_of(texts, grid=None):
    """The files' curves averaged on the data's grid, level 0 from 300 Hz to 1 kHz; None when a file has no curve
    from 40 Hz to 15 kHz (the conversion by the curve needs the whole of it)."""
    grid = data()["grid"] if grid is None else grid
    curves = []
    for text in texts:
        pairs = [(float(m.group(1)), float(m.group(2))) for m in map(_NUMBERS.match, text.splitlines()) if m]
        f, v = np.array([p[0] for p in pairs]), np.array([p[1] for p in pairs])
        keep = (f > 0) & np.isfinite(v)
        f, v = f[keep], v[keep]
        if len(f) < 20 or f.min() > 40 or f.max() < 15000:
            return None
        order = np.argsort(f)
        curves.append(np.interp(np.log(grid), np.log(f[order]), v[order]))
    if not curves:
        return None
    mean = np.mean(curves, axis=0)
    return mean - mean[(grid >= ALIGN_HZ[0]) & (grid <= ALIGN_HZ[1])].mean()


def _shape_side(device, frm, to):
    """(the pair, "from" or "to": the side the measurement is on, +1 or -1) for a target of rig `frm` and a
    measurement of rig `to`, or None without a conversion by the curve for them."""
    for p in data()["pairs"]:
        if p["device"] != device or not p.get("shape"):
            continue
        for side, sign, key in (("to", 1, (frm, to)), ("from", -1, (to, frm))):
            if (p["from"], p["to"]) == key and error_of((p["shape"].get(side) or {}).get("bands")) is not None:
                return p, side, sign
    return None


def find_by_curve(device, frm, to, curve, unit=None):
    """find()'s conversion made for one measurement, from its own curve (curve_of's), with its database's own part
    when the data has one for `unit`. None when the data has no such conversion for the rigs."""
    got = _shape_side(device, frm, to)
    if got is None or curve is None:
        return None
    p, side, sign = got
    m = p["shape"][side]
    if "arrays" not in m:  # (made once: the lists are long)
        m["arrays"] = {k: np.asarray(m[k], dtype=float) for k in ("mx", "md", "p", "q")}
    a = m["arrays"]
    if len(curve) != len(a["mx"]):
        return None
    diff = a["md"] + ((smooth(np.asarray(curve, dtype=float)) - a["mx"]) @ a["p"]) @ a["q"]
    own = (m.get("own") or {}).get(unit)
    if own is not None and len(own) == len(diff):
        diff = diff + np.asarray(own, dtype=float)
    return {"device": device, "from": frm, "to": to, "models": m["models"], "bands": m["bands"],
            "conversion": (sign * diff).tolist(), "uncertainty": m["uncertainty"], "mismatch": p["mismatch"],
            "via": None, "by_curve": True}


def _measured_curve(meas_paths):
    """curve_of the measurement's files, or None when one can't be read."""
    try:
        return curve_of([textfile.read_fr(p) for p in meas_paths])
    except (OSError, ValueError):
        return None


def find_unit(unit, frm):
    """A database's own conversion (AutoEQ Local's app\\tools\\build_unit_conversions.py) from rig `frm` to its
    measurements, or None: {"conversion", "uncertainty", "mismatch", "models", "bands", "device", "name", "rig"}."""
    for u in data().get("units", []):
        if u["unit"] == unit and u["from"] == frm:
            return {k: u[k] for k in ("conversion", "uncertainty", "mismatch", "models", "bands", "device", "name", "rig")}
    return None


def devices_for(frm, to):
    return [p["device"] for p in data()["pairs"] if {p["from"], p["to"]} == {frm, to}]


_IEM = re.compile(r"\biem\b|in-?ear|\bie\b|harman ie|earphone|\b711\b", re.I)
_HP = re.compile(r"over-?ear|\boe\b|headphone|on-?ear", re.I)


def device_kind(meas_rig, target_rig, target_name, meas_hint=""):
    """"iem" or "headphone": from the rigs (a 711 coupler only takes IEMs, a 43AG is for headphones), the target's
    and measurement's names or sources, else whichever the data has for this pair (IEMs if both)."""
    if "711" in (meas_rig,) or (meas_rig != "43AG" and target_rig == "711" and not _HP.search(target_name)):
        return "iem"
    if meas_rig == "43AG":
        return "headphone"
    for text in (target_name, meas_hint):
        if _HP.search(text or ""):
            return "headphone"
        if _IEM.search(text or ""):
            return "iem"
    if target_rig == "43AG":
        return "headphone"
    have = devices_for(meas_rig, target_rig)
    return have[0] if len(have) == 1 else "iem"


def status(cfg, target_path, meas_paths):
    """What the Measurement field's rig note shows, and whether the target is converted."""
    tname = os.path.basename(target_path)
    trig, how = rigs.target_rig(tname)
    found, sure, hint, units = set(), True, "", set()
    recorded = rigs.sources()
    for p in meas_paths:
        r, s = rigs.file_rig(os.path.basename(p), os.path.dirname(p), recorded)
        found.add(r)
        sure = sure and s
        units.add(rigs.file_unit(os.path.basename(p), os.path.dirname(p), recorded))
        rec = recorded.get(os.path.basename(p)) or {}
        # (no record: the folder, e.g. "downloads\Earphones Archive headphones (5128)"; the join gave " " before)
        hint = hint or " ".join(str(rec.get(k) or "") for k in ("site", "sub")).strip() or os.path.dirname(p)
    out = {"meas_rig": None, "meas_sure": sure, "target_rig": trig, "target_how": how, "enabled": bool(cfg.get("rig_convert", {}).get("enabled", True)),
           "applied": False}
    # the measurement's database has a conversion of its own from the target's rig: it knows that database's setup
    # (a clone of a rig, a fixture none of the four, its calibration) better than the rigs' average does
    unit = units.pop() if len(units) == 1 else None
    uc = find_unit(unit, trig) if unit and trig else None
    if uc and len(found) == 1:
        mrig = next(iter(found))
        # (on another rig than the target's: by the measurement's curve with the database's own part, which is
        # closer than the database's own average: the builder's notes)
        by_curve = find_by_curve(uc["device"], trig, mrig, _measured_curve(meas_paths), unit) \
            if mrig and mrig != trig and _shape_side(uc["device"], trig, mrig) else None
        c = by_curve or uc
        out.update(meas_rig=mrig, state="available", applied=out["enabled"], device=uc["device"], unit=uc["name"],
                   by_curve=bool(by_curve), **{k: c[k] for k in ("models", "bands", "conversion", "uncertainty", "mismatch")})
        return out
    if len(found) != 1 or None in found:
        out["state"] = "mixed" if len(found - {None}) > 1 else "unknown"
        return out
    mrig = found.pop()
    out["meas_rig"] = mrig
    if not trig:
        out["state"] = "unknown"
        return out
    if mrig == trig:
        out["state"] = "same"
        return out
    dev = device_kind(mrig, trig, tname, hint)
    # (the target, made for its rig, converted to the measurement's: by the measurement's curve when the data and
    # the files allow, else the rigs' average)
    by_curve = find_by_curve(dev, trig, mrig, _measured_curve(meas_paths), unit) if _shape_side(dev, trig, mrig) else None
    conv = by_curve or find(dev, trig, mrig)
    out["device"] = dev
    if not conv:
        out["state"] = "nodata"
        return out
    out.update(state="available", applied=out["enabled"], by_curve=bool(by_curve),
               **{k: conv[k] for k in ("models", "bands", "conversion", "uncertainty", "mismatch", "via")})
    return out


# ---------------------------------------------------------------- how close a measurement can get to a target's rig
# (for ranking measurements and marking them in the search list; all errors 1-10 kHz, dB, on models left out)
def error_of(bands, after=True):
    """A conversion's typical error from its bands: after converting (after), or without it."""
    ks = [k for k in ("1000-3000", "3000-6000", "6000-10000") if k in (bands or {})]
    return float(np.sqrt(np.mean([bands[k][1 if after else 0] ** 2 for k in ks]))) if ks else None


def same_rig_spread(device):
    """How far a database's measurements of a model are from the reference sources' on the same rig (units and
    seating; the median over databases): what a measurement from the target's own rig is off by anyway."""
    if "spread" not in _data:
        d, out = data(), {}
        for dev in ("iem", "headphone"):
            v = [u["error_1k_10k"][0] for u in d.get("units_tested", [])
                 if u["device"] == dev and u.get("rig") == u["from"] and not u.get("via") and u.get("error_1k_10k")]
            out[dev] = float(np.median(v)) if v else {"iem": 1.9, "headphone": 2.3}[dev]
        _data["spread"] = out
    return _data["spread"].get(device, 2.0)


def expected_rig_error(device, target_rig, meas_rig, unit, enabled=True):
    """How a measurement relates to a target's rig: {"how": "same" | "own" | "rigs" | "nodata" | "unknown", "error":
    the typical error left after converting (without, when converting is off), "rig_part": what the rig adds on top of
    the usual units-and-seating spread, "models"}. "own": its database's own conversion; "rigs": the rigs' average."""
    own = find_unit(unit, target_rig) if unit and target_rig else None
    # (status() converts by the measurement's curve when it can: its error figures, for a measurement of any curve)
    shape = _shape_side((own or {}).get("device") or device, target_rig, meas_rig) \
        if meas_rig and target_rig and meas_rig != target_rig else None
    by_curve = dict(shape[0]["shape"][shape[1]], device=shape[0]["device"]) if shape else None
    if own:
        c, how = by_curve or own, "own"
    elif meas_rig and meas_rig == target_rig:
        return {"how": "same"}
    elif not meas_rig:
        return {"how": "unknown"}
    else:
        c, how = by_curve or find(device, target_rig, meas_rig), "rigs"
        if not c:
            return {"how": "nodata"}
    e = error_of(c["bands"], after=enabled)
    s = same_rig_spread(c.get("device") or device)
    return {"how": how, "error": e, "rig_part": float(np.sqrt(max(0.0, e * e - s * s))), "models": c["models"], "enabled": enabled}


def page_units():
    """{a database as the page names it (site name, or "AutoEq (GitHub)|<source> · <form>"): its own conversions
    [{"from", "device", "models", "error", "before"}]}, for the search list's marks."""
    out = {}
    for u in data().get("units", []):
        name = u["name"]
        if u["unit"].startswith("autoeq|"):
            _, src, form = u["unit"].split("|", 2)
            name = f"AutoEq (GitHub)|{src} · {form}"
        out.setdefault(name, []).append({"from": u["from"], "device": u["device"], "models": u["models"],
                                         "error": round(error_of(u["bands"]), 1), "before": round(error_of(u["bands"], False), 1)})
    return out


def convert_text(text, conversion):
    """The target file's text with the conversion added to every frequency/dB line (interpolated on a log scale;
    beyond the data's 20 Hz–20 kHz, its end values)."""
    grid = np.log10(data()["grid"])
    conv = np.asarray(conversion, dtype=float)
    out = ["* AutoEQ Studio changed this target for the rig of the measurement"]
    for ln in text.splitlines():
        parts = re.split(r"[\s,]+", ln.strip())
        try:
            f, v = float(parts[0]), float(parts[1])
        except (ValueError, IndexError):
            continue
        if f <= 0:
            continue
        out.append(f"{f:g}\t{v + float(np.interp(np.log10(f), grid, conv)):.3f}")
    return "\n".join(out) + "\n"


def on_grid(values, f):
    """Values on rigdata's grid, on another frequency grid (the curves')."""
    return np.interp(np.log10(np.asarray(f, dtype=float)), np.log10(data()["grid"]), np.asarray(values, dtype=float)).tolist()
