"""tests\\tracer: the tracer (ui\\trace_core.py, ui\\trace_window.py) and Windows' text reader (ui\\ocr.py).

What every file here shares: it starts from the same state, whatever ran before it (helpers.eq.file_reset: no run
going, nothing set aside, offline, the studio as new, no window left open), as the files of tests\\eq and
tests\\eq_screen do. A file that needs the tracer's window opens it from its own Make an EQ (the eq_screen fixture,
on the starting settings helpers.eqpage.OLD_START).
"""
import pytest

from helpers import eq


@pytest.fixture(scope="module", autouse=True)
def reset_before_file():
    eq.file_reset()


@pytest.fixture(autouse=True)
def text_reader_alone(monkeypatch):
    """The tests' stand-ins for the text reader say which labels are read. The look-alikes' labels are drawn sharply,
    so trace_auto.drawn_labels would read each one the stand-in leaves out: it is off here. Returns its real limits
    (DRAWN) for the test that turns it on."""
    from ui import trace_auto
    real = trace_auto.DRAWN
    monkeypatch.setattr(trace_auto, "DRAWN", None)
    return real

