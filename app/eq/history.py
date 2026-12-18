"""Past EQs, kept between sessions in data\\eq\\history.json (oldest first): each one's IEM or headphone, target,
method, filters and scores, and whether it was saved (Save filters or Copy).

The page adds an entry when an EQ is saved (and, with History keeps (in the History window): All results, and the
EQs that you save, after every run). Its key names the result and its filters, so saving the same EQ again updates
that entry, and an edited version gets its own. At most MAX entries are kept: past that, the oldest unsaved ones go
first."""
import math
import os
import threading
import time

from . import exports
from . import paths
import textfile

PATH = os.path.join(paths.DATA, "history.json")
MAX = 1000
_LOCK = threading.Lock()  # (service calls also run in worker threads, ui\tasks.py: one change to the file at a time)
TEXT = ("key", "base", "device", "target", "target_file", "mode", "label")  # (the entry's words, each kept short)


def entries():
    # (a file that can't be read is kept as history.json.bad, never written over: textfile.read_json_kept)
    out = []
    for e in textfile.read_json_kept(PATH, list):
        kept = _as_read(e)
        if kept is not None:
            out.append(kept)
    return out


def _as_read(e):
    """An entry from the file with each part of the type the screens use, its own time kept; None for one that isn't
    an entry (a key that is a list made History fail as it opened, an entry without its time or filters, Show)."""
    if not isinstance(e, dict) or not isinstance(e.get("key"), str) or not e["key"].strip():
        return None
    try:
        kept = _clean(e)
    except (ValueError, TypeError, OverflowError):
        return None
    when = e.get("when")
    kept["when"] = float(when) if isinstance(when, (int, float)) and not isinstance(when, bool) and math.isfinite(when) \
        else 0.0
    return kept


def _plain(d):
    """A dict of numbers, words, yes/no and None only (a result's scores, the target adjustments)."""
    if not isinstance(d, dict):
        return {}
    return {str(k)[:40]: (v[:200] if isinstance(v, str) else v) for k, v in list(d.items())[:60]
            if v is None or isinstance(v, (bool, int, float, str))}


def _number(v, default=None):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else default


def add(entry):
    """Add an entry, or update the one with its key (it stays saved once saved). Returns all entries."""
    e = _clean(entry)
    with _LOCK:
        return _add(e)


def restore(back):
    """Entries taken out a moment ago put back as they were (History's Undo): each kept as it was, its time too, and
    in its place by that time. One whose key is there again meanwhile stays as it is now. Returns all entries."""
    if not isinstance(back, list):
        raise ValueError("No history entries to restore")
    with _LOCK:
        items = entries()
        have = {x["key"] for x in items}
        for entry in back:
            when = _number(entry.get("when")) if isinstance(entry, dict) else None
            if when is None or not isinstance(entry.get("key"), str) or entry["key"] in have:
                continue
            e = _clean(entry)
            e["when"] = when
            items.append(e)
            have.add(e["key"])
        items.sort(key=lambda x: x.get("when") or 0)
        _trim(items)  # (entries added meanwhile: still MAX at most, as after an add)
        textfile.write_json(PATH, items, quiet=False)
        return items


def _clean(entry):
    """An entry as it's kept: its words short, its numbers numbers, its parts plain; its time now."""
    if not isinstance(entry, dict) or not isinstance(entry.get("key"), str) or not entry["key"].strip():
        raise ValueError("EQ has no name")
    e = {k: str(entry.get(k) or "")[:300] for k in TEXT}
    files = entry.get("meas_files")
    e.update({
        "when": time.time(),
        "saved": bool(entry.get("saved")),
        "filters": exports.clean_filters(entry.get("filters")),
        "meas_files": [str(n)[:300] for n in files[:200]] if isinstance(files, list) else [],
        "adjust": _plain(entry.get("adjust")),
        "result": _plain(entry.get("result")),
        "rms": _number(entry.get("rms")), "preamp": _number(entry.get("preamp"), 0.0),
        "n_filters": int(n) if math.isfinite(n := _number(entry.get("n_filters"), 0)) else 0,
        # (what shaped the curves it was scored on: History's Show brings them back with the files)
        "site": _plain(entry.get("site")), "rig_convert": entry.get("rig_convert") is not False,
        "band": [float(x) for x in band] if isinstance(band := entry.get("band"), list) and len(band) == 2
                and all(_number(x) is not None for x in band) else None,
    })
    return e


def _add(e):
    items = entries()
    old = next((x for x in items if x["key"] == e["key"]), None)
    if old:
        e["saved"] = e["saved"] or bool(old.get("saved"))
        items.remove(old)
    items.append(e)
    _trim(items)
    textfile.write_json(PATH, items, quiet=False)
    return items


def _trim(items):
    while len(items) > MAX:
        items.remove(next((x for x in items if not x.get("saved")), items[0]))


def remove(keys):
    """Remove the entries with these keys (all of them: keys=None). Returns what's left."""
    with _LOCK:
        items = [] if keys is None else [x for x in entries() if x["key"] not in set(keys)]
        textfile.write_json(PATH, items, quiet=False)
        return items
