"""Finds target and frequency-response files on this PC for the search box.

Walks the chosen folders in a background thread, keeps any .txt/.csv/.tsv/.frd file that contains a frequency
response (at least 32 frequency/dB points covering 100 Hz-8 kHz), and groups channel/seating files such as
"GATe Wide L1.txt" ... "GATe Wide R5.txt" into one entry. Results are cached so rescans are quick. After a change
to the app's own folders (a file added, removed or moved), refresh_app searches only those folders again at once.
"""
import hashlib
import os
import re
import threading
import time

from . import inputs
from . import paths
import textfile
from .inputs import CHANNEL_RE, EXTS, TARGET_RE

CACHE_PATH = os.path.join(paths.CACHE, "library.json")
MAX_BYTES = 3_000_000
MAX_DEPTH = 16
SKIP_DIRS = {".venv", "venv", "env", "node_modules", ".git", ".svn", "__pycache__", "site-packages", "appdata",
             "$recycle.bin", "system volume information", "windows", "program files", "program files (x86)",
             "programdata", "recovery", "msocache", ".cache", "cache", "temp", "tmp", "$windows.~bt", "$winreagent"}
# the app's own: saved EQs (filter files), data and caches aren't curves, nor is the program; its
# downloads are the online databases' entries, found under Online databases (Use takes the copy on this PC: offline
# too). With every database downloaded (tools\download_all.py) they were ~95,000 files: each Find… went through them
# all again and listed them twice
SKIP_PATHS = {os.path.normcase(os.path.join(paths.PROGRAM, d))
              for d in ("output", "data", ".venv", "app", "presets", "releases", "downloads", "runtime")} \
    | {os.path.normcase(p) for p in (paths.OUTPUT_DIR, paths.DOWNLOAD_DIR, paths.STUDIO_DATA,
                                     paths.CACHE)}
IN_APP = [os.path.normcase(paths.TARGET_DIR), os.path.normcase(paths.MEAS_DIR)]

_lock = threading.Lock()
_state = {"scanning": False, "seen": 0, "found": 0, "cloud": 0, "folders": [], "finished": None, "items": [],
          "error": "", "app_changes": 0, "app_asked": 0, "app_shown": 0}
_by_id = {}
_sniffed = {}  # (the last search's {path: [mtime, size, sniff()]}, kept in memory for refresh_app)


def _usual_folders():
    home = os.path.expanduser("~")
    cands = [os.path.join(home, d) for d in ("Downloads", "Documents", "Desktop", "Music")]
    od = os.environ.get("OneDrive")
    if od:
        cands += [os.path.join(od, d) for d in ("Documents", "Desktop")]
    return list(dict.fromkeys(cands))


def default_folders():
    return [c for c in _usual_folders() if os.path.isdir(c)]


def _asked_for(cfg):
    """The folders to search, yours or the usual ones, not yet looked at."""
    user = [os.path.expandvars(os.path.expanduser(f.strip())) for f in (cfg.get("library", {}).get("folders") or [])
            if f.strip()]
    return user or _usual_folders()


def sniff(path):
    """Frequency-response check. Returns {"points", "fmin", "fmax"} or None."""
    try:
        if os.path.getsize(path) > MAX_BYTES:
            return None
        with open(path, "rb") as fh:
            raw = fh.read()
    except OSError:
        return None
    text = textfile.decode(raw)
    if "\0" in text[:4096]:
        return None
    return sniff_text(textfile.normalize_fr(text))


def sniff_text(text):
    """{"points", "fmin", "fmax"} when the text holds a frequency response (at least 32 rising frequencies covering
    100 Hz-8 kHz), else None. The 32 is inputs.MIN_POINTS, the number that Add files gives in its message, read at
    each call: the search then never lists a file that Add files refuses for its number of points."""
    fs = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line[0] in "*#;":
            continue
        parts = re.split(r"[\s,;]+", line)
        if len(parts) < 2:
            continue
        try:
            f, v = float(parts[0]), float(parts[1])
        except ValueError:
            continue
        if not (0 < f < 50000 and -250 < v < 250):
            continue
        fs.append(f)
    if len(fs) < inputs.MIN_POINTS:
        return None
    rising = sum(b > a for a, b in zip(fs, fs[1:]))
    if rising < 0.9 * (len(fs) - 1) or min(fs) > 100 or max(fs) < 8000:
        return None
    return {"points": len(fs), "fmin": min(fs), "fmax": max(fs)}


def guess_kind(path):
    parts = os.path.normpath(path).split(os.sep)
    name = os.path.splitext(parts[-1])[0]
    here = os.path.normcase(os.path.dirname(path))
    if here == os.path.normcase(paths.TARGET_DIR):
        return "target"
    if here == os.path.normcase(paths.MEAS_DIR):
        return "measurement"
    if TARGET_RE.search(name) or any(re.fullmatch(r"targets?", p, re.IGNORECASE) for p in parts[-4:-1]):
        return "target"
    return "measurement"


# file attributes of a file that isn't on this PC (OneDrive's "online-only" files): recall on open / on data access,
# offline
CLOUD_ONLY = 0x40000 | 0x400000 | 0x1000


def _app_downloads(parent, name):
    """A downloads folder of another copy of AutoEQ Studio (a test copy, an unzipped one) or of AutoEQ Local: online
    databases' entries too, not your own curves (beside it, app\\eq\\databases.py or app\\databases.py)."""
    return name.lower() == "downloads" and any(os.path.isfile(os.path.join(parent, "app", *sub, "databases.py"))
                                               for sub in (("eq",), ()))


def _walk(root, seen_cb, cloud_cb=lambda: None):
    """Yields (path, mtime, size) for candidate files under root."""
    stack = [(root, 0)]
    while stack:
        d, depth = stack.pop()
        if os.path.normcase(d) in SKIP_PATHS:
            continue
        try:
            with os.scandir(d) as it:
                entries = list(it)
        except OSError:
            continue
        for e in entries:
            try:
                # (a link is not followed, to a folder or to a file: is_dir(follow_symlinks=False) is True for a
                # junction, and junctions back to the folder above made the search go round, 3^16 folders; a file
                # link to \\server\share made the search open a network path)
                if e.is_symlink() or e.is_junction():
                    continue
                if e.is_dir(follow_symlinks=False):
                    if depth < MAX_DEPTH and e.name.lower() not in SKIP_DIRS and not e.name.startswith(".") \
                            and not _app_downloads(d, e.name):
                        stack.append((e.path, depth + 1))
                elif e.name.lower().endswith(EXTS):
                    st = e.stat()
                    if getattr(st, "st_file_attributes", 0) & CLOUD_ONLY:  # (not on this PC: reading it downloads it)
                        cloud_cb()
                        continue
                    seen_cb()
                    yield e.path, st.st_mtime, st.st_size
            except OSError:
                continue


def _group(files):
    """files: [(path, info)] -> index entries (channel/seating files of one device merged)."""
    groups = {}
    for path, info in files:
        folder, fname = os.path.split(path)
        stem = os.path.splitext(fname)[0]
        m = CHANNEL_RE.match(stem)
        base = m.group(1).strip() if m and m.group(1).strip() else stem
        key = (os.path.normcase(folder), base.lower(), guess_kind(path))
        groups.setdefault(key, {"name": base, "folder": folder, "kind": key[2], "files": [], "points": 0})
        g = groups[key]
        g["files"].append(path)
        g["points"] = max(g["points"], info["points"])
    items = []
    for g in groups.values():
        if len(g["files"]) == 1:  # a lone "Name L" stays under its full name
            g["name"] = os.path.splitext(os.path.basename(g["files"][0]))[0]
        g["files"].sort()
        g["in_app"] = any(textfile.inside(g["folder"], d) for d in IN_APP)
        items.append(g)
    _sort(items)
    for g in items:  # (by folder and name: a position changed with every rescan, and an old id got another group)
        g["id"] = hashlib.sha1(f"{os.path.normcase(g['folder'])}|{g['name']}|{g['kind']}".encode("utf-8", "replace")).hexdigest()[:12]
    return items


def _sort(items):
    items.sort(key=lambda g: (g["name"].lower(), g["folder"].lower()))
    return items


def _publish(items):
    """items become the list (under _lock)."""
    _state["items"] = items
    _by_id.clear()
    _by_id.update({g["id"]: g for g in items})


def refresh_app():
    """The app's own folders (Targets, Measurements) searched again at once, in the caller's thread, after a file was
    added, removed or moved there (the tracer, Add…, a drop, a paste, Use, an average, Delete…, Move, Undo): the list
    has the change when Which measurement or Find… opens, before the next search of This PC. Without it, a measurement
    just traced was not in "Other measurements of this model" for up to a minute (a search asked for within
    RESCAN_AFTER starts none), and a deleted one was still offered. Only these two folders are read; the files of
    the last search that did not change are not read again (_sniffed, or its saved cache). A search that is running
    when this is done keeps these groups of the app's folders, not the ones it found (_scan). About 3 ms with 5,000
    files in the list and 21 in the app; a file not read before, about 1.4 ms more (measured 2026-11-11). A problem
    on the disk never fails the change that called it: the list then waits for the next search.
    Two at the same time (Use in a background thread, an add on the window's thread): the one that started last
    publishes, also when it ends first (it saw each change made before either started); the other one's groups are
    dropped. No lock is held while the folders are read, so no caller waits for the other one's search (with a
    search of 5,000 files in work: 0.9 to 7 ms a call, the longest 37 ms; measured 2026-11-12)."""
    try:
        _refresh_app()
    except Exception:  # noqa: BLE001 - (the file was added or removed: that must not give an error)
        import traceback
        traceback.print_exc()


def _refresh_app():
    with _lock:
        _state["app_asked"] += 1
        mine_no = _state["app_asked"]  # (this one's place: a later one saw a newer state of the folders)
        known = dict(_sniffed)
    if not known:  # (no search since the app started: the saved results of the last one)
        known = textfile.read_json(CACHE_PATH, {})
        known = known if isinstance(known, dict) else {}
    found, fresh = [], {}
    for root in (paths.TARGET_DIR, paths.MEAS_DIR):
        for path, mtime, size in _walk(root, lambda: None):
            key = os.path.normcase(path)
            if key in fresh:
                continue
            c = known.get(key)
            info = c[2] if c and c[0] == mtime and c[1] == size else sniff(path)
            fresh[key] = [mtime, size, info]
            if info:
                found.append((path, info))
    mine = _group(found)
    with _lock:
        _sniffed.update(fresh)
        if mine_no < _state["app_shown"]:  # (one that started later published already: these groups are older)
            return
        _state["app_shown"] = mine_no
        _publish(_sort([g for g in _state["items"] if not g.get("in_app")] + mine))
        _state["app_changes"] += 1


def _good_cache(cache):
    """The cache's entries of the form the search writes: [time, size, None or {"points", "fmin", "fmax"}] (a cache of
    another form, e.g. AutoEQ Local's brought over, made every search end in an error and was never written again)."""
    if not isinstance(cache, dict):
        return {}
    num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)  # noqa: E731
    return {k: c for k, c in cache.items() if isinstance(c, list) and len(c) == 3 and num(c[0]) and num(c[1])
            and (c[2] is None or isinstance(c[2], dict) and all(num(c[2].get(f)) for f in ("points", "fmin", "fmax")))}


def _scan(folders):
    cache = _good_cache(textfile.read_json(CACHE_PATH, {}))  # {path: [mtime, size, sniff()]}: unchanged ones not read again
    new_cache, found = {}, []
    with _lock:
        changes = _state["app_changes"]  # (refresh_app done while this runs: its groups of the app's folders kept)

    def seen():
        with _lock:
            _state["seen"] += 1

    def cloud():
        with _lock:
            _state["cloud"] += 1

    try:
        roots = list(dict.fromkeys(folders + [paths.TARGET_DIR, paths.MEAS_DIR]))
        done = set()
        for root in roots:
            for path, mtime, size in _walk(root, seen, cloud):
                key = os.path.normcase(path)
                if key in done:
                    continue
                done.add(key)
                c = cache.get(key)
                info = c[2] if c and c[0] == mtime and c[1] == size else sniff(path)
                new_cache[key] = [mtime, size, info]
                if info:
                    found.append((path, info))
                    with _lock:
                        _state["found"] = len(found)
        items = _group(found)
        textfile.write_json(CACHE_PATH, new_cache)
        with _lock:
            if _state["app_changes"] != changes:  # (a file of the app changed while this ran: refresh_app's are newer)
                items = _sort([g for g in items if not g.get("in_app")]
                              + [g for g in _state["items"] if g.get("in_app")])
            _sniffed.clear()
            _sniffed.update(new_cache)
            _publish(items)
            _state.update(finished=time.time(), error="")
    except Exception as e:  # keep the app usable whatever happens on disk
        with _lock:
            _state["error"] = str(e)
    finally:
        with _lock:
            _state["scanning"] = False


RESCAN_AFTER = 60  # seconds: the same folders searched again within this only when asked (force)


def start_scan(cfg, force=False):
    """Search the folders in the background. Not again for the same folders within RESCAN_AFTER unless force (Find…
    asks each time it opens; a search that had just ended was done again, and the list drawn again after it). Which
    of them exist is seen in the search's own thread: on a network folder that doesn't answer (or a disk asleep) that
    took seconds, and Make an EQ, Find… and Sources ask from the window's thread (2026-10-24)."""
    asked = _asked_for(cfg)
    with _lock:
        if _state["scanning"]:
            return False
        if not force and _state["finished"] and time.time() - _state["finished"] < RESCAN_AFTER \
                and _state.get("asked") == asked and not _state["error"]:
            return False
        _state.update(scanning=True, seen=0, found=0, cloud=0, asked=asked)
    threading.Thread(target=_scan_asked, args=(asked,), daemon=True).start()
    return True


def _scan_asked(asked):
    folders = [f for f in asked if os.path.isdir(f)]
    with _lock:
        _state["folders"] = folders
    _scan(folders)


def status(with_items=False):
    with _lock:
        out = {k: v for k, v in _state.items() if k != "items"}
        out["count"] = len(_state["items"])
        if with_items:
            out["items"] = list(_state["items"])
    return out


def item(item_id):
    with _lock:
        g = _by_id.get(str(item_id))
    if not g:
        raise ValueError("File not in the This PC list. Run Search again in Find… › Sources… › This PC, then retry.")
    return g
