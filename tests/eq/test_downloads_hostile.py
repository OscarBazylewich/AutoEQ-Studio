"""What the online databases send, broken or hostile (eq\\databases.py): only web addresses are fetched, also after
a site's own redirect; a slow site ends within its time; a site's text can't freeze the app with patterns that read
it again and again; fields of the wrong type, deep nesting and huge counts are left out or capped; squig.link's list
and the lists' cache keep their good entries. Nothing is downloaded: _get or the opener is stood in for."""
import json
import os
import time
import urllib.error
import urllib.request

import pytest

from eq import databases
import net
import textfile
from helpers import qt


def test_only_web_addresses_are_fetched(monkeypatch, check):
    # (a site's config named the folders and the phone book: file://server/share/ made Windows connect to that server)
    monkeypatch.setattr(net, "check", lambda what=None: None)
    opened = []
    monkeypatch.setattr(databases, "_open", lambda req, timeout: opened.append(req.full_url))
    said = {}
    for url in ("file://attacker.example/share/x.json", "file:///C:/Windows/win.ini", "ftp://x.example/a",
                "data:text/plain,hi", "javascript:alert(1)", "\\\\host\\share\\x"):
        try:
            databases._get(url)
            said[url] = "fetched"
        except ValueError as e:
            said[url] = str(e).split(":")[0]
    check("downloads: an address that is not http or https is refused before anything is opened",
          set(said.values()) == {"not a web address"} and opened == [], (said, opened))
    handler = databases._WebRedirects()
    req = urllib.request.Request("https://a.example/")
    sent = {}
    for to in ("file://attacker.example/share/", "ftp://a.example/x", "https://b.example/ok"):
        try:
            handler.redirect_request(req, None, 302, "Found", {}, to)
            sent[to] = "followed"
        except urllib.error.URLError:
            sent[to] = "refused"
    check("downloads: a redirect is followed to a web address only",
          sent == {"file://attacker.example/share/": "refused", "ftp://a.example/x": "refused",
                   "https://b.example/ok": "followed"}, sent)
    names = {type(h).__name__ for h in databases._OPENER.handlers}
    check("downloads: the opener has no handler for files, ftp or data addresses",
          not names & {"FileHandler", "FTPHandler", "DataHandler", "CacheFTPHandler"}, sorted(names))


def test_a_slow_site_ends_within_its_time(monkeypatch, check):
    # (a server that sent a byte every 19 s kept a list's loading busy for days: each wait was under the timeout)
    monkeypatch.setattr(net, "check", lambda what=None: None)

    class Drip:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read1(self, n):
            time.sleep(0.02)
            return b"x"

        def geturl(self):
            return "https://slow.example/"
    monkeypatch.setattr(databases, "_open", lambda req, timeout: Drip())
    started = time.monotonic()
    try:
        databases._get("https://slow.example/", total=0.3)
        said = "no error"
    except TimeoutError as e:
        said = str(e)
    took = time.monotonic() - started
    check("downloads: a file that comes too slowly ends with an error after the total time",
          said == "the site took over 0.3 s to send the file" and took < 2, (said, took))


def _pages(monkeypatch, pages):
    monkeypatch.setattr(databases, "_get", lambda url, **k: pages[url])


def test_a_sites_text_cant_freeze_the_app(monkeypatch, check):
    # (patterns that read on to the end from each repeated opening: 2.8 s for 72 KB of "targets=[", and the window
    # waited, Python's lock held. Each reading now takes one scan)
    n = 60_000
    pages = {"https://a.test/": ("<script " * n + '<script src="config.js"></script>', "https://a.test/"),
             "https://a.test/config.js": ('DIR = "data/"; ' + "targets=[" * n + " default_channels=[" * n, ""),
             "https://m.test/": ("<meta " * n + "<p>no graph", "https://m.test/")}
    _pages(monkeypatch, pages)
    took = {}
    for url in ("https://a.test/", "https://m.test/"):
        started = time.monotonic()
        try:
            databases._squig_config({"url": url})
        except ValueError:
            pass
        took[url] = round(time.monotonic() - started, 2)
    # (time_limit: longer on a busy PC, as the suite's other timings; the old patterns took more than 10 minutes)
    check("downloads: a page and a config of 60,000 repeated openings are read in under 2 s each (more on a busy PC)",
          all(t < qt.time_limit(2.0) for t in took.values()), took)


def test_a_config_of_the_wrong_types_and_sizes(monkeypatch, check):
    # (a target group's type null or a number broke Find…'s rows; 16,000 levels of nesting broke the saving of the
    # lists; num_samples 100000000 made a Use build 10^8 downloads)
    deep = "[" * 16_000 + "]" * 16_000
    pages = {"https://a.test/": ('<script src="config.js"></script>', "https://a.test/"),
             "https://a.test/config.js": ('DIR = "data/"; num_samples = 100000000; default_channels = ["L", "R", '
                                          + ", ".join(f'"c{i}"' for i in range(50)) + "];\n"
                                          'targets = [{type: null, files: ["A", 5, null]}, {type: 5, files: "B"}, '
                                          f'{{type: "T", files: ["C"], d: {deep}}}, "x", null];', "")}
    _pages(monkeypatch, pages)
    conf = databases._squig_config({"url": "https://a.test/"})
    check("downloads: target groups keep words only, the samples and channels are capped",
          conf["targets"] == [{"type": "target", "files": ["A"]}, {"type": "target", "files": []},
                              {"type": "T", "files": ["C"]}]
          and conf["samples"] == databases.MAX_SAMPLES and len(conf["channels"]) == databases.MAX_CHANNELS, conf)
    check("downloads: the config can be saved", bool(json.dumps(conf)), "")


def test_a_phone_book_of_the_wrong_types(monkeypatch, check):
    # (a brand that is no object, a name null, phones that are no list: the list stopped at the first)
    book = [None, "x", {"name": None, "phones": "nope"}, {"name": 5, "phones": [{"name": None, "file": "F"}]},
            {"name": "Good", "phones": ["One", {"name": ["Two"], "samples": 10 ** 8}]}]
    pages = {"https://a.test/": ('<script src="config.js"></script>', "https://a.test/"),
             "https://a.test/config.js": ('DIR = "data/";', ""),
             "https://a.test/data/phone_book.json": (json.dumps(book), "")}
    _pages(monkeypatch, pages)
    items, _conf = databases._index_squig({"url": "https://a.test/", "short": "A"})
    names = sorted(it["name"] for it in items)
    two = next(it for it in items if it["name"] == "Good Two")
    check("downloads: a phone book's entries of the wrong types are left out, the good ones kept, samples capped",
          names == ["F", "Good One", "Good Two"] and two["ref"]["samples"] == databases.MAX_SAMPLES
          and all(isinstance(it["sub"], str) for it in items), items)
    pages["https://a.test/data/phone_book.json"] = ('{"not": "a list"}', "")
    pages2 = dict(pages)
    _pages(monkeypatch, pages2)
    check("downloads: a phone book that is no list gives no entries",
          databases._index_squig({"url": "https://a.test/", "short": "A"})[0] == [], "")


def test_squiglinks_list_of_the_wrong_types(db_guard, monkeypatch, tmp_path, check):
    # (an entry without a username, a type null, an entry that is no object: the whole list failed, and was asked
    # for again at each opening of Sources)
    monkeypatch.setattr(databases, "DIRECTORY_PATH", os.path.join(tmp_path, "squigsites.json"))
    sites = [{"urlType": "subdomain", "dbs": [{"type": "iems", "folder": "/"}]},
             {"username": "good", "urlType": "subdomain", "name": "Good", "dbs": [{"type": None}, {"type": 5}]},
             "x", None, {"username": "f", "urlType": "altDomain", "altDomain": "file:///C:/", "dbs": [{"folder": "/"}]},
             {"username": "j", "urlType": "altDomain", "altDomain": None, "dbs": "nope"}]
    db_guard.stub_get(lambda url, **k: (json.dumps(sites), url))
    got = databases.directory(refresh=True)
    check("downloads: squig.link's list keeps its good entries, each name and type in words, web addresses only",
          [d["url"] for d in got] == ["https://good.squig.link/", "https://good.squig.link/"]
          and all(isinstance(d["type"], str) and isinstance(d["name"], str) for d in got), got)
    db_guard.stub_get(lambda url, **k: ('{"a": 1}', url))
    check("downloads: squig.link's list that is no list gives the saved one", databases.directory(refresh=True) == got, "")


def test_a_damaged_lists_cache(monkeypatch, tmp_path, check):
    # (a cache whose top or entries had the wrong types made every refresh fail until the file was deleted by hand)
    monkeypatch.setattr(databases, "CACHE_PATH", os.path.join(tmp_path, "databases.json"))
    good = {"time": 1.0, "v": databases.LIST_VERSION, "items": [{"kind": "target", "name": "N", "ref": {"file": "N"}}]}
    seen = {}
    for name, data in (("null", None), ("a list", []), ("deep", "[" * 200_000),
                       ("mixed", {"https://a/": good, "https://b/": {"v": 2, "time": "x"}, "https://c/": "x",
                                  "https://d/": dict(good, items=[None, {"kind": 5}, good["items"][0]])})):
        if isinstance(data, str):
            with open(databases.CACHE_PATH, "w", encoding="utf-8") as fh:
                fh.write(data)
        else:
            textfile.write_json(databases.CACHE_PATH, data)
        seen[name] = databases.load_cache()
    check("downloads: a damaged cache gives only its usable lists",
          seen["null"] == {} and seen["a list"] == {} and seen["deep"] == {}
          and sorted(seen["mixed"]) == ["https://a/", "https://d/"]
          and [(it["kind"], it["name"], it["ref"]) for it in seen["mixed"]["https://d/"]["items"]]
          == [("target", "N", {"file": "N"})], seen)


@pytest.mark.parametrize("given", [10 ** 8, "x", None])
def test_a_download_makes_a_capped_number_of_requests(db_guard, monkeypatch, given, check):
    # (an entry's samples from a site made one request each: 10^8 of them)
    it = {"id": "i", "site": "S", "site_url": "https://s.test/", "name": "N", "tag": "S", "kind": "measurement",
          "ref": {"file": "N", "samples": given}}
    monkeypatch.setattr(databases, "item", lambda item_id: it)
    monkeypatch.setattr(databases, "_conf_for", lambda item: {"base": "https://s.test/data/", "samples": 0,
                                                              "channels": ["L", "R"] + [f"c{i}" for i in range(50)]})
    asked = []

    def fake(url, **k):
        asked.append(url)
        raise urllib.error.HTTPError(url, 404, "Not Found", {}, None)
    db_guard.stub_get(fake)
    try:
        databases.download("i", lambda text: 0)
    except Exception:  # noqa: BLE001 - every file missing: the download fails, as for a real 404
        pass
    check("downloads: at most samples × channels × folders requests, all on the site's own address",
          0 < len(asked) <= databases.MAX_SAMPLES * databases.MAX_CHANNELS * 2 * 2
          and all(u.startswith("https://s.test/data/") for u in asked), len(asked))


def test_a_cached_entry_with_parts_of_other_types(monkeypatch, tmp_path, check):
    # (a "h" that was a list made the ids fail, a ref's file of a list broke the links, a missing sub broke Find…)
    monkeypatch.setattr(databases, "CACHE_PATH", os.path.join(tmp_path, "databases.json"))
    items = [{"kind": "target", "name": "A", "h": ["x"], "ref": {"file": ["no"], "samples": "3", "url": 5}},
             {"kind": "measurement", "name": "B", "sub": None, "tag": 5, "ref": {"file": "B", "samples": 3}}]
    textfile.write_json(databases.CACHE_PATH, {"https://a/": {"time": 1.0, "items": items}})
    got = databases.load_cache()["https://a/"]["items"]
    check("downloads: a cached entry's parts of another type are reset: words for sub and tag, no id part, a ref of "
          "words and a whole number only",
          got == [{"kind": "target", "name": "A", "sub": "", "tag": "", "ref": {}},
                  {"kind": "measurement", "name": "B", "sub": "", "tag": "", "ref": {"file": "B", "samples": 3}}], got)
    databases.assign_ids([dict(it, site="S", site_url="https://a/") for it in got])


def test_a_download_with_a_long_name_stays_in_its_folder(db_guard, monkeypatch, check):
    # (names of 110 characters made paths over Windows' 260: the download either fails with an error or is written,
    # and nothing goes outside the database's download folder)
    site = "S" * 110
    it = {"id": "i", "site": site, "site_url": "https://s.test/", "name": "N" * 110, "tag": "T" * 30,
          "kind": "measurement", "ref": {"file": "N"}}
    monkeypatch.setattr(databases, "item", lambda item_id: it)
    monkeypatch.setattr(databases, "_conf_for", lambda item: {"base": "https://s.test/data/", "samples": 0,
                                                              "channels": ["L", "R"]})
    curve = "".join(f"{20 * 1.1 ** i:.2f}\t{80 + i % 5}\n" for i in range(80))
    db_guard.stub_get(lambda url, **k: (curve, url))
    folder = os.path.join(databases.DOWNLOAD_DIR, databases.folder_name(site))
    before = set(os.listdir(databases.DOWNLOAD_DIR)) if os.path.isdir(databases.DOWNLOAD_DIR) else set()
    try:
        paths, _it = databases.download("i", lambda text: 80)
        said = "written"
    except (OSError, ValueError) as e:
        paths, said = [], type(e).__name__
    finally:
        import shutil
        made = (set(os.listdir(databases.DOWNLOAD_DIR)) if os.path.isdir(databases.DOWNLOAD_DIR) else set()) - before
    check("downloads: a download with names past the path limit is written inside its folder or fails with an error",
          all(textfile.inside(p, folder) for p in paths) and made <= {os.path.basename(folder)}, (said, paths, made))
    if os.path.basename(folder) in made:
        shutil.rmtree(folder, ignore_errors=True)  # (the test's own download folder)


def test_a_site_on_a_local_network_address(db_guard, monkeypatch, tmp_path, check):
    # (a site in the lists can point the app at an address of the local network; the tests never connect past this PC,
    # so the guard refuses it: the list fails as any list that can't be loaded, and nothing is written)
    monkeypatch.setattr(net, "check", lambda what=None: None)
    db_guard.stub_get(db_guard.saved["attrs"]["_get"])  # (the real one: its connection is the guard's to refuse)
    monkeypatch.setattr(databases, "CACHE_PATH", os.path.join(tmp_path, "databases.json"))
    site = {"name": "LAN", "url": "http://192.168.1.1/", "short": "LAN", "type": "", "group": "added"}
    before = set(os.listdir(tmp_path))
    from helpers import guard
    with guard.expect_blocked():
        databases.refresh_now([site], force=True)
    state = databases.status()
    err = next((s["error"] for s in state["sites"] if s["url"] == site["url"]), None)
    check("downloads: a site on a local network address that can't be reached is that list's error, nothing written "
          "but the lists' own file", bool(err) and set(os.listdir(tmp_path)) - before <= {"databases.json"}, (err, state))


def test_a_downloads_names_fit_windows_path_limit(db_guard, monkeypatch, tmp_path, check):
    # (names of 110 characters in a deep folder made paths over 259 characters: Use failed with Windows' words)
    deep = os.path.join(tmp_path, "d" * 60, "downloads")
    monkeypatch.setattr(databases, "DOWNLOAD_DIR", deep)
    it = {"id": "i", "site": "S" * 110, "site_url": "https://s.test/", "name": "N" * 110, "tag": "T" * 30,
          "kind": "measurement", "ref": {"file": "N"}}
    monkeypatch.setattr(databases, "item", lambda item_id: it)
    monkeypatch.setattr(databases, "_conf_for", lambda item: {"base": "https://s.test/data/", "samples": 0,
                                                              "channels": ["L", "R"]})
    curve = "".join(f"{20 * 1.1 ** i:.2f}\t{80 + i % 5}\n" for i in range(80))
    db_guard.stub_get(lambda url, **k: (curve, url))
    paths, _it = databases.download("i", lambda text: 80)
    check("downloads: each downloaded file's path fits Windows' 259 characters, its name cut to the room left",
          paths and all(len(p) <= databases.PATH_MAX and os.path.isfile(p) for p in paths), [len(p) for p in paths])
    monkeypatch.setattr(databases, "DOWNLOAD_DIR", os.path.join(tmp_path, "x" * 240))
    try:
        databases.download("i", lambda text: 80)
        said = "downloaded"
    except ValueError as e:
        said = str(e)
    check("downloads: a downloads folder too deep for any name is said in the app's words",
          said.startswith("The downloads folder's path is too long"), said)
