"""More of what the app reads from outside, broken or hostile: AutoEQ Local's folder brought over (eq\\bring_over.py:
a folder link that goes round, files of another form) and the AutoEq repository's list of files (eq\\databases.py's
_index_autoeq: answers of another form, names that try to leave its folder). Nothing is downloaded; every folder is
the test's own. (Equalizer APO's config.txt and Benchmark's words: tests\\switcher\\test_hostile_settings.py.)"""
import json
import os

import pytest

from eq import bring_over, databases


def test_autoeq_local_brought_over_with_a_folder_link_and_odd_files(monkeypatch, tmp_path, check):
    # (a junction back to a folder above made the walk go round; files of another form are copied and then read by
    # readers that check them: History's, the search's cache, the settings)
    import _winapi
    src = os.path.join(tmp_path, "AutoEQ Local")
    target = os.path.join(src, "inputs", "target")
    os.makedirs(os.path.join(src, "data", "cache"))
    os.makedirs(target)
    with open(os.path.join(target, "T.csv"), "w", encoding="utf-8") as fh:
        fh.write("20,0\n")
    for name, text in (("history.json", '[{"key": ["a"]}, 5]'), ("settings.json", "[" * 50_000),
                       ("cache/library.json", '[1, 2]')):
        with open(os.path.join(src, "data", *name.split("/")), "w", encoding="utf-8") as fh:
            fh.write(text)
    loop = os.path.join(target, "loop")
    dest = os.path.join(tmp_path, "studio")
    monkeypatch.setattr(bring_over.paths, "SETTINGS_PATH", os.path.join(dest, "data", "settings.json"))
    monkeypatch.setattr(bring_over.paths, "CACHE", os.path.join(dest, "data", "cache"))
    monkeypatch.setattr(bring_over.paths, "DATA", os.path.join(dest, "data"))
    monkeypatch.setattr(bring_over.paths, "SOURCES_PATH", os.path.join(dest, "inputs", "sources.json"))
    monkeypatch.setattr(bring_over, "FOLDERS", [(r"inputs\target", os.path.join(dest, "Targets"))])
    _winapi.CreateJunction(src, loop)
    try:
        done = bring_over.bring_over(src)
    finally:
        os.rmdir(loop)  # (the link only)
    copied = sorted(os.path.relpath(p, dest) for p in done)
    check("bring over: AutoEQ Local's files are copied once each into the app's folders, no folder link followed",
          copied == sorted([os.path.join("Targets", "T.csv"), os.path.join("data", "cache", "library.json"),
                            os.path.join("data", "history.json"), os.path.join("data", "settings.json")])
          and all(not os.path.relpath(p, dest).startswith("..") for p in done), copied)
    from eq import history, library
    monkeypatch.setattr(history, "PATH", os.path.join(dest, "data", "history.json"))
    with open(os.path.join(dest, "data", "cache", "library.json"), encoding="utf-8") as fh:
        cache = json.load(fh)
    check("bring over: the copied files of another form are read as empty, no error",
          history.entries() == [] and library._good_cache(cache) == {}, "")


@pytest.mark.parametrize("answer", ["[]", '{"tree": 5}', '{"tree": [{"path": "measurements"}]}', "not json"])
def test_autoeqs_list_of_another_form(db_guard, answer, check):
    # (the repository's list of files from GitHub: an answer of another form fails that list with an error, and the
    # other databases go on)
    db_guard.stub_get(lambda url, **k: (answer, url))
    try:
        databases._index_autoeq({"url": "https://github.com/jaakkopasanen/AutoEq", "short": "AutoEq"})
        said = "read"
    except Exception as e:  # noqa: BLE001 - refresh_now's one() keeps such an error as that list's, words and all
        said = type(e).__name__
    check("autoeq: a list of another form is an error of that list, not of the app", said != "read", said)


def test_autoeqs_names_stay_in_its_folder(db_guard, check):
    # (a file's path in the list becomes part of a download address on raw.githubusercontent.com, quoted: never
    # another host, never outside the repository's folder)
    root = {"tree": [{"path": "measurements", "sha": "m"}, {"path": "targets", "sha": "t"}]}
    files = {"m": {"tree": [{"path": "../../../x/evil.csv", "type": "blob"}, {"path": "src/in-ear/A.csv", "type": "blob"},
                            {"path": "//evil.example/b.csv", "type": "blob"}]}, "t": {"tree": []}}

    def answer(url, **k):
        key = url.split("/trees/")[1].split("?")[0]
        return json.dumps(root if key == "master" else files[key]), url
    db_guard.stub_get(answer)
    items, _conf = databases._index_autoeq({"url": "https://github.com/jaakkopasanen/AutoEq", "short": "AutoEq"})
    urls = [it["ref"]["url"] for it in items]
    base = "https://raw.githubusercontent.com/jaakkopasanen/AutoEq/master/measurements/"
    check("autoeq: every address is on the repository's host, in its measurements folder, its path quoted; a path "
          "that leaves the folder is no file of the list",
          urls == [base + "src/in-ear/A.csv"], urls)
