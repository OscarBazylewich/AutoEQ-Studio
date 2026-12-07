"""Online or offline: one switch for the whole app (Settings' tick box Offline, saved in data\\settings.json).

Offline, AutoEQ Studio never connects to the internet: no database lists, no downloads, no looking things up. It uses
only what's on this PC (your files, curves downloaded before, the lists it has). Online, it does both. Every connection
the app makes goes through check() first (eq\\databases.py's _get is the one place it downloads), so nothing can slip
past the switch; a link you click to a website (e.g. Equalizer APO's) is turned off too while offline.
"""
_state = {"offline": False}
# (a link to a website clicked while offline. Every offline message says what to do: untick Offline in Settings,
# the one control since 2026-12-06, when the top bar's Online went)
OFFLINE_WEBSITES = "Offline: untick Offline in Settings to open websites"
_listeners = []


class Offline(OSError):
    """Something needed the internet while the app is offline (the message says what to do)."""


def offline():
    return _state["offline"]


def set_offline(on):
    on = bool(on)
    if on != _state["offline"]:
        _state["offline"] = on
        for fn in list(_listeners):
            try:
                fn(on)
            except RuntimeError as e:  # (a window that's gone: Qt says "already deleted"; it's let go)
                if "already deleted" not in str(e):
                    raise
                _listeners.remove(fn)


def on_change(fn):
    """fn(offline) is called whenever the switch changes."""
    _listeners.append(fn)


def check(what=None):
    """Raise Offline when the app is offline: call before any connection."""
    if _state["offline"]:
        raise Offline((f"{what}: " if what else "") + "Offline. Untick Offline in Settings to download.")
