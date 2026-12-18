"""Online databases: squig.link-style graph sites and the AutoEq repository on GitHub.

Each squig.link site (CrinGraph graph tool) has a page -> config*.js (DIR, PHONE_BOOK, channels, samples, targets)
-> phone_book.json -> "<file> L1.txt"... text files. The AutoEq repository lists its measurements/ and targets/
CSV files through the GitHub trees API. Indexes are cached for a few days; files are downloaded on demand into
downloads/<database>/ (the "This PC" search leaves it out: those are these entries, used from there when downloaded).
A list-only database (list_only: marked in SITES, or one whose server refused a download) has its entries in the
lists, its targets too, each with a link to the website (entry_link: the share link that opens the entry, or only the
page of the database, where the user selects the entry); Use traces a picture of it.
"""
import functools
import hashlib
import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from . import paths
import net
import paths as studio_paths
import textfile

DOWNLOAD_DIR = paths.DOWNLOAD_DIR
CACHE_PATH = os.path.join(paths.CACHE, "databases.json")
MAX_AGE = 3 * 24 * 3600
RECHECK = 30 * 60  # (a refresh asked for within this of the last one, for the same databases, is skipped; not a forced one)
LIST_VERSION = 2  # lists made by an older version of the reading below are made again (2: modernGraphTool, comments)
UA = f"AutoEQ-Studio/{studio_paths.VERSION} (personal EQ tool)"

# The largest databases, with what's known about them (DATABASES.txt): rig: (ear simulator, stated by the source?) for
# "Which measurement to use"; browse: the site doesn't let other programs download its files, so entries are listed
# and open on the site; group: how Settings groups them (GROUPS). Every other database in squig.link's own list
# (directory_sites) is added after these and is on too; any of them can be turned off in Settings > Sources.
SITES = [
    {"group": "all", "name": "AutoEq (GitHub)", "short": "AutoEq", "url": "https://github.com/jaakkopasanen/AutoEq", "type": "autoeq"},
    {"group": "iem", "name": "Hangout.Audio IEMs (Crinacle, 711)", "short": "Hangout 711", "url": "https://graph.hangout.audio/iem/711/",
     "rig": ("711", True), "browse": True},
    {"group": "5128", "name": "Hangout.Audio IEMs (Crinacle, 5128)", "short": "Hangout 5128", "url": "https://graph.hangout.audio/iem/5128/",
     "rig": ("5128", True), "browse": True},
    {"group": "hp", "name": "Hangout.Audio headphones (Crinacle)", "short": "Hangout HP", "url": "https://graph.hangout.audio/headphones/",
     "rig": ("43AG", False), "browse": True},
    {"group": "iem", "name": "Aftersound IEMs", "short": "Aftersound", "url": "https://aftersound.squig.link/", "rig": ("711", False)},
    {"group": "iem", "name": "HBB", "short": "HBB", "url": "https://hbb.squig.link/", "rig": ("711", False)},
    {"group": "iem", "name": "Paul Wasabi IEMs", "short": "PW", "url": "https://pw.squig.link/", "rig": ("711", False)},
    {"group": "iem", "name": "Super* Review IEMs", "short": "Super", "url": "https://squig.link/", "rig": ("711", False)},
    {"group": "iem", "name": "Jaytiss IEMs", "short": "Jaytiss", "url": "https://jaytiss.squig.link/", "rig": ("711", False)},
    {"group": "iem", "name": "Audio Amigo IEMs", "short": "Amigo", "url": "https://audioamigo.squig.link/", "rig": ("711", False)},
    {"group": "5128", "name": "Earphones Archive IEMs (5128)", "short": "EA IEM", "url": "https://earphonesarchive.squig.link/",
     "rig": ("5128", True)},
    {"group": "5128", "name": "Earphones Archive headphones (5128)", "short": "EA HP", "url": "https://earphonesarchive.squig.link/headphones/",
     "rig": ("5128", True)},
    {"group": "hp", "name": "Unheard Lab headphones", "short": "Unheard", "url": "https://sai.squig.link/", "rig": (None, False)},
    {"group": "hp", "name": "Gadgetry Tech headphones", "short": "Gadgetry", "url": "https://gadgetrytech.squig.link/headsets/",
     "rig": (None, False)},
    {"group": "5128", "name": "listener800 5128 IEMs", "short": "L800 IEM", "url": "https://listener800.github.io/5128iem.html",
     "rig": ("5128", True)},
    {"group": "5128", "name": "listener800 5128 headphones", "short": "L800 HP", "url": "https://listener800.github.io/", "rig": ("5128", True)},
    # smaller ones
    {"group": "iem", "name": "Precogvision", "short": "Precog", "url": "https://precog.squig.link/", "rig": ("711", False)},
    {"group": "iem", "name": "Audio Discourse IEMs", "short": "AD IEM", "url": "https://iems.audiodiscourse.com/", "rig": ("711", False)},
    {"group": "hp", "name": "Audio Discourse headphones", "short": "AD HP", "url": "https://headphones.audiodiscourse.com/"},
    {"group": "hp", "name": "Super* Review headphones", "short": "Super HP", "url": "https://squig.link/hp.html"},
]
GROUPS = {"all": "Groups (many measurement sources)", "iem": "IEMs · 711-type coupler", "5128": "IEMs and headphones · B&K 5128",
          "hp": "Headphones", "earbuds": "Earbuds", "added": "Added by you"}
DIRECTORY_URL = "https://squig.link/squigsites.json"   # the list behind squig.link's "More squiglinks" menu
DIRECTORY_PATH = os.path.join(paths.CACHE, "squigsites.json")
RETRY_AFTER = 600  # seconds before squig.link's list is asked for again after a try that failed (offline, slow network)
_dir_failed = {"at": 0.0}
_TYPE_GROUP = {"IEMs": "iem", "5128": "5128", "Headphones": "hp", "Earbuds": "earbuds"}
# (the app opens the website: the entry itself with a share link, or only the page of the database, entry_link)
BROWSE_NOTE = "{site} blocks direct downloads. Click Use to open the page and trace the graph."
REFUSED_NOTE = "{site} blocks direct downloads. Opening the page to trace the graph instead."
# A database is list only when SITES marks it ("browse"), or when its server refused each address of an entry with
# HTTP 401 or 403 (a 404, a time-out or a network error is not a refusal). The app keeps such a refusal with its
# time in LIST_ONLY_PATH; RETRY_AFTER_DAYS later the lists are made without the mark, and the next Use tries the
# download again (a success removes the mark). The app never goes around a refusal: the same request, no other one.
LIST_ONLY_PATH = os.path.join(paths.CACHE, "list_only.json")
REFUSED = (401, 403)
RETRY_AFTER_DAYS = 7

_lock = threading.Lock()
# (a refusal (_learn_refusal, _keep_refusal) and the end of a refresh (refresh_now) one at a time: each reads the
# items and the marks, then writes them. At the same time, one of them would lose the links or the mark of the other:
# a refusal while the lists load, or two refusals of two databases. The network part stays outside it)
_lists_lock = threading.RLock()
_state = {"loading": False, "sites": [], "items": [], "updated": None, "changes": 0}
_by_id = {}


class ListOnly(ValueError):
    """Use on an entry of a list-only database: its words, and the id of the entry (with its link in the lists of
    this moment), so that the app can trace it from the website."""

    def __init__(self, message, entry_id):
        super().__init__(message)
        self.entry_id = entry_id


# ---------------------------------------------------------------- helpers
WEB = ("http", "https")
MAX_SAMPLES = 20  # (numbered samples of a measurement: a site's number made that many downloads, 10^8 an out of memory)
MAX_CHANNELS = 8


class _WebRedirects(urllib.request.HTTPRedirectHandler):
    """A redirect is followed to a web address only (urllib's own also goes to ftp:)."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urllib.parse.urlsplit(newurl).scheme.lower() not in WEB:
            raise urllib.error.URLError(f"the site sent the app to an address that is not a web page ({newurl[:80]})")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


# (web addresses only: urlopen's own handlers also open file:, ftp: and data: addresses, and the addresses come from
# the sites' own files: a config's file://server/share/ made Windows connect to that server, sending the user's login)
_OPENER = urllib.request.OpenerDirector()
for _h in (urllib.request.ProxyHandler(), urllib.request.UnknownHandler(), urllib.request.HTTPHandler(),
           urllib.request.HTTPSHandler(), urllib.request.HTTPDefaultErrorHandler(), _WebRedirects(),
           urllib.request.HTTPErrorProcessor()):
    _OPENER.add_handler(_h)


def _open(req, timeout):
    return _OPENER.open(req, timeout=timeout)


def _get(url, timeout=20, limit=20_000_000, total=90):
    """(text, final address) of a web address. timeout: seconds of each wait for the server; total: seconds for the
    whole file (a server that sent a byte every 19 s kept a list's loading busy for days)."""
    net.check()  # (offline: nothing goes out; net.Offline is an OSError)
    if urllib.parse.urlsplit(url).scheme.lower() not in WEB:
        raise ValueError(f"not a web address: {url[:80]}")
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    end = time.monotonic() + total
    with _open(req, timeout) as r:
        read = r.read1 if hasattr(r, "read1") else r.read
        parts, got = [], 0
        while True:
            part = read(min(1 << 16, limit + 1 - got))
            if not part:
                break
            parts.append(part)
            got += len(part)
            if got > limit:
                raise ValueError(f"file is too large (over {limit // 1_000_000} MB)")
            if time.monotonic() > end:
                raise TimeoutError(f"the site took over {total} s to send the file")
        return b"".join(parts).decode("utf-8", "ignore"), r.geturl()


def _text(v, default=""):
    """A downloaded value as text: a site's JSON can have null, a number or a list where the app needs words."""
    return v if isinstance(v, str) else default


def _clean_targets(raw):
    """A config's target groups as [{"type": words, "files": [names]}]: the rest of a site's text, nested or of other
    types, is left out (16,000 levels of nesting there made every saving of the lists fail)."""
    out = []
    for g in raw if isinstance(raw, list) else []:
        if isinstance(g, dict):
            files = [f for f in g.get("files") or [] if isinstance(f, str)] if isinstance(g.get("files"), list) else []
            out.append({"type": _text(g.get("type"), "target") or "target", "files": files})
    return out


def _after(text, start_pattern, end_char):
    """The text after the first match of start_pattern up to end_char (None when either is missing): one scan of the
    text, where a pattern like [^]]* after each repeated opening read to the end again for each one."""
    m = re.search(start_pattern, text)
    if not m:
        return None
    j = text.find(end_char, m.end())
    return text[m.end():j] if j >= 0 else None


PATH_MAX = 259  # characters of a whole path that Windows takes when its long paths are off (Windows 11 Home's default)


@functools.lru_cache(maxsize=8192)  # (asked for every database for each file found: 2.9 million times a list)
def folder_name(name, max_len=110):
    """The folder in the downloads folder for a database (or a file name part): a name Windows accepts, not too long."""
    return textfile.safe_name(name, "file", max_len=max_len)


def norm_url(u):
    return u.strip().rstrip("/").lower()


def _js_literal_to_json(src):
    """A plain JS array/object literal (quoted or bare keys, ' or " strings, comments, trailing commas) -> JSON."""
    out, i, n = [], 0, len(src)
    while i < n:
        c = src[i]
        if c in "\"'`":
            j, buf = i + 1, []
            esc = {"n": "\n", "t": "\t", "r": "\r", "b": "\b", "f": "\f", "v": "\v", "0": "\0"}
            while j < n and src[j] != c:
                if src[j] == "\\" and j + 1 < n:
                    e = src[j + 1]
                    if e == "u" and re.fullmatch(r"[0-9a-fA-F]{4}", src[j + 2:j + 6]):
                        buf.append(chr(int(src[j + 2:j + 6], 16))); j += 6
                    else:
                        buf.append(esc.get(e, e)); j += 2
                else:
                    buf.append(src[j]); j += 1
            out.append(json.dumps("".join(buf), ensure_ascii=False)); i = j + 1
        elif src.startswith("//", i):
            i = src.find("\n", i) if src.find("\n", i) >= 0 else n
        elif src.startswith("/*", i):
            i = src.find("*/", i) + 2 if src.find("*/", i) >= 0 else n
        elif c.isalpha() or c in "_$":
            j = i
            while j < n and (src[j].isalnum() or src[j] in "_$"):
                j += 1
            word = src[i:j]
            k = j
            while k < n and src[k].isspace():
                k += 1
            out.append(f'"{word}"' if k < n and src[k] == ":" else word)
            i = j
        else:
            out.append(c); i += 1
    return re.sub(r",(\s*[\]}])", r"\1", "".join(out))


def _skip_string(src, i):
    """The index after the JS string literal starting at src[i]."""
    q, j = src[i], i + 1
    while j < len(src) and src[j] != q:
        j += 2 if src[j] == "\\" else 1
    return j + 1


def _strip_comments(src):
    """JS source without its comments (strings kept whole: a URL's // isn't one). A config's commented-out
    `// PHONE_BOOK = "phone_book.json"` line (the graph tool's template has one) was read as if it were set."""
    out, i, n = [], 0, len(src)
    while i < n:
        c = src[i]
        if c in "\"'`":
            j = _skip_string(src, i)
            out.append(src[i:j]); i = j
        elif src.startswith("//", i):
            i = src.find("\n", i) if src.find("\n", i) >= 0 else n
        elif src.startswith("/*", i):
            i = src.find("*/", i) + 2 if src.find("*/", i) >= 0 else n
        else:
            out.append(c); i += 1
    return "".join(out)


def _bracketed(src, i):
    """The [...] or {...} starting at src[i], to its matching bracket (strings skipped)."""
    depth, j = 0, i
    while j < len(src):
        c = src[j]
        if c in "\"'`":
            j = _skip_string(src, j); continue
        if c in "[{":
            depth += 1
        elif c in "]}":
            depth -= 1
            if depth == 0:
                return src[i:j + 1]
        j += 1
    raise ValueError("missing bracket")


def site_on(s, cfg):
    db = cfg.get("databases", {})
    if s.get("on", True):
        return s["name"] not in set(db.get("disabled") or [])
    return s["name"] in set(db.get("enabled") or [])


def _web_only(items):
    """Only entries whose address is a web page (http or https): the list comes from another site, and its addresses
    become links and downloads."""
    return [d for d in items if isinstance(d, dict) and str(d.get("url", "")).lower().startswith(("http://", "https://"))]


def directory(refresh=False):
    """squig.link's list of databases: [{name, type, group, url}], saved for a few days."""
    c = textfile.read_json(DIRECTORY_PATH)
    if not isinstance(c, dict) or "items" not in c or "time" not in c:
        c = None
    elif not refresh and time.time() - c["time"] < MAX_AGE:
        return _web_only(c["items"])
    if not refresh and time.time() - _dir_failed["at"] < RETRY_AFTER:  # (each call would wait up to 20 s again)
        return _web_only(c["items"]) if c else []
    try:
        sites = json.loads(_get(DIRECTORY_URL)[0])
    except net.Offline:  # (the app is offline: not a failed try, so going online asks again at once)
        return _web_only(c["items"]) if c else []
    except Exception:
        _dir_failed["at"] = time.time()
        return _web_only(c["items"]) if c else []
    if not isinstance(sites, list):
        _dir_failed["at"] = time.time()
        return _web_only(c["items"]) if c else []
    items = []
    for s in sites:  # (an entry with a field missing or of another type is left out, not the whole list)
        if not isinstance(s, dict) or not isinstance(s.get("dbs") or [], list):
            continue
        kind, user = s.get("urlType"), _text(s.get("username"))
        if kind in ("subdomain", None) and not user or kind not in ("root", "altDomain", "subdomain") and not user:
            continue
        base = ("https://squig.link" if kind == "root" else _text(s.get("altDomain")) if kind == "altDomain"
                else f"https://{user}.squig.link" if kind == "subdomain" else f"https://squig.link/lab/{user}")
        dbs = [d for d in s.get("dbs") or [] if isinstance(d, dict)]
        for d in dbs:
            kind_db = _text(d.get("type"))
            name = (_text(s.get("name")) or user or "?") + (f" ({kind_db})" if len(dbs) > 1 else "")
            items.append({"name": name, "type": kind_db, "group": _TYPE_GROUP.get(kind_db, "added"),
                          "url": base.rstrip("/") + (_text(d.get("folder"), "/") or "/")})
    items = _web_only(items)
    textfile.write_json(DIRECTORY_PATH, {"time": time.time(), "items": items})
    return items


def saved_directory():
    """squig.link's list as last saved, never fetched: for lookups the window may wait on (fetching, up to 20 s, is
    left to the background refresh)."""
    c = textfile.read_json(DIRECTORY_PATH)
    return _web_only(c["items"]) if isinstance(c, dict) and isinstance(c.get("items"), list) else []


_extra_sites = {}  # url -> site, for sites the user added (so their rig and name are known elsewhere)


def added_sites():
    """The sites the user added (Find… › Sources…) that are in use."""
    return list(_extra_sites.values())


def added_names(urls):
    """{address: {"name", "group"}} of addresses the user added, as added_site names and groups them (from squig.link's
    saved list when it's there), with nothing kept: for the Sources window's rows of added databases switched off,
    whose lists aren't loaded."""
    known = {norm_url(d["url"]): d for d in saved_directory()}
    out = {}
    for u in urls:
        d = known.get(norm_url(u))
        p = urllib.parse.urlparse(u.strip())
        out[u] = {"name": d["name"] if d else p.netloc + p.path.rstrip("/"), "group": d["group"] if d else "added"}
    return out


def added_site(u):
    """A site the user added: named and grouped from squig.link's list when it's there."""
    known = {norm_url(d["url"]): d for d in saved_directory()}
    d = known.get(norm_url(u))
    p = urllib.parse.urlparse(u)
    s = {"name": d["name"] if d else p.netloc + p.path.rstrip("/"), "short": (d["name"] if d else p.netloc.split(".")[0])[:12],
         "url": u.strip(), "group": d["group"] if d else "added", "extra": True,
         "rig": ("5128", True) if d and d["type"] == "5128" else ("711", False) if d and d["type"] == "IEMs" else (None, False)}
    _extra_sites[norm_url(u)] = s
    return s


_DIR_RIG = {"5128": ("5128", True), "IEMs": ("711", False)}  # squig.link lists 5128 databases as such; its other
# IEM databases almost all use 711-type couplers (or clones); headphone and earbud rigs vary, so they stay unknown
_dir_sites = {"mtime": None, "sites": [], "by_url": {}}


def directory_sites():
    """Every database in squig.link's list that isn't one of SITES, as a site (named and grouped as squig.link lists
    it). The list is read from its saved copy (refreshed with the database lists), again only when that changes."""
    now = time.time()
    if now - _dir_sites.get("checked", 0) < 5:  # (looked up for every entry of the lists: the file is checked now and then)
        return _dir_sites["sites"]
    _dir_sites["checked"] = now
    try:
        mtime = os.path.getmtime(DIRECTORY_PATH)
    except OSError:
        mtime = None
    # (built the first time too: without squig.link's saved list, a first start offline, its time stays "none", as
    # at the start, and the index, the built-in databases' included, must still be built: else no device type or rig
    # for AutoEq's entries)
    if mtime != _dir_sites["mtime"] or not _dir_sites["by_url"]:
        items = saved_directory() if mtime else []
        have = {norm_url(s["url"]) for s in SITES}
        out, shorts = [], {s["short"] for s in SITES}
        for d in items:
            if norm_url(d["url"]) in have:
                continue
            have.add(norm_url(d["url"]))
            short = d["name"][:24]
            while short in shorts:
                short += "+"
            shorts.add(short)
            out.append({"group": d["group"], "name": d["name"], "short": short, "url": d["url"], "dir": True,
                        "rig": _DIR_RIG.get(d["type"], (None, False))})
        _dir_sites.update(mtime=mtime, sites=out, by_url={norm_url(s["url"]): s for s in SITES + out})
    return _dir_sites["sites"]


def all_sites():
    """The databases the app knows: SITES, then the rest of squig.link's list."""
    return SITES + directory_sites()


def find_site(url):
    n = norm_url(url or "")
    directory_sites()  # (the index, kept up to date)
    return _dir_sites["by_url"].get(n) or _extra_sites.get(n)


def sites_for(cfg):
    db = cfg.get("databases", {})
    known = all_sites()
    # (an added page switched off in Sources stays in "extra" and is listed in "extra_off": only ✕ removes it)
    have = {norm_url(s["url"]) for s in known} | {norm_url(u) for u in db.get("extra_off") or []}
    extra = [added_site(u) for u in (db.get("extra") or []) if u.strip().startswith(("http://", "https://"))
             and norm_url(u) not in have]
    return [s for s in known if site_on(s, cfg)] + extra


# ---------------------------------------------------------------- list-only databases
# (the marks of LIST_ONLY_PATH in memory: list_only() is asked for each database of each state and each refresh, and
# a read of the file took 0.18 ms, about 28 ms for each state with 150 databases, 2026-11-13. Read at the first use,
# and again when LIST_ONLY_PATH changes (a test's own folder); each write reads the file again and gives the memory
# its new marks)
_marks = {"path": None, "sites": {}}
_marks_lock = threading.Lock()


def _read_marks():
    """The marks of LIST_ONLY_PATH into the memory (with _marks_lock: a write gives the file and the memory together,
    so a read never puts older marks into the memory)."""
    d = textfile.read_json(LIST_ONLY_PATH)
    sites = d.get("sites") if isinstance(d, dict) else None
    _marks.update(path=LIST_ONLY_PATH, sites={k: v for k, v in sites.items() if isinstance(k, str)
                                              and isinstance(v, (int, float))} if isinstance(sites, dict) else {})


def load_refusals():
    """The refusals read again from LIST_ONLY_PATH into the memory, and returned (as refusals())."""
    with _marks_lock:
        _read_marks()
        return dict(_marks["sites"])


def refusals():
    """{site address (norm_url): the time of the refusal} of the databases that refused a download."""
    with _marks_lock:
        if _marks["path"] != LIST_ONLY_PATH:
            _read_marks()
        return dict(_marks["sites"])


def list_only(site, now=None):
    """Whether the app cannot download the entries of this database: SITES marks it, or it refused a download less
    than RETRY_AFTER_DAYS ago. Never AutoEq (GitHub: not a graph page). A mark with a time after this time (the clock
    set back) is not valid: it kept the database list only for that time and 7 days more."""
    if not site or site.get("type") == "autoeq":
        return False
    if site.get("browse"):
        return True
    at = refusals().get(norm_url(site.get("url") or ""))
    return at is not None and 0 <= (now or time.time()) - at < RETRY_AFTER_DAYS * 24 * 3600


def _keep_refusal(site_url, on):
    """The refusal of a database kept (with this time) or removed, in LIST_ONLY_PATH and in the memory."""
    with _lists_lock, _marks_lock:
        mine = dict(_marks["sites"]) if _marks["path"] == LIST_ONLY_PATH else {}
        # (the file again before a write: a second process (download_all.py) can have kept a mark since the app read
        # it, and a write from the memory alone would remove that mark. A mark in both: the later time)
        _read_marks()
        d = dict(mine)
        for k, v in _marks["sites"].items():
            d[k] = max(v, d.get(k, v))
        if on:
            d[norm_url(site_url)] = time.time()
        elif d.pop(norm_url(site_url), None) is None:
            _marks["sites"] = d
            return
        _marks["sites"] = d  # (also when the file cannot be written: the app knows it until it closes)
        try:
            textfile.write_json(LIST_ONLY_PATH, {"sites": d})
        except OSError:  # (not kept: the next start tries the download again)
            pass


def entry_link(site_url, it, conf):
    """The address that opens an entry of a list-only database on its website. The graph tool (CrinGraph) opens a
    curve from its share link: its file name with "_" for each space (a target's file is "<name> Target"), as
    squig.link's database explorer makes it (a target's link seen working on graph.hangout.audio by the owner,
    2026-11-12; not tried on other websites). For modernGraphTool (its config has a folder of its own for targets)
    the app knows no such link: the page of the database, where the user selects the entry. A file name with a comma
    gets the page too (inferred: the graph tool divides the names of a share link at each comma, from memory, not
    verified). An address that has a query already ("?lang=en") gets "&share=", not a second "?"."""
    f = (it.get("ref") or {}).get("file")
    if not f or "," in f or (conf or {}).get("targets_base"):
        return site_url
    return site_url + ("&" if "?" in site_url else "?") + "share=" + urllib.parse.quote(f.replace(" ", "_"))


def _site_targets(site, entries, conf):
    """The targets of a list-only database's graph tool (its config) that its list does not have as entries yet
    (an older list can leave them out), as entries."""
    have = {it["name"] for it in entries if it.get("kind") == "target"}
    out = []
    for group in _clean_targets((conf or {}).get("targets")):
        for t in group["files"]:
            if t not in have:
                have.add(t)
                it = {"kind": "target", "name": t, "sub": group["type"], "tag": site["short"],
                      "ref": {"file": t + " Target"}}
                out.append(dict(it, h=entry_base(site["url"], it), site=site["name"], site_url=site["url"]))
    return out


def _with_links(site, entries, conf):
    """A database's entries for the lists: each with its link when the database is list only (and its targets from
    the config), else with none."""
    lo = list_only(site)
    out = []
    for it in entries:
        e = dict(it)
        e.pop("link", None)
        if lo:
            e["link"] = entry_link(site["url"], e, conf)
        out.append(e)
    if lo:
        out += [dict(t, link=entry_link(site["url"], t, conf)) for t in _site_targets(site, out, conf)]
    return out


def _learn_refusal(site_url):
    """A database refused a download: kept, and its entries in the lists of this moment get their links (Find… and
    Which measurement show them at once; the next lists make them from the mark)."""
    with _lists_lock:
        _keep_refusal(site_url, True)
        with _lock:
            now = _state["items"]
            sites = [dict(s, list_only=True) if s.get("url") == site_url else s for s in _state["sites"]]
        mine = [it for it in now if it["site_url"] == site_url]
        site = find_site(site_url) or {}
        # (its name and tag as its entries have them: a database that the app does not know by its address has none)
        site = dict(site, url=site_url, name=mine[0]["site"] if mine else site.get("name", site_url),
                    short=site.get("short") or (mine[0]["tag"] if mine else site_url))
        made = _with_links(site, mine, _confs.get(site_url))
        in_turn = iter(made)
        entries = [next(in_turn) if it["site_url"] == site_url else it for it in now] + made[len(mine):]
        assign_ids(entries)
        set_items(entries)
        with _lock:
            _state["sites"] = sites


# ---------------------------------------------------------------- indexing
def _index_autoeq(site):
    api = "https://api.github.com/repos/jaakkopasanen/AutoEq/git/trees/"
    root = json.loads(_get(api + "master")[0])
    subs = {e["path"]: e["sha"] for e in root["tree"]}
    items = []

    def tree(sha, prefix=""):
        """Every file under a folder. GitHub cuts a recursive answer past 100,000 entries or 7 MB (and says so):
        then the folder is walked one folder at a time."""
        t = json.loads(_get(api + sha + "?recursive=1", timeout=60)[0])
        if not t.get("truncated"):
            return [dict(e, path=prefix + e["path"]) for e in t["tree"]]
        out = []
        for e in json.loads(_get(api + sha, timeout=60)[0])["tree"]:
            out += tree(e["sha"], prefix + e["path"] + "/") if e["type"] == "tree" else [dict(e, path=prefix + e["path"])]
        return out
    for folder, kind in (("measurements", "measurement"), ("targets", "target")):
        for e in tree(subs[folder]):
            p = e["path"]
            if e["type"] != "blob" or not p.lower().endswith(".csv"):
                continue
            parts = p.split("/")
            if any(part in ("", ".", "..") for part in parts):  # (a path that leaves its folder: no file of the list)
                continue
            name = os.path.splitext(parts[-1])[0]
            if kind == "measurement":
                source = parts[0]
                form = parts[2] if len(parts) > 3 else ""
                sub = f"{source}{' · ' + form if form else ''}"
                tag = source
            else:
                sub, tag = "target", "AutoEq"
            items.append({"kind": kind, "name": name, "sub": sub, "tag": tag,
                          "ref": {"url": "https://raw.githubusercontent.com/jaakkopasanen/AutoEq/master/"
                                         + urllib.parse.quote(f"{folder}/{p}")}})
    return items, {}


def _fetch_page(url, timeout=20, redirects=3):
    """A page's HTML and its final address, also after a <meta http-equiv="refresh"> redirect (DHRME's headphones
    page moved to its own domain that way)."""
    html, final = _get(url, timeout=timeout)
    for _ in range(redirects):
        if any(re.search(r'src=["\'][^"\']*config[^/"\']*\.js', t) for t in _script_tags(html)):
            break
        # (a tag's text up to the next "<": a pattern up to the next ">" read on to the end from each "<meta")
        meta = [m for m in re.findall(r"<meta\b[^<>]*>", html, re.I) if re.search(r"http-equiv=[\"']?refresh", m, re.I)]
        to = re.search(r"content=[\"']?\s*\d*\s*;?\s*url=([^\"'>\s]+)", meta[0], re.I) if meta else None
        if not to:
            break
        html, final = _get(urllib.parse.urljoin(final, to.group(1)), timeout=timeout)
    return html, final


def _script_tags(html):
    """The page's <script ...> tags (each read up to the next "<", one scan: [^>]+ after each "<script" read on to the
    end of the page again for each one, seconds for a page of many)."""
    return re.findall(r"<script\b[^<>]*>", html, re.I)


def _modern_config(cfg_text, final):
    """modernGraphTool (a newer graph tool, e.g. Doltonius, SilicaGel): `const CONFIG = {PATH: {PHONE_MEASUREMENT,
    TARGET_MEASUREMENT, PHONE_BOOK}, TARGET_MANIFEST: [...] or {default: [...]}}`; measurements "<file> L.txt" in
    their own folder, targets "<name> Target.txt" in theirs."""
    val = lambda key, default: (re.search(rf'\b{key}\s*:\s*["\']([^"\']*)["\']', cfg_text) or [None, default])[1]
    folder = lambda key, default: urllib.parse.urljoin(final, val(key, default).rstrip("/") + "/")
    targets = []
    m = re.search(r"\bTARGET_MANIFEST\s*:\s*([\[{])", cfg_text)
    if m:
        try:
            block = _bracketed(cfg_text, m.start(1))
            if block[0] == "{":
                d = re.search(r"\bdefault\s*:\s*\[", block)
                block = _bracketed(block, d.end() - 1) if d else "[]"
            targets = json.loads(_js_literal_to_json(block))
        except (ValueError, AttributeError, RecursionError):
            targets = []
    return {"base": folder("PHONE_MEASUREMENT", "./data/phones"), "targets_base": folder("TARGET_MEASUREMENT", "./data/target"),
            "phone_book": urllib.parse.urljoin(final, val("PHONE_BOOK", "./data/phone_book.json")),
            "samples": 0, "channels": ["L", "R"], "targets": _clean_targets(targets)}


def _squig_config(site):
    html, final = _fetch_page(site["url"])
    scripts = [m[1] for m in (re.search(r'src=["\']([^"\']+)["\']', t) for t in _script_tags(html)) if m]
    cfgs = [s for s in scripts if re.search(r"config[^/]*\.js", s)]
    if not cfgs:
        raise ValueError("no squig.link graph found on that page")
    cfg_text = _strip_comments(_get(urllib.parse.urljoin(final, cfgs[0]))[0])
    if re.search(r"\bCONFIG\s*=\s*\{", cfg_text) and not re.search(r"\bDIR\s*=", cfg_text):
        return _modern_config(cfg_text, final)
    val = lambda pat: (re.search(pat, cfg_text) or [None, None])[1]
    d = val(r'\bDIR\s*=\s*["\']([^"\']*)["\']') or "data/"
    pb = val(r'\bPHONE_BOOK\s*=\s*["\']([^"\']*)["\']')
    ns = val(r'\bnum_samples\s*=\s*(\d{1,30})')
    ch = _after(cfg_text, r'\bdefault_channels\s*=\s*\[', "]")
    base = urllib.parse.urljoin(final, d)
    targets = []
    # (the first "targets = [" to its matching bracket: one scan, where [.*?] up to "];" read to the end again from
    # each repeated "targets=[", 2.8 s for 72 KB of them and the window waiting)
    m = re.search(r'\btargets\s*=\s*(?=\[)', cfg_text)
    if m:
        try:
            targets = json.loads(_js_literal_to_json(_bracketed(cfg_text, m.end())))
        except (ValueError, RecursionError):
            targets = []
    channels = re.findall(r'["\']([^"\']+)["\']', ch)[:MAX_CHANNELS] if ch else ["L", "R"]
    return {"base": base, "phone_book": urllib.parse.urljoin(final, pb) if pb else base + "phone_book.json",
            "samples": min(int(ns), MAX_SAMPLES) if ns else 0, "channels": channels or ["L", "R"],
            "targets": _clean_targets(targets)}


def _phone_variants(p):
    """[(name shown, ref)] for one phone-book entry. ref: {"file"} ("<file> L.txt"...), with "samples": n when the
    entry has its own numbered samples ("<file> L1.txt"...), or {"file", "files"} for a set of files averaged
    together (modernGraphTool's seating positions, "hptfs")."""
    if isinstance(p, str):
        return [(p, {"file": p})]
    if not isinstance(p, dict):
        return []
    # (as squig.link's own page reads them: a name given as a list, "sufix"/"Sufix" for suffix)
    p = dict(p)
    if isinstance(p.get("name"), list):
        p["name"] = str(p["name"][0]) if p["name"] else ""
    p["name"] = str(p.get("name") or "")
    for k in ("sufix", "Sufix", "Suffix"):
        if k in p and "suffix" not in p:
            p["suffix"] = p[k]
    if isinstance(p.get("suffix"), str):
        p["suffix"] = [p["suffix"]]
    n = min(p["samples"], MAX_SAMPLES) if isinstance(p.get("samples"), int) and p["samples"] > 0 else 0
    ref = lambda f, **more: dict({"file": f}, **({"samples": n} if n else {}), **more)
    extra = [e for e in (p.get("hptfs") or []) + (p.get("variants") or []) if isinstance(e, dict)]
    f = p.get("file") or (None if extra else p["name"])
    if isinstance(f, str):
        out = [(p["name"] or f, ref(f))]
    elif isinstance(f, list):
        f = [str(x) for x in f]
        if p.get("suffix"):
            names = [p["name"] + (" " + s if s else "") for s in p["suffix"]]
        elif p.get("prefix"):
            reg = re.compile("^" + re.escape(p["prefix"]) + r"\s*", re.I)
            names = [p["name"] + (" " + reg.sub("", x) if reg.sub("", x) else "") for x in f]
        else:
            names = list(f)
        out = [(nm, ref(x)) for nm, x in zip(names, f)]
    else:
        out = []
    for e in extra:  # modernGraphTool's own keys: hptfs [{suffix, files}], variants [{suffix, file, samples}]
        smp = e.get("samples") if isinstance(e.get("samples"), dict) else {"count": e.get("samples")}
        files = e.get("files") or smp.get("files")
        name = (p["name"] + " " + str(e.get("suffix") or "")).strip()
        if isinstance(files, list) and files and not e.get("file"):
            r = {"file": str(files[0]), "files": [str(x) for x in files[:MAX_SAMPLES]]}
        else:
            r = {"file": str(e.get("file") or p["name"])}
            if isinstance(smp.get("count"), int) and smp["count"] > 1:
                r["samples"] = min(smp["count"], MAX_SAMPLES)
        same = [i for i, (_, o) in enumerate(out) if o["file"] == r["file"]]
        if same:  # (a variant naming a file the entry already has replaces it, as modernGraphTool does)
            out[same[0]] = (name, r)
        else:
            out.append((name, r))
    return out


def _index_squig(site):
    conf = _squig_config(site)
    book = json.loads(_get(conf["phone_book"])[0])
    items = []
    for b in book if isinstance(book, list) else []:
        if not isinstance(b, dict):
            continue
        brand = _text(b.get("name"))
        for p in b.get("phones") if isinstance(b.get("phones"), list) else []:
            for disp, ref in _phone_variants(p):
                full = disp if disp.lower().startswith(brand.lower()) else f"{brand} {disp}".strip()
                items.append({"kind": "measurement", "name": full, "sub": brand, "tag": site["short"], "ref": ref})
    # (a list-only database's too: the lists give the links when they load, from the mark)
    for group in _clean_targets(conf["targets"]):
        for t in group["files"]:
            items.append({"kind": "target", "name": t, "sub": group["type"], "tag": site["short"],
                          "ref": {"file": t + " Target"}})
    if site.get("browse"):  # (kept in the saved lists too: version 1.6.1 and before read the links only from there,
        # and without them they tried the download, HTTP 403. This version makes them again when the lists load)
        for it in items:
            it["link"] = entry_link(site["url"], it, conf)
    return items, conf


_confs = {}  # site url -> its graph tool's config, from the lists as last loaded


def load_cache():
    """{site url: {"time", "items", "conf"}}: every database's list as last downloaded. Read a site at a time, Python's
    lock let go between them: json.loads of the whole file (9 MB, 55,000 entries) held it ~55 ms in one go, and the
    window, which needs it to answer, waited that long (2026-10-24; the biggest site's list takes ~7 ms). A file that
    isn't one JSON object of sites is read whole, as before; one that can't be read gives none."""
    try:
        text = textfile.read(CACHE_PATH)
    except OSError:
        return {}
    try:
        cache = _sites_one_at_a_time(text)
    except (ValueError, IndexError, RecursionError):
        try:
            cache = json.loads(text)
        except (ValueError, RecursionError):
            return {}
    return _good_cache(cache)


def _good_item(it):
    """A saved entry with each part the lists use of its type: words for sub and tag, an id part "h" in words (else
    made again), the ref's file, files and url as words, samples a whole number (a "h" of a list made the ids fail,
    a ref's file of a list broke the links, a missing sub broke Find…'s rows)."""
    it = dict(it, sub=_text(it.get("sub")), tag=_text(it.get("tag")))
    if not isinstance(it.get("h"), str):
        it.pop("h", None)
    ref = {}
    for k, v in (it.get("ref") or {}).items():
        if k in ("file", "url") and isinstance(v, str) or k == "files" and isinstance(v, list) and all(
                isinstance(x, str) for x in v) or k == "samples" and isinstance(v, int) and not isinstance(v, bool):
            ref[k] = v
    if "ref" in it:
        it["ref"] = ref
    return it


def _good_cache(cache):
    """The cache's sites whose saved list the app can use: {"time": a number, "items": [entries with a kind, a name
    and no ref or a ref that is an object]}; a damaged file (another program, a disk fault) made every refresh fail until it was deleted."""
    if not isinstance(cache, dict):
        return {}
    out = {}
    for url, c in cache.items():
        if not (isinstance(c, dict) and isinstance(c.get("time"), (int, float)) and isinstance(c.get("items"), list)):
            continue
        items = [_good_item(it) for it in c["items"] if isinstance(it, dict) and isinstance(it.get("kind"), str)
                 and isinstance(it.get("name"), str) and isinstance(it.get("ref", {}), dict)]
        out[url] = dict(c, items=items, conf=c.get("conf") if isinstance(c.get("conf"), dict) else None)
    return out


_SPACE = " \t\n\r"


def _skip_space(text, i):
    while text[i] in _SPACE:  # (IndexError at the end: not one whole object, read whole instead)
        i += 1
    return i


def _sites_one_at_a_time(text):
    """The lists file's object read one site's list after another (json.JSONDecoder.raw_decode), Python's lock let go
    after each (time.sleep(0): the window's thread, waiting for it, takes it then). ValueError when it isn't one."""
    dec, out = json.JSONDecoder(), {}
    i = _skip_space(text, 0)
    if text[i] != "{":
        raise ValueError("invalid JSON object")
    i = _skip_space(text, i + 1)
    if text[i] == "}":
        return out
    while True:
        key, i = dec.raw_decode(text, i)
        i = _skip_space(text, i)
        if not isinstance(key, str) or text[i] != ":":
            raise ValueError("invalid website name")
        out[key], i = dec.raw_decode(text, _skip_space(text, i + 1))
        time.sleep(0)
        i = _skip_space(text, i)
        if text[i] == "}":
            return out
        if text[i] != ",":
            raise ValueError("missing comma")
        i = _skip_space(text, i + 1)


def _save_cache(cache):
    """The lists file written a site at a time, the same text json.dumps(cache) makes (all 9 MB at once held Python's
    lock ~0.1 s). Quietly: a cache that can't be written simply isn't kept."""
    parts = []
    for url, c in cache.items():
        parts.append(json.dumps(url) + ": " + json.dumps(c))
        time.sleep(0)
    try:
        os.makedirs(os.path.dirname(CACHE_PATH), exist_ok=True)
        textfile.write_atomic(CACHE_PATH, "{" + ", ".join(parts) + "}")
    except OSError:
        pass


def entry_base(site_url, it):
    """The first part of an entry's id, the same for the same entry through every refresh (assign_ids): kept with
    each entry in the lists file ("h"), worked out as its list is downloaded (hashing all 55,000 at every start took
    ~146 ms of Python's time, shared with the window)."""
    return hashlib.sha1(json.dumps([site_url, it["kind"], it["name"], it.get("ref")], sort_keys=True)
                        .encode()).hexdigest()[:12]


def refresh_now(sites, force=False):
    """Load the lists of these sites (from the cache while it's recent, unless force), in this thread."""
    cache = load_cache()

    def one(site):  # (site, its cache entry, error)
        c = cache.get(site["url"])
        if c and not force and c.get("v") == LIST_VERSION and time.time() - c["time"] < MAX_AGE:
            return site, c, None
        try:
            found, conf = (_index_autoeq if site.get("type") == "autoeq" else _index_squig)(site)
            return site, {"time": time.time(), "items": found, "conf": conf, "v": LIST_VERSION}, None
        # (the words of the error alone: Sources shows them as the tooltip of "failed to load", and the Python name of
        # the error's type before them is not for the user ("ValueError: file is too large (over 20 MB)"; offline
        # they started "Offline: Offline."). An error with no words (a TimeoutError) gives that name: all there is)
        except (OSError, ValueError) as e:  # (the connection, the site's answer, the app's own checks: a sentence)
            return site, c, str(e) or type(e).__name__
        # (an error of the code, as a KeyError for a list with a field missing: its words are no sentence ('items'),
        # so the name of its type stays before them; it is what a report of the fault needs)
        except Exception as e:  # noqa: BLE001 - a site that's down: an older list is kept if there is one
            return site, c, f"{type(e).__name__}: {e}" if str(e) else type(e).__name__

    with ThreadPoolExecutor(10) as ex:
        results = {site["url"]: (c, err) for site, c, err in ex.map(one, sites)}
    downloaded = any(c is not None and c is not cache.get(url) for url, (c, _) in results.items())
    added = False  # (ids' first parts worked out for entries without them: a list just downloaded, or saved before)
    with _lists_lock:  # (a refusal learned meanwhile waits for the new items: its links are not lost)
        status, entries = [], []
        for site in sites:
            c, err = results[site["url"]]
            n, lo = 0, list_only(site)
            if c:
                cache[site["url"]] = c
                for it in c["items"]:
                    if "h" not in it:
                        it["h"] = entry_base(site["url"], it)
                        added = True
                    e = dict(it, site=site["name"], site_url=site["url"])
                    # (a saved list has the links of the marked databases, for 1.6.1: made again from the mark)
                    e.pop("link", None)
                    if lo:
                        e["link"] = entry_link(site["url"], e, c.get("conf"))
                    entries.append(e)
                    n += 1
                    if not n % 1000:
                        time.sleep(0)  # (Python's lock let go now and then: the window's thread may wait for it)
                if lo:
                    more = [dict(t, link=entry_link(site["url"], t, c.get("conf")))
                            for t in _site_targets(site, entries[len(entries) - n:], c.get("conf"))]
                    entries += more
                    n += len(more)
            status.append({"name": site["name"], "url": site["url"], "count": n, "error": err,
                           "group": site.get("group", "added"), "extra": bool(site.get("extra")),
                           "updated": c["time"] if c else None, "list_only": lo})
        assign_ids(entries)
        # (only then: writing every list takes a while and slowed the app's start; ids' first parts added to lists
        # saved without them are written once, so later starts read them)
        if downloaded or added:
            _save_cache(cache)
        keep_confs(cache)
        set_items(entries)  # (before "loading" ends: the page asks for the entries as soon as it does)
        with _lock:
            _state.update(loading=False, sites=status, updated=time.time())


def keep_confs(cache):
    """Each site's graph tool config from these lists (load_cache()'s), kept in memory: each download needs its
    site's, and the lists file is 8 MB. (The rig builds, which read the lists themselves, use it too.)"""
    _confs.clear()
    _confs.update({url: c.get("conf") for url, c in cache.items() if isinstance(c, dict)})


def assign_ids(entries):
    """Each entry's id (download() and item() find it by it): one that stays the same through a refresh (a position
    changed with every database added: a Use button still holding one got another entry). Entries of one database
    with the same name are told apart ("dup": their files get their own local names). (The rig builds use it too.)"""
    seen, names = {}, {}
    for it in entries:
        names[(it["site_url"], it["kind"], it["name"])] = names.get((it["site_url"], it["kind"], it["name"]), 0) + 1
    for it in entries:
        base = it.get("h") or entry_base(it["site_url"], it)
        seen[base] = seen.get(base, 0) + 1
        it["id"] = base if seen[base] == 1 else f"{base}-{seen[base]}"
        if names[(it["site_url"], it["kind"], it["name"])] > 1:
            it["dup"] = True


def set_items(entries):
    """The entries every search uses (each with its "id", "site" and "site_url")."""
    with _lock:
        _state["items"] = entries
        _state["changes"] += 1  # (Find… asks for the rows again when this changes: status())
        _by_id.clear()
        _by_id.update({it["id"]: it for it in entries})


def items():
    """Every entry of every database in use (a copy of the list; the entries themselves are shared)."""
    with _lock:
        return list(_state["items"])


def start_refresh(cfg, force=False):
    """The lists, loaded in a background thread (squig.link's list first: it can wait on the network, and the app's
    window, opened after this, mustn't). Not again when these databases' lists were loaded a short while ago
    (RECHECK) without errors (offline, errors are expected): each Find… asked, and loading 55,000 entries again
    held the window up."""
    urls = sorted(s["url"] for s in sites_for(cfg))
    with _lock:
        if _state["loading"]:  # (a database added meanwhile: loaded by another refresh right after this one)
            _state["again"] = (cfg, force)
            return False
        if not force and _state["updated"] and time.time() - _state["updated"] < RECHECK \
                and sorted(s.get("url") or "" for s in _state["sites"]) == urls \
                and (net.offline() or not any(s.get("error") for s in _state["sites"])):
            return False
        _state["loading"] = True

    def run(cfg, force):
        while True:
            try:
                try:
                    directory(refresh=force)  # (squig.link's list: new databases join the next lists)
                except Exception:  # noqa: BLE001 - offline: the saved list is used
                    pass
                refresh_now(sites_for(cfg), force)
            except Exception as e:
                with _lock:
                    _state.update(loading=False, sites=[{"name": "all", "error": str(e), "count": 0}])
            with _lock:
                again = _state.pop("again", None)
                if not again:
                    return
                (cfg, force), _state["loading"] = again, True
    threading.Thread(target=run, args=(cfg, force), daemon=True).start()
    return True


def status(with_items=False, rig=None):
    with _lock:
        out = {"loading": _state["loading"], "sites": list(_state["sites"]), "count": len(_state["items"]),
               "updated": _state["updated"], "changes": _state["changes"]}
        if with_items:  # compact rows for the picker: id, kind, name, sub, site, the page link for list-only sites
            # (or null), the rig tag (rig(item), e.g. "5128", "711?" or ""), the device type ("iem", "hp", "earbud", "")
            # Made once per list (the same list object back until a refresh replaces it: Find… then knows its rows
            # are made already); not to be changed by the caller
            made = _rows_made.get("rows") if _rows_made.get("of") is _state["items"] and _rows_made.get("rig") == bool(rig) else None
            if made is None:
                for it in _state["items"]:
                    if "form" not in it:
                        it["form"] = item_form(it)
                made = [[it["id"], it["kind"][0], it["name"], it["sub"], it["site"], it.get("link"), rig(it) if rig else "",
                         it["form"]] for it in _state["items"]]
                _rows_made.update(of=_state["items"], rig=bool(rig), rows=made)
            out["items"] = made
    return out


_rows_made = {}  # status()'s rows of the list in use


# ---------------------------------------------------------------- device type (IEM, headphone, earbud)
_FORM_OF_GROUP = {"iem": "iem", "hp": "hp", "earbuds": "earbud"}
_AUTOEQ_FORMS = {"in-ear": "iem", "over-ear": "hp", "earbud": "earbud"}
_FORM_WORDS = [("earbud", re.compile(r"earbud", re.I)),
               ("iem", re.compile(r"\biems?\b|in-ear|\bie\b", re.I)),
               ("hp", re.compile(r"headphone|over-ear|on-ear|\bhp\b|\boe\b", re.I))]


def name_form(text):
    """"iem", "hp" or "earbud" when a name says so ("Harman IE 2019", "… (headphones)"), else ""."""
    return next((form for form, rx in _FORM_WORDS if rx.search(text or "")), "")


def site_form(site):
    """What a database measures: from its group, else its name or address (the 5128 ones hold either)."""
    site = site or {}
    return _FORM_OF_GROUP.get(site.get("group")) or name_form(site.get("name", "") + " " + site.get("url", "").replace("/", " "))


def item_form(it):
    """An entry's device type (a target: the kind it's made for): AutoEq says it by folder, a target's name usually
    does, else its database's kind; "" when nothing says."""
    site = find_site(it.get("site_url")) or {}
    if site.get("short") == "AutoEq" and it.get("kind") == "measurement":
        return _AUTOEQ_FORMS.get((it.get("sub") or "").partition(" · ")[2], "")
    if it.get("kind") == "target":
        return name_form(it.get("name")) or ("" if site.get("short") == "AutoEq" else site_form(site))
    return site_form(site) or name_form(it.get("name"))


def item(item_id):
    with _lock:
        it = _by_id.get(str(item_id))
    if not it:
        raise ValueError("Entry not found in the database lists. Click Update the lists in Find… › Sources…, then try "
                         "again.")
    return it


# ---------------------------------------------------------------- downloading
def _conf_for(it):
    conf = _confs.get(it["site_url"])
    if not conf:
        raise ValueError("Database data is missing. Click Update the lists in Find… › Sources….")
    return conf


_found_in = {}  # site url -> the folder under its data folder its measurements turned out to be in


def download(item_id, count_points):
    """Download one entry into downloads/<database>/. Returns (the local file paths, the entry); existing copies are
    reused."""
    it = item(item_id)
    if it.get("link"):
        raise ListOnly(BROWSE_NOTE.format(site=it["site"]), it["id"])
    # (the database's folder cut only when the path would pass Windows' limit: 24 characters kept for the file's name)
    folder = os.path.join(DOWNLOAD_DIR, folder_name(it["site"], max_len=max(12, min(
        110, PATH_MAX - len(os.path.join(DOWNLOAD_DIR, "")) - 40 - 24))))
    os.makedirs(folder, exist_ok=True)
    # (another entry of that database has this name: told apart by its file, or for AutoEq's by its address)
    own = (it["ref"].get("file") or hashlib.sha1(it["ref"].get("url", "").encode()).hexdigest()[:6]) if it.get("dup") \
        else ""
    # (the name cut to the room its folder leaves: a path over 259 characters made Use fail with Windows' words,
    # "No such file or directory". 40: the longest ending, " 12 <channel of 20>20.txt")
    room = PATH_MAX - len(os.path.join(folder, "")) - 40
    if room < 12:
        raise ValueError(f"The downloads folder's path is too long for {it['site']}'s files. Choose a folder for your "
                         "files with a shorter path in Settings › Your files.")
    label = folder_name(f"{it['name']}{' [' + own + ']' if own else ''} ({it['tag']})", max_len=min(110, room))
    if "url" in it["ref"]:  # AutoEq: one CSV
        tries = [(None, [(it["ref"]["url"], os.path.join(folder, label + ".csv"))])]
    elif it["kind"] == "target":
        conf = _conf_for(it)
        f = urllib.parse.quote(it["ref"]["file"])
        path = os.path.join(folder, folder_name(f"{it['name']} Target ({it['tag']})", max_len=min(110, room)) + ".txt")
        # (modernGraphTool: targets in their own folder; the graph tool: in targets/ or next to the measurements)
        tries = [(None, [(conf["targets_base"] + f + ".txt", path)])] if conf.get("targets_base") else []
        tries += [(None, [(conf["base"] + "targets/" + f + ".txt", path)]), (None, [(conf["base"] + f + ".txt", path)])]
    else:
        conf = _conf_for(it)
        ref = it["ref"]
        n = next((v for v in (ref.get("samples"), conf.get("samples")) if isinstance(v, int) and v > 0), 0)
        n = min(n, MAX_SAMPLES)
        samples = [str(k) for k in range(1, n + 1)] or [""]
        # (the channel names come from the site's config: made safe for the local name, like the label)
        mk = lambda sub, smp: [(conf["base"] + sub + urllib.parse.quote(f"{f} {ch}{s}") + ".txt",
                                os.path.join(folder, f"{label}{' ' + str(i + 1) if len(files) > 1 else ''} "
                                                     f"{textfile.safe_name(str(ch), '', max_len=20)}{s}.txt"))
                               for i, f in enumerate(files) for ch in conf["channels"][:MAX_CHANNELS] for s in smp]
        files = (ref.get("files") or [ref["file"]])[:MAX_SAMPLES]
        # (numbered samples, else one file per channel; some sites' graph tool keeps them in a measurements/ folder)
        subs = sorted(("", "measurements/"), key=lambda sub: sub != _found_in.get(it["site_url"], ""))
        tries = [(sub, mk(sub, smp)) for sub in subs for smp in ([samples, [""]] if samples != [""] else [[""]])]
    if not all(textfile.inside(path, folder) for _, jobs in tries for _, path in jobs):
        raise ValueError(f"{it['site']} referenced files outside its download folder, so they were skipped for safety")
    # (answers: for each address tried, its HTTP error code, "ok" for an answer, or None for a different error)
    missing, answers = [], []

    def fetch(job):
        url, path = job
        if os.path.exists(path):  # (a copy from before: used when it's a whole curve, else fetched again)
            try:
                if count_points(textfile.read(path)) >= 32:
                    return path
            except OSError:
                pass
        try:
            text, _ = _get(url)
        except Exception as e:  # noqa: BLE001
            code = getattr(e, "code", None)
            missing.append(code == 404)
            answers.append(code if isinstance(e, urllib.error.HTTPError) else None)
            return None
        answers.append("ok")
        if count_points(text) < 32:
            return None
        textfile.write_atomic(path, text)  # (in one step: an interrupted download leaves no half file)
        return path

    with ThreadPoolExecutor(8) as ex:
        for sub, jobs in tries:
            got = [p for p in ex.map(fetch, jobs) if p]
            if got:
                if sub is not None:
                    _found_in[it["site_url"]] = sub  # (tried first next time)
                break
    if not got:
        if net.offline():  # (no copy from before on this PC, and the app may not go online for it)
            raise net.Offline(f"No local copy of {it['name']} from {it['site']}, and you're offline. Untick Offline "
                              "in Settings to download it.")
        # (a graph page that refused each address: list only from now on, and this Use goes on with the trace)
        if "url" not in it["ref"] and answers and all(a in REFUSED for a in answers):
            _learn_refusal(it["site_url"])
            raise ListOnly(REFUSED_NOTE.format(site=it["site"]), it["id"])
        if missing and all(missing):
            raise ValueError(f"{it['name']} is listed on {it['site']}, but its file is missing there. Try an entry "
                             "from another database.")
        raise ValueError(f"Couldn't download {it['name']} from {it['site']}")
    # (a new try after RETRY_AFTER_DAYS: the website answered, so the database downloads again)
    if "ok" in answers and norm_url(it["site_url"]) in refusals():
        _keep_refusal(it["site_url"], False)
    return sorted(got), it
