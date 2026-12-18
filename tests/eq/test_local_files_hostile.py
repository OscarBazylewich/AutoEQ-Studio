"""Files of this PC that the app reads, broken or hostile: EQ text with numbers past what arithmetic can hold
(eq\\eqtext.py), History's file damaged or of another form (eq\\history.py), the search of this PC (eq\\library.py)
with a folder link that goes round and a cache of another form, and a file chosen by the user that is gigabytes
(textfile.read_limited). None raises, loops or reads outside the folders asked for."""
import json
import math
import os

from eq import eqtext, history, library
import textfile


def test_eq_text_with_extreme_numbers(check):
    # (an overflow or a division by 0 made the whole file refused, though read() never raises)
    lines = ["Filter: ON LS Fc 100 Hz Gain 1e308 dB Q 0.7", "Filter: ON LS Fc 100 Hz Gain 1e-300 dB Q 0.7",
             "Filter: ON PK Fc 100 Hz Gain 3 dB BW Oct 1e300", "Filter: ON LS Fc 100 Hz Gain 3 dB Q 1e-200",
             "Preamp: 1e400 dB", "100 1e400 1", "Filter: ON PK Fc 1000 Hz Gain -2 dB Q 1"]
    try:
        got = eqtext.read("\n".join(lines))
        said = (len(got["filters"]), got["left_out"], got["preamp"])
    except Exception as e:  # noqa: BLE001 - the check says it
        said = repr(e)
    check("eq text: lines with extreme numbers are left out with a reason, the good filter is kept",
          isinstance(said, tuple) and said[0] == 2 and any("too large or too small) ×3" in w for w in said[1])
          and (said[2] is None or math.isfinite(said[2])), said)
    check("eq text: broken text gives no filters and no error", eqtext.read("\x00\xff garbage")["filters"] == [], "")


def test_history_of_another_form(monkeypatch, tmp_path, check):
    # (a key that is a list, an entry without its time or filters: History failed as it opened, Show too)
    monkeypatch.setattr(history, "PATH", os.path.join(tmp_path, "history.json"))
    f = [{"type": "PK", "freq": 100, "gain": 2, "q": 1, "enabled": True}]
    textfile.write_json(history.PATH, [{"key": ["a"]}, {"key": "nofilters", "when": 1}, {"key": "bad", "filters": "x"},
                                       {"key": "inf", "filters": f, "n_filters": float("inf"), "when": float("inf")},
                                       {"key": "ok", "filters": f, "when": 5, "n_filters": 1}, 5, None])
    try:
        got = history.entries()
        said = {e["key"]: (e["when"], len(e["filters"]), e["n_filters"]) for e in got}
    except Exception as e:  # noqa: BLE001
        said = repr(e)
    check("history: entries of another form are left out or made usable: each kept one has a time, filters and a "
          "count", said == {"inf": (0.0, 1, 0), "ok": (5.0, 1, 1)}, said)
    with open(history.PATH, "w", encoding="utf-8") as fh:
        fh.write("[" * 100_000)
    check("history: a file nested too deep gives no entries and no error", history.entries() == [], "")


def test_the_search_of_this_pc_follows_no_link(tmp_path, check):
    # (junctions back to the folder above made the search go round, 3^16 folders; a link was read where it pointed)
    import _winapi
    root = os.path.join(tmp_path, "Documents")
    inner = os.path.join(root, "a")
    os.makedirs(inner)
    with open(os.path.join(inner, "curve.txt"), "w", encoding="utf-8") as fh:
        fh.write("".join(f"{20 * 1.1 ** i:.1f}\t{80 + i % 3}\n" for i in range(60)))
    outside = os.path.join(tmp_path, "elsewhere")
    os.makedirs(outside)
    with open(os.path.join(outside, "other.txt"), "w", encoding="utf-8") as fh:
        fh.write("20\t80\n")
    links = [os.path.join(inner, "loop1"), os.path.join(inner, "loop2"), os.path.join(root, "out")]
    try:
        for link, to in zip(links, (root, root, outside)):
            _winapi.CreateJunction(to, link)
        found = [os.path.relpath(p, root) for p, _t, _s in library._walk(root, lambda: None)]
    finally:
        for link in links:
            if os.path.lexists(link):
                os.rmdir(link)  # (the link only: the folder it points to stays)
    check("library: the search finds the file once and goes into no folder link",
          found == [os.path.join("a", "curve.txt")], found)


def test_the_searchs_cache_of_another_form(check):
    # (AutoEQ Local's cache, or one written by another program: every search ended in an error, never rewritten)
    good = {"c:\\a.txt": [1.0, 10, {"points": 60, "fmin": 20.0, "fmax": 20000.0}], "c:\\b.txt": [1.0, 10, None]}
    junk = dict(good, **{"c:\\x": [1, 2], "c:\\y": "z", "c:\\w": [1, "2", None], "c:\\v": [1, 2, {"points": "x"}]})
    check("library: a cache of another form gives only its usable entries",
          library._good_cache(junk) == good and library._good_cache([1]) == {} and library._good_cache(None) == {},
          library._good_cache(junk))


def test_a_chosen_file_of_gigabytes_is_refused_by_its_size(tmp_path, check):
    # (a file chosen under "All files" was read whole on the window's thread: the app froze or ran out of memory)
    big = os.path.join(tmp_path, "big.txt")
    with open(big, "wb") as fh:
        fh.seek(textfile.TEXT_LIMIT + 10)
        fh.write(b"0")
    try:
        textfile.read_limited(big)
        said = "read"
    except OSError as e:
        said = str(e)
    check("files: a file over the limit is refused with words, before it is read whole",
          said.startswith("the file is larger than 20 MB"), said)
    small = os.path.join(tmp_path, "small.txt")
    with open(small, "wb") as fh:
        fh.write(b"20 80\n")
    check("files: a file under the limit is read", textfile.read_limited(small) == "20 80\n", "")
    check("files: json of a file nested too deep is the default", textfile.read_json(_deep(tmp_path), "d") == "d", "")


def _deep(tmp_path):
    p = os.path.join(tmp_path, "deep.json")
    with open(p, "w", encoding="utf-8") as fh:
        fh.write("[" * 100_000)
    json.dumps([])  # (json is imported for the file's readers)
    return p


def test_eq_settings_nested_too_deep(tmp_path, check):
    # (json raised RecursionError, which is no ValueError: the EQ part stopped as it read its settings)
    from eq import settings
    path = os.path.join(tmp_path, "settings.json")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("[" * 100_000)
    try:
        s = settings.load(path)
        said = isinstance(s, dict) and s.get("mode") == settings.DEFAULTS["mode"]
    except Exception as e:  # noqa: BLE001
        said = repr(e)
    check("settings: EQ settings nested too deep give the defaults, the file kept aside", said is True
          and os.path.isfile(path + ".bad"), (said, os.listdir(tmp_path)))


def test_output_names_from_outside_stay_plain_names(check):
    # (a saved EQ's name comes from a measurement's or a database's name: it becomes a file in Saved EQs)
    from eq import exports
    bad = ["..\\..\\evil", "C:\\Windows\\x", "a:b:$DATA", "CON", "NUL.txt", "x/../../y", "\\\\host\\share\\z",
           "name\x00with\x1fcontrol", "." * 5, " ", "a" * 400]
    names = [exports.file_base(n) for n in bad]
    check("exports: every name from outside is a plain file name: no folder, drive, stream or Windows' own name",
          all(n and "\\" not in n and "/" not in n and ":" not in n and n.split(".")[0].strip().upper()
              not in textfile.RESERVED and len(n) <= exports.NAME_MAX and not any(ord(c) < 32 for c in n)
              for n in names), names)


def test_a_file_added_when_999_of_its_name_are_there(monkeypatch, tmp_path, check):
    # (with every number up to 999 taken by other files, the 999th was written over)
    from eq import inputs
    monkeypatch.setattr(inputs, "folder", lambda kind: str(tmp_path))
    monkeypatch.setattr(inputs, "_free_or_same", lambda path, content: False)
    curve = "".join(f"{20 * 1.1 ** i:.2f}\t{80 + i % 5}\n" for i in range(80))
    try:
        inputs.add_files("target", [("T.txt", curve)])
        said = "added"
    except ValueError as e:
        said = str(e)
    check("inputs: with no free number left the file is refused with words, nothing written over",
          "999 files of this name" in said and os.listdir(tmp_path) == [], (said, os.listdir(tmp_path)))
