"""Reading and writing the app's files: text the way different Windows PCs and programs write it, JSON, and writes
that never leave a half-written file behind.

Encodings: UTF-8 (with or without the byte-order mark Notepad adds), UTF-16 (Notepad's "Unicode", PowerShell's
">" redirect, some measurement software) and Windows-1252 (older programs, e.g. with "°" or "µ" in a header).

Frequency-response files: the parser (squiglink's) reads numbers separated by spaces, tabs or commas, with decimal
points. Files saved on a PC set to a European language often use decimal commas and semicolons instead
("20,5;85,3" or "20,5<tab>85,3", as Excel and REW write them there); those lines are rewritten so they read the
same. Lines that aren't numbers (headers, comments) are left as they are.
"""
import json
import os
import re
import threading
import time
import unicodedata

_DATA = re.compile(r"\s*[-+]?(\d|\.\d)")
_COMMA_DECIMAL = re.compile(r"\s*[-+]?\d+,\d+\s*[;\t ]\s*[-+]?\d")  # "20,5;85,3", "20,5<tab>85,3", "20,5 85,3"
RESERVED = {"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$", *(f"COM{i}" for i in range(1, 10)),
            *(f"LPT{i}" for i in range(1, 10)), *(f"{d}{s}" for d in ("COM", "LPT") for s in "\u00b9\u00b2\u00b3")}


def decode(raw):
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw[2:].decode("utf-16-le" if raw[:2] == b"\xff\xfe" else "utf-16-be", "replace")
    head = raw[:512]
    if len(head) >= 8 and head.count(0) > len(head) // 4:  # UTF-16 without the mark (plain text: every other byte 0)
        return raw.decode("utf-16-le" if head[1::2].count(0) >= head[0::2].count(0) else "utf-16-be", "replace")
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252", "replace")


def read(path):
    with open(path, "rb") as fh:
        return decode(fh.read())


TEXT_LIMIT = 20_000_000  # bytes: a curve or an EQ file chosen by the user (the largest real ones are under 1 MB)


def read_limited(path, most=TEXT_LIMIT):
    """read(), for a file the user chose: one over `most` bytes raises OSError with its words (a file of gigabytes
    chosen under "All files" was read whole on the window's thread, and the app froze or ran out of memory)."""
    with open(path, "rb") as fh:
        raw = fh.read(most + 1)
    if len(raw) > most:
        raise OSError(f"the file is larger than {most // 1_000_000} MB, so it isn't a curve or an EQ file")
    return decode(raw)


def encoding_of(path, default="utf-8"):
    """The encoding to write a file back in, so a program that wrote it still reads it: "utf-16" (with its mark),
    "utf-8-sig", "cp1252" for a file without a mark that isn't UTF-8 (Notepad's ANSI: as decode() reads it; written
    as UTF-8 its accented letters, a device's name in config.txt, changed), or default (UTF-8, or no file)."""
    try:
        with open(path, "rb") as fh:
            raw = fh.read(TEXT_LIMIT)
    except OSError:
        return default
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return "utf-16"
    if raw[:3] == b"\xef\xbb\xbf":
        return "utf-8-sig"
    try:
        raw.decode("utf-8")
    except UnicodeDecodeError:
        return "cp1252"
    return default


def normalize_fr(text):
    """Frequency-response text with decimal points and no semicolons (see above); anything else is unchanged."""
    text = text.replace("\0", "")
    lines = text.split("\n")
    data = [ln for ln in lines if _DATA.match(ln)]
    if not data:
        return text
    comma = sum(1 for ln in data if _COMMA_DECIMAL.match(ln)) >= len(data) / 2
    if not comma and not any(";" in ln for ln in data):
        return text
    out = []
    for ln in lines:
        if _DATA.match(ln):
            if comma:
                ln = re.sub(r"(?<=\d),(?=\d)", ".", ln)
            ln = ln.replace(";", "\t")
        out.append(ln)
    return "\n".join(out)


def read_fr(path):
    return normalize_fr(read_limited(path))


_EXT = re.compile(r"\.[A-Za-z][A-Za-z0-9]{0,4}$")  # a file's extension: ".txt", ".csv", ".json" (not ".1 - best fit")
_CUT_END = " .-,(["  # what a cut name may not end in: "…A (" of "…A (2)", a dash or a comma left alone


def _reserved(name):
    return name.split(".")[0].rstrip(" ").upper() in RESERVED  # ("CON .txt" and "CON.anything" are the console too)


def safe_name(name, fallback="file", max_len=150, keep_ext=True):
    """A file name Windows accepts: no \\ / : * ? " < > | or control characters, no trailing dots or spaces, not a
    reserved device name (CON, NUL, COM1…), and at most max_len characters. A name that is too long keeps its start
    (and its extension, a short one of letters and digits after the last period, when keep_ext): never a long text
    after a period ("v2.1 - best fit") taken for the extension. keep_ext=False: the caller adds the extension, so
    the whole name is the part that can be cut ("HD 600 Mk.II"). A cut name does not end in " (" or " -"."""
    # (no format character: a right-to-left override showed a file's name reversed, "graph\u202egnp.exe")
    name = "".join(ch for ch in (name or "") if unicodedata.category(ch) != "Cf")
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip().rstrip(". ")
    if _reserved(name):
        name = "_" + name
    if len(name) > max_len:  # (well within Windows' 260-character paths, with the app's folder in front)
        m = _EXT.search(name) if keep_ext else None
        ext = m.group(0) if m and 0 < m.start() and len(m.group(0)) < max_len else ""
        room = max_len - len(ext)
        cut = name[:room].rstrip(_CUT_END)
        if not cut:  # (a name of only "(", "-", "." … before its extension: the fallback, not ".txt" with no name)
            cut = (fallback or "file")[:room].rstrip(_CUT_END)
        if _reserved(cut + ext):  # (the cut can leave "CON" alone: "CON" and spaces before the rest)
            cut = ("_" + cut)[:room].rstrip(_CUT_END)
        name = cut + ext
    return name or fallback


# ---------------------------------------------------------------- writing, and JSON
def write_atomic(path, text, encoding="utf-8", newline=None, errors="strict"):
    """Write text (or bytes) in one step (a temporary file, then a rename), so a reader never sees half a file: another
    request reading settings.json, Equalizer APO reading its config. The temporary file is on the disk before the
    rename (fsync): after a crash or a power loss the file is the old one or the new one, never empty or half written.
    Windows refuses the rename while someone reads the file, so it is tried again for about a second."""
    tmp = f"{path}.{os.getpid()}-{threading.get_ident()}.tmp"  # (each writer its own: two at once never mix)
    try:
        with (open(tmp, "wb") if isinstance(text, bytes) else
              open(tmp, "w", encoding=encoding, newline=newline, errors=errors)) as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        for _ in range(40):
            try:
                os.replace(tmp, path)
                return
            except PermissionError:
                time.sleep(0.025)
        os.replace(tmp, path)
    except BaseException:  # (a disk full, the file kept open by another program: no temporary file left behind)
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def read_json(path, default=None):
    """A JSON file's contents, or default when it is missing or unreadable (a cache that can be rebuilt). Any
    encoding decode() knows (e.g. a settings file re-saved in Notepad as "Unicode")."""
    try:
        return json.loads(read(path))
    except (OSError, ValueError, RecursionError):  # (RecursionError: nesting deeper than Python reads)
        return default


def inside(path, folder):
    """Is path this folder or somewhere in it? (Not a folder beside it whose name starts the same: "inputs2".)"""
    p, f = os.path.normcase(os.path.abspath(path)), os.path.normcase(os.path.abspath(folder))
    return p == f or p.startswith(f.rstrip(os.sep) + os.sep)


def read_json_kept(path, kind):
    """A data file of the user's (history, EQs to compare) that is written back whole: its contents (a `kind`: list or
    dict), or an empty one when it isn't there. One that isn't that (a hand edit gone wrong, a cut-off copy) is kept as
    <file>.bad, said in the log, instead of being written over; one another program has open right now raises
    OSError, so nothing is written over it either."""
    if not os.path.exists(path):
        return kind()
    try:
        data = json.loads(read(path))
    except (ValueError, RecursionError):  # (RecursionError: nesting deeper than Python reads, kept aside as damaged)
        data = None
    if isinstance(data, kind):
        return data
    set_aside(path)
    return kind()


# (file, copy) of each set_aside() until taken: eq\service.handle adds them to its next answer; the Switcher takes
# its own (core._load)
_SET_ASIDE = []


def set_aside(path):
    """A file that can't be read, kept beside it as <file>.bad (<file>.2.bad … when there is one already: an
    earlier copy is never replaced), said in the log and to the page. Returns where it went."""
    bad, n = path + ".bad", 2
    while os.path.exists(bad):
        bad, n = f"{path}.{n}.bad", n + 1
    os.replace(path, bad)
    print(f"{path} couldn't be read: it is kept as {bad} and a new one is started.")
    _SET_ASIDE.append((path, bad))
    return bad


def set_aside_words(path, bad):
    """The words of one set_aside() for the person (the EQ part's files; the switcher's settings have their own)."""
    return f"Couldn't read {os.path.basename(path)}. Backed up as {os.path.basename(bad)} and created a new file."


def take_set_aside_files():
    """The (file, copy) pairs of set_aside() since it was last asked (for a caller with words of its own)."""
    pairs = list(_SET_ASIDE)
    _SET_ASIDE.clear()
    return pairs


def take_set_aside():
    """What set_aside() said since it was last asked ("" when nothing)."""
    return " ".join(set_aside_words(p, b) for p, b in take_set_aside_files())


def copy_atomic(src, dst, retries=40):
    """Copy a file in one step: its bytes streamed into a temporary file beside dst (any size: a file of gigabytes read
    whole ran out of memory), on the disk (fsync), its times and read-only mark kept as shutil.copy2 kept them, then
    renamed onto dst. An interrupted copy leaves the old file or none, never half of it."""
    import shutil
    tmp = f"{dst}.{os.getpid()}-{threading.get_ident()}.tmp"
    try:
        with open(src, "rb") as fin, open(tmp, "wb") as fout:
            shutil.copyfileobj(fin, fout, 1 << 20)
            fout.flush()
            os.fsync(fout.fileno())
        shutil.copystat(src, tmp)
        for _ in range(retries):  # (retries: tries of 25 ms while a reader holds dst; 0: at once, the caller goes on)
            try:
                os.replace(tmp, dst)
                return
            except PermissionError:
                time.sleep(0.025)
        os.replace(tmp, dst)
    except BaseException:
        try:
            if os.path.exists(tmp):
                os.chmod(tmp, 0o666)  # (a read-only copy can't be removed as it is)
            os.remove(tmp)
        except OSError:
            pass
        raise


def move_file(src, dst):
    """Move a file: a rename on the same drive (one step), else copy_atomic, then the source removed (shutil.move
    copied straight into dst on another drive: an interrupted move left half a file there)."""
    try:
        os.replace(src, dst)
    except OSError:
        if not os.path.isfile(src):
            raise
        had = os.path.exists(dst)
        copy_atomic(src, dst)
        try:
            os.remove(src)
        except OSError:  # (held by another program: the copy taken back, no file twice; the move fails as a whole)
            if not had:
                os.remove(dst)
            raise


def write_json(path, data, indent=None, quiet=True):
    """Save data as JSON (its folder made if needed). quiet: a cache that couldn't be written is simply not kept."""
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        write_atomic(path, json.dumps(data, indent=indent))
    except OSError:
        if not quiet:
            raise
