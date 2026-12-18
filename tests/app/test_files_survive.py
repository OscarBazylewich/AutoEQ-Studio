"""The files of the app as a whole, through a crash or a power cut in the middle of a save, and damaged on load:
textfile.write_atomic (every save's way: a process killed while it saves leaves the old file or the new one, whole),
copy_atomic and move_file, a backup made and one restored, the first start's samples and lists, your files moved to
a new folder, and the app's log. Everything in the test's own folder. (tests\\helpers\\files.py: the power cut)"""
import json
import os
import subprocess
import sys
import time
import zipfile

import pytest

import backup
import paths
import textfile
import userfiles
from helpers.files import saved_under_cut

# (the writer that is killed: saves a large JSON file again and again, A then B, through textfile.write_atomic)
WRITER = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
import textfile
path = sys.argv[2]
big = "x" * 2_000_000
n = 0
while True:
    textfile.write_atomic(path, json.dumps({"n": n, "pad": big}))
    n += 1
"""


def test_a_process_killed_while_it_saves_leaves_a_whole_file(tmp_path, check):
    # (a crash in the middle of a save: the file is the one before or the one after, never cut off)
    path = os.path.join(tmp_path, "settings.json")
    textfile.write_atomic(path, json.dumps({"n": -1, "pad": ""}))
    app = os.path.dirname(textfile.__file__)
    seen = []
    for delay in (0.15, 0.3, 0.45, 0.6, 0.9):
        p = subprocess.Popen([sys.executable, "-c", WRITER, app, path], creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        time.sleep(delay)
        p.kill()
        p.wait(10)
        for _ in range(80):  # (Windows lets go of a killed process's files a moment later; a scanner may hold it too)
            try:
                with open(path, encoding="utf-8") as fh:
                    text = fh.read()
                break
            except PermissionError:
                time.sleep(0.025)
        try:
            seen.append(json.loads(text)["n"])
        except ValueError as e:
            seen.append(f"cut off: {e}")
    left = [n for n in os.listdir(tmp_path) if n.endswith(".tmp")]
    for n in left:  # (the killed writer's own temporary file: it had no chance to remove it)
        for _ in range(80):  # (held a moment longer by the killed process, as above)
            try:
                os.remove(os.path.join(tmp_path, n))
                break
            except PermissionError:
                time.sleep(0.025)
    check("files: a process killed while it saves leaves the file whole each time (the one before or after)",
          all(isinstance(n, int) for n in seen), seen)


def test_copies_and_moves(tmp_path, check):
    src = os.path.join(tmp_path, "a.txt")
    with open(src, "w", encoding="utf-8") as fh:
        fh.write("the file")
    dst = os.path.join(tmp_path, "b.txt")
    err, changed, left = saved_under_cut(tmp_path, lambda: textfile.copy_atomic(src, dst))
    check("files: a copy cut off leaves no copy and no temporary file", not changed and not left, (sorted(changed), left))
    other = os.path.join(tmp_path, "other drive")  # (a move to another drive: copied, then the source removed)
    os.makedirs(other)
    real = os.replace

    def no_rename(a, b):
        if a == src:
            raise OSError(17, "not the same drive (test)")
        return real(a, b)
    os.replace = no_rename
    try:
        err, changed, left = saved_under_cut(tmp_path, lambda: textfile.move_file(src, os.path.join(other, "a.txt")))
    finally:
        os.replace = real
    check("files: a move to another drive cut off leaves the file where it was, whole, and no copy",
          not changed and not left and os.path.isfile(src), (err, sorted(changed), left))
    textfile.move_file(src, os.path.join(other, "a.txt"))
    check("files: the move then goes whole", not os.path.exists(src)
          and textfile.read(os.path.join(other, "a.txt")) == "the file", os.listdir(other))


@pytest.fixture
def place(tmp_path, monkeypatch):
    top = str(tmp_path)
    monkeypatch.setenv("AUTOEQSTUDIO_ROOT", top)
    monkeypatch.setenv("AUTOEQSTUDIO_DATA", os.path.join(top, "data"))
    paths.locate()
    prof = os.path.join(top, "apo", "AutoEQ Studio", "profiles")
    os.makedirs(prof)
    os.makedirs(os.path.join(top, "data"))
    with open(os.path.join(top, "data", "settings.json"), "w", encoding="utf-8") as fh:
        fh.write('{"profiles": {}}')
    yield top, prof
    monkeypatch.undo()
    paths.locate()


def test_a_backup_made_and_one_restored(place, check):
    top, prof = place
    dest = os.path.join(top, "backups", "b.zip")
    backup.make(dest, prof)
    with open(os.path.join(top, "data", "settings.json"), "w", encoding="utf-8") as fh:
        fh.write('{"profiles": {}, "notify": false}')
    err, changed, left = saved_under_cut(os.path.dirname(dest), lambda: backup.make(dest, prof))
    check("backup: a power cut in the middle of making one leaves the backup before, whole, and no temporary file",
          not changed and not left and zipfile.is_zipfile(dest), (err, sorted(changed), left))
    members = {"backup.json": json.dumps({"app": "AutoEQ Studio", "format": 1}), "data/settings.json": '{"a": 1}',
               "inputs/target/T.txt": "20 1\n"}
    src = os.path.join(top, "in.zip")
    with zipfile.ZipFile(src, "w") as z:
        for n, d in members.items():
            z.writestr(n, d)
    real_make = backup.make
    backup.make = lambda dest, apo_profiles: {"files": 0}  # (the copy kept first: the cut is then in the restore's own writes)
    try:
        err, changed, left = saved_under_cut(top, lambda: backup.restore(src, prof))
    finally:
        backup.make = real_make
    check("backup: a power cut in the middle of a restore leaves each file as it was, and no temporary file",
          err is not None and not changed and not left, (err, sorted(changed), left))
    with open(dest, "wb") as fh:
        fh.write(b"PK\x03\x04 cut off")
    try:
        backup.read(dest)
        said = "read"
    except ValueError as e:
        said = str(e)
    check("backup: a damaged backup is said as no backup", said == "This file isn't an AutoEQ Studio backup", said)


def test_the_first_starts_samples_and_lists(place, monkeypatch, check):
    top, _prof = place
    seed = os.path.join(top, "seed")
    for rel, text in (("Targets/T.txt", "20 1\n"), ("Measurements/M.txt", "20 1\n"), ("sources.json", "{}"),
                      ("cache/databases.json", "{}")):
        p = os.path.join(seed, *rel.split("/"))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(text)
    monkeypatch.setattr(paths, "SEED", seed)
    err, changed, left = saved_under_cut(top, paths.first_start)
    made = [p for p in changed if not p.startswith(seed)]
    check("first start: a power cut in the middle leaves no half sample, list or record",
          not made and not [p for p in left if not p.endswith(".part")], (err, sorted(made), left))
    paths.first_start()
    check("first start: the next start copies the samples and the lists whole",
          os.path.isfile(os.path.join(paths.TARGETS, "T.txt")) and os.path.isfile(os.path.join(paths.MEASUREMENTS, "M.txt"))
          and os.path.isfile(paths.SOURCES) and not os.path.exists(paths.TARGETS + ".part"),
          (os.listdir(top), os.path.exists(paths.TARGETS + ".part")))


def test_your_files_moved_to_a_new_folder(tmp_path, check):
    old, new = os.path.join(tmp_path, "old"), os.path.join(tmp_path, "new")
    os.makedirs(os.path.join(old, "Targets"))
    with open(os.path.join(old, "Targets", "T.txt"), "w", encoding="utf-8") as fh:
        fh.write("20 1\n")
    from helpers.files import snapshot
    before = snapshot(tmp_path)
    err, changed, left = saved_under_cut(tmp_path, lambda: userfiles.move_tree(old, new))
    after = snapshot(tmp_path)
    # (a rename on the same drive goes in one step, with no fsync: the file is then at its new place, whole)
    kept = all(any(v == data for v in after.values()) for data in before.values())
    half = [p for p, data in after.items() if data not in before.values()]
    check("your files: a move cut off loses no file and leaves no half copy", kept and not half and not left,
          (err, sorted(changed), left, half))


def test_the_apps_log(tmp_path, monkeypatch, check):
    # (the log is only added to: a crash leaves its last line cut; a damaged log is added to, or set aside past 1 MB)
    import start
    monkeypatch.setattr(paths, "DATA", str(tmp_path))
    monkeypatch.setattr(paths, "LOG", os.path.join(tmp_path, "app.log"))
    monkeypatch.setattr(sys, "stdout", sys.stdout)
    monkeypatch.setattr(sys, "stderr", sys.stderr)
    with open(paths.LOG, "wb") as fh:
        fh.write(b"\x00\xff cut off line" * 100_000)
    try:
        start.open_log()
        print("a line after the damaged log")
        sys.stdout.flush()
        log = sys.stdout
    finally:
        monkeypatch.undo()
    log.close() if hasattr(log, "close") else None
    check("log: a damaged log is set aside and a new one written", os.path.isfile(os.path.join(tmp_path, "app.log.old"))
          and "a line after" in open(os.path.join(tmp_path, "app.log"), encoding="utf-8", errors="replace").read(),
          os.listdir(tmp_path))


def test_the_data_is_on_the_disk_before_its_rename(tmp_path, check):
    # (fsync before the rename is not enough if Python's buffer still holds the data: flush first)
    path = os.path.join(tmp_path, "big.json")
    data = "x" * 3_000_000
    sizes = []
    real = os.fsync

    def seen(fd):
        sizes.append(os.fstat(fd).st_size)
        return real(fd)
    os.fsync = seen
    try:
        textfile.write_atomic(path, data)
        src = os.path.join(tmp_path, "src.bin")
        with open(src, "wb") as fh:
            fh.write(b"y" * 2_500_000)
        textfile.copy_atomic(src, os.path.join(tmp_path, "copy.bin"))
    finally:
        os.fsync = real
    check("files: when the data is forced to the disk, the temporary file holds all of it (the saver and the copy)",
          sizes == [3_000_000, 2_500_000], sizes)


def test_a_copy_keeps_its_read_only_mark_and_its_time(tmp_path, check):
    import stat
    src = os.path.join(tmp_path, "ro.txt")
    with open(src, "w", encoding="utf-8") as fh:
        fh.write("mine")
    os.utime(src, (1_000_000_000, 1_000_000_000))
    os.chmod(src, stat.S_IREAD)
    dst = os.path.join(tmp_path, "copy.txt")
    try:
        textfile.copy_atomic(src, dst)
        st = os.stat(dst)
        seen = (not st.st_mode & stat.S_IWRITE, int(st.st_mtime))
    finally:
        for p in (src, dst):
            if os.path.exists(p):
                os.chmod(p, stat.S_IWRITE)
    check("files: a copy keeps the read-only mark and the time, as shutil.copy2 kept them",
          seen == (True, 1_000_000_000), seen)


def test_a_first_start_cut_between_its_folders(place, monkeypatch, check):
    # (Targets renamed, Measurements copied but not renamed yet: the next start renames it)
    top, _prof = place
    seed = os.path.join(top, "seed")
    for rel in ("Targets/T.txt", "Measurements/M.txt"):
        p = os.path.join(seed, *rel.split("/"))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as fh:
            fh.write("20 1\n")
    monkeypatch.setattr(paths, "SEED", seed)
    os.makedirs(paths.TARGETS)
    with open(os.path.join(paths.TARGETS, "Mine.txt"), "w", encoding="utf-8") as fh:
        fh.write("mine")
    os.makedirs(paths.MEASUREMENTS + ".part")
    with open(os.path.join(paths.MEASUREMENTS + ".part", "M.txt"), "w", encoding="utf-8") as fh:
        fh.write("20 1\n")
    paths.first_start()
    check("first start: a whole copy left before its rename is renamed; the folder there is left as it is",
          os.listdir(paths.MEASUREMENTS) == ["M.txt"] and os.listdir(paths.TARGETS) == ["Mine.txt"]
          and not os.path.exists(paths.MEASUREMENTS + ".part"), (os.listdir(top)))


def test_a_copy_onto_a_file_in_use_gives_up_at_once_when_asked(tmp_path, check):
    # (the launcher's copy while the launcher runs: it waited a second of tries, then gave up as before)
    src = os.path.join(tmp_path, "pythonw.exe")
    dst = os.path.join(tmp_path, "AutoEQ Studio.exe")
    for p, data in ((src, b"new"), (dst, b"old")):
        with open(p, "wb") as fh:
            fh.write(data)
    held = open(dst, "rb")  # (open without delete sharing, as a running program's file: Windows refuses its replace)
    started = time.monotonic()
    try:
        textfile.copy_atomic(src, dst, retries=0)
        said = "copied"
    except PermissionError:
        said = "in use"
    finally:
        took = time.monotonic() - started
        held.close()
    check("files: a copy onto a file in use, with no retries, gives up at once and leaves it as it was",
          said == "in use" and took < 0.3 and open(dst, "rb").read() == b"old"
          and not [n for n in os.listdir(tmp_path) if n.endswith(".tmp")], (said, took))


def test_a_move_to_another_drive_of_a_file_in_use_leaves_no_duplicate(tmp_path, check):
    # (copied to the other drive, the source held by another program could not be removed: the file was then there
    # twice. Now the copy is taken back and the move fails as a whole)
    src = os.path.join(tmp_path, "a.txt")
    with open(src, "w", encoding="utf-8") as fh:
        fh.write("the file")
    dst = os.path.join(tmp_path, "other", "a.txt")
    os.makedirs(os.path.dirname(dst))
    real_replace, real_remove = os.replace, os.remove

    def no_rename(a, b):
        if a == src:
            raise OSError(17, "not the same drive (test)")
        return real_replace(a, b)

    def held(p):
        if p == src:
            raise PermissionError(32, "used by another process (test)")
        return real_remove(p)
    os.replace, os.remove = no_rename, held
    try:
        textfile.move_file(src, dst)
        said = "moved"
    except OSError as e:
        said = type(e).__name__
    finally:
        os.replace, os.remove = real_replace, real_remove
    check("files: a move whose source is in use leaves the file once, where it was",
          said == "PermissionError" and os.path.isfile(src) and not os.path.exists(dst), (said, os.listdir(tmp_path)))
