"""A power cut in the middle of a save, for the tests of the files the app writes (tests\\*\\test_files_survive.py).
Every save of the app reaches os.fsync (textfile.write_atomic and copy_atomic, backup.make) before the file it saves
changes: power_cut() makes os.fsync fail there, as a power cut before the data is on the disk. What is checked:
the file is as it was before the save (or still not there), and no temporary file is left beside it."""
import contextlib
import os


@contextlib.contextmanager
def power_cut():
    """os.fsync fails while the block runs: each save stops before its rename."""
    real = os.fsync

    def cut(fd):
        raise OSError(5, "power cut (test)")
    os.fsync = cut
    try:
        yield
    finally:
        os.fsync = real


def snapshot(folder):
    """{path: bytes} of every file under folder."""
    out = {}
    for d, _subs, names in os.walk(folder):
        for n in names:
            p = os.path.join(d, n)
            with open(p, "rb") as fh:
                out[p] = fh.read()
    return out


def saved_under_cut(folder, save):
    """save() run during a power cut; returns (the error it raised or None, the files that differ from before as
    {path: (before, after)}, temporary files left). A save that stops before its rename changes nothing."""
    before = snapshot(folder)
    err = None
    with power_cut():
        try:
            save()
        except Exception as e:  # noqa: BLE001 - the save's own handling (a quiet cache gives none) is what is tested
            err = e
    after = snapshot(folder)
    changed = {p: (before.get(p), after.get(p)) for p in set(before) | set(after) if before.get(p) != after.get(p)}
    left = [p for p in after if p.endswith((".tmp", ".part", ".restoring"))]
    return err, changed, left
