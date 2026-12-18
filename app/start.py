"""AutoEQ Studio starts here (AutoEQ Studio.bat, its Start menu shortcut when installed, or Windows at sign-in with
--tray).

One copy runs at a time: starting it again shows the running one's window. The app itself is ui\\app.py.
For the installer: --quit asks a running copy to quit (and waits until it has); --uninstall takes AutoEQ Studio out of
Equalizer APO's config.txt and removes this copy's Start with Windows entry (as Settings does), before its files go.

Nothing but main() runs here when the file is loaded: Windows starts the EQ part's fitting workers by loading this
file again in each one (multiprocessing's "spawn"), and they mustn't open the log, load Qt or start an app.

Anything that goes wrong is written to the log (paths.LOG), each line with its time; one that stops the app is also
said in a message box.
"""
import os
import sys
import time
import traceback
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402

# one copy per Windows user; a test copy (its own data or APO folder) has a channel of its own, so it can never reach
# the copy the user is running
_TEST = os.environ.get("AUTOEQSTUDIO_DATA") or os.environ.get("AUTOEQSTUDIO_APO_CONFIG") or \
    ("test build" if paths.TEST_BUILD else "")
SERVER = "AutoEQStudio-" + os.environ.get("USERNAME", "user") + \
    (f"-test{zlib.crc32(os.path.normcase(_TEST).encode()):08x}" if _TEST else "")
APP_ID = "AutoEQStudio.AutoEQStudio"  # (Windows' id for the app: the taskbar groups and pins it by this, as the
#                                      Start menu shortcut the installer makes says too)
MUTEX = "AutoEQStudioRunning" + ("-test" if paths.TEST_BUILD else "")  # (held while the app runs: tools\installer.iss
#                                                                        asks for it by this name)
_RUNNING = None


class _Stamped:
    def __init__(self, f):
        self.f, self.at_start = f, True

    def write(self, text):
        out = []
        for part in text.splitlines(keepends=True):
            if self.at_start:
                out.append(time.strftime("%Y-%m-%d %H:%M:%S  "))
            out.append(part)
            self.at_start = part.endswith("\n")
        return self.f.write("".join(out))

    def __getattr__(self, name):
        return getattr(self.f, name)


def open_log():
    os.makedirs(paths.DATA, exist_ok=True)
    if os.path.exists(paths.LOG) and os.path.getsize(paths.LOG) > 1_000_000:
        try:
            os.replace(paths.LOG, paths.LOG + ".old")
        except OSError:  # (held open, e.g. by another copy closing: this one just adds to it)
            pass
    log = _Stamped(open(paths.LOG, "a", encoding="utf-8", buffering=1))
    sys.stdout = sys.stderr = log


def _server_pid(sock):
    """The id of the process serving the one-copy channel this socket is connected to (Windows says it, from the
    channel's pipe), or 0 when it can't be told."""
    try:
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.GetNamedPipeServerProcessId.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.ULONG)]
        pid = wintypes.ULONG(0)
        if k32.GetNamedPipeServerProcessId(wintypes.HANDLE(int(sock.socketDescriptor())), ctypes.byref(pid)):
            return int(pid.value)
    except (AttributeError, OSError, ValueError):
        pass
    return 0


def _same_user(pid):
    """Whether that process runs as this Windows user (its token's user, compared as text). False when it can't be
    told: another user's process can't be opened, and a channel of another user's is not this app's."""
    import ctypes
    from ctypes import wintypes
    try:
        # (each handle typed: without, ctypes passes a 64-bit handle as a 32-bit int and the calls fail)
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        adv = ctypes.WinDLL("advapi32", use_last_error=True)
        k32.OpenProcess.restype = wintypes.HANDLE
        k32.GetCurrentProcess.restype = wintypes.HANDLE
        k32.CloseHandle.argtypes = [wintypes.HANDLE]
        k32.LocalFree.argtypes = [ctypes.c_void_p]
        adv.OpenProcessToken.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE)]
        adv.GetTokenInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD,
                                            ctypes.POINTER(wintypes.DWORD)]
        adv.ConvertSidToStringSidW.argtypes = [ctypes.c_void_p, ctypes.POINTER(wintypes.LPWSTR)]

        def user_of(process):
            token = wintypes.HANDLE()
            if not adv.OpenProcessToken(process, 0x0008, ctypes.byref(token)):  # (TOKEN_QUERY)
                return None
            try:
                size = wintypes.DWORD(0)
                adv.GetTokenInformation(token, 1, None, 0, ctypes.byref(size))  # (TokenUser: its size first)
                buf = ctypes.create_string_buffer(size.value)
                if not adv.GetTokenInformation(token, 1, buf, size, ctypes.byref(size)):
                    return None
                text = wintypes.LPWSTR()
                sid = ctypes.cast(buf, ctypes.POINTER(ctypes.c_void_p))[0]  # (TOKEN_USER's first field: the SID)
                if not adv.ConvertSidToStringSidW(sid, ctypes.byref(text)):
                    return None
                out = text.value
                k32.LocalFree(text)
                return out
            finally:
                k32.CloseHandle(token)
        other = k32.OpenProcess(0x1000, False, pid)  # (PROCESS_QUERY_LIMITED_INFORMATION)
        if not other:
            return False
        try:
            theirs = user_of(other)
        finally:
            k32.CloseHandle(other)
        mine = user_of(k32.GetCurrentProcess())
        return theirs is not None and theirs == mine
    except (AttributeError, OSError, ValueError):
        return False


def _qt_args(argv):
    """What Qt is given of the command line: the program's name only. Qt reads its own options there
    (-platformpluginpath loads the libraries of a folder, -stylesheet a file); the app's own (--tray, --quit) are read
    from sys.argv."""
    return list(argv[:1])


def _wait_process_gone(pid, seconds):
    """True when that process has ended within `seconds`, False when it still runs, None when it can't be watched."""
    import ctypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    handle = k32.OpenProcess(0x00100000, False, pid)  # (SYNCHRONIZE: only to wait for it)
    if not handle:
        return True if ctypes.get_last_error() == 87 else None  # (87: no such process: it has ended already)
    try:
        return k32.WaitForSingleObject(handle, int(seconds * 1000)) == 0
    finally:
        k32.CloseHandle(handle)


def ask_running(message, wait_gone=0.0):
    """Send the running copy a message ("show", "quit"): None when none runs, else True. wait_gone: seconds to wait
    until it has quit (then False when it hasn't by then). That copy's own process is waited for: during a restart
    after a restore a new copy takes over the channel the moment the old one has gone, so a channel that's still
    answering doesn't mean the copy asked is still running."""
    from PySide6.QtNetwork import QLocalSocket
    sock = QLocalSocket()
    sock.connectToServer(SERVER)
    if not sock.waitForConnected(500):
        return None
    serving = _server_pid(sock)
    # (a channel of the same name made by another Windows user's program, first: not this app, nothing is sent and
    # this copy starts. A server that can't be told stays trusted, as before)
    if serving and not _same_user(serving):
        sock.abort()
        return None
    serving = serving if wait_gone else 0
    sock.write(message)
    sock.waitForBytesWritten(500)
    sock.disconnectFromServer()
    if serving:
        gone = _wait_process_gone(serving, wait_gone)
        if gone is not None:
            return gone
    t = time.time()  # (its process can't be told or watched: wait until the channel has gone quiet)
    while wait_gone and time.time() - t < wait_gone:
        probe = QLocalSocket()
        probe.connectToServer(SERVER)
        if not probe.waitForConnected(300):
            return True
        probe.abort()
        time.sleep(0.3)
    return not wait_gone


def uninstall():
    """Before the installer removes the program: AutoEQ Studio's line out of APO's config.txt (the lines it turned off
    on again: every device back to APO's own configuration) and this copy's Start with Windows entry (another copy's
    is left). Your files and the profiles' EQ files stay."""
    from switcher.apo import Apo
    from ui import winsys
    install, config = paths.apo_folders()
    apo = Apo(config, install)
    if apo.found and apo.includes_studio():
        apo.remove_line()
        print("Uninstall: AutoEQ Studio taken out of Equalizer APO's config.txt")
    if winsys.autostart_on():
        winsys.set_autostart(False)
        print("Uninstall: Start with Windows turned off")


def main():
    # the maths libraries' threads, before anything loads numpy (eq\__init__.py says why; the EQ screen imports numpy
    # before the eq package)
    for v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ.setdefault(v, "1")
    if "--quit" in sys.argv or "--uninstall" in sys.argv:  # (the installer's: no window)
        from PySide6.QtCore import QCoreApplication
        QCoreApplication(_qt_args(sys.argv))
        gone = ask_running(b"quit", wait_gone=15) is not False
        if "--uninstall" in sys.argv:
            open_log()
            uninstall()
        return 0 if gone else 1
    import ctypes
    try:  # (the taskbar shows AutoEQ Studio's own icon and pins it as AutoEQ Studio, not as Python)
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
    except (AttributeError, OSError):
        pass
    from PySide6.QtNetwork import QLocalServer, QLocalSocket
    from PySide6.QtWidgets import QApplication
    qapp = QApplication(_qt_args(sys.argv))
    qapp.setApplicationName("AutoEQ Studio")
    qapp.setApplicationVersion(paths.VERSION)
    qapp.setQuitOnLastWindowClosed(False)
    # one copy: a second start asks the first to show its window, then ends (before the log is touched: the running
    # copy has it open)
    if "--restarted" in sys.argv:  # (started by the copy that's quitting, after a restore: wait until it's gone)
        t = time.time()
        probe = QLocalSocket()
        probe.connectToServer(SERVER)
        while probe.waitForConnected(300) and time.time() - t < 15:
            probe.abort()
            time.sleep(0.3)
            probe.connectToServer(SERVER)
    if ask_running(b"show"):
        return 0
    open_log()
    from ui.app import App
    server = QLocalServer()
    server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)  # (this Windows user's programs only)
    QLocalServer.removeServer(SERVER)
    server.listen(SERVER)
    if not _TEST or paths.TEST_BUILD:  # (the installer sees by it that AutoEQ Studio runs, and offers to close it:
        #                                tools\installer.iss)
        global _RUNNING
        _RUNNING = ctypes.windll.kernel32.CreateMutexW(None, False, MUTEX)
    app = App(qapp, show="--tray" not in sys.argv)
    try:  # (Start with Windows on: listed as "AutoEQ Studio" in Task Manager, not "pythonw"; ui\winsys.py)
        from ui import winsys
        winsys.autostart_refresh()
    except OSError:
        pass

    def other_start():
        sock = server.nextPendingConnection()
        if sock:  # ("show": another start; "quit": the installer, before it updates or removes the program)
            sock.readyRead.connect(lambda: said(sock))
            sock.disconnected.connect(sock.deleteLater)

    def said(sock):
        """Only the two words, whole: any message with "quit" in it closed the app, any other brought it to the front,
        and a message was read whatever its length."""
        word = bytes(sock.read(16)).strip()
        if word == b"quit":
            app.quit()
        elif word == b"show":
            app.win.show_front()
    server.newConnection.connect(other_start)
    print(f"AutoEQ Studio {paths.VERSION} started ({'installed' if paths.INSTALLED else 'from its folder'}; "
          f"APO config folder: {app.sw.apo.config})")
    return qapp.exec()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        traceback.print_exc()
        if not os.environ.get("AUTOEQSTUDIO_NO_MESSAGE_BOX"):  # (the tests' copies: a box nobody clicks would hang them)
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, "AutoEQ Studio couldn't start:\n\n" + traceback.format_exc(limit=3)
                                             + f"\n\nCheck {paths.LOG} for details.", "AutoEQ Studio",
                                             0x10)
        sys.exit(1)
